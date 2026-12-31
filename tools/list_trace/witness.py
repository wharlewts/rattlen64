"""Compare the causal slice to the two first TLBL vectors and boot controls."""
from bisect import bisect_left
from typing import NamedTuple

import numpy as np

from cases import require


class Pair(NamedTuple):
    vector: int
    epc: int
    status_pc: int
    slot: int
    link: int
    initial_read: int
    clear: int
    timer: int
    pi: int


PAIR = {
    "original": Pair(8626878, 0x80121854, 0x80111E60, 0x146110, 0x3C7620,
                     4765161, 8354346, 0x14B918, 4),
    "assault": Pair(9757182, 0x801111D4, 0x80105770, 0x126F00, 0x3B0550,
                    4067073, 8393220, 0x21B908, 5),
}
# Physical link and the separate stores to its back and forward pointers.
CONTROL = {"neutral": (0x112320, 6224434, 6224435), "control": (0x3670F0, 5861082, 5861089)}


def snapshots(key, lines):
    if key not in PAIR:
        require(not any(line.startswith(("FAULT", "TLB")) for line in lines), "control fault")
        return []
    w = PAIR[key]
    expected = [
        f"FAULT {w.vector} {w.epc:08X} FFFFFFFF80000000 0000000000000010 "
        f"FFFFFFFF{w.epc:08X} 2000FF02 00000008 0000000000000000 0 0",
        f"FAULT {w.vector+176} {w.status_pc:08X} FFFFFFFF{w.status_pc+4:08X} 0000000000000010 "
        f"FFFFFFFF{w.epc:08X} 0000FF02 00000008 0000000000000000 0 0",
    ]
    table = [f"TLB {i} 00000000 FFFFFFFF80000000 0000000000000000 0000000000000000 false"
             for i in range(31)]
    table.append("TLB 31 00000000 C00000FFC0000000 0000000002000017 0000000000000001 true")
    require(lines[1:67] == [expected[0], *table, expected[1], *table],
            "missing first vector, changed TLB or missing stale-Cause control")
    return lines[1:67]


def event(rows, step, tag):
    steps = rows[:, 1]
    lo, hi = bisect_left(steps, step), bisect_left(steps, step + 1)
    found = rows[lo:hi]
    found = found[found[:, 0] == tag]
    require(len(found) == 1, f"missing or repeated tag {tag} at {step}")
    return tuple(map(int, found[0, 2:]))


def stores(rows, step, address, size):
    """Include partial overlaps. Tag 35 owns all eight bytes, 36 completes its value."""
    rows = rows[(rows[:, 0] >= 32) & (rows[:, 0] <= 35) & (rows[:, 1] <= step)]
    ends = rows[:, 3].astype(np.int64) + (1 << (rows[:, 0] - 32))
    return rows[(ends > address) & (rows[:, 3] < address + size)].tolist()


def initialization(rows, w, rom):
    s, ptr = w.vector, w.link | 0x80000000
    clear = rows[(rows[:, 0] == 34) & (rows[:, 2] == 0x8007102C) & (rows[:, 1] < s)]
    require(len(clear) > 2 and np.all(clear[:, 4] == 0)
            and np.all(np.diff(clear[:, 3]) == 4) and np.all(np.diff(clear[:, 1]) == 4),
            "discontinuous zeroing loop")
    history = stores(rows, s, w.link, 8)
    require(history == [[34, w.clear + i*4, 0x8007102C, w.link + i*4, 0] for i in range(2)],
            "first list writes changed or another write overlapped a link")
    require(not stores(rows, s, w.slot, 4), "list pointer overwritten")
    require(event(rows, w.initial_read, 11) == (0x80000130, w.slot, ptr), "IPL3 pointer")
    regs = rows[(rows[:, 0] == 34) & (rows[:, 1] <= s)
                & (rows[:, 3] >= 0x04600000) & (rows[:, 3] <= 0x0460000C)]
    require(regs[:, 3].tolist() == [0x04600000, 0x04600004, 0x0460000C] * w.pi,
            "unexpected PI register sequence")
    transfers = regs[:, 4].reshape(-1, 3).tolist()
    require(transfers[0] == [0x71000, 0x10001000, 0xFFFFF], "IPL3 transfer")
    offset = w.slot - 0x71000 + 0x1000
    require(int.from_bytes(rom[offset:offset+4], "big") == ptr, "ROM pointer")
    for dst, _, length in transfers:
        require(dst + length < w.link or dst >= w.link + 8, "PI request overlaps link")
    for dst, _, length in transfers[1:]:
        require(dst + length < w.slot or dst >= w.slot + 4, "PI request overlaps pointer")
    return dict(link_writes=history, pi_requests=transfers, global_rom_offset=offset,
                first_clear=clear[0].tolist(), last_clear=clear[-1].tolist())


