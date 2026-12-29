"""Held placement, gaps and DP source. See docs/validation/ip2-predictions.md."""
import edges

GAPS = (0, 2, 3, 10, 11, 16)
OFFSET = 16
ACTIONS = edges.ACTIONS[:4] + (
    (32, 1, 1, 1, 0), (32, 1, 0, 1, 1),  # pending DP, disable then enable
    (32, 1, 0, 1, 0), (32, 1, 1, 1, 1),  # same commands, already in place
)
GROUP, EXPECTED = edges.matrix(1420, 0x50524431, ACTIONS)


def pcs(cid, index):
    if not 1420 <= cid <= 1425 or not 0 <= index < 16:
        raise ValueError("unknown predict trial")
    return edges.addresses(cid - 1420, GAPS[cid - 1420], OFFSET)
