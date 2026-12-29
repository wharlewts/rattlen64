"""Score the frozen IP2 hypotheses on one campaign run at a time.

Use a campaign.py JSON file. Add --csv for word-by-word evidence.
The five older groups are retrospective controls. For next_sp and next_ip
we assume first-use instruction misses on subsequent lines. Their code does
not explicitly invalidate the I-cache. All clock timing remains UNPINNED.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

import check_ip
import cross
import edges
import fine
import gap
import ip
import phase
import predict
import sp

PROFILES = {f"next_{p.__name__}": p for p in (sp, ip, gap, fine, phase, cross, edges, predict)}
ALL = tuple(range(6))
PHASE_LINES = (ALL, (), (0,), (1,), (2,), (0, 1, 2), (), (), (), ())


def layout(p, cid, index):
    """Store and sample addresses, invalidation set, pre-level."""
    if p in (sp, ip):
        trial = 2 if p is sp else cid - 1100
        store = 0x80000000 + check_ip.STORES[trial]
        return store, store + 4 * (ip.GAPS[trial] + 1), ALL, 1
    store, sample = p.pcs(cid, index)
    if p is cross:
        lines = cross.INVALIDATE[index % 5]
    elif p is phase:
        lines = PHASE_LINES[index]
    elif p in (gap, fine):
        lines = () if index % (2 if p is gap else 3) else ALL
    else:
        lines = (1,) if index % 2 else ()
    return store, sample, lines, (p.EXPECTED[cid, index] >> 9) & 1


def predict_word(group, cid, index):
    """Full H1 word for one selected early sample, including all control bits."""
    p = PROFILES[group]
    if (cid == p.GROUP[0] or (p is sp and (cid, index) != (1037, 2))
            or (p is ip and index != 5) or (cid, index) not in p.EXPECTED):
        raise ValueError("not an early sample")
    store, sample, lines, pre = layout(p, cid, index)
    g = (sample - store) // 4 - 1
    distances = [8 * line - (store % 32) // 4 for line in lines]
    model = p.EXPECTED[cid, index]
    if g >= 12 or any(4 <= distance <= g + 2 for distance in distances):
        return model
    return (model & ~0x400) | pre << 10


def rows(group, words):
    p = PROFILES[group]
    if words.keys() != p.EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid run")
    for (cid, index), model in p.EXPECTED.items():
        if cid == p.GROUP[0] or (p is sp and (cid, index) != (1037, 2)) or (p is ip and index != 5):
            if words[cid, index] != model:
                raise ValueError(f"unexpected prerequisite or control at {cid}.{index}")
            continue
        hardware = words[cid, index]
        store, sample, _, _ = layout(p, cid, index)
        yield dict(case=cid, index=index, store=hex(store), sample=hex(sample),
                   gap=(sample - store) // 4 - 1, h0=model, h1=predict_word(group, cid, index),
                   hardware=hardware, context_error=bool((hardware ^ model) & ~0x400))


def score(group, words):
    data = list(rows(group, words))
    return dict(trials=len(data), h0_errors=sum(d["h0"] != d["hardware"] for d in data),
                h1_errors=sum(d["h1"] != d["hardware"] for d in data),
                context_errors=sum(d["context_error"] for d in data))


def report(campaign, full):
    from campaign import restore
    for name, block in campaign["blocks"].items():
        group = block["group"]
        if group not in PROFILES:
            continue
        for number, run in enumerate(block["runs"], 1):
            digest = run["digest"]
            words = restore(group, digest, campaign["outputs"][digest])
            meta = dict(block=name, group=group, run=number, silent=run["silent"], digest=digest)
            if full:
                for row in rows(group, words):
                    yield meta | row
            else:
                yield meta | score(group, words)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path)
    parser.add_argument("--csv", action="store_true")
    args = parser.parse_args()
    records = list(report(json.loads(args.campaign.read_text()), args.csv))
    if not records:
        parser.error("no IP2 profiles in campaign")
    if args.csv:
        writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    else:
        print(json.dumps(records, indent=2))
