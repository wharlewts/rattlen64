"""Guest-only comparison of busy counter clears with an active frozen queue."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from itertools import product
from pathlib import Path
import json
import re
import subprocess
import tempfile

from audit_pair import digest, read, require, validate_rom
from candidate import decode_candidate
from check_dpclear import Checker, GROUPS, HEADERS, HERE
import physical
import run
import terminal

PLAN = "4983f1ada94f2199db0482f657d93aa78b3e6d6ab6a5d35109d6233da8ad1825"
ARCHIVE = HERE/"dpclear.json"
END = terminal.START+70*8
LANES = ("overlap","wait")
KEYS = list(product(("original","corrected"), LANES, GROUPS, (False,True), range(3)))
# Synchronous expected fields in the transport are independent of the active timing model.
SYNC = [0,0,0,END,32,2,END,32,0,0,0,0,2,END,32,32,END,32,END,32,END,0,
        *terminal.RECOVERY,*terminal.GUARDS]


@contextmanager
def registered():
    old, cases = run.PLATFORM, physical.cases
    expected = {(h+j,i):word for h in HEADERS for j in range(5)
                for i,word in enumerate(SYNC if j else [terminal.COMPLETE])}
    require(not set(GROUPS) & (run.GROUPS.keys() | run.CHECKPOINTS.keys() | physical.CHECKS.keys())
            and not expected.keys() & run.EXPECTED.keys(), "profile collision")

    def catalog(group, discovery=False):
        rows = cases(group, discovery)
        if group in GROUPS:
            for row in rows:
                row["replay_cmd"] = 'python3 -B tests/hw_probes/dpclear.py --model "$ROOT" "$INITIAL" "$CORRECTED"'
        return rows

    try:
        run.PLATFORM = (*old, *GROUPS)
        run.EXPECTED.update(expected)
        physical.cases = catalog
        for i,g in enumerate(GROUPS):
            run.GROUPS[g] = (HEADERS[i], HEADERS[i]+1, [1]+[31]*4)
            run.CHECKPOINTS[g] = (63,)
            physical.CHECKS[g] = Checker(i)
        yield
    finally:
        run.PLATFORM, physical.cases = old, cases
        for g in GROUPS:
            del run.GROUPS[g], run.CHECKPOINTS[g], physical.CHECKS[g]
        for key in expected:
            del run.EXPECTED[key]


def images(root):
    result = {}
    for g in GROUPS:
        folder = root/g
        info = read(folder/"bundle_manifest.json")
        require(info["discovery"] is True, "discovery required")
        for silent in (False, True):
            label = g+("-silent" if silent else "")
            rom = (folder/(label+".z64")).read_bytes()
            validate_rom(rom, info["profiles"][label], g)
            require(read(folder/(label+".json")) == physical.cases(g, True), "wrong cases")
            result[g,silent] = rom
    return result


def execute(key, roms, runners):
    variant, lane, group, silent, ordinal = key
    token = int.from_bytes(sha256(f"dpedge-offline-v1/{ordinal}".encode()).digest()[:8], "big")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"model.z64"
        with path.open("wb") as f:
            f.write(roms[group, silent])
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8, "big"))
        exe = runners[variant,lane]
        proc = subprocess.run([exe, path, str(run.LIMIT), "--pipeline"], timeout=120,
                              check=True, capture_output=True)
    steps, rows = decode_candidate(group, token, proc.stdout, silent)
    primer = int(re.search(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", proc.stdout)[1])
    return dict(key=list(key), primer=primer, steps=steps, stdout=digest(proc.stdout), words=[r[6] for r in rows])


def model(root, initial, corrected):
    roms = images(root)
    runners = {("original",l):initial/f"{l}-23-42" for l in LANES}
    runners.update({("corrected",l):corrected/l for l in LANES})
    hashes = {v+"-"+l:digest(path.read_bytes()) for (v,l),path in runners.items()}
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda key: execute(key, roms, runners), KEYS))
    return dict(plan=PLAN, images={g+("-silent" if s else ""):digest(b) for (g,s),b in roms.items()},
                runners=hashes, rows=rows)


def trials(words):
    require(len(words)==125 and words[0]==terminal.COMPLETE and
            all(type(w) is int and 0<=w<2**32 for w in words), "bad stage or word")
    for i in range(4):
        row = words[1+31*i:32+31*i]
        require(row[0]==0 and row[17:]==[32,END,32,END,0,*terminal.RECOVERY,*terminal.GUARDS],
                "hold, idle, ACK, recovery or guards")
        require(all(terminal.START<=row[j]<=END and not row[j]&7 for j in (3,6,13,16))
                and all(not row[j]&~0x777 for j in (1,2,5,12))
                and not row[15]&~0x77720 and all(row[j] in (0,32) for j in (4,7,14)),
                "invalid read")
        yield i,row


def check(row, code, corrected):
    status = 0x162 if corrected else 0x162 ^ (code<<5)
    post = [int(not code&2), int(not code&1)]
    return dict(active=row[1]&terminal.BUSY and row[2]&terminal.BUSY and row[4]==0,
                before=row[5]==0x162 and terminal.START<row[6]<END and row[7:10]==[0,1,1],
                raw=row[10:12]==post, busy=row[12]==status, paused=row[13:15]==[row[6],0],
                advanced=row[16]>row[13] and not (row[15]>>8)&2)


def score(doc):
    require(doc["plan"]==PLAN==digest((HERE/"dpclear-plan.md").read_bytes()), "changed prediction")
    runner_hash = "7caf470e824151818e5c944cb0053b7af4e278b70f272afaf67018e070c5287d"
    require(digest(json.dumps(doc["runners"],sort_keys=True).encode())==runner_hash, "wrong runners")
    images = doc["images"]
    require(set(images)=={g+s for g in GROUPS for s in ("","-silent")}
            and len(set(images.values()))==4 and all(re.fullmatch("[0-9a-f]{64}",v)
            for v in images.values()), "wrong images")
    matched, original, offsets, seen = {}, {}, [set() for _ in range(4)], set()
    errors, drift, changed, unexpected = [], [], 0, []
    for key,record in zip(KEYS,doc["rows"],strict=True):
        variant, lane, group, silent, ordinal = key
        require(record["key"]==list(key) and type(record["key"][3]) is bool
                and all(type(record[k]) is int and 0<record[k]<=run.LIMIT for k in ("steps","primer"))
                and re.fullmatch("[0-9a-f]{64}",record["stdout"]), "job identity")
        identity = (*key[:-1],record["stdout"])
        require(identity not in seen, "duplicate challenge")
        seen.add(identity)
        words = record["words"]
        if matched.setdefault((variant,lane,group,ordinal),words)!=words:
            drift.append(key)
        for i,row in trials(words):
            code = 3-i if group==GROUPS[1] else i
            offsets[i].add((row[6]-terminal.START)//8)
            tests = check(row, code, variant=="corrected")
            if not all(tests.values()):
                errors.append([key,i,[k for k,v in tests.items() if not v]])
            sample = lane,group,silent,ordinal,i
            if variant=="original":
                original[sample] = row
            else:
                delta = [a^b for a,b in zip(original[sample],row)]
                changed += bool(delta[12])
                if delta!=[0]*12+[code<<5]+[0]*18:
                    unexpected.append(sample)
    return dict(jobs=len(KEYS), trials=4*len(KEYS), deviations=errors, observer_drift=drift,
                frozen_commands=[sorted(s) for s in offsets], changed=changed, unexpected=unexpected)


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--build",type=Path,nargs=3)
    modes.add_argument("--model",type=Path,nargs=3)
    args = parser.parse_args()
    with registered():
        if args.build:
            root, reference, license_file = args.build
            root.mkdir(parents=True)
            for group in GROUPS:
                physical.build_pair(group, reference.resolve(), license_file, root/group, discovery=True)
            images(root)
        else:
            doc = model(*args.model) if args.model else read(ARCHIVE)
            result = score(doc)
            print(json.dumps(doc if args.model else result,separators=(",",":")))
