"""Score one warm reset at a time using the frozen repeat_ip2.md protocol."""
import argparse
import csv
import json
from pathlib import Path
import sys

from edges import ACTIONS, pack
from sled import START

GROUP = (2512, 2500, [1] + [10] * 12)
SIGNATURE = 0x52505431
IP2 = 0x400
ACTIONS_BY_NAME = ("disable", "enable", "ack", "assert")
TARGETS = {"A": (18, 2), "B": (18, 3), "C": (19, 2), "D": (19, 3)}
CONTROLS = (((16, 2), (24, 3)), ((18, 0), (19, 1)),
            ((16, 3), (24, 2)), ((18, 1), (19, 0)))
BLOCKS = ("AB-CDDC-BA", "BD-ACCA-DB", "CA-DBBD-AC", "DC-BAAB-CD")
RULES = ("model", "frozen", "later", "first", "schedule")


def trial(cid, index):
    if not 2500 <= cid <= 2511 or not 0 <= index < 10:
        raise ValueError("unknown repeat trial")
    block = (cid - 2500) % 4
    target = BLOCKS[block][index]
    if target == "-":
        return CONTROLS[block][int(index == 7)]
    return TARGETS[target]


def pcs(cid, index):
    trial(cid, index)
    return START + 72, START + 332


EXPECTED = {(2512, 0): SIGNATURE}
for case in range(2500, 2512):
    for column in range(10):
        EXPECTED[case, column] = pack(*ACTIONS[trial(case, column)[1]])


def context_ok(words, key):
    return ((words[key] ^ EXPECTED[key]) & ~IP2) == 0


def trained(words, key):
    """Use only the preselected training word's early bit. Keep failures explicit."""
    if not 2500 <= key[0] < 2504:
        raise ValueError("prediction source outside training set")
    return words[key] if context_ok(words, key) else None


def rows(words):
    if words.keys() != EXPECTED.keys() or any(type(v) is not int or not 0 <= v < 2**32
                                               for v in words.values()):
        raise ValueError("incomplete or invalid repeat run")
    if words[2512, 0] != SIGNATURE:
        raise ValueError("bad repeat preflight")
    first = {}
    for cid in range(2500, 2512):
        block = (cid - 2500) % 4
        for index, tag in enumerate(BLOCKS[block]):
            key = cid, index
            gap, action = trial(cid, index)
            model = EXPECTED[key]
            frozen = model ^ (IP2 if gap == 16 else 0)
            later = frozen ^ (IP2 if tag in ("A", "B") else 0)
            if tag == "-":
                split = "control"
                initial = schedule = frozen
            elif cid < 2504:
                split = "train"
                first.setdefault(tag, key)
                initial = schedule = None
            else:
                split = "held"
                initial = trained(words, first[tag])
                schedule = trained(words, (2500 + block, index))
            yield dict(case=cid, index=index, split=split, target=tag, gap=gap,
                       action=ACTIONS_BY_NAME[action], model=model, frozen=frozen,
                       later=later, first=initial, schedule=schedule, hardware=words[key],
                       context_error=not context_ok(words, key))


def compare(data, split):
    selected = [r for r in data if r["split"] == split]
    rules = RULES[:3] if split == "train" else RULES
    errors = {name: sum(r[name] is not None and r[name] != r["hardware"] for r in selected)
              for name in rules}
    invalid = {name: sum(r[name] is None for r in selected) for name in rules}
    return dict(trials=len(selected), errors=errors, invalid=invalid,
                context_errors=sum(r["context_error"] for r in selected))


def score(words):
    data = list(rows(words))
    result = {split: compare(data, split) for split in ("control", "train", "held")}
    changes = {}
    for target in TARGETS:
        observations = [r for r in data if r["target"] == target]
        bits = "".join("?" if r["context_error"] else str((r["hardware"] >> 10) & 1)
                       for r in observations)
        changes[target] = dict(bits=bits, varies="0" in bits and "1" in bits,
                               flips=sum(a + b in ("01", "10") for a, b in zip(bits, bits[1:])))
    result["within_reset"] = changes
    result["context_failures"] = [[r["case"], r["index"]] for r in data if r["context_error"]]
    return result


def report(campaign, full=False):
    from campaign import restore
    if (campaign["domain"], campaign["reset"], campaign["memory_bytes"]) != ("I_boot", "warm", 8 << 20):
        raise ValueError("expected warm 8 MiB I_boot campaign")
    for label, block in campaign["blocks"].items():
        if block["group"] != "next_repeat":
            continue
        runs = block["runs"]
        if any(sum(r["silent"] is flag for r in runs) != 3 for flag in (False, True)) or len(runs) != 6:
            raise ValueError("need three normal and three silent runs")
        for number, run in enumerate(runs, 1):
            digest = run["digest"]
            words = restore("next_repeat", digest, campaign["outputs"][digest],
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
        parser.error("no next_repeat runs")
    if args.csv:
        writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    else:
        print(json.dumps(records, indent=2))
