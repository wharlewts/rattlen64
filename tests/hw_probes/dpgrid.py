"""Validate a matched timing discriminator over the 11 tied retirement models."""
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
from check_dpgrid import Checker, name
import dpedge
import physical
import run

HERE = Path(__file__).resolve().parent
PLAN = "cc459a514938e3b6853f7e8d381940f982fb17e3c60635985f98845591dbc701"
PADS = tuple(range(7,14))
MODELS = [(start, cost) for start in (23,24) for cost in range(42,48) if start+cost <= 70]
ORDERS = ("overlap", "wait")


@contextmanager
def registered():
    names = [name(p) for p in PADS]
    with dpedge.registered():
        old, cases = run.PLATFORM, physical.cases
        require(not set(names) & (run.GROUPS.keys() | run.CHECKPOINTS.keys() | physical.CHECKS.keys()),
                "profile collision")

        def catalog(group, discovery=False):
            rows = cases(group, discovery)
            if group in names:
                for row in rows:
                    row["replay_cmd"] = 'python3 -B tests/hw_probes/dpgrid.py --model "$ROOT" "$RUNNERS"'
            return rows

        try:
            run.PLATFORM = (*old, *names)
            physical.cases = catalog
            for p in PADS:
                g = name(p)
                run.GROUPS[g] = dpedge.layout(76)[0]
                run.CHECKPOINTS[g] = (63,)
                physical.CHECKS[g] = Checker(p)
            yield
        finally:
            run.PLATFORM, physical.cases = old, cases
            for g in names:
                del run.GROUPS[g], run.CHECKPOINTS[g], physical.CHECKS[g]


def images(root):
    result = {}
    for p in PADS:
        g = name(p)
        folder = root/g
        info = read(folder/"bundle_manifest.json")
        require(info["discovery"] is True, "missing discovery flag")
        for silent in (False, True):
            label = g+("-silent" if silent else "")
            rom = (folder/(label+".z64")).read_bytes()
            validate_rom(rom, info["profiles"][label], g)
            require(read(folder/(label+".json")) == physical.cases(g, True), "wrong cases")
            result[p, silent] = rom
    return result


def execute(key, roms, runners):
    pad, lane, start, service, silent, ordinal = key
    token = int.from_bytes(sha256(f"dpedge-offline-v1/{ordinal}".encode()).digest()[:8], "big")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"model.z64"
        with path.open("wb") as f:
            f.write(roms[pad, silent])
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8, "big"))
        exe = runners/f"{lane}-{start}-{service}"
        proc = subprocess.run([exe, path, str(run.LIMIT), "--pipeline"], timeout=120,
                              check=True, capture_output=True)
    steps, rows = decode_candidate(name(pad), token, proc.stdout, silent)
    primer = int(re.search(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", proc.stdout)[1])
    words = [r[6] for r in rows]
    dpedge.windows(76, words)
    return dict(key=list(key), primer=primer, steps=steps, stdout=digest(proc.stdout), words=words)


def keys(pads, models, ordinals):
    return [(p, o, s, k, silent, i)
            for p,o,(s,k),silent,i in product(pads, ORDERS, models, (False,True), ordinals)]


def calibrate(roms, runners, jobs):
    with ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda key: execute(key, roms, runners), jobs))


