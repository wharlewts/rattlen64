"""Retrospective SP visibility conflicts. Run offline with python3 -B sp_history.py."""
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
import json

from audit_pair import require
from phase_holdout import HASHES, TRAIN, read
import read_order
import margin_ip2
import repeat_ip2
import tail_ip2

PANELS = {"next_repeat": repeat_ip2, "next_margin": margin_ip2, "next_tail": tail_ip2}
REPORTS = {**HASHES, "drain-first.json": "f1c456a28e187eccaeabc6c90064b5bcf01dd2f4bca667225158b16a8a266ff4"}
IP2 = repeat_ip2.IP2


@dataclass(frozen=True)
class Run:
    label: str
    ordinal: int
    image: str
    silent: bool
    first: int
    trace: tuple
    misses: frozenset

    def key(self, j):
        return self.first + j // 10, j % 10

    def old(self, j):
        return self.trace[j][2] != self.trace[j][3]


def trace(panel, words):
    first = min(panel.EXPECTED)[0]
    signature = first + 12
    require(words.keys() == panel.EXPECTED.keys() and
            words[signature, 0] == panel.EXPECTED[signature, 0], "bad inventory or signature")
    result = []
    for j in range(120):
        k = first + j // 10, j % 10
        gap, action = panel.trial(*k)
        word, expected = words[k], panel.EXPECTED[k]
        require(type(word) is int and word ^ expected in (0, IP2), "bad context")
        if j % 10 in (2, 7):
            require((word != expected) == (gap == 16), "control failure")
        result.append((gap, action, word, expected))
    require([t[:2] for t in result] == [t[:2] for t in result[:40]] * 3, "schedule changed")
    return tuple(result)


