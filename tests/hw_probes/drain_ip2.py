"""Synthetic warm SP/MI write and read interaction study. No device access."""
from argparse import ArgumentParser
from contextlib import contextmanager
import json
import re
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

from audit_pair import digest, require
from candidate import decode_candidate
import check_drain
import run

HERE = Path(__file__).resolve().parent
GROUP = "next_drain"
LAYOUT = (2888, 2880, [2, 24, 24, 24, 24])
KEYS = [(2888, 0), (2888, 1)] + [(c, i) for c in range(2880, 2884) for i in range(24)]
GAPS = (0, 4, 8, 12, 16, 32)
LOADS = ("nop", "mi_intr", "mi_mask", "sp_status")
PHASES = (0, 3, 6)
KINDS = ("overlap", "wait_first")
ROM_SHA256 = [
    "60c2d340645ba7d287ae4b7a4b66d1d8820853fd4e6e5135fa503203fe03defc",
    "dde8fc1865ea5b9ab7d3e68ed44725bbb5caaef23a2637360ce72e3e4d11ab6e",
]


@contextmanager
def registered():
    platform = run.PLATFORM
    require(GROUP not in run.GROUPS and GROUP not in platform and GROUP not in run.CHECKPOINTS
            and not run.EXPECTED.keys() & set(KEYS), "drain profile collision")
    try:
        run.GROUPS[GROUP] = LAYOUT
        run.EXPECTED.update(dict.fromkeys(KEYS, 0))
        run.CHECKPOINTS[GROUP] = (50,)
        run.PLATFORM = (*platform, GROUP)
        yield
    finally:
        run.PLATFORM = platform
        del run.GROUPS[GROUP], run.CHECKPOINTS[GROUP]
        for key in KEYS:
            del run.EXPECTED[key]


def unpack(cid, index, word):
    """Decode one measurement. Invalid setup or delivery cannot count as a timing result."""
    require(2880 <= cid <= 2883 and 0 <= index < 24 and type(word) is int and 0 <= word < 2**32,
            "invalid drain trial")
    gap, lane = divmod(index, 4)
    posted = bool(cid & 1)
    sp = cid < 2882
    read = (word >> 10) & 63
    count = word >> 16
    early = (word >> 8) & 1
    final = word & 255
    problems = []
    if not count or word & 512:
        problems.append("count")
    if final != (0xc1 if not posted else 1 if sp else 64):
        problems.append("late_state")
    if not posted and early != 1:
        problems.append("baseline_ip2")
    if lane == 0 and read != 63:
        problems.append("nop_sentinel")
    if lane == 1 and (not posted or not sp) and not read & 1:
        problems.append("source_control")
    if lane == 2 and read not in ((1, 0) if posted and not sp else (1,)):
        problems.append("mask_control")
    if lane == 3 and not read & 1:
        problems.append("sp_halt")
    return dict(case=cid, index=index, gap=GAPS[gap], access=LOADS[lane],
                target="sp_ack" if sp else "mi_disable", posted=posted,
                count=count, read=read, ip2=early, late_ip2=final >> 7,
                pending=(final >> 6) & 1, mask=final & 63, problems=problems)


def compare(trials, base, gap_index, lane):
    """A 2x2 contrast in Count ticks, preserving all four distinct observations."""
    offset = 4 * gap_index
    a, b, c, d = [trials[key] for key in ((base, offset), (base+1, offset),
                                         (base, offset+lane), (base+1, offset+lane))]
    valid = all(not row["problems"] for row in (a, b, c, d))
    extra = d["count"] - b["count"] - c["count"] + a["count"]
    return dict(target=d["target"], gap=d["gap"], access=d["access"], valid=valid,
                interaction=extra if valid else None, posted_ip2=d["ip2"],
                nop_ip2=b["ip2"], read=d["read"], control_read=c["read"])


def score(words):
    require(list(words) == KEYS, "wrong drain key order")
    require(words[2888, 0] == 0x44524e31 and words[2888, 1] == 0, "failed entry, setup or cleanup")
    trials = {key: unpack(*key, words[key]) for key in KEYS[2:]}
    contrasts = [compare(trials, base, gap, lane) for base in (2880, 2882)
                 for gap in range(6) for lane in (1, 2, 3)]
    return dict(trials=list(trials.values()), contrasts=contrasts,
                invalid_trials=sum(bool(t["problems"]) for t in trials.values()),
                unresolved=sum(not c["valid"] for c in contrasts))


def build_linked(directory):
    """Verify all measured instructions independently of compiler-generated logging code."""
    targets = [directory / (GROUP + suffix + ext) for suffix in ("", "-silent")
               for ext in (".dis", ".z64")]
    subprocess.run(["make", "-s", "OBSERVE=", "BUILD_DIR="+str(directory),
                    "IPL3_FILE="+str(directory / "ipl3_stub.bin"), *targets],
                   cwd=HERE, check=True, timeout=120, stdout=sys.stderr)
    return check_drain.verify(directory)


