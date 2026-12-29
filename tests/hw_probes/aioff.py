"""Run AI offset controls on two offline warm models and rescore the reduced records."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from audit_pair import digest, read, require
from candidate import decode_candidate
from check_aioff import FIRST, GROUPS, INDICES, TRIGGER, images
import run

HERE = Path(__file__).resolve().parent
TOOL = HERE.parents[1]/"tools/timing_candidate"
sys.path.insert(0, str(TOOL))
import ai_window
import campaign

PLAN = "d66bab68f930ae1de921cdc3b130bbd9058a789d87475d3b4e1e3f4033ad0b10"
PHASE_PLAN = "a383309bc37559d4e6750b544e0dc6494a53f194854d374a95c308bc7fead0f2"
PHASE_ARCHIVE = HERE/"aioff-phase-results.json"
TARGET_PLAN = "ea662a114a5486a3aa93007636e0c107b3ecd272015cba0e8fd269fdf96c69ac"
TARGET_ARCHIVE = HERE/"aioff-target-results.json"
ARCHIVE = HERE/"aioff-results.json"
LANES = ("overlap", "wait")
RECEIPTS = {"initial": ARCHIVE, "phase": PHASE_ARCHIVE, "target": TARGET_ARCHIVE}
PANELS = {name: list(product(LANES, INDICES[name], (False, True), range(offset, offset+3)))
          for name, offset in (("initial", 1), ("phase", 4), ("target", 7))}
KEYS = PANELS["initial"]
BUSY = 0x40000000
CONTROL = [0x41494F31, 0, 0, 0]


@contextmanager
def registered():
    saved = run.PLATFORM
    words = {(3480+i, j): 0 for i in range(25) for j in range(5 if i else 4)}
    require(not words.keys() & run.EXPECTED.keys() and not
            set(GROUPS) & (run.GROUPS.keys() | run.CHECKPOINTS.keys() | set(saved)), "case collision")
    try:
        run.EXPECTED.update(words)
        run.PLATFORM = (*saved, *GROUPS)
        for group in GROUPS:
            run.GROUPS[group] = (3480, 3481, [4]+[5]*24)
            run.CHECKPOINTS[group] = (64,)
        yield
    finally:
        run.PLATFORM = saved
        for group in GROUPS:
            del run.GROUPS[group], run.CHECKPOINTS[group]
        for key in words:
            del run.EXPECTED[key]


def token(i):
    """Matched offline model challenge only."""
    return int.from_bytes(sha256(f"ai-offset-v1/{i}".encode()).digest()[:8], "big")


def launch(key, rom, binaries, folder):
    lane, index, silent, ordinal = key
    group = GROUPS[index]
    path = folder/"-".join(map(str, key))
    path.mkdir()
    nonce = token(ordinal)
    raw, trace = binaries[lane]
    meta = dict(key=key, group=group, domain="I_boot", reset="warm", pipeline=True,
                controllers="none", memory=8 << 20, maximum=run.LIMIT, nonce=nonce,
                image=digest(rom), runners=[digest(exe.read_bytes()) for exe in (raw, trace)])
    (path/"manifest").write_text(json.dumps(meta))
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        image = Path(tmp)/"boot.z64"
        with image.open("wb") as f:
            f.write(rom)
            f.seek(0x03F00FC0)
            f.write(nonce.to_bytes(8, "big"))
        def execute(exe):
            return subprocess.run([exe, image, str(run.LIMIT), "--pipeline"], capture_output=True,
                                  check=True, timeout=120)
        initial, observed = execute(raw), execute(trace)
    require(not initial.stderr and initial.stdout == observed.stdout, "observer changed output")
    (path/"stdout").write_bytes(initial.stdout)
    (path/"trace").write_bytes(observed.stderr)
    decode_candidate(group, nonce, initial.stdout, silent)


def replay(root, raw, trace, out, study="initial", workers=4):
    keys = PANELS[study]
    arms = images(root, study)
    runners = {l: (raw/f"raw-{l}-warm", trace/f"aiobs-{l}-warm") for l in LANES}
    out.mkdir(mode=0o700)
    with registered(), ThreadPoolExecutor(workers) as pool:
        list(pool.map(lambda k: launch(k, arms[k[1:3]], runners, out), keys))


def compact(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def runner_fields(raw, trace):
    return {l: [digest(p.read_bytes()) for p in (raw/f"raw-{l}-warm", trace/f"aiobs-{l}-warm")]
            for l in LANES}


def consume(stream, count):
    try:
        return [next(stream) for _ in range(count)]
    except StopIteration as exc:
        raise ValueError("short AI window") from exc


def events(raw):
    for line in raw.splitlines():
        tag, *fields = line.split()
        require(tag == b"AO" and len(fields) == 23, "wrong AI record")
        row = list(map(int, fields))
        require(min(row) >= 0 and row[3] > row[2] and row[21] in (0, 1), "bad AI step")
        yield row


def check_window(rows, idx, n, last, steps):
    jump, start, *body = rows
    require(last < jump[0] and rows[-1][0] < steps, "misplaced trial")
    shift = 64 if idx >= 32 else 32 if idx >= 8 else 0
    targets = [TRIGGER-4+shift, TRIGGER+shift, *range(FIRST+shift-4*n, FIRST+shift+16, 4)]
    for j, (r, addr) in enumerate(zip(rows, targets, strict=True)):
        require(r[:2] == [jump[0]+j, addr] and r[4:6] == [n, 8], "wrong PC, step or offset")
        require(not j or r[2] == rows[j-1][3], "missing clocks")
        dt = r[3]-jump[3]
        require(r[22]-jump[22] == 6*dt and
                (2*(r[20]-jump[20])+r[21]-jump[21]) % (1 << 33) == dt, "clock accounting")
    paused = bool(idx & 2)
    irq = 0 if paused else 4
    require(jump[9:16] == ([0,1519,1,8,0,0,38] if paused else [1,1519,0,0,0,0,38]) and
            jump[19] == 0, "wrong pre-trigger descriptor")
    require(start[9:16] == [1,1519,1,8,0,0,37] and start[19] == irq
            and start[17:19] == jump[17:19] and start[16] == (jump[16]+1) % ai_window.PERIOD
            and start[3]-start[2] == 1, "wrong trigger state")
    for r in body:
        state = ai_window.advance(start[9:19], r[3]-start[3])
        require(r[9:11] == [1, 1519] and state == [0, *r[11:19]] and r[19] == irq, "service drift")
    require(all(r[3]-r[2] == 1 for r in body[:-4]), "nonresident pad")
    reads = body[-4:-1]
    require(all(r[3]-r[2] == d+int(r[2] % 3 == 1) for r, d in zip(reads, (22,22,15), strict=True)),
            "unexpected read duration")
    status, length, mi = [reads[idx & 1][6] & 0xc0000001, reads[1-(idx & 1)][7], reads[2][8] & 4]
    return [start[3] % 3, *(r[3]-start[3] for r in reads), status, length, mi, reads[0][11]]


def expected(index, samples):
    held = BUSY | (8 << 3) | 4 if index & 2 else 0
    words = CONTROL.copy()
    for _, _, _, _, status, length, irq, _ in samples:
        words.extend([0, held, held, status | (length << 3) | irq, 0])
    return words


def targeted(stream, idx, n, prefix, extra):
    """Verify all control branches. Bind the complete trace through the varying delay slot."""
    pcs = [0x7ec,0x7f0,0x7f4,0x7f8]
    if n == 15:
        pcs.extend([0x7fc,0x800])
        pcs.extend(range(0x824-4*((idx-32)//4),0x824,4))
    pcs.extend([0x824,0x828,0x82c])
    setup = consume(stream, len(pcs))
    for r,addr in zip(setup,pcs,strict=True):
        require(r[1] == 0x80000000+addr and r[4:6] == [n,8], "wrong target control")
    if n < 15:
        prefix.extend(setup)
    if n == 15:
        prefix.extend(setup[:6])
        extra["prefix"] = digest(compact(prefix).encode())
    return setup


def reduce_job(folder, key, meta, first):
    lane, idx, silent, ordinal = key
    group, nonce = GROUPS[idx], token(ordinal)
    path = folder/"-".join(map(str, key))
    require(read(path/"manifest") == dict(key=list(key), group=group, domain="I_boot", reset="warm",
            pipeline=True, controllers="none", memory=8 << 20, maximum=run.LIMIT, nonce=nonce,
            image=meta["images"][2*(idx-first)+silent], runners=meta["runners"][lane]), "bad job identity")
    raw = (path/"stdout").read_bytes()
    trace = (path/"trace").read_bytes()
    steps, rows = decode_candidate(group, nonce, raw, silent)
    primer = int(re.search(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", raw)[1])
    observed = [row[6] for row in rows]
    stream = events(trace)
    samples, prefix, extra = [], [], {}
    last = -1
    for n in range(24):
        setup = targeted(stream, idx, n, prefix, extra) if idx >= 32 else []
        window = consume(stream, n+6)
        if setup:
            require(setup[0][0] > last, "nonmonotone control sequence")
            for a,b in zip(setup, setup[1:]+[window[0]], strict=True):
                require(b[0] == a[0]+1 and b[2] == a[3], "interrupted control")
            if n < 15:
                prefix.extend(window)
            if n == 15:
                extra.update(trigger=window[1][3], ordinal=window[1][0])
        samples.append(check_window(window, idx, n, last, steps))
        last = window[-1][0]
    require(next(stream, None) is None, "extra device records")
    require(observed == expected(idx, samples), "failed guest control or readback mismatch")
    return samples, dict(**extra, key=list(key), steps=steps, primer=primer,
                         guest=digest(compact(observed).encode()), trace=digest(trace),
                         samples=digest(compact(samples).encode()))


def history():
    source = read(TOOL/"ai-window.json")
    result = {}
    require(source["ledger"] == ai_window.HASH, "wrong archived AI ledger")
    for group, (c, i) in ai_window.TARGET.items():
        panel = source["warm"][group]
        words = campaign.model(group)
        words.update({(a, b): observed for a, b, observed in panel["changes"]})
        visit = ai_window.visits(group, words)["repeat"]
        require(visit == panel["visits"]["repeat"], "archived physical comparison drift")
        anchors, rest = [], []
        for trial in visit["misses"]:
            repeat = words[c, i]
            rest.append(0)
            for a, b, val in trial:
                require(val == words[a,b]+64 and not ((val ^ words[a,b]) & 0xc0000007),
                        "disagreement outside LEN")
                if (a,b) == (c,i):
                    repeat = val
                else:
                    rest[-1] += 1
            anchors.append((repeat >> 3) & 0x3ffff)
        result[group] = dict(lengths=anchors, other=rest, archive=visit["archive"],
                models={l: source["lanes"][l]["windows"][group][1][0]-1 for l in LANES})
    return result


def fixed(study="initial"):
    extra = {}
    if study != "initial":
        require(digest((HERE/"aioff-phase-plan.md").read_bytes()) == PHASE_PLAN, "changed follow-up")
        extra = dict(phase_plan=PHASE_PLAN, prior=digest(ARCHIVE.read_bytes()))
    if study == "target":
        require(digest((HERE/"aioff-target-plan.md").read_bytes()) == TARGET_PLAN, "changed target")
        extra.update(target_plan=TARGET_PLAN, source=digest(PHASE_ARCHIVE.read_bytes()))
    require(digest((HERE/"aioff-plan.md").read_bytes()) == PLAN, "changed plan")
    return dict(**extra, plan=PLAN, observer=digest((TOOL/"ai-offset.patch").read_bytes()),
                history=history(), domain="I_boot", reset="warm", memory=8 << 20,
                controllers="none", horizon=run.LIMIT, pipeline=True)


def reduce_all(root, raw, trace, out, study="initial"):
    keys = PANELS[study]
    arms = images(root, study)
    require({x.name for x in out.iterdir()} == {"-".join(map(str, key)) for key in keys},
            "missing or extra jobs")
    report = dict(meta=fixed(study), runners=runner_fields(raw,trace),
                  images=[digest(arms[i,s]) for i,s in sorted(arms)],
                  runs=[], vectors={})
    with registered():
        for key in keys:
            samples, row = reduce_job(out, key, report, INDICES[study].start)
            report["runs"].append(row)
            report["vectors"][row["samples"]] = samples
    return report


def transition(first_clock):
    """Executions sample the register before the final CPU tick of the load."""
    return first_clock-1 < 37


def restore(key, samples, row):
    lane, idx, silent, ordinal = key
    require(compact(row["key"]) == compact(key) and len(samples) == 24 and
            0 < row["steps"] <= run.LIMIT and 0 < row["primer"] <= run.LIMIT and
            re.fullmatch("[0-9a-f]{64}", row["trace"]), "invalid replay metadata")
    require(row["samples"] == digest(compact(samples).encode()) and
            row["guest"] == digest(compact(expected(idx, samples)).encode()), "changed job")
    for n, sample in enumerate(samples):
        r, first, second, mi, status, length, irq, slots = sample
        require(all(type(x) is int for x in sample) and r in range(3), "bad sample")
        t = n
        for observed, cost in zip((first, second, mi), (22,22,15), strict=True):
            t += cost + int((t+r) % 3 == 1)
            require(observed == t, "wrong MMIO timing")
        require(slots == int(first < 37), "wrong post-step occupancy")
        require(status in (0, BUSY) and length in (0, 8) and irq == (0 if idx & 2 else 4),
                "unexpected register or interrupt")


def threshold_bound(history, lane):
    # Only hypotheses under which equal modeled sample offsets imply
    # equal reported lengths. Count inevitable errors within each bin.
    at = {}
    for panel in history.values():
        t = panel["models"][lane]
        counts = at.setdefault(t, [0,0])
        for b in panel["lengths"]:
            require(b in (0,8), "invalid eight-byte anchor")
            counts[int(bool(b))] += 1
    return dict(bins=at, lower_bound=sum(min(pair) for pair in at.values()))


def phase_summary(doc):
    """Match only principal arms within this experiment, never the earlier image layout."""
    arms = {tuple(row["key"]): doc["vectors"][row["samples"]] for row in doc["runs"]}
    totals = {lane: Counter() for lane in LANES}
    splits = Counter()
    triples = Counter()
    residues = Counter()
    for (lane, idx, silent, ordinal), early in arms.items():
        if idx >= 16:
            continue
        later = [arms[lane, idx+i, silent, ordinal] for i in (8,16)]
        total = totals[lane]
        for n, group in enumerate(zip(early, *later, strict=True)):
            phases = [r[0] for r in group]
            residues.update(phases)
            triples["".join(map(str, phases))] += 1
            total["triples"] += 1
            total["ordered"] += all((b-a) % 3 == 1 for a,b in zip(phases, phases[1:]))
            total["distinct"] += len(set(phases)) == 3
            total["constant"] += len(set(phases)) == 1
            first = [bool(r[4+int(idx & 1)]) for r in group]
            if len(set(first)) != 1:
                splits[n] += 1
                total["splits"] += 1
    return dict(by_lane=totals, splits=splits, triples=triples, residues=residues)


def target_summary(doc):
    rows = {tuple(r["key"]):r for r in doc["runs"]}
    result = Counter()
    later = Counter()
    patterns = Counter()
    for (lane,idx,silent,ordinal), first in rows.items():
        if idx >= 36:
            continue
        group = [first, rows[lane, idx+4, silent, ordinal], rows[lane, idx+8, silent, ordinal]]
        samples = [doc["vectors"][r["samples"]] for r in group]
        require(len({(r["prefix"],r["primer"]) for r in group}) == 1
                and re.fullmatch("[0-9a-f]{64}",first["prefix"])
                and all(s[:15] == samples[0][:15] for s in samples), "mismatched history")
        require(all(r["ordinal"] == first["ordinal"]+i and 0 < r["ordinal"] < r["steps"]
                    and s[15][0] == r["trigger"] % 3
                    for i,(r,s) in enumerate(zip(group,samples,strict=True))), "target step mismatch")
        active = [bool(s[15][4+(idx & 1)]) for s in samples]
        result["triples"] += 1
        result["shift"] += [r["trigger"]-first["trigger"] for r in group] == [0, 1, 2]
        result["two_old"] += sum(active) == 2
        patterns["".join("O" if a else "N" for a in active)] += 1
        for n in range(16,24):
            later["compared"] += 1
            later["duration"] += len({tuple(s[n][1:4]) for s in samples}) > 1
            later["outcome"] += len({tuple(s[n][4:7]) for s in samples}) > 1
    return dict(result=result, later=later, patterns=patterns)


def paired_controls(panels, study):
    # Flip one bit of the assignment at a time. In the targeted study
    # bit 2 selects the inserted delay rather than the hold duration.
    factors = {"order": 1, "trigger": 2, "observer": 0, "lane": 0}
    if study != "target":
        factors["hold"] = 4
    comparisons = {}
    for name, bit in factors.items():
        checks = Counter()
        for (lane, idx, silent, ordinal), a in panels.items():
            if (name == "observer" and silent) or (name == "lane" and lane != "overlap") or bit & idx:
                continue
            other_lane = "wait" if name == "lane" else lane
            other_observer = True if name == "observer" else silent
            b = panels[other_lane, idx ^ bit, other_observer, ordinal]
            for x, y in zip(a, b, strict=True):
                checks["pairs"] += 1
                checks["duration"] += x[:3] != y[:3]
                checks["old_new"] += x[3:] != y[3:]
        comparisons[name] = checks
    return comparisons


def score(doc, study="initial"):
    keys = PANELS[study]
    count = 2*len(INDICES[study])
    require(doc["meta"] == fixed(study), "wrong AI study")
    require(set(doc["runners"]) == set(LANES) and all(len(a) == 2 for a in doc["runners"].values())
            and len(doc["images"]) == count, "missing images or runners")
    hashes = doc["images"]+[item for v in doc["runners"].values() for item in v]
    require(len(set(hashes)) == count+4 and all(re.fullmatch("[0-9a-f]{64}", h) for h in hashes),
            "ambiguous image identity")
    require(set(doc["vectors"]) == {v["samples"] for v in doc["runs"]}, "extra or missing vectors")
    tally = Counter()
    times, active, inactive, panels = {}, [], [], {}
    for key, row in zip(keys, doc["runs"], strict=True):
        lane, idx, silent, ordinal = key
        samples = doc["vectors"][row["samples"]]
        restore(key, samples, row)
        normalized = []
        for n, (phase, first, second, mi, status, length, irq, slots) in enumerate(samples):
            a,b = (length, status) if idx & 1 else (status, length)
            counts = times.setdefault(first, Counter())
            counts["reads"] += 1
            counts["old"] += bool(a)
            counts["slots"] += slots
            normalized.append((first,second,mi,bool(a),bool(b)))
            tally["windows"] += 1
            tally["read_model_miss"] += bool(a) != transition(first)
            tally["post_step_miss"] += bool(a) != bool(slots)
            tally["second_nonzero"] += bool(b)
            tally["outside_prediction"] += (n < 14 and not a) or (n > 15 and bool(a))
            tally["coincident"] += first == 37
            (active if a else inactive).append(n)
        panels[key] = normalized
    comparisons = paired_controls(panels, study)
    extra = {}
    if study == "phase":
        extra["phase"] = phase_summary(doc)
    if study == "target":
        extra["target"] = target_summary(doc)
    return dict(**extra, tally=tally, last_active=max(active,default=None), first_idle=min(inactive,default=None),
                first_clock=times, comparisons=comparisons,
                archive={l: threshold_bound(doc["meta"]["history"], l) for l in LANES})


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, nargs=4, metavar=("IMAGES", "PLAIN", "TRACE", "JOBS"))
    panel = parser.add_mutually_exclusive_group()
    for study in ("phase", "target"):
        panel.add_argument("--"+study, action="store_const", const=study, default="initial", dest="study")
    parser.add_argument("--replay", action="store_true")
    args = parser.parse_args()
    if args.replay:
        if not args.build:
            parser.error("--replay requires --build and fresh JOBS")
        replay(*args.build, args.study)
    report = reduce_all(*args.build, args.study) if args.build else read(RECEIPTS[args.study])
    result = score(report, args.study)
    print(compact(report if args.build else result))