def signature(words, trial):
    base = 31*trial
    first, second = ((words[base+i]-dpedge.terminal.START)//8 for i in (7, 10))
    return (int(bool(words[base+2] & 0x40)), first, second)


def expected(start, cost):
    pairs = [(70,74), (70,72), (68,72), (68,70), (66,70), (66,68)]
    return (int(start == 23), *pairs[cost-42])


def inspect(rows, jobs):
    matched, groups, seen = {}, {}, set()
    misses = [0, 0]
    drift = []
    for row, key in zip(rows, jobs, strict=True):
        pad, lane, start, cost, silent, ordinal = key
        require(row["key"] == list(key) and type(row["key"][4]) is bool and
                all(type(row[k]) is int and 0 < row[k] <= run.LIMIT for k in ("steps","primer"))
                and re.fullmatch("[0-9a-f]{64}", row["stdout"]), "job identity")
        identity = (*key[:-1], row["stdout"])
        require(identity not in seen, "duplicate ordinal output")
        seen.add(identity)
        words = row["words"]
        dpedge.windows(76, words)
        sample = pad, lane, start, cost, ordinal
        if matched.setdefault(sample, words) != words:
            drift.append(sample)
        for j in (1, 2, 3):
            point = signature(words, j)
            target = expected(start, cost)
            misses[0] += point[0] != target[0]
            misses[1] += point[1:] != target[1:]
            groups.setdefault(point, set()).add((start,cost))
    ties = sorted(v for v in (sorted(s) for s in groups.values()) if len(v) > 1)
    return dict(jobs=len(rows), ties=ties, observer_drift=drift, cmd_misses=misses[0], current_misses=misses[1])


def choose(rows):
    jobs = keys(PADS, MODELS, [0])
    require(len(rows) == len(jobs), "missing development jobs")
    summary = {}
    for pad in PADS:
        ids = [i for i,k in enumerate(jobs) if k[0] == pad]
        summary[pad] = inspect([rows[i] for i in ids], [jobs[i] for i in ids])
    selected = next((p for p in PADS if not summary[p]["ties"] and not summary[p]["observer_drift"]), None)
    return selected, summary


VOTE_PLAN = "f3289377f6bb6db8b5be2c97c4ada9bfb0120b45deb990e9ad443d33ec7098eb"
ORDER_PLAN = "7a45519acf7ee21a90f804b3ce577f5741b3a8764233558b95bfea75b35e7276"
RUNNER_HASH = "85083613d663ca9b7b9cbb709587f3cc740220a91455c9990535b6c510476484"
ARCHIVE = HERE/"dpgrid.json"
RUNNERS = [f"{lane}-{start}-{cost}" for lane in ORDERS for start,cost in MODELS]
IMAGES = [name(p)+("-silent" if silent else "") for p,silent in product(PADS,(False,True))]


def pack(roms, runners, rows):
    images = {name(p)+("-silent" if s else ""):digest(data) for (p,s),data in roms.items()}
    binaries = {r:digest((runners/r).read_bytes()) for r in RUNNERS}
    keys, vectors, jobs = {}, [], []
    for row in rows:
        vector = tuple(row["words"])
        if vector not in keys:
            keys[vector] = len(vectors)
            vectors.append(vector)
        jobs.append([row["key"], row["primer"], row["steps"], row["stdout"], keys[vector]])
    return dict(protocol=PLAN, order_plan=ORDER_PLAN, vote_plan=VOTE_PLAN,
                images=images, runners=binaries, vectors=vectors, jobs=jobs)


def repeated(rows, pad, ordinals):
    panel = [r for r in rows if r["key"][0] == pad]
    jobs = keys([pad], MODELS, ordinals)
    repeats = [r for r in panel if r["key"][5] in ordinals]
    result = inspect(repeats, jobs)
    check = inspect(panel, keys([pad], MODELS, [0])+keys([pad], MODELS, [1,2])
                    + keys([pad], MODELS, [3,4,5]))
    result["combined_ties"] = check["ties"]
    dev = {tuple(r["key"][:-1]):r["words"] for r in panel if r["key"][5]==0}
    result["drift"] = sum(r["words"] != dev[tuple(r["key"][:-1])] for r in repeats)
    return result


def combined(rows, ordinals):
    groups, votes, order_misses, failures = {}, {}, [], []
    vectors = {tuple(r["key"]):r["words"] for r in rows}
    for key in keys([8], MODELS, ordinals):
        _, order, startup, service, silent, ordinal = key
        reads = [(vectors[key][4+31*j]-dpedge.terminal.START)//8 for j in (1,2,3)]
        majority = next((c for c in (12,14) if reads.count(c) >= 2), None)
        target = 14 if order == "overlap" else 12
        if majority != target:
            failures.append((key, reads))
        for j, immediate in enumerate(reads, 1):
            if immediate != target:
                order_misses.append((key, j+1, immediate))
            sig = signature(vectors[(12,*key[1:])], j)
            groups.setdefault((immediate,*sig), set()).add((order,startup,service))
            votes.setdefault((majority,*sig), set()).add((order,startup,service))
    ties = sorted(sorted(g) for g in groups.values() if len(g)>1)
    collisions = sorted(sorted(g) for g in votes.values() if len(g)>1)
    return dict(order_misses=order_misses, signatures=len(groups), unresolved=ties,
                vote_misses=failures, vote_signatures=len(votes), vote_ties=collisions)


def score(doc):
    require(doc["vote_plan"] == VOTE_PLAN == digest((HERE/"dpgrid-majority-plan.md").read_bytes()),
            "changed vote plan")
    require(doc["order_plan"] == ORDER_PLAN == digest((HERE/"dpgrid-order-plan.md").read_bytes()),
            "changed read-order plan")
    require(digest(json.dumps(doc["runners"],sort_keys=True).encode()) == RUNNER_HASH,
            "different candidate runners")
    require(doc["protocol"] == PLAN == digest((HERE/"dpgrid-plan.md").read_bytes()), "changed plan")
    for field, names in (("images",IMAGES), ("runners",RUNNERS)):
        hashes = doc[field]
        require(set(hashes) == set(names) and len(set(hashes.values())) == len(names)
                and all(re.fullmatch("[0-9a-f]{64}",v) for v in hashes.values()), "inventory")
    rows, indices = [], set()
    for key, primer, steps, stdout, index in doc["jobs"]:
        require(type(index) is int and 0 <= index < len(doc["vectors"]), "word index")
        indices.add(index)
        rows.append(dict(key=key, primer=primer, steps=steps, stdout=stdout, words=list(doc["vectors"][index])))
    require(indices == set(range(len(doc["vectors"]))), "unused words")
    split = len(keys(PADS, MODELS, [0]))
    selected, summary = choose(rows[:split])
    require(selected == 12, "different development selection")
    jobs = keys([12,8], MODELS, [1,2]) + keys([12,8], MODELS, [3,4,5])
    require([r["key"] for r in rows[split:]] == [list(k) for k in jobs],
            "repeat inventory")
    return dict(selected=selected, development=summary, repeats=repeated(rows, 12, [1,2]),
                supplemental=repeated(rows, 8, [1,2]), joint=combined(rows, range(3)),
                majority={p:repeated(rows, p, [3,4,5]) for p in (8,12)},
                extra=combined(rows, [3,4,5]), total=combined(rows, range(6)))


def model(root, runners):
    roms = images(root)
    rows = calibrate(roms, runners, keys(PADS, MODELS, [0]))
    selected, _ = choose(rows)
    require(selected == 12, "different development selection")
    rows.extend(calibrate(roms, runners, keys([selected,8], MODELS, [1,2])))
    rows.extend(calibrate(roms, runners, keys([selected,8], MODELS, [3,4,5])))
    return pack(roms, runners, rows)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--build", type=Path, nargs=3)
    modes.add_argument("--model", type=Path, nargs=2)
    args = parser.parse_args()
    with registered():
        if args.build:
            root, ref, license_file = args.build
            root.mkdir(parents=True)
            for pad in PADS:
                physical.build_pair(name(pad), ref.resolve(), license_file, root/name(pad), discovery=True)
            images(root)
        else:
            doc = model(*args.model) if args.model else read(ARCHIVE)
            result = score(doc)
            print(json.dumps(doc if args.model else result, separators=(",",":")))
