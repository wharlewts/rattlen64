"""Hold the SW and early MFC0 PCs fixed with a jump to a resident NOP sled."""
import post

GAPS = (2, 4, 6, 8, *range(10, 33), 36, 48, 64)
HELD = (17, 19, 21, 23, 25, 27)
START = 0x80001740
ACTIONS = post.ACTIONS
GROUP, EXPECTED = post.matrix(1840, 0x534C4431)


def pcs(cid, index):
    if not 1840 <= cid <= 1869 or not 0 <= index < 4:
        raise ValueError("unknown sled trial")
    return START + 72, START + 332


def target(cid):
    _, sample = pcs(cid, 0)
    return sample - 4 * (GAPS[cid - 1840] - 2)
