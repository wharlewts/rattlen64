"""Score each next_swap reset independently using swap_ip2.md."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import sys

import repeat_ip2 as original

GROUP = (2552, 2540, [1] + [10] * 12)
SIGNATURE = 0x53575031
IP2 = original.IP2
SWAP = str.maketrans("ABCD", "CDAB")
EXPECTED = {(2552, 0): SIGNATURE}
EXPECTED.update({(cid + 40, index): word for (cid, index), word in original.EXPECTED.items()
                 if cid < 2512})


def trial(cid, index):
    gap, action = original.trial(cid - 40, index)
    if 2544 <= cid < 2548 and action >= 2 and gap in (18, 19):
        gap = 37 - gap
    return gap, action


def source(block, index):
    """Location of the same-direction opposite-gap target in this half."""
    layout = original.BLOCKS[block]
    offset = (index // 5) * 5
    if layout[index] == "-":
        raise ValueError("no gap partner for a control")
    return layout.index(layout[index].translate(SWAP), offset, offset + 5)


def trained(words, key):
    if not 2540 <= key[0] < 2544:
        raise ValueError("source outside training pass")
    return words[key] if (words[key] ^ EXPECTED[key]) & ~IP2 == 0 else None


def rows(words):
    if words.keys() != EXPECTED.keys() or any(type(v) is not int or not 0 <= v < 2**32
                                              for v in words.values()):
        raise ValueError("incomplete or invalid swap run")
    if words[2552, 0] != SIGNATURE:
        raise ValueError("bad swap preflight")
    for cid in range(2540, 2552):
        cycle, block = divmod(cid - 2540, 4)
        for index, tag in enumerate(original.BLOCKS[block]):
            gap, action = trial(cid, index)
            hw, model = words[cid, index], EXPECTED[cid, index]
            frozen = model ^ (IP2 if gap == 16 else 0)
            split = ("train", "swap", "restore")[cycle] if tag != "-" else "control"
            slot_word = gap_word = partner = None
            if split in ("swap", "restore"):
                partner = source(block, index) if cycle == 1 else index
                slot_word = trained(words, (2540 + block, index))
                gap_word = trained(words, (2540 + block, partner))
            yield dict(case=cid, index=index, split=split, cycle=cycle,
                       target=tag.translate(SWAP) if cycle == 1 else tag,
                       gap=gap, action=original.ACTIONS_BY_NAME[action],
                       model=model, frozen=frozen, partner=partner,
                       by_slot=slot_word, by_gap=gap_word, hardware=hw,
                       context_error=bool((hw ^ model) & ~IP2))


def compare(data, split):
    selected = [r for r in data if r["split"] == split]
    rules = ["model", "frozen"]
    if split in ("swap", "restore"):
        rules.extend(["by_slot", "by_gap"])
    failures = {k: [[r["case"], r["index"]] for r in selected
                    if r[k] is not None and r[k] != r["hardware"]] for k in rules}
    invalid = {k: sum(r[k] is None for r in selected) for k in rules}
    return dict(trials=len(selected), errors={k: len(v) for k, v in failures.items()},
                failures=failures, invalid=invalid,
                context_errors=sum(r["context_error"] for r in selected))


def outcome(row):
    if row["by_slot"] is None or row["by_gap"] is None:
        return "missing_source"
    if row["context_error"]:
        return "bad_context"
    if row["by_slot"] == row["by_gap"]:
        return "both" if row["by_slot"] == row["hardware"] else "neither"
    return "slot" if row["by_slot"] == row["hardware"] else "gap"


def score(words):
    data = list(rows(words))
    result = {split: compare(data, split) for split in ("control", "train", "swap", "restore")}
    counts = Counter()
    restoration = {k: Counter() for k in ("stable", "drift", "invalid")}
    for pos in range(40, 80):
        row, restored = data[pos], data[pos + 40]
        if row["split"] == "control":
            continue
        bucket = outcome(row)
        counts[bucket] += 1
        status = "stable" if restored["by_slot"] == restored["hardware"] else "drift"
        if restored["by_slot"] is None or restored["context_error"]:
            status = "invalid"
        restoration[status][bucket] += 1
    result.update(swapped_outcomes=counts, by_restoration=restoration,
                  separating=counts["gap"] + counts["slot"],
                  context_failures=[[r["case"], r["index"]] for r in data if r["context_error"]])
    return result


def report(campaign, full=False):
    from campaign import restore
    if (campaign["domain"], campaign["reset"], campaign["memory_bytes"]) != ("I_boot", "warm", 8 << 20):
        raise ValueError("expected warm 8 MiB I_boot campaign")
    for label, block in campaign["blocks"].items():
        if block["group"] != "next_swap":
            continue
        runs = block["runs"]
        if any(sum(r["silent"] is flag for r in runs) != 3 for flag in (False, True)) or len(runs) != 6:
            raise ValueError("need three normal and three silent runs")
        for number, run in enumerate(runs, 1):
            digest = run["digest"]
            words = restore("next_swap", digest, campaign["outputs"][digest],
                            block.get("original_predictions", ()))
            meta = dict(block=label, run=number, silent=run["silent"], digest=digest)
            if full:
                for row in rows(words):
                    yield meta | row
            else:
                yield meta | score(words)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args()
    records = list(report(json.loads(args.campaign.read_text()), args.csv))
    if not records:
        parser.error("no next_swap runs")
    if args.csv:
        writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    else:
        print(json.dumps(records, indent=2))