def timer(rows, w):
    s = w.vector
    require(event(rows, s-222, 30)[1] == 0x40024800, "missing Count read")
    count = event(rows, s-219, 34)[2]
    compare, now, limit = event(rows, s-135, 31)
    require((now, limit) == (count, 23437500) and now < limit, "timer threshold")
    require(event(rows, s-135, 30)[:2] == (compare, 0x0323082B)
            and event(rows, s-134, 31) == (compare+4, 1, 0)
            and event(rows, s-134, 30)[1] == 0x1020002D
            and event(rows, s-132, 30)[0] == compare+12, "timer path bypassed")
    require(event(rows, s-34, 34)[1:] == (w.timer+16, 0)
            and event(rows, s-32, 34)[1:] == (w.timer+20, limit-count)
            and event(rows, s-5, 11)[1:] == (w.timer+20, limit-count)
            and event(rows, s-4, 11)[1:] == (w.timer+16, 0), "timer value")
    return dict(count=count, threshold=limit, ticks=limit-count, compare_pc=compare)


def fault(rows, w):
    s, pc, ptr = w.vector, w.epc, w.link | 0x80000000
    require(event(rows, s-10, 11) == (pc-40, w.slot, ptr)
            and event(rows, s-7, 11) == (pc-28, w.link, 0), "pointer chain")
    require(event(rows, s-2, 30)[:2] == (pc-8, 0x11EE0029)
            and event(rows, s-2, 31) == (pc-8, 0, ptr), "sentinel test")
    require(event(rows, s, 30)[:2] == (pc, 0x8DEA0010) and event(rows, s, 31)[1] == 0,
            "faulting load bypassed")
    require([event(rows, s, tag) for tag in range(20, 25)] == [
        (pc, 0, 63), (pc, 0x2000FF02, 8), (pc, pc, 0x80000000), (pc, w.pi, 0), (pc, 0, 0)
    ], "guest vector bypassed")
    require(event(rows, s+176, 30)[:2] == (w.status_pc, 0x409B6000)
            and event(rows, s+176, 21) == (w.status_pc, 0xFF02, 8)
            and event(rows, s+176, 22) == (w.status_pc, pc, w.status_pc+4),
            "second EXL event is no longer a sequential Status write")
    return dict(step=s, epc=pc, status_write=w.status_pc, next_link=0)


def analyze(key, raw, rom, checkpoint):
    rows = np.memmap(raw, mode="r", dtype=">u4").reshape(-1, 5).astype(np.uint32)
    require(rows[0, 1] == 1 and np.all(rows[1:, 1] >= rows[:-1, 1])
            and rows[-1, 1] == 20000000, "invalid timeline")
    require(event(rows, 20000000, 22)[2] == int(checkpoint[2], 16)
            and event(rows, 20000000, 24)[1:] == tuple(map(int, checkpoint[3:5])),
            "checkpoint disagrees with trace")
    if key in CONTROL:
        link, back, front = CONTROL[key]
        require(event(rows, back, 34)[1:] == (link+4, link | 0x80000000)
                and event(rows, front, 34)[1:] == (link, link | 0x80000000),
                "control lacks list initialization")
        return dict(link=link, previous_store=back, next_store=front)
    w = PAIR[key]
    return dict(**initialization(rows, w, rom.read_bytes()), **timer(rows, w), **fault(rows, w))
