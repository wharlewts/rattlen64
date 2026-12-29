"""Compare missed words by physical reset and case across three read orders."""
from collections import Counter
import json

from audit_pair import require
import campaign
import hourly
import margin_ip2
from phase_holdout import TRAIN, predicted, read
import repeat_ip2
import tail_ip2


def measured():
    blocks = {}
    for panel in ("visits", "repeat", "repeat2", "margin", "tail"):
        data = json.loads((hourly.DATA / f"hourly-{panel}.json").read_bytes())
        for label, block in data["blocks"].items():
            if label == "next_margin":
                label = "side:margin"
            if label.startswith("h3:"):
                continue
            for i, leg in enumerate(block["runs"]):
                key = leg["digest"]
                words = campaign.restore(block["group"], key, data["outputs"][key])
                blocks[label, i] = (block["group"], block["rom_sha256"][int(leg["silent"])],
                                    key, words, leg["unresolved"])
    return blocks


def residuals(data, samples):
    missed = set()
    seen = set()
    for ordinal, row in enumerate(data["runs"]):
        reset = row["block"], ordinal % 6
        require(reset not in seen, "duplicate reset")
        seen.add(reset)
        group, image, digest, actual, count = samples[reset]
        require((image, digest, count) == (row["image"], row["digest"], row["immediate"]),
                "different measurement")
        choices = [predicted(data, group, key) for key in row["predictions"]]
        require(len(choices) == 3, "missing phase")
        outside = {k for k in actual if all(actual[k] != words[k] for words in choices)}
        require(len(outside) == row["outside_union"], "wrong residual count")
        for k in outside:
            require(all(actual[k] ^ words[k] == repeat_ip2.IP2 for words in choices),
                    "disagreement extends beyond the early IP2 bit")
            missed.add((*reset, k))
    require(seen == samples.keys(), "incomplete inventory")
    return missed


def compare():
    with margin_ip2.registered(), tail_ip2.registered():
        samples = measured()
        original, wait, overlap = [residuals(read(TRAIN / (name + "-first.json")), samples)
                                   for name in ("cp", "drain", "rp")]
    shared = original & wait & overlap
    by_gap = Counter()
    for label, i, k in shared:
        group = samples[label, i][0]
        panel = {"next_repeat": repeat_ip2, "next_margin": margin_ip2, "next_tail": tail_ip2}[group]
        gap, action = panel.trial(*k)
        by_gap[f"{gap} {repeat_ip2.ACTIONS_BY_NAME[action]}"] += 1
        # Four 10-trial rows repeat three times. Exclude the first trial
        # of the reset from predecessor comparisons.
        first = {"next_repeat": 2500, "next_margin": 2780, "next_tail": 2840}[group]
        cid, col = k
        slot = (cid - first) % 4
        words = samples[label, i][3]
        peers = [(first + slot + 4*j, col) for j in range(3)]
        require(all(panel.trial(*peer) == (gap, action) for peer in peers), "schedule changed")
        require(all(words[peer] ^ words[k] == repeat_ip2.IP2 for peer in peers if peer != k),
                "shared miss is not isolated within its schedule slot")
        previous = []
        for row, index in peers:
            if row != first or index:
                previous.append(panel.trial(row, index-1) if index else panel.trial(row-1, 9))
        require(k != (first, 0) and len(previous) >= 2 and len(set(previous)) == 1,
                "different preceding trials")
    return dict(shared=len(shared), affected_resets=len({(x, i) for x, i, _ in shared}), by_gap=by_gap,
                wait_vs_original=[len(wait - original), len(original - wait)],
                overlap_vs_wait=[len(overlap - wait), len(wait - overlap)],
                overlap_vs_original=[len(overlap - original), len(original - overlap)])


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2, sort_keys=True))
