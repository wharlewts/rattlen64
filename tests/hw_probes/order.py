"""Ordering and stall controls. See docs/validation/ip2-order-predictions.md.

Post-SP is bit 0, post-mask bits 1..6, pre-SP bit 7, control overflow bit 8.
Bits 9..11 give pre, early and late IP2. Pre-mask uses bits 12..17.
Bits 18..31 contain the result of the test slots. For MI_INTR and SP_STATUS
only bit 0 is selected. All six bits of MI_INTR_MASK are checked.
"""
from edges import ACTIONS

GAPS = (6, 13, 20)
ARMS = ("nop", "sync", "hit", "miss", "uncached", "mask", "source", "status", "dmultu", "divu")
GROUP = (2180, 2150, [1] + [4] * 30)
MAGIC = 0x1234


def case(cid, index):
    if not 2150 <= cid <= 2179 or not 0 <= index < 4:
        raise ValueError("unknown order trial")
    panel, arm = divmod(cid - 2150, 10)
    return GAPS[panel], ARMS[arm]


def pcs(cid, index):
    case(cid, index)
    return 0x80001448, 0x8000148C


def expected(cid, index):
    _, arm = case(cid, index)
    _, before, enabled, after, unmasked = ACTIONS[index]
    result = {"nop": 0, "sync": 0, "hit": MAGIC, "miss": MAGIC, "uncached": MAGIC,
              "mask": unmasked, "source": after, "status": 1, "dmultu": 384 * 3,
              "divu": 384 // 3}[arm]
    return (after | (unmasked << 1) | (before << 7) | ((before & enabled) << 9)
            | ((after & unmasked) * 0xC00) | (enabled << 12) | (result << 18))


EXPECTED = {(2180, 0): MAGIC}
EXPECTED.update({(cid, i): expected(cid, i) for cid in range(2150, 2180) for i in range(4)})


def predict_word(cid, index, rule):
    gap, arm = case(cid, index)
    if rule not in ("time", "read"):
        raise ValueError("unknown order hypothesis")
    effective = gap
    if arm in ("miss", "uncached", "mask", "source", "status"):
        effective = 20
    elif rule == "time":
        effective += {"dmultu": 7, "divu": 36}.get(arm, 0)
    threshold = 11 if index < 2 else 18
    return EXPECTED[cid, index] ^ (0x400 if effective < threshold else 0)


def rows(words):
    if words.keys() != EXPECTED.keys() or any(
            type(v) is not int or not 0 <= v < 2**32 for v in words.values()):
        raise ValueError("incomplete or invalid order run")
    if words[2180, 0] != MAGIC:
        raise ValueError("RDRAM sentinel mismatch")
    for cid in range(2150, 2180):
        for index in range(4):
            gap, arm = case(cid, index)
            model = EXPECTED[cid, index]
            hardware = words[cid, index]
            yield dict(case=cid, index=index, gap=gap, arm=arm, held=arm not in ARMS[:3],
                       h0=model, time=predict_word(cid, index, "time"),
                       read=predict_word(cid, index, "read"), hardware=hardware,
                       context_error=bool((hardware ^ model) & ~0x400))


def score(words, held=None):
    data = [r for r in rows(words) if held is None or r["held"] == held]
    errors = {f"{name}_errors": sum(r[name] != r["hardware"] for r in data)
              for name in ("h0", "time", "read")}
    return dict(trials=len(data), **errors, context_errors=sum(r["context_error"] for r in data))
