"""Guest-only comparison of early and late frozen redirects."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from itertools import product
from pathlib import Path
import json
import re

from audit_pair import digest, read, require, validate_rom
from dpclear import execute
from check_dpredirect import Checker, GROUPS, HEADERS, HERE
import physical
import run
import terminal

PLAN = "1a140c618d151b15b7e9b7922d99c245b0de14f9f13d93ffa1f3fed3986db908"
ARCHIVE = HERE/"dpredirect.json"
END = terminal.START+24*8
LANES = ("overlap","wait")
KEYS = list(product(("original","first","corrected"), LANES, GROUPS, (False,True), range(3)))
# Synchronous expected fields in the transport are independent of the active timing model.
SYNC = [0,0,2,END,32,2,END,32,END,0,32,0,0,END,0,0,END,0,END,0,END,0,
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
                row["replay_cmd"] = 'python3 -B tests/hw_probes/dpredirect.py --model "$ROOT" "$INITIAL" "$FIRST" "$CORRECTED"'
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


def model(root, initial, first, corrected):
    roms = images(root)
    runners = {("original",l):initial/f"{l}-23-42" for l in LANES}
    runners.update({("first",l):first/l for l in LANES})
    runners.update({("corrected",l):corrected/l for l in LANES})
    hashes = {v+"-"+l:digest(path.read_bytes()) for (v,l),path in runners.items()}
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(lambda key: execute(key, roms, runners), KEYS))
    return dict(plan=PLAN, images={g+("-silent" if s else ""):digest(b) for (g,s),b in roms.items()},
                runners=hashes, rows=rows)



def pack(doc):
    indices, vectors, rows = {}, [], []
    for row in doc["rows"]:
        vector = tuple(row["words"])
        if vector not in indices:
            indices[vector] = len(vectors)
            vectors.append(list(vector))
        rows.append([row["key"], row["primer"], row["steps"], row["stdout"], indices[vector]])
    return dict(doc,vectors=vectors,rows=rows)


def trials(words):
    require(len(words)==125 and words[0]==terminal.COMPLETE and
            all(type(w) is int and 0<=w<2**32 for w in words), "bad stage or word")
    for i in range(4):
        row = words[1+31*i:32+31*i]
        require(row[0]==0 and row[20:]==[END,0,*terminal.RECOVERY,*terminal.GUARDS]
                and row[19] in (0,32), "idle, ACK, recovery or guards")
        require(all(terminal.START<=row[j]<=END and not row[j]&7 for j in (3,6,8,13,16,18))
                and all(not row[j]&~0x777 for j in (1,2,5,9,12))
                and all(not row[j]&~0x77720 for j in (15,17))
                and all(row[j] in (0,32) for j in (4,7,10,11,14)), "invalid read")
        yield i,row


def check(row, arm, version):
    drain, redirect = divmod(arm,2)
    status = 0x62 if drain else 0x122
    before = END if drain else terminal.START
    after = END-8 if redirect else before
    if drain:
        progress = row[8]==END
    elif redirect:
        progress = row[8]==(END if version=="first" else END-8)
    else:
        progress = row[8]==terminal.START if version=="original" else row[8]>=terminal.START+16
    irq = 32 if drain and redirect else 0
    return dict(frozen=row[2:5]==[status,before,0],
                intervention=row[5:8]==[status,after,0],
                progress=progress, first=row[10]==32, ack=row[11]==0,
                held=row[17:20]==[irq,END,irq])


def score(doc):
    require(doc["plan"]==PLAN==digest((HERE/"dpredirect-plan.md").read_bytes()), "changed prediction")
    runner_hash = "f8939041e7b512b177c20fd7e93b91d16e095f2641c77fe3fa8a6be368054a79"
    require(digest(json.dumps(doc["runners"],sort_keys=True).encode())==runner_hash, "wrong runners")
    images = doc["images"]
    require(set(images)=={g+s for g in GROUPS for s in ("","-silent")}
            and len(set(images.values()))==8 and all(re.fullmatch("[0-9a-f]{64}",v)
            for v in images.values()), "wrong images")
    paired, seen, used, progress = {}, set(), set(), {}
    errors, drift, acked, second = [], [], 0, 0
    for key,record in zip(KEYS,doc["rows"],strict=True):
        version,lane,group,silent,ordinal = key
        desc,primer,steps,stdout,index = record
        require(desc==list(key) and type(desc[3]) is bool and all(type(n) is int and 0<n<=run.LIMIT
                for n in (steps,primer)) and re.fullmatch("[0-9a-f]{64}",stdout), "job identity")
        identity = (*key[:-1],stdout)
        require(identity not in seen, "duplicate challenge")
        seen.add(identity)
        require(type(index) is int and 0<=index<len(doc["vectors"]), "bad word index")
        used.add(index)
        words = doc["vectors"][index]
        if paired.setdefault((version,lane,group,ordinal),words)!=words:
            drift.append(key)
        arm = GROUPS.index(group)
        for i,row in trials(words):
            tests = check(row,arm,version)
            if not all(tests.values()):
                errors.append([key,i,[k for k,v in tests.items() if not v]])
            acked += tests["first"] and tests["ack"]
            second += row[17]==32
            sample = f"{version}-{arm}"
            progress.setdefault(sample,[set(),set()])[int(i>0)].add((row[8]-terminal.START)//8)
    require(used==set(range(len(doc["vectors"]))), "unused vectors")
    return dict(jobs=len(KEYS), trials=4*len(KEYS), deviations=errors, observer_drift=drift,
                acked=acked, second=second, first_current={k:[sorted(x) for x in pair]
                                                          for k,pair in progress.items()})


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--build",type=Path,nargs=3)
    modes.add_argument("--model",type=Path,nargs=4)
    args = parser.parse_args()
    with registered():
        if args.build:
            root, reference, license_file = args.build
            root.mkdir(parents=True)
            for group in GROUPS:
                physical.build_pair(group, reference.resolve(), license_file, root/group, discovery=True)
            images(root)
        else:
            doc = pack(model(*args.model)) if args.model else read(ARCHIVE)
            result = score(doc)
            print(json.dumps(doc if args.model else result,separators=(",",":")))