def build(directory):
    """Only byte-identical observer images may enter a scored replay."""
    images = build_linked(directory)
    require(list(map(digest, images)) == ROM_SHA256, "synthetic observer images changed")
    return images


def trial(runner, image, silent, nonce, phase):
    with tempfile.TemporaryDirectory(prefix="drain-log-") as directory:
        cart = Path(directory) / "boot.z64"
        with cart.open("wb") as stream:
            stream.write(image)
            stream.seek(0x03f00fc0)
            stream.write(nonce.to_bytes(8, "big"))
        proc = subprocess.run([runner, cart, str(run.LIMIT), "--pipeline"], check=True,
                              stdout=subprocess.PIPE, timeout=120)
        steps, rows = decode_candidate(GROUP, nonce, proc.stdout, silent)
    primer, = [line for line in proc.stdout.splitlines() if line.startswith(b"RATTLEN64_WARM_PRIMER ")]
    words = {(r[1], r[2]): r[6] for r in rows}
    return dict(phase=phase, silent=silent, steps=steps,
                primer_steps=int(primer.split(b"=")[1]), nonce_sha256=digest(nonce.to_bytes(8, "big")),
                runner_sha256=digest(runner.read_bytes()), rom_sha256=digest(image),
                log_sha256=digest(proc.stdout), aux=list(words.values()), **score(words))


def model(runners):
    require(len(runners) == 3 and len({digest(path.read_bytes()) for path in runners}) == 3,
            "supply three distinct warm pipeline executables in phase order")
    samples, used = [], {0}
    with tempfile.TemporaryDirectory(prefix="drain-build-") as directory, registered():
        images = build(Path(directory))
        for phase, runner in zip(PHASES, runners, strict=True):
            for silent, image in enumerate(images):
                nonce = secrets.randbits(64)
                while nonce in used:
                    nonce = secrets.randbits(64)
                used.add(nonce)
                samples.append(trial(runner, image, bool(silent), nonce, phase))
    drift = []
    for normal, silent in zip(samples[::2], samples[1::2], strict=True):
        keys = [k for k, a, b in zip(KEYS, normal["aux"], silent["aux"], strict=True) if a != b]
        drift.append(dict(phase=normal["phase"], keys=keys))
    return dict(profile=GROUP, domain="I_boot", reset="warm", loader="synthetic IPL3",
                controllers="none", memory_bytes=8 << 20, pipeline=True, limit=run.LIMIT,
                kernel_sha256=digest(check_drain.KERNEL), runs=samples, observer_drift=drift,
                invalid_contrasts=sum(s["unresolved"] for s in samples),
                differing_pairs=sum(len(d["keys"]) for d in drift))


def runner_ids():
    folder = HERE.parents[1] / "tools/timing_candidate"
    names = ("rp-first.json", "drain-first.json")
    ids = {k: json.loads((folder / name).read_bytes())["runners"]
           for k, name in zip(KINDS, names, strict=True)}
    require(all(len(v) == 3 for v in ids.values()) and len(set(sum(ids.values(), []))) == 6,
            "expected six distinct published runners")
    return ids


def compact(row):
    return {k: row[k] for k in ("phase", "silent", "runner_sha256", "rom_sha256",
                                 "nonce_sha256", "log_sha256", "steps", "primer_steps", "aux")}


def verify_run(row, phase, silent, runner):
    require(set(row) == set(compact(row)), "unexpected run fields")
    require(type(row["phase"]) is int and row["phase"] == phase and row["silent"] is silent
            and row["runner_sha256"] == runner and row["rom_sha256"] == ROM_SHA256[int(silent)],
            "wrong model or observer order")
    require(all(re.fullmatch("[a-f0-9]{64}", row[k]) for k in ("nonce_sha256", "log_sha256")),
            "missing run identity")
    require(all(type(row[k]) is int and 0 < row[k] <= run.LIMIT for k in ("steps", "primer_steps")),
            "invalid horizon")
    require(len(row["aux"]) == len(KEYS) and all(type(x) is int for x in row["aux"]),
            "wrong sample count or type")
    return score(dict(zip(KEYS, row["aux"], strict=True)))


def differences(left, right):
    return {k: [i for i, (a, b) in enumerate(zip(left["trials"], right["trials"], strict=True))
                if a[k] != b[k]] for k in ("count", "ip2", "read", "pending", "mask", "late_ip2")}


