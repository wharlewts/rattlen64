"""Describe repeated early IP2 observations at fixed schedule positions."""
import argparse
from collections import Counter
import csv
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import re
import sys

from audit_pair import require
from campaign import restore
from repeat_ip2 import BLOCKS, IP2, TARGETS, rows


ROMS = ["0297c742fa879b2bb80e029ccebf3fc79d7fa24d87c5fa708a8257721be3c1ad",
        "0cb04d077fe163a670d20c1a6a00b4d2e02518e1a43c29e39752497101a45604"]
SCOPE = dict(domain="I_boot", reset="warm", memory_bytes=8 << 20, controller_inputs="none")
POSITIONS = {tag: [(2500+b, i) for b, seq in enumerate(BLOCKS)
                   for i, t in enumerate(seq) if t == tag] for tag in TARGETS}


def pairs(bits, lag):
    """Every endpoint pair at fixed lag. Never shift positions around bad words."""
    windows = [a+b for a, b in zip(bits, bits[lag:])]
    counts = Counter(windows)
    return dict(counts={key: counts[key] for key in ("00", "01", "10", "11")},
                flips=counts["01"] + counts["10"], invalid=sum("?" in p for p in windows))


def sequence(bits):
    """A '?' breaks a run. Alternating triples require three observed endpoints."""
    require(len(bits) == 24 and set(bits) <= set("01?"), "need three cycles of eight observations")
    lengths = [(c, len(list(g))) for c, g in groupby(bits)]
    triples = [bits[i:i+3] for i in range(22)]
    cycles = [bits[i:i+8] for i in (0, 8, 16)]
    fixed = ["".join(column) for column in zip(*cycles, strict=True)]
    return dict(bits=bits, cycles=cycles, ones=[s.count("1") for s in cycles],
                unknown=[s.count("?") for s in cycles],
                runs={c: [n for v, n in lengths if v == c] for c in "01"},
                lag1=pairs(bits, 1), lag8=pairs(bits, 8), lag16=pairs(bits, 16),
                alternating_triples=sum(t in ("010", "101") for t in triples),
                invalid_triples=sum("?" in t for t in triples),
                fixed=fixed, fixed_changed=sum("0" in t and "1" in t for t in fixed),
                fixed_alternating=sum(t in ("010", "101") for t in fixed))


def run_stats(words):
    data = list(rows(words))
    controls = [[r["case"], r["index"]] for r in data
                if r["split"] == "control" and r["hardware"] != r["frozen"]]
    context = [[r["case"], r["index"]] for r in data if r["context_error"]]
    targets = {}
    for tag in TARGETS:
        selected = [r for r in data if r["target"] == tag]
        # One = departure from the original one-gap-later predictor.
        bits = "".join("?" if r["context_error"] else str(int(r["later"] != r["hardware"]))
                       for r in selected)
        raw = "".join(str(int(bool(r["hardware"] & IP2))) for r in selected)
        adjacent = ["".join(bits[i:i+2]) for i, r in enumerate(selected) if r["index"] == 4]
        targets[tag] = dict(raw_ip2=raw, adjacent=adjacent, **sequence(bits))
    locations = [[r["case"], r["index"]] for r in data if r["target"] in TARGETS
                 and not r["context_error"] and r["hardware"] != r["later"]]
    by_case = Counter(cid for cid, _ in locations)
    return dict(eligible=not controls and not context, controls_failed=controls,
                context_failed=context, departures=locations,
                departures_by_case=[by_case[i] for i in range(2500, 2512)], targets=targets)


def observer(runs, silent):
    """For each observer preserve all three reset ordinals and all 96 locations."""
    panel = [r for r in runs if r["silent"] is silent]
    require(len(panel) == 3, "need three resets per observer")
    stats = {}
    for tag in TARGETS:
        streams = [run["targets"][tag]["bits"] for run in panel]
        histories = ["".join(column) for column in zip(*streams, strict=True)]
        stats[tag] = dict(histories=histories, reset_counts=[s.count("1") for s in streams],
                          variable=sum("0" in h and "1" in h for h in histories),
                          recurrent=sum(h.count("1") >= 2 for h in histories),
                          unknown=sum("?" in h for h in histories))
    return dict(runs=[r["run"] for r in panel], eligible=all(r["eligible"] for r in panel),
                targets=stats)


