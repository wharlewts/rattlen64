"""Independently reconstruct every linked word and reuse the verified sled body."""
import struct

import check_sled
from ip2_kernel import BASE, check, verify_pair
from repeat_ip2 import START, trial

END = 0x800018E8


def dispatch():
    words = [0x03E03025]
    words.extend(0xBCB40000 + n for n in range(0, 448, 32))
    return words + [0xF, 0x00A0F809, 0x34070001, 0xAC820004, 0x00C00008, 0x24840004]


def expected_kernel():
    words = [0x27BDFFF0, 0xFFB00000, 0xFFB10008, 0x03E0C825, 0x3C08A404, 0x3C0CA430,
             0x34090555, 0xAD89000C, 0x3C0F5250, 0x35EF5431, 0xAC8F0000,
             0x3C058000, 0x34A51740, 0x34110003]
    loop = len(words)
    # MI disable/enable, SP acknowledgement/assertion. The two commands
    # within each family differ in setup and the word written by SW.
    for cid in range(2500, 2504):
        for index in range(10):
            gap, action = trial(cid, index)
            words.extend([0x340F0555 if action == 1 else 0x340F0556,
                          0x34180008 if action == 3 else 0x34180010,
                          0x2583000C if action < 2 else 0x25030010,
                          0x340E0000 | (1, 2, 8, 16)[action], 0x0C000300,
                          0x24B00000 | (340 - 4 * gap)])
    relative = loop - len(words) - 2
    words.extend([0x2631FFFF, 0x16200000 | (relative & 0xFFFF), 0, 0x34090555,
                  0xAD89000C, 0x34090008, 0xAD090010, 0xDFB00000, 0xDFB10008,
                  0x03200008, 0x27BD0010])
    words.extend([0] * (0x570 // 4 - len(words)))
    words.extend(dispatch())
    start = START - BASE
    return struct.pack(f">{len(words)}I", *words).ljust(start, b"\0") + check_sled.KERNEL[start:]


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("repeat", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("repeat", check_image)
