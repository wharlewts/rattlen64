"""Cross-check observer arms against warm overlap model instrumentation."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import tempfile

from audit_pair import digest, require
from candidate import decode_candidate
from phase_holdout import read
import run
import sp_queue as queue
import spref as ref

RECEIPT = Path(__file__).with_name("spref-results.json")
FOLLOWUP = Path(__file__).with_name("spref-followup.json")
KEYS = tuple(product(ref.PHASES, range(4), (False, True), range(1, 5), (False, True)))


def token(ordinal):
    """Fixed model challenge. Never used for console observations."""
    return int.from_bytes(sha256(f"spref-model-v1/{ordinal}".encode()).digest()[:8], "big")


def execute(key, arms, runners, base, groups=ref.GROUPS):
    phase, panel, silent, ordinal, status = key
    idx = base+2*panel+int(status)
    rom = arms[idx, silent]
    challenge = token(ordinal)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "boot.z64"
        with path.open("wb") as f:
            f.write(rom)
            f.seek(0x03F00FC0)
            f.write(challenge.to_bytes(8, "big"))
        proc = subprocess.run([runners[phase], path, str(run.LIMIT), "--pipeline"],
                              capture_output=True, check=True, timeout=120)
    steps, rows = decode_candidate(groups[idx], challenge, proc.stdout, silent)
    words = {row[1:3]: row[6] for row in rows}
    obs = ref.decode(idx, words)
    ts = queue.snapshots(proc.stderr, phase, steps)
    for t, (gap, action), value in zip(ts, ref.schedule(panel), obs["observations"], strict=True):
        queue.verify(t, gap, action, value)
    (_, first, _), expected = ref.layout(panel)
    changes = [[j, w] for j, w in enumerate(obs["observations"]) if w != expected[first+j//10, j%10]]
    trace = [(t.store, t.posted, t.sample, t.result) for t in ts]
    return dict(key=key, steps=steps, raw=obs["raw"], changes=changes,
                issue="".join(str(t.posted.issue%9) for t in ts),
                words=digest(b"".join(w.to_bytes(4, "big") for w in words.values())),
                trace=digest(queue.compact(trace).encode()))


def model(root, binaries, workers, base):
    arms = ref.images(root)
    runners = dict(zip(ref.PHASES, binaries, strict=True))
    with ThreadPoolExecutor(workers) as pool:
        rows = list(pool.map(lambda k: execute(k, arms, runners, base), KEYS))
    return dict(runners=[digest(p.read_bytes()) for p in binaries],
                images=[digest(arms[i, s]) for i in range(base,base+8) for s in (False, True)],
                runs=rows)


def restore(row, key):
    phase, panel, silent, ordinal, status = key
    require(row["key"] == list(key) and type(row["key"][2]) is type(row["key"][4]) is bool and
            0 < row["steps"] <= run.LIMIT, "wrong job identity")
    require(len(row["issue"]) == 120 and set(row["issue"]) <= set("036"), "invalid store phases")
    require(len(row["trace"]) == 64 and bytes.fromhex(row["trace"]).hex() == row["trace"], "invalid trace")
    (header, first, _), words = ref.layout(panel)
    require(len(row["raw"]) == 7, "missing reference sample")
    for i, w in enumerate(row["raw"], 1):
        words[header, i] = w
    prev = -1
    for j, value in row["changes"]:
        require(type(j) is int and prev < j < 120 and words[first+j//10, j%10] != value,
                "invalid word delta")
        words[first+j//10, j%10] = value
        prev = j
    obs = ref.decode(2*panel+int(status), words)
    require(row["words"] == digest(b"".join(w.to_bytes(4, "big") for w in words.values())),
            "unmatched observation digest")
    return obs


def compare(a, b, x, y):
    return dict(invalid_reference=not x["reference"]["valid"] or not y["reference"]["valid"],
                context=bool(x["bad_context"] or y["bad_context"]),
                control=bool(x["bad_controls"] or y["bad_controls"]),
                count=x["reference"]["counts"] != y["reference"]["counts"],
                trace=a["trace"] != b["trace"], issue=a["issue"] != b["issue"],
                output=x["observations"] != y["observations"])


def held(samples, use_clock):
    tally = Counter()
    targets = Counter()
    train = defaultdict(set)
    for (phase, panel, silent, ordinal, _), obs in samples:
        r = obs["reference"]
        group = phase, panel, silent, r["counts"], r["clock"] if use_clock else None
        for j, (gap, action) in enumerate(ref.schedule(panel)):
            if gap not in range(17, 23) or action < 2:
                continue
            word = obs["observations"][j]
            votes = train[group, j]
            if ordinal <= 2:
                votes.add(word)
                continue
            label = "unseen" if not votes else "mixed" if len(votes) != 1 else "correct" if word in votes else "wrong"
            tally[label] += 1
            targets[f"{gap}-{ref.repeat_ip2.ACTIONS_BY_NAME[action]}-{label}"] += 1
    return dict(total=tally, targets=targets)


def score(report):
    require(len(set(report["runners"])) == len(report["runners"]) == 3 and
            len(set(report["images"])) == len(report["images"]) == 16, "incomplete runner or ROM inventory")
    for h in [*report["runners"], *report["images"]]:
        require(len(h) == 64 and bytes.fromhex(h).hex() == h, "bad digest")
    data = [(key, row, restore(row, key)) for key, row in zip(KEYS, report["runs"], strict=True)]
    tests, classes = defaultdict(Counter), Counter()
    groups, windows = defaultdict(Counter), defaultdict(set)
    samples = []
    for (key, a, x), (_, b, y) in zip(data[::2], data[1::2], strict=True):
        phase, panel, silent, ordinal, _ = key
        failed = compare(a, b, x, y)
        tests[phase].update(failed)
        tests[phase]["pairs"] += 1
        marker = x["reference"]
        classes[",".join(map(str, marker["classes"]))] += 1
        windows[phase, panel, silent, marker["counts"]].add(marker["clock"])
        for row, obs in ((a, x), (b, y)):
            for j, (gap, action) in enumerate(ref.schedule(panel)):
                ip = (obs["observations"][j] >> 10) & 1
                old = ip != (action % 2)
                guess = action >= 2 and (gap < 18 or gap == 18 and row["issue"][j] != "3")
                counts = groups[f"{gap}-{ref.repeat_ip2.ACTIONS_BY_NAME[action]}"]
                counts["old"] += old
                counts["words"] += 1
                counts["rule_errors"] += old != guess
        if not any(failed.values()):
            samples.append((key, x))
    out = dict(failures=tests, classes=classes, observations=groups, eligible=len(samples),
               split_count_keys=sum(len(s) > 1 for s in windows.values()), advance=False)
    if len(samples) == len(data)//2:
        out["count"], out["both"] = held(samples, False), held(samples, True)
        baseline, augmented = out["count"]["total"], out["both"]["total"]
        out["advance"] = bool(out["split_count_keys"] and augmented["correct"] > baseline["correct"] and
                              augmented["wrong"] <= baseline["wrong"] and
                              augmented["mixed"] + augmented["unseen"] <= baseline["mixed"] + baseline["unseen"])
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    cli = parser.add_subparsers(dest="cmd", required=True)
    build = cli.add_parser("build")
    build.add_argument("root", type=Path)
    build.add_argument("reference", type=Path)
    build.add_argument("license", type=Path)
    for cmd in ("model", "score"):
        sub = cli.add_parser(cmd)
        sub.add_argument("--followup", action="store_true")
        if cmd == "model":
            sub.add_argument("root", type=Path)
            sub.add_argument("binaries", nargs=3, type=Path)
            sub.add_argument("--workers", type=int, choices=range(1, 5), default=4)
    args = parser.parse_args()
    with ref.registered():
        if args.cmd == "build":
            ref.build(args.root.resolve(), args.reference.resolve(), args.license.resolve())
        elif args.cmd == "model":
            report = model(args.root, [r.resolve() for r in args.binaries], args.workers, 8 if args.followup else 0)
            score(json.loads(queue.compact(report)))
            print(queue.compact(report))
        else:
            print(json.dumps(score(read(FOLLOWUP if args.followup else RECEIPT)), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
