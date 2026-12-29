"""Check fixed-PC queue snapshots against the archived overlap predictions."""
import argparse
from collections import Counter, defaultdict, namedtuple
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
import json
from itertools import combinations
from pathlib import Path
import subprocess
import string
import tempfile

from audit_pair import digest, require
from campaign import collect
from candidate import decode_candidate
import margin_ip2
from phase_holdout import HASHES, PHASES, TRAIN, predicted, read
import run
import sp_history
import tail_ip2

STORE, READ = 0x80001788, 0x8000188C
IP2 = 0x400
Snapshot = namedtuple("Snapshot", "step pc after cycles tick length accept head issue due addr value "
                      "intr mask cause t8 target count bus_free line_tick event")


@dataclass(frozen=True)
class Trial:
    store: Snapshot
    posted: Snapshot
    sample: Snapshot
    result: Snapshot

    @property
    def slack(self):
        return self.sample.tick - self.posted.due

    def queue_key(self):
        """Local state for one transition. Excludes absolute time and stale empty slots."""
        a, b, c, d = self.store, self.posted, self.sample, self.result
        return (b.addr, b.value, b.issue % 9, b.accept-b.issue, b.due-b.accept,
                c.tick-b.issue, d.tick-c.tick, tuple((s.length, s.intr & 1, s.mask & 63, s.cause & IP2)
                                     for s in (a, b, c, d)), d.t8 & IP2)


def snapshots(raw, phase, steps):
    frames = []
    for line in raw.splitlines():
        fields = line.split()
        require(len(fields) == 22 and fields[0] == b"SPQ" and all(f.isdigit() for f in fields[1:]),
                "unexpected diagnostic output")
        s = Snapshot(*map(int, fields[1:]))
        require(s.step < steps and s.tick == s.cycles*6 + phase and s.length <= 4, "clock or queue mismatch")
        frames.append(s)
    require(len(frames) == 480, "expected 120 store/read pairs")
    previous = previous_tick = -1
    trials = []
    for i in range(0, len(frames), 4):
        a, b, c, d = frames[i:i+4]
        require([(s.pc, s.after) for s in (a, b, c, d)] ==
                [(STORE, 0), (STORE, 1), (READ, 0), (READ, 1)], "wrong instruction order")
        require(previous < a.step == b.step < c.step == d.step and a.tick < b.tick < c.tick < d.tick,
                "invalid step pairing")
        require(previous_tick <= a.tick, "clock regressed between trials")
        previous, previous_tick = c.step, d.tick
        trials.append(Trial(a, b, c, d))
    return trials


