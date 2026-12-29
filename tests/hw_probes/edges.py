"""MI enable/disable and SP assertion/acknowledgement. IP2 latency UNPINNED.

See docs/validation/ip2-predictions.md. Only the selected source's pending
state participates in a row. MI mask readback includes all six sources.
"""
GAPS = (0, 3, 4, 10, 12, 16)
OFFSET = 8
# Selected source, pending before, enabled before, pending after, enabled after.
ACTIONS = (
    (1, 1, 1, 1, 0), (1, 1, 0, 1, 1),  # disable, enable
    (1, 1, 1, 0, 1), (1, 0, 1, 1, 1),  # acknowledge, assert
    (1, 1, 0, 1, 0), (1, 1, 1, 1, 1),  # disable, enable again
    (1, 0, 1, 0, 1), (1, 1, 1, 1, 1),  # acknowledge, assert again
    (1, 1, 0, 0, 0), (1, 0, 0, 1, 0),  # acknowledge, assert while masked
)


def pack(src, before, enabled, after, unmasked):
    pre = (src * enabled << 24) | (src * before << 16) | (before & enabled) << 9
    final = (src * unmasked << 1) | after
    return pre | final | (after & unmasked) * 0xC00


def matrix(first, magic, actions):
    counts = [1] + [2 * len(actions)] * 6
    words = {(first + 6, 0): magic}
    for cid in range(first, first + 6):
        for index in range(2 * len(actions)):
            words[cid, index] = pack(*actions[index // 2])
    return (first + 6, first, counts), words


def addresses(trial, gap, offset):
    store = 0x80001100 + 320 * trial + 64 + offset
    return store, store + 4 * (gap + 1)


def pcs(cid, index):
    if not 1410 <= cid <= 1415 or not 0 <= index < 20:
        raise ValueError("unknown edges trial")
    return addresses(cid - 1410, GAPS[cid - 1410], OFFSET)


GROUP, EXPECTED = matrix(1410, 0x45444731, ACTIONS)