def analyze_block(label, block, outputs):
    require(block["rom_sha256"] == ROMS, "unexpected repeat image pair")
    require(re.fullmatch("[0-9a-f]{40}", block["capture_commit"])
            and re.fullmatch("[0-9a-f]{64}", block["capture_diff"]), "missing capture identity")
    require(len(block["runs"]) == 6, "need six runs")
    results, matrices = [], []
    for number, run in enumerate(block["runs"], 1):
        key = run["digest"]
        require(type(run["silent"]) is bool and run["frame"] in ("720x240", "720x480"),
                "bad observer or frame")
        require(key in outputs and len(outputs[key]) == run["unresolved"], "bad run delta")
        words = restore("next_repeat", key, outputs[key], block.get("original_predictions", ()))
        matrices.append(words)
        results.append(dict(run=number, **run, **run_stats(words)))
    varying = [list(k) for k in matrices[0] if len({row[k] for row in matrices}) > 1]
    require(varying == block["varying"], "wrong drift inventory")
    return dict(block=label, capture_commit=block["capture_commit"], capture_diff=block["capture_diff"],
                runs=results, normal=observer(results, False), silent=observer(results, True))


def analyze(data):
    require(all(data.get(k) == v for k, v in SCOPE.items()), "expected warm 8 MiB no-input I_boot")
    require(data["columns"] == ["case", "index", "model", "hardware"], "wrong delta schema")
    require(data["unique_nonces"] == sum(len(b["runs"]) for b in data["blocks"].values()),
            "nonce inventory mismatch")
    blocks = [analyze_block(label, block, data["outputs"]) for label, block in data["blocks"].items()
              if block["group"] == "next_repeat"]
    require(blocks, "no next_repeat blocks")
    return blocks


def compare(left, right):
    """Preserve block order and compare counts at identical trial locations only."""
    result = {}
    for name in ("normal", "silent"):
        a, b = left[name], right[name]
        changes = []
        for tag, grid in POSITIONS.items():
            before, after = [side["targets"][tag]["histories"] for side in (a, b)]
            for i, (x, y) in enumerate(zip(before, after, strict=True)):
                if "?" in x+y or x.count("1") != y.count("1"):
                    cid, col = grid[i%8]
                    changes.append(dict(case=cid + 4*(i//8), index=col, target=tag, before=x, after=y,
                                        delta=None if "?" in x+y else y.count("1")-x.count("1")))
        result[name] = dict(eligible=a["eligible"] and b["eligible"], changes=changes)
    return result


def report(paths):
    blocks, hashes = [], set()
    for path in paths:
        raw = path.read_bytes()
        key = sha256(raw).hexdigest()
        require(key not in hashes, "duplicate campaign file")
        hashes.add(key)
        for block in analyze(json.loads(raw)):
            blocks.append(dict(source=path.name, sha256=key, **block))
    changes = [dict(before=i, after=i+1, **compare(a, b))
               for i, (a, b) in enumerate(zip(blocks, blocks[1:]), 1)]
    return dict(**SCOPE, rom_sha256=ROMS, positions=POSITIONS, blocks=blocks,
                consecutive_blocks=changes, unresolved_trials=720*len(blocks))


def table(result):
    """One row per reset. Keep the two observers in acquisition order."""
    for visit, block in enumerate(result["blocks"], 1):
        for run in block["runs"]:
            targets = run["targets"]
            yield dict(visit=visit, source=block["source"], block=block["block"], run=run["run"],
                       observer="silent" if run["silent"] else "normal", eligible=run["eligible"],
                       digest=run["digest"], model_differences=run["unresolved"],
                       **{tag: sum(t["ones"]) for tag, t in targets.items()},
                       **{f"cycle{i+1}": sum(t["ones"][i] for t in targets.values()) for i in range(3)},
                       **{f"lag{k}_flips": sum(t[f"lag{k}"]["flips"] for t in targets.values())
                          for k in (1, 8, 16)},
                       fixed_changed=sum(t["fixed_changed"] for t in targets.values()),
                       fixed_alternating=sum(t["fixed_alternating"] for t in targets.values()),
                       adjacent_flips=sum(pair in ("01", "10") for t in targets.values()
                                          for pair in t["adjacent"]),
                       control_errors=len(run["controls_failed"]), context_errors=len(run["context_failed"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("campaign", type=Path, nargs="+", help="files in visit order")
    parser.add_argument("--csv", action="store_true", help="compact per-reset table")
    args = parser.parse_args()
    result = report(args.campaign)
    if args.csv:
        records = list(table(result))
        writer = csv.DictWriter(sys.stdout, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    else:
        print(json.dumps(result, indent=2))
    raise SystemExit(int(any(not run["eligible"] for b in result["blocks"] for run in b["runs"])))
