"""Warm, matched model-only DP terminal boundary experiment."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import struct
import re
import tempfile

import audit_pair
from audit_pair import digest, require
from candidate import decode_candidate
from check_dpedge import Checker, groups, HERE, LENGTHS
import physical
import run
import terminal

PLAN = "4790ed3bb6c426732ffef7312196862fff48115b0b53d43826da6cea3d434f3c"
REVERSE = "a2adafc9ca6857ef6635d6df59e839ae14fc112cc0c0165fedde0037a73d9324"
KEYS = list(product((42, 47), ("overlap", "wait"), LENGTHS, (False, True), range(3)))
ARCHIVE = HERE/"dpedge-results.json"


def layout(n, reverse=False):
    header = 3300+10*LENGTHS.index(n)
    expected = {}
    for (cid, i), word in terminal.EXPECTED.items():
        if word in (0x2e0230, 0x2e0270):
            word += 8*(n-70)
        if reverse and i in (2, 5, 8, 11, 13, 15, 17):
            word ^= 4 if i < 11 else 4 << 8
        expected[header+cid-2620, i] = word
    return (header, header+1, [1]+[31]*4), expected


@contextmanager
def registered(reverse=False):
    names = groups(reverse)
    old, cases = run.PLATFORM, physical.cases
    words = {k: w for n in LENGTHS for k, w in layout(n, reverse)[1].items()}
    require(not set(names) & (run.GROUPS.keys() | run.CHECKPOINTS.keys() | physical.CHECKS.keys())
            and not words.keys() & run.EXPECTED.keys(), "profile collision")

    def catalog(group, discovery=False):
        rows = cases(group, discovery)
        if group in names:
            for row in rows:
                row["replay_cmd"] = 'python3 -B tests/hw_probes/dpedge.py --model "$BUNDLES" "$A" "$B" "$C" "$D"'
                if reverse:
                    row["replay_cmd"] += " --reverse"
        return rows

    try:
        physical.cases = catalog
        run.PLATFORM = (*old, *names)
        run.EXPECTED.update(words)
        for n, g in zip(LENGTHS, names):
            run.GROUPS[g] = layout(n, reverse)[0]
            run.CHECKPOINTS[g] = (63,)
            physical.CHECKS[g] = Checker(n, reverse)
        yield
    finally:
        physical.cases, run.PLATFORM = cases, old
        for g in names:
            del run.GROUPS[g], run.CHECKPOINTS[g], physical.CHECKS[g]
        for k in words:
            del run.EXPECTED[k]


def images(root, reverse):
    names = groups(reverse)
    result = {}
    for n, g in zip(LENGTHS, names):
        p = root/g
        info = audit_pair.read(p/"bundle_manifest.json")
        require(info["discovery"] is True, "wrong transport")
        for silent in (False, True):
            name = g + ("-silent" if silent else "")
            rom = (p/(name+".z64")).read_bytes()
            audit_pair.validate_rom(rom, info["profiles"][name], g)
            require(info["profiles"][name]["address"] == 0x80000690
                    and audit_pair.read(p/(name+".json")) == physical.cases(g, True), "wrong cases")
            result[n, silent] = rom
    return result


def execute(key, roms, runners, reverse):
    service, lane, n, silent, i = key
    token = int.from_bytes(sha256(f"dpedge-offline-v1/{i}".encode()).digest()[:8], "big")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"model.z64"
        with path.open("wb") as f:
            f.write(roms[n, silent])
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8, "big"))
        p = subprocess.run([runners[service, lane], path, str(run.LIMIT), "--pipeline"],
                           check=True, capture_output=True, timeout=120)
    steps, rows = decode_candidate(groups(reverse)[LENGTHS.index(n)], token, p.stdout, silent)
    primer = int(re.search(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", p.stdout)[1])
    return dict(key=list(key), steps=steps, primer=primer, stdout=digest(p.stdout), words=[r[6] for r in rows])


def model(root, paths, reverse):
    roms = images(root, reverse)
    runners = dict(zip(product((42, 47), ("overlap", "wait")), paths, strict=True))
    with ThreadPoolExecutor(max_workers=4) as pool:
        runs = list(pool.map(lambda k: execute(k, roms, runners, reverse), KEYS))
    return dict(protocol=REVERSE if reverse else PLAN, images=[digest(r) for r in roms.values()],
                runners=[digest(p.read_bytes()) for p in paths], runs=runs)


def windows(n, words, reverse=False):
    require(len(words) == 125 and all(type(w) is int and 0 <= w < 2**32 for w in words)
            and words[0] == terminal.COMPLETE, "failed recovery stage or invalid word")
    out = []
    for j in range(4):
        end = terminal.START + 8*(n+8*(j//2))
        row = words[1+j*31:32+j*31]
        samples = [tuple(row[i:i+3]) for i in (2, 5, 8)]
        samples.extend((row[i] >> 8, row[i+1], row[i] & 255) for i in range(11, 21, 2))
        status, current, irq = zip(*samples)
        require(row[0] == 0 and row[21:] == [0, *terminal.RECOVERY, *terminal.GUARDS]
                and status[-1] == 0 and current[-1] == end, "idle, ACK or guard")
        flag = 4 if (j in (1, 2)) != reverse else 0
        require(not row[1] & ~0x770 and row[1] & terminal.BUSY and status[0] & terminal.BUSY
                and all(not s & ~0x777 and s & 7 == flag for s in status[:-1]), "FLUSH or bracket")
        require(all(terminal.START <= c <= end and not c & 7 for c in current)
                and tuple(sorted(current)) == current and all(v in (0, 32) for v in irq)
                and tuple(sorted(irq)) == irq and irq[-2] == 32, "CURRENT or IRQ")
        out.append(samples)
    return out


def score(doc, reverse=False):
    if reverse:
        require(doc["protocol"] == REVERSE == digest((HERE/"dpedge-reverse-plan.md").read_bytes()), "reverse plan")
    require((reverse or doc["protocol"] == PLAN) and PLAN == digest((HERE/"dpedge-plan.md").read_bytes()), "changed plan")
    for field in ("images", "runners"):
        hashes = doc[field]
        require(len(set(hashes)) == len(hashes) == 4 and all(len(h) == 64 and
                bytes.fromhex(h).hex() == h for h in hashes), "wrong inventory")
    errors, offsets, drift, matched = [], {}, [], {}
    require(len({(row["key"][1], row["stdout"]) for row in doc["runs"]}) == len(KEYS), "repeated stdout")
    for key, row in zip(KEYS, doc["runs"], strict=True):
        service, lane, n, silent, ordinal = key
        require(row["key"] == list(key) and type(row["key"][3]) is bool and
                all(type(row[k]) is int and 0 < row[k] <= run.LIMIT for k in ("steps", "primer"))
                and re.fullmatch("[0-9a-f]{64}", row["stdout"]), "job identity")
        words = row["words"]
        pair = service, lane, n, ordinal
        if matched.setdefault(pair, words) != words:
            drift.append(pair)
        for j, samples in enumerate(windows(n, words, reverse)):
            status, current, irq = samples[2]
            count = (current-terminal.START)//8
            length = n+8*(j//2)
            label = f"{service}/{length}"
            offsets.setdefault(label, []).append(count)
            if irq or (count == length) != (service == 42 and j < 2):
                errors.append([*key, j, status, count, irq])
    return dict(drift=drift, errors=errors, commands={k: sorted(set(v)) for k,v in offsets.items()})


def compare_images(original, reversed_images):
    for (n, silent), rom in original.items():
        base = rom[0x1960:]
        reverse = reversed_images[n, silent][0x1960:]
        a, b = [struct.pack(">125I", *layout(n, rev)[1].values()) for rev in (False, True)]
        k, r = Checker(n).KERNEL, Checker(n, True).KERNEL
        require(base.count(a) == base.count(k) == 1 and
                base.replace(a, b).replace(k, r) == reverse, "unmatched payload")


def reversal(a, b):
    score(a)
    score(b, True)
    require(a["runners"] == b["runners"] and len(set(a["images"]+b["images"])) == 8,
            "mismatched runners or duplicate image")
    changed, misses, deltas = [], [], {"steps": [], "primer": []}
    for old, new in zip(a["runs"], b["runs"], strict=True):
        service, _, n, _, _ = key = old["key"]
        for field in deltas:
            deltas[field].append(new[field]-old[field])
        flags = [x ^ y for x,y in zip(layout(n)[1].values(), layout(n, True)[1].values())]
        if [x ^ y for x,y in zip(old["words"], new["words"])] != flags:
            changed.append(key)
        for j, samples in enumerate(windows(n, new["words"], True)):
            length = n+8*(j//2)
            early = min(length, 76) if service == 42 else (74 if not j else 70)
            middle = 82 if service == 47 and length == 84 else length
            for i, count in enumerate((early, middle, length), 2):
                _, current, irq = samples[i]
                if current != terminal.START+8*count or irq != (32 if i == 4 else 0):
                    misses.append([*key, j, i, current, irq])
    return dict(changed=changed, misses=misses, **{k: [min(v), max(v)] for k,v in deltas.items()})


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--build", type=Path, nargs=3)
    mode.add_argument("--model", type=Path, nargs=5)
    mode.add_argument("--pairs", type=Path, nargs=2)
    cli.add_argument("--reverse", action="store_true")
    args = cli.parse_args()
    if args.pairs:
        with registered():
            normal = images(args.pairs[0], False)
        with registered(True):
            compare_images(normal, images(args.pairs[1], True))
        print(json.dumps(reversal(audit_pair.read(ARCHIVE), audit_pair.read(HERE/"dpedge-reverse.json"))))
        raise SystemExit()
    names = groups(args.reverse)
    with registered(args.reverse):
        if args.build:
            root, ref, license_file = args.build
            root.mkdir(parents=True)
            for group in names:
                physical.build_pair(group, ref.resolve(), license_file, root/group, discovery=True)
            images(root, args.reverse)
        else:
            data = model(args.model[0], args.model[1:], args.reverse) if args.model else audit_pair.read(HERE/"dpedge-reverse.json" if args.reverse else ARCHIVE)
            result = score(data, args.reverse)
            print(json.dumps(data if args.model else result, separators=(",", ":")))