def load():
    with margin_ip2.registered(), tail_ip2.registered():
        samples = read_order.measured()
        shared = set.intersection(*(read_order.residuals(read(TRAIN / name, sha), samples)
                                    for name, sha in REPORTS.items()))
    runs = []
    for name in ("repeat", "repeat2", "margin", "tail"):
        data = read(read_order.hourly.DATA / f"hourly-{name}.json")
        scope = tuple(data[k] for k in ("domain", "reset", "memory_bytes", "controller_inputs"))
        require(scope == ("I_boot", "warm", 8 << 20, "none"), "wrong scope")
        require(data["unique_nonces"] == 6 * len(data["blocks"]), "bad nonce count")
        for label, block in data["blocks"].items():
            label = "side:margin" if label == "next_margin" else label
            require(len(block["runs"]) == 6, "incomplete block")
            for i, leg in enumerate(block["runs"]):
                group, image, digest, words, count = samples[label, i]
                panel = PANELS[group]
                first = min(panel.EXPECTED)[0]
                require(leg["silent"] is bool((i + (name == "repeat2" or label == "t2:tail")) % 2)
                        and digest == leg["digest"] and image == block["rom_sha256"][int(leg["silent"])]
                        and count == leg["unresolved"], "reset mismatch")
                trials = trace(panel, words)
                require(sum(word != model for _, _, word, model in trials) == count,
                        "immediate-model mismatch count changed")
                misses = frozenset(j for j in range(120) if (label, i, (first+j//10, j%10)) in shared)
                runs.append(Run(label, i+1, image, leg["silent"], first, trials, misses))
    require(len({(r.label, r.ordinal) for r in runs}) == len(runs) == 30, "wrong resident inventory")
    require(sum(len(r.misses) for r in runs) == len(shared), "miss outside resident trials")
    return runs


def suffix(rows, i, j):
    """Consecutive equal earlier observations. Never wrap at the reset boundary."""
    n = 0
    while n < min(i, j) and rows[i-1-n] == rows[j-1-n]:
        n += 1
    return n


TARGETS = tuple(j for j in range(120) if j % 10 not in (2, 7))


def conflicts(runs, n):
    """Exact in-sample lower bound and reset-excluded vote for these features."""
    bins = defaultdict(Counter)
    for r in runs:
        for j in TARGETS:
            history = r.trace[max(0, j-n):j]
            bins[r.label, r.image, j, history, r.trace[j][0]][r.old(j)] += 1
    late = ambiguous = minimum = unseen = tied = wrong = total = 0
    # Each key must include absolute trial, so each reset contributes at most once.
    for (*_, gap), counts in bins.items():
        if gap >= 19:
            late += min(counts[True], counts[False])
        ambiguous += len(counts) == 2
        minimum += min(counts[True], counts[False])
        for old, frequency in counts.items():
            same, other = frequency - 1, counts[not old]
            total += frequency
            if same == other == 0:
                unseen += frequency
            elif same == other:
                tied += frequency
            elif same < other:
                wrong += frequency
    return dict(keys=len(bins), ambiguous=ambiguous, minimum_errors=minimum, late_minimum=late,
                unseen=unseen, tied=tied, scored=total-unseen-tied, vote_errors=wrong)


def compare_cycles(runs):
    counts = {n: Counter() for n in (0, 1, 40)}
    witnesses = []
    for r in runs:
        require(r.misses <= set(TARGETS), "miss in controls")
        for j in sorted(r.misses):
            peers = [i for i in TARGETS if i != j and i % 40 == j % 40]
            require(r.old(j) and all(not r.old(i) for i in peers), "miss no longer isolated")
            require(j and all(r.trace[i-1][:2] == r.trace[j-1][:2] for i in peers if i),
                    "different predecessor")
            length, peer = max((suffix(r.trace, i, j), i) for i in peers)
            other_runs = [s.ordinal for s in runs if (s.label, s.image) == (r.label, r.image)
                          and s.trace[:j] == r.trace[:j] and not s.old(j)]
            witnesses.append(dict(full_prefix_peers=other_runs, block=r.label, run=r.ordinal, trial=r.key(j), peer=r.key(peer),
                                  prior=length, gap=r.trace[j][0], action=r.trace[j][1]))
            for n, c in counts.items():
                c["matched_misses"] += length >= n
        for slot in (j for j in TARGETS if j < 40):
            for i, j in combinations(range(slot, 120, 40), 2):
                length = suffix(r.trace, i, j)
                for n, c in counts.items():
                    c["available"] += i >= n
                    if length >= n:
                        c["matched"] += 1
                        if r.old(i) != r.old(j):
                            c["conflicts"] += 1
                            c["shared_pairs"] += i in r.misses or j in r.misses
    return counts, witnesses


def paired(runs):
    c = Counter()
    for a, b in zip(runs[::2], runs[1::2], strict=True):
        require(a.label == b.label and a.silent != b.silent and a.ordinal+1 == b.ordinal,
                "unpaired resets")
        for j in range(120):
            require(a.trace[j][:2] == b.trace[j][:2], "unmatched trials")
            if j not in TARGETS:
                c["control_pairs"] += 1
                c["control_conflicts"] += a.trace[j] != b.trace[j]
                continue
            c["target_pairs"] += 1
            c["target_conflicts"] += a.old(j) != b.old(j)
            c["shared_both"] += j in a.misses and j in b.misses
            if j in a.misses or j in b.misses:
                c["shared_any"] += 1
    return c


def analyze(runs):
    counts, witnesses = compare_cycles(runs)
    gaps = defaultdict(Counter)
    splits = defaultdict(Counter)
    for r in runs:
        for j in TARGETS:
            gap, action, _, _ = r.trace[j]
            require((j in r.misses) == (gap >= 19 and r.old(j)), "residual set has changed")
            gaps[gap]["targets"] += 1
            gaps[gap]["old"] += r.old(j)
            gaps[gap][repeat_ip2.ACTIONS_BY_NAME[action]] += j in r.misses
            for k in (f"cycle{1+j//40}", "silent" if r.silent else "normal",
                      "first" if r.ordinal % 2 else "second"):
                splits[k]["targets"] += 1
                splits[k]["misses"] += j in r.misses
    models = {n: conflicts(runs, n) for n in (0, 1, 40, 120)}
    return dict(gaps=gaps, splits=splits, history=counts, witnesses=witnesses, models=models,
                paired=paired(runs), affected=sum(bool(r.misses) for r in runs),
                immediate=sum(r.old(j) for r in runs for j in range(120)),
                images=sorted({r.image for r in runs}))


if __name__ == "__main__":
    print(json.dumps(analyze(load()), indent=2, sort_keys=True))
