"""Reconstruct both linked paths and every transfer to and from a test arm."""
import struct

import check_edges
from ip2_kernel import BASE, check, verify_pair
import order

END = 0x80001C90
# Opcodes selecting S1 as the LW pointer. Unused pointers stay at KSEG0.
POINTERS = {"uncached": 0x25B10000, "mask": 0x2591000C, "source": 0x25910008,
            "status": 0x25110010}
ARM_WORDS = ((0, 0), (0xF, 0), (0x8E230000, 0), (0x0274001D, 0x1812),
             (0x0274001B, 0x1812))


def select(panel, arm):
    number = {"nop": 0, "sync": 1, "dmultu": 3, "divu": 4}.get(arm, 2)
    target = 0x1800 + 512 * panel + 32 * number
    return [0x26450000 if arm == "miss" else 0x26450010,
            POINTERS.get(arm, 0x26510000), 0x3C108000, 0x0C000300, 0x36100000 | target]


def dispatch():
    old = check_edges.dispatch(order.ACTIONS[:4])
    words = [0x03E03025]
    for action in range(4):
        start = 1 + 24 * action
        words.extend([0x0C0002C0, 0, *old[start+2:start+6], 0x02A0F809, 0,
                      0xAC820004, 0xAC830008, 0x24840008])
    return words + [0x00C00008, 0x3C0DA02B]


def trial():
    old = check_edges.trial(0, 8)
    # Move the pre-mask and pre-pending bits to make room for the test value.
    old[7:10] = [0x00021300, 0x33180001, 0x0018C1C0]
    # Restore the selected-source bit using an immediate mask.
    after = old.index(0x01475024)
    old[after:after+2] = [0x314A0001]
    return old[:19] + [0x02000008, 0x00001825] + [0] * 14 + old[19:]


def expected_kernel():
    words = [0x27BDFFD0]
    words.extend(0xFFB00000 + 0x10008 * n for n in range(6))
    words.extend([0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x3C12802B, 0x3C0DA02B,
                  0xBE510000, 0xBE510010, 0x34091234, 0xADA90000, 0xADA90010, 0x8DA90000,
                  0, 0xAC890000, 0x34130180, 0x34140003, 0x3C158000, 0x36B51400])
    for panel in range(3):
        for arm in order.ARMS:
            words.extend(select(panel, arm))
    words.extend([0x34090555, 0xAD89000C, 0x34090008, 0xAD090010])
    words.extend(0xDFB00000 + 0x10008 * n for n in range(6))
    words.extend([0x03200008, 0x27BD0030])
    words.extend([0] * (0x470 // 4 - len(words)))
    words.extend([0x8E490000, 0x8E4A0010, 0xBCB10000])
    words.extend(0xBEB40000 + n for n in range(0, 256, 32))
    words.extend([0xBE140000, 0x03E00008, 0xF])
    words.extend([0] * (0x570 // 4 - len(words)))
    words.extend(dispatch())
    words.extend([0] * (0xD70 // 4 - len(words)))
    words.extend(trial())
    for panel, gap in enumerate(order.GAPS):
        target = 0x148C - 4 * (gap - 6)
        for n, test in enumerate(ARM_WORDS):
            address = 0x80001800 + 512 * panel + 32 * n
            words.extend([0] * ((address - BASE) // 4 - len(words)))
            words.extend([*test, 0x08000000 | (target >> 2), 0])
    return struct.pack(f">{len(words)}I", *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("order", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("order", check_image)