def separated(results, observer):
    # A stronger discriminator must have disjoint prediction ranges even
    # if two executions start in different phases. Never choose a phase.
    first, second = [[results[k][j] for j in range(observer, 6, 2)] for k in KINDS]
    out = {}
    for field in ("count", "ip2", "read", "interaction"):
        key = "contrasts" if field == "interaction" else "trials"
        def valid(row):
            return row["valid"] if key == "contrasts" else not row["problems"]
        indices = []
        for i in range(len(first[0][key])):
            a, b = [[r[key][i] for r in side] for side in (first, second)]
            if not all(map(valid, a+b)):
                continue
            x, y = [r[field] for r in a], [r[field] for r in b]
            if max(x) < min(y) or max(y) < min(x):
                indices.append(i)
        out[field] = indices
    return out


def reconstruct(runs):
    ids = runner_ids()
    require(set(runs) == set(KINDS) and all(len(runs[k]) == 6 for k in KINDS), "wrong run count")
    nonces, logs, paired = set(), {}, []
    results = {k: [] for k in KINDS}
    for i in range(6):
        phase, silent = PHASES[i//2], bool(i % 2)
        a, b = (runs[k][i] for k in KINDS)
        require(a["nonce_sha256"] == b["nonce_sha256"] and a["nonce_sha256"] not in nonces,
                "unmatched or reused pair nonce")
        nonces.add(a["nonce_sha256"])
        for k in KINDS:
            row = runs[k][i]
            results[k].append(verify_run(row, phase, silent, ids[k][i//2]))
            # A perfectly matching same-nonce pair can legitimately share a log.
            require(logs.setdefault(row["log_sha256"], i) == i, "log reused with different nonce")
        left, right = (results[k][i] for k in KINDS)
        x, y = [[c["interaction"] for c in side["contrasts"]] for side in (left, right)]
        delta = [v-u if None not in (u, v) else None for u, v in zip(x, y, strict=True)]
        paired.append(dict(phase=phase, silent=silent, overlap=x, wait_first=y,
                           delta=delta, differences=differences(left, right)))
    drift = {k: [differences(rows[i], rows[i+1]) for i in (0, 2, 4)] for k, rows in results.items()}
    unresolved = sum(r["unresolved"] for rows in results.values() for r in rows)
    return dict(schema=1, profile=GROUP, domain="I_boot", reset="warm", pipeline=True,
                controllers="none", memory_bytes=8 << 20, loader="synthetic IPL3", limit=run.LIMIT,
                kernel_sha256=digest(check_drain.KERNEL), inputs_sha256=digest(canonical(runs)),
                runs=runs, paired=paired, observer_drift=drift, invalid_contrasts=unresolved,
                disjoint_ranges=dict(normal=separated(results, 0), silent=separated(results, 1)))


def canonical(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True).encode()


def paired(executables):
    runners = dict(overlap=executables[:3], wait_first=executables[3:])
    require({k: [digest(p.read_bytes()) for p in paths] for k, paths in runners.items()} == runner_ids(),
            "expected published overlap then wait-first runners, phases 0/3/6")
    runs = {k: [] for k in KINDS}
    used = {0}
    with tempfile.TemporaryDirectory(prefix="drain-build-") as directory, registered():
        images = build(Path(directory))
        for index, phase in enumerate(PHASES):
            for silent, image in enumerate(images):
                nonce = secrets.randbits(64)
                while nonce in used:
                    nonce = secrets.randbits(64)
                used.add(nonce)
                for k in KINDS:
                    runs[k].append(compact(trial(runners[k][index], image, bool(silent), nonce, phase)))
    return reconstruct(runs)


def read_report(path):
    def unique(pairs):
        obj = dict(pairs)
        require(len(obj) == len(pairs), "duplicate report field")
        return obj
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def check(report):
    require(canonical(report) == canonical(reconstruct(report["runs"])), "archived drain report changed")
    return dict(inputs_sha256=report["inputs_sha256"], invalid_contrasts=report["invalid_contrasts"],
                disjoint_ranges=report["disjoint_ranges"])


def main():
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("build").add_argument("directory", type=Path)
    actions.add_parser("model").add_argument("runners", nargs=3, type=Path,
                                             help="warm pipeline executables for phases 0, 3 and 6")
    actions.add_parser("paired").add_argument("runners", nargs=6, type=Path,
                                              help="overlap 0/3/6 then wait-first 0/3/6")
    actions.add_parser("check").add_argument("report", type=Path)
    args = parser.parse_args()
    if args.action == "check":
        print(json.dumps(check(read_report(args.report)), indent=2))
        return
    if args.action == "paired":
        report = paired([path.resolve() for path in args.runners])
        print(canonical(report).decode())
        raise SystemExit(int(bool(report["invalid_contrasts"])))
    if args.action == "build":
        directory = args.directory.resolve()
        directory.mkdir(parents=True, exist_ok=False)
        print(json.dumps([digest(image) for image in build(directory)]))
        return
    report = model([path.resolve() for path in args.runners])
    print(json.dumps(report, indent=2))
    raise SystemExit(int(bool(report["invalid_contrasts"] or report["differing_pairs"])))


if __name__ == "__main__":
    main()
