"""Offline hidden-phase experiment with a paired RDRAM and DP observer."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path

from audit_pair import digest, require
from check_spram import GROUPS, Checker, matched
import spref as ref
import spref_model as old

HERE = Path(__file__).resolve().parent
PANEL = HERE/"spram-results.json"
PLAN = "cab7ccba221e6a3ee57df6d909c248d01b43afebd27f651a0644f79daad5fc66"
SOURCE = "d4154e85d3381f657578ce7d220ac80c04ac25e1377b74b0c1c915376ec1a037"
COMMAND = 'python3 -B tests/hw_probes/spram.py model "$BUNDLES" "$P0" "$P3" "$P6"'
KEYS = tuple(product(ref.PHASES, range(4), (False, True), range(11, 15), (False, True)))
STAGES = ((1,0,0,0), (1,0,0,1), (0,1,0,0))
NAMES = ("repeat", "swap", "margin", "tail")


def signature(k, origin, stages=STAGES):
    """UNPINNED. RDRAM row hit, no background stall. See spram-plan.md."""
    now = k
    count, clock = [], []
    for before, middle, after, ram_first in stages:
        count.append(now//2)
        now += 1+before
        for i in range(2):
            if i == ram_first:
                now += 21+(now%3 == 1)
                clock.append(now*2//3)
                now += 1
            else:
                tick = now*6+origin
                end = (((tick+8)//9)*9+183+5)//6*6+12
                now += (end-tick)//6
            now += after if i else middle
    count.append(now//2)
    return ref.deltas(count, 32), ref.deltas(clock, 24)


def maps(stages):
    count, both = defaultdict(set), defaultdict(set)
    for k, p in product(range(6), ref.PHASES):
        c, d = signature(k, p, stages)
        count[c].add(p)
        both[c, d].add(p)
    return count, both


def design():
    def order(stages):
        counts, both = maps(stages)
        def ambiguous(table):
            return sum(len(v) > 1 for v in table.values())
        return ambiguous(both), -ambiguous(counts), -len(both), sum(map(sum, stages)), stages
    choices = tuple(product((0,1), repeat=4))
    return min(order(parts) for parts in product(choices, repeat=3))


def run(root, paths):
    images = ref.images(root, GROUPS, matched)
    runners = dict(zip(ref.PHASES, paths, strict=True))
    with ThreadPoolExecutor(4) as pool:
        jobs = list(pool.map(lambda k: old.execute(k, images, runners, 0, GROUPS), KEYS))
    return dict(plan=PLAN, source=SOURCE, runners=[digest(p.read_bytes()) for p in paths],
                images=[digest(data) for data in images.values()], runs=jobs)


def templates():
    panel = old.read(old.FOLLOWUP, SOURCE)
    data = {}
    for key, row in zip(old.KEYS, panel["runs"], strict=True):
        obs = old.restore(row, key)
        require(data.setdefault(key[:2], obs["observations"]) == obs["observations"],
                "template is not fixed within a phase and schedule")
    return panel["runners"], data


def vote(observed, options):
    if len(options) != 1:
        return "abstain"
    return "correct" if observed in options else "wrong"


def classify(rows, table, first=None):
    outcomes = defaultdict(Counter)
    for n, (panel, candidates, values) in enumerate(rows):
        name = NAMES[panel]
        for j, ((gap, action), value) in enumerate(zip(ref.schedule(panel), values, strict=True)):
            if action < 2 or gap not in range(17,23):
                continue
            phases = first[n][1] if first is not None and j == 0 else candidates
            result = vote(value, {table[p, panel][j] for p in phases})
            for key in ("total", name, f"{gap}-{ref.repeat_ip2.ACTIONS_BY_NAME[action]}"):
                outcomes[key][result] += 1
    return outcomes


def better(a, b):
    return b["correct"] > a["correct"] and b["wrong"] <= a["wrong"] and b["abstain"] <= a["abstain"]


def transfers(rows, table):
    """Diagnose transport differences only after the two independent forecasts."""
    residues = {}
    for r in old.read(old.FOLLOWUP, SOURCE)["runs"]:
        key = tuple(r["key"][:2])
        require(residues.setdefault(key, r["issue"]) == r["issue"], "prior issue variation")
    words, issues = Counter(), Counter()
    unresolved = 0
    for key, row, obs in rows[::2]:
        p, panel = key[:2]
        for j, (word, issue) in enumerate(zip(obs["observations"], row["issue"], strict=True)):
            prior = residues[p, panel][j]
            label = f"{NAMES[panel]}-phase{p}-trial{j}-{prior}to{issue}"
            gap, action = ref.schedule(panel)[j]
            new = action < 2 or gap > 18 or (gap == 18 and issue == "3")
            flip = (issue == "3") != (prior == "3") and gap == 18 and action >= 2
            ip = (word >> 10) & 1
            if (word != table[p,panel][j]) != flip or new != (ip == (action & 1)):
                unresolved += 1
            if prior != issue:
                issues[label] += 1
            if word != table[p,panel][j]:
                words[label] += 1
    return dict(words=words, issues=issues, unresolved=unresolved)


def score(doc, keys=KEYS, fallback=False):
    runners, table = templates()
    require(digest((HERE/"spram-plan.md").read_bytes()) == doc["plan"] == PLAN
            and doc["source"] == SOURCE and doc["runners"] == runners, "unexpected scope")
    require(len(set(doc["images"])) == len(doc["images"]) == 16 and
            all(len(h) == 64 and bytes.fromhex(h).hex() == h for h in doc["images"]), "bad image hashes")
    rows = [(k, r, old.restore(r, k)) for k, r in zip(keys, doc["runs"], strict=True)]
    counts, both = maps(STAGES)
    gates = Counter()
    phases = defaultdict(Counter)
    signatures = defaultdict(set)
    packets = defaultdict(list)
    for (key, a, x), (_, b, y) in zip(rows[::2], rows[1::2], strict=True):
        phase, panel, _, _, _ = key
        ca, cb = x["raw"][::2], y["raw"][::2]
        dp, status = x["raw"][1::2], y["raw"][1::2]
        require(all(type(w) is int and 0 <= w < 2**32 for w in x["raw"] + y["raw"]),
                "non-word reference")
        count, stamp = ref.deltas(ca, 32), ref.deltas(dp, 24)
        signatures[count].add(stamp)
        candidates = {"count": counts.get(count, set()), "joint": both.get((count, stamp), set())}
        gates.update(status=len(set(status)) != 1 or status[0] & ~8 != 128,
                     clock=max(dp) >= 2**24 or candidates["joint"] != {phase},
                     count=ca != cb, context=bool(x["bad_context"] or y["bad_context"]),
                     control=bool(x["bad_controls"] or y["bad_controls"]),
                     trace=a["trace"] != b["trace"], issue=a["issue"] != b["issue"],
                     resident=x["observations"] != y["observations"])
        for method, options in candidates.items():
            phases[method][vote(phase, options)] += 1
            packets[method].append((panel, options, x["observations"]))
    splits = sum(len(stamps) > 1 for stamps in signatures.values())
    result = dict(gates=gates, pairs=len(rows)//2, phases=phases, split_count_keys=splits, advance=False)
    if not any(gates.values()):
        a, b = [classify(packets[m], table) for m in ("count", "joint")]
        result.update(count=a, joint=b, advance=splits > 0 and all(better(a[k],b[k]) for k in ("total","swap")))
        if fallback:
            conservative = classify(packets["joint"], table, packets["count"])
            result.update(conservative=conservative,
                          conservative_pass=all(better(a[k], conservative[k]) for k in ("total","swap")))
        result["transfer"] = transfers(rows, table)
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    command = parser.add_subparsers(dest="action", required=True)
    build = command.add_parser("build")
    for arg in ("root", "reference", "license"):
        build.add_argument(arg, type=Path)
    model = command.add_parser("model")
    model.add_argument("root", type=Path)
    model.add_argument("runners", nargs=3, type=Path)
    command.add_parser("score")
    command.add_parser("design")
    args = parser.parse_args()
    with ref.registered(GROUPS, Checker, COMMAND):
        if args.action == "build":
            ref.build(args.root.resolve(), args.reference.resolve(), args.license.resolve(), GROUPS, matched)
        elif args.action == "model":
            doc = run(args.root, [r.resolve() for r in args.runners])
            encoded = old.queue.compact(doc)
            score(json.loads(encoded))
            print(encoded)
        elif args.action == "score":
            print(json.dumps(score(old.read(PANEL)), indent=2, sort_keys=True))
        else:
            print(design())


if __name__ == "__main__":
    main()
