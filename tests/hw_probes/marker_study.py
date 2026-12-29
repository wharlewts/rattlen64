"""Score adjacent warm SI marker captures in campaign.py's chronological CSV.

The operator must preserve dispatch order, including other profiles between
marker runs. Omit no resets. A validated boot nonce does not certify adjacency.
This checks a retained address hypothesis independently of SI status bit 3.
"""
from argparse import ArgumentParser
from collections import Counter
import csv
import json
from pathlib import Path

from campaign import collect, model, restore
from marker import CONTROL, DMA_MARK, IDLE_MARK, STATUS, predicted


GROUPS = {"next_marker": (1510, IDLE_MARK), "next_markdma": (1520, DMA_MARK)}


def inspect(group, words, prior):
    base, marker = GROUPS[group]
    early = [words[base, i] ^ marker for i in (2, 5)]
    control = [words[base + 2, i] for i in (0, 3)]
    final = [words[base + 2, i] for i in (8, 11)]
    service = base + 1
    timeout = next((i for i in (0, 2, 6) if words[service, i] == 0xdeadbeef), None)
    local = timeout is None and control == list(CONTROL) and final == [marker, marker]
    if not local:
        result = "timeout" if timeout is not None else "bad-readback"
    elif early[0] != early[1]:
        result = "changed-within-entry"
    elif prior is None:
        result = "unprimed"
    elif early[0] == prior:
        result = "matched"
    elif early[0] == 0:
        result = "zero"
    else:
        result = "other"
    sampled = [(base + j, i) for j, indices in enumerate(STATUS) for i in indices]
    if timeout is not None:
        sampled = [key for key in sampled if key < (service, timeout)]
    changes = ["%d.%d" % b for a, b in zip(sampled, sampled[1:]) if (words[a] ^ words[b]) & 8]
    return dict(entry=early, entry_status=words[base, 1], changes=changes, controls=control,
                final=final, observed_marker=marker if local else None, prior=prior, outcome=result,
                timeout_at=None if timeout is None else f"{service}.{timeout}")


def conditional(group, words, prior, baseline):
    """Hypotheses only. Preserve the original guest predictions separately."""
    base, marker = GROUPS[group]
    residual = {}
    for fixture in (None, "pak", "sticky", "both"):
        expected = {k: predicted(*k, w, fixture) for k, w in baseline.items()}
        if prior is not None:
            for i in (2, 5):
                expected[base, i] = prior ^ marker
        residual[fixture or "default"] = ["%d.%d" % k for k, v in expected.items() if words[k] != v]
    return residual


def score(rows, report):

    if report["reset"] != "warm":
        raise ValueError("marker study requires warm captures")
    prior = None
    seen = Counter()
    results = []
    for row in rows:
        label, group = row["block"], row["group"]
        if group not in GROUPS:
            prior = None
            continue
        block = report["blocks"][label]
        if block["group"] != group:
            raise ValueError("wrong marker block")
        run = block["runs"][seen[label]]
        seen[label] += 1
        key = run["digest"]
        words = restore(group, key, report["outputs"][key])
        result = inspect(group, words, prior)
        residual = conditional(group, words, prior, model(group)) if result["timeout_at"] is None else None
        results.append(dict(block=label, index=seen[label], **run, **result, conditional=residual))
        prior = result["observed_marker"]
    if not results:
        raise ValueError("missing SI marker captures")
    return results


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("inventory", type=Path)
    args = parser.parse_args()
    with args.inventory.open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    report = collect(rows)
    runs = score(rows, report)
    changing = [name for name, b in report["blocks"].items() if b["group"] in GROUPS and b["varying"]]
    print(json.dumps(dict(reset="warm", runs=runs, drift=changing), indent=2))
    # The same-image comparison remains open even if a fixture matches.
    raise SystemExit(int(bool(changing) or any(run["unresolved"] for run in runs)))


if __name__ == "__main__":
    main()