def verify(t, gap, action, word):
    a, b, c, d = t.store, t.posted, t.sample, t.result
    require(c.step-a.step == gap+1 and a.target == 0x80001740+340-4*gap, "unexpected jump or gap")
    require((b.addr, b.value) == ((0x0430000C if action < 2 else 0x04040010),
                                   (1, 2, 8, 16)[action]), "wrong queued write")
    require(b.length == a.length+1 == 1 and b.head == b.due and a.tick <= b.issue < b.tick,
            "store did not post to an empty queue")
    aligned = ((b.issue + 6 + 8) // 9) * 9
    accept = max(aligned, a.accept + 18 if a.accept else 0)
    require(b.accept == accept and b.due == accept + (63 if action < 2 else 108),
            "unexpected slot or deadline")
    require(b.issue == a.tick and b.tick-a.tick == d.tick-c.tick == 6, "stall in sampled step")
    require(c.tick-b.issue == 6*(gap+1), "stall between store and sample")
    require(c.length == int(c.tick < b.due) and d.length == int(d.tick < b.due),
            "unexpected retirement")
    for live in (c, d):
        # Only these stall-free windows must keep an unchanged queued entry.
        # Empty queue slots may contain stale data.
        if live.length:
            require((live.accept, live.head, live.issue, live.due, live.addr, live.value) ==
                    (b.accept, b.head, b.issue, b.due, b.addr, b.value), "changed pending write")
    require(d.t8 & IP2 == word & IP2, "early Cause register differs from guest word")
    require(bool(d.t8 & IP2) == bool(c.intr & c.mask & 63), "sample differs from pre-read MI state")
    require((c.intr & 1, c.mask & 1) == ((int(action != 3), int(action != 1)) if c.length else
                                        (int(action != 2), int(action != 0))), "unexpected MI transition")


def inventory(path, history):
    with path.open(newline="") as stream:
        records = [r for r in csv.DictReader(stream) if r["group"] in sp_history.PANELS]
    tokens = {read(Path(r["capture"]) / "manifest.json")["nonce"] for r in records}
    require(len(tokens) == len(records) == 30, "incomplete resident inventory")
    # Different schedules can have the same observation digest but different model deltas.
    blocks = {label: collect([r for r in records if r["block"] == label])["blocks"][label]
              for label in dict.fromkeys(r["block"] for r in records)}
    replay = read(TRAIN / "rp-first.json", HASHES["rp-first.json"])
    rows = [row for row in replay["runs"] if row["block"] in blocks]
    tasks = []
    for rec, row, r in zip(records, rows, history, strict=True):
        block = blocks[r.label]
        sample = block["runs"][r.ordinal-1]
        require(rec["block"] == row["block"] == r.label and sample["digest"] == row["digest"]
                and sample["silent"] == r.silent and row["image"] == r.image and
                block["rom_sha256"][int(r.silent)] == r.image, "unmatched reset")
        tasks.append((rec, r, row))
    return tasks


def replay(runner, phase, item, archive):
    rec, r, row = item
    idx = PHASES.index(phase)
    expected = predicted(archive, rec["group"], row["predictions"][idx])
    steps = row["steps"][idx]
    group = rec["group"]
    profile = group + ("-silent" if r.silent else "")
    manifest = read(Path(rec["capture"]) / "manifest.json")
    nonce = int(manifest["nonce"], 16)
    rom = (Path(rec["bundle"]) / (profile + ".z64")).read_bytes()
    require(manifest["profile"] == profile and digest(rom) == r.image, "image mismatch")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "boot.z64"
        with path.open("wb") as f:
            f.write(rom)
            f.seek(0x03F00FC0)
            f.write(nonce.to_bytes(8, "big"))
        proc = subprocess.run([runner, path, str(run.LIMIT), "--pipeline"], capture_output=True,
                              check=True, timeout=120)
    observed_steps, rows = decode_candidate(group, nonce, proc.stdout, r.silent)
    output = {row[1:3]: row[6] for row in rows}
    require(observed_steps == steps and output == expected, "instrumentation changed guest output or steps")
    trials = snapshots(proc.stderr, phase, steps)
    for j, trial in enumerate(trials):
        verify(trial, *r.trace[j][:2], expected[r.key(j)])
    return trials


ALPHABET = string.ascii_letters + string.digits
RECEIPT = TRAIN / "sp-queue.json"
Point = namedtuple("Point", "key alignment slack pending after")


def compact(value):
    return json.dumps(value, separators=(",", ":"))


def contested(history):
    return {(r.image, j) for r in history for j in r.misses}


def leg(r, trials, table, selected):
    codes = []
    exact = {}
    snapshots = []
    for j, t in enumerate(trials):
        code = table.setdefault(t.queue_key(), len(table))
        require(code < len(ALPHABET), "too many queue states")
        codes.append(ALPHABET[code])
        snapshot = (t.store, t.posted, t.sample, t.result)
        snapshots.append(snapshot)
        if (r.image, j) in selected:
            exact[str(j)] = digest(compact(snapshot).encode())
    return dict(block=r.label, ordinal=r.ordinal, codes="".join(codes), exact=exact,
                trace_sha256=digest(compact(snapshots).encode()))


def evaluate(path, runners, workers):
    history = sp_history.load()
    selected = contested(history)
    archive = read(TRAIN / "rp-first.json", HASHES["rp-first.json"])
    table, phases = {}, {}
    with margin_ip2.registered(), tail_ip2.registered(), ThreadPoolExecutor(workers) as pool:
        tasks = inventory(path, history)
        for phase, runner in zip(PHASES, runners, strict=True):
            rows = pool.map(lambda item: replay(runner, phase, item, archive), tasks)
            legs = [leg(r, trials, table, selected) for r, trials in zip(history, rows, strict=True)]
            phases[str(phase)] = dict(runner_sha256=digest(runner.read_bytes()), legs=legs)
    return dict(archive_sha256=HASHES["rp-first.json"], patch_sha256=digest((TRAIN/"sp-queue.patch").read_bytes()),
                states=list(table), phases=phases)


def point(key, state, gap, action, word):
    addr, value, alignment, delay, posted, elapsed, step, frames, sample = state
    require((addr, value) == ((0x0430000C if action < 2 else 0x04040010), (1, 2, 8, 16)[action]),
            "unexpected write")
    require(alignment in (0, 3, 6) and delay == ((alignment+14)//9)*9-alignment, "slot mismatch")
    require(posted == (63 if action < 2 else 108) and elapsed == 6*(gap+1) and step == 6,
            "extra stall or changed deadline")
    slack = elapsed - posted - delay
    before = [int(action != 3), int(action != 1)]
    final = [int(action != 2), int(action != 0)]
    occupancy = [0, 1, int(slack < 0), int(slack+step < 0)]
    for i, (n, intr, mask, cause) in enumerate(frames):
        require(n == occupancy[i] and [intr, mask] == (before if i < 2 or n else final),
                "queue or MI state mismatch")
        require(cause == (intr & mask)*IP2, "stale Cause bit")
    require(len(frames) == 4 and frames[2][3] == sample == (word & IP2), "sample mismatch")
    return Point(key, alignment, slack, occupancy[2], occupancy[3])


def validate_hash(value):
    require(type(value) is str and len(value) == 64 and all(c in "0123456789abcdef" for c in value),
            "invalid SHA-256")


def validate_table(states, phases):
    # Metrics group by state code. Reject JSON numeric aliases before interning,
    # so one physical state cannot split across multiple codes.
    require(type(states) is list and 0 < len(states) <= len(ALPHABET), "wrong state count")
    for state in states:
        require(isinstance(state, (list, tuple)) and len(state) == 9
                and all(type(n) is int for n in (*state[:7], state[8])), "invalid state fields")
        frames = state[7]
        require(isinstance(frames, (list, tuple)) and len(frames) == 4
                and all(isinstance(frame, (list, tuple)) and len(frame) == 4
                        and all(type(n) is int for n in frame) for frame in frames), "invalid state frames")
    require(len({compact(s) for s in states}) == len(states), "duplicate states")
    require(phases.keys() == set(map(str, PHASES)), "unexpected phases")
    used, runners = set(), set()
    for phase in phases.values():
        validate_hash(phase["runner_sha256"])
        runners.add(phase["runner_sha256"])
        for leg in phase["legs"]:
            require(type(leg["codes"]) is str and type(leg["ordinal"]) is int, "invalid leg fields")
            used.update(leg["codes"])
    require(len(runners) == len(PHASES), "repeated phase runner")
    require(used == set(ALPHABET[:len(states)]), "unused or unknown states")


def restore(data, phase, history, archive):
    idx = PHASES.index(phase)
    selected = contested(history)
    table = data["states"]
    trace = data["phases"][str(phase)]
    rows = [row for row in archive["runs"] if row["block"] in {r.label for r in history}]
    samples = []
    for r, row, record in zip(history, rows, trace["legs"], strict=True):
        require(r.label == row["block"] == record["block"] and r.ordinal == record["ordinal"]
                and r.image == row["image"] and len(record["codes"]) == 120, "wrong leg")
        validate_hash(record["trace_sha256"])
        require(record["exact"].keys() == {str(j) for j in range(120) if (r.image, j) in selected},
                "incomplete snapshot comparison")
        for h in record["exact"].values():
            validate_hash(h)
        group = next(g for g, p in sp_history.PANELS.items() if min(p.EXPECTED)[0] == r.first)
        expected = predicted(archive, group, row["predictions"][idx])
        trials = []
        for j, code in enumerate(record["codes"]):
            require(code in ALPHABET[:len(table)], "unknown state")
            trials.append(point(code, table[ALPHABET.index(code)], *r.trace[j][:2], expected[r.key(j)]))
        samples.append((r, trials, expected, record["exact"]))
    return samples


def full_legs(samples, legs):
    matched, total = [], 0
    for i, j in combinations(range(len(samples)), 2):
        a, b = samples[i][0], samples[j][0]
        if a.image != b.image:
            continue
        total += 1
        if legs[i]["trace_sha256"] != legs[j]["trace_sha256"]:
            continue
        require(legs[i]["codes"] == legs[j]["codes"] and legs[i]["exact"] == legs[j]["exact"],
                "equal trace with inconsistent projections")
        changed = [list(a.key(k)) for k in range(120) if a.trace[k] != b.trace[k]]
        matched.append([a.label, a.ordinal, b.label, b.ordinal, changed])
    return dict(pairs=total, equal=matched)


def metrics(samples, legs):
    counts, pairs = Counter(), Counter()
    gaps, by_slack, by_phase = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    peers = defaultdict(list)
    groups, shared_slack = defaultdict(Counter), Counter()
    for r, trials, expected, exact in samples:
        for j, t in enumerate(trials):
            gap, action, actual, immediate = r.trace[j]
            candidate = expected[r.key(j)]
            require(candidate ^ immediate in (0, IP2), "non-IP2 prediction change")
            require((candidate != immediate) == (t.slack < 0), "prediction inconsistent with deadline")
            label = "shared" if j in r.misses else "other" if candidate != actual else "match"
            require(label != "shared" or candidate != actual, "shared miss resolved")
            counts[label] += 1
            groups[t.key][actual] += 1
            if label == "shared":
                shared_slack[t.slack] += 1
            counts["post_pending"] += t.after
            counts["pre_pending"] += t.pending
            name = f"{'MI' if action < 2 else 'SP'}{gap}"
            gaps[name][label] += 1
            by_slack[name][t.slack] += 1
            if j in sp_history.TARGETS:
                by_phase[t.alignment][label] += 1
                if label == "match" and str(j) in exact:
                    peers[r.image, j].append((r, t, exact[str(j)]))
    require(sum(counts[k] for k in ("match", "other", "shared")) == 3600, "wrong total")
    examples = []
    for r, trials, expected, exact in samples:
        for j in sorted(r.misses):
            t = trials[j]
            same_slot = [i for i in range(j%40, 120, 40) if i != j]
            require(all(expected[r.key(i)] == r.trace[i][2] for i in same_slot), "peer mismatch")
            n = sum(trials[i].key == t.key for i in same_slot)
            pairs["same_queue_pairs"] += n
            pairs["with_same_queue"] += n > 0
            others = peers[r.image, j]
            identical = [(s, u) for s, u, h in others if exact[str(j)] == h]
            for s, u in identical:
                require(t == u, "hash agreement with unequal queue state")
                examples.append([r.label, r.ordinal, *r.key(j), s.label, s.ordinal])
            pairs["other_reset_matches"] += len(others)
            pairs["exact_pairs"] += len(identical)
            pairs["with_exact_peer"] += bool(identical)
            pairs["same_block_exact"] += any(s.label == r.label for s, _ in identical)
    floor = sum(sum(c.values()) - max(c.values()) for c in groups.values())
    return dict(counts=counts, pairs=pairs, gaps=gaps, slack=by_slack, alignment=by_phase, examples=examples,
                full_legs=full_legs(samples, legs), queue_floor=floor, shared_slack=shared_slack)


def score(data):
    history = sp_history.load()
    archive = read(TRAIN / "rp-first.json", HASHES["rp-first.json"])
    require(data["archive_sha256"] == HASHES["rp-first.json"] and
            data["patch_sha256"] == digest((TRAIN/"sp-queue.patch").read_bytes()), "different archive or patch")
    validate_table(data["states"], data["phases"])
    with margin_ip2.registered(), tail_ip2.registered():
        return {p: metrics(restore(data, p, history, archive), data["phases"][str(p)]["legs"])
                for p in PHASES}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", nargs=4, type=Path, metavar=("INVENTORY", "ZERO", "THREE", "SIX"))
    parser.add_argument("--workers", choices=range(1, 5), default=4, type=int)
    args = parser.parse_args()
    if args.replay:
        source, *binaries = args.replay
        data = evaluate(source, [p.resolve() for p in binaries], args.workers)
        score(json.loads(compact(data)))
        print(compact(data))
    else:
        print(json.dumps(score(read(RECEIPT)), sort_keys=True, indent=2))
