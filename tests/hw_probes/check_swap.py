"""Validate the exact linked schedule, cycle selectors, dispatcher and sled."""
import struct

from check_repeat import END, KERNEL as ORIGINAL
from ip2_kernel import check, verify_pair
from repeat_ip2 import trial


def expected_kernel():
    words = [0x27BDFFE0, 0xFFB00000, 0xFFB10008, 0xFFB20010, 0xFFB30018,
             0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x34090555, 0xAD89000C,
             0x3C058000, 0x34A51740, 0x10000113, 0x34110003]
    for i in range(40):
        pos = 56 + i * 24
        call = list(struct.unpack_from(">6I", ORIGINAL, pos))
        gap, action = trial(2500 + i // 10, i % 10)
        if action >= 2 and gap in (18, 19):
            call[-1] = 0x2650010C if gap == 18 else 0x26700108
        words.extend(call)
    words.extend([0x2631FFFF, 0x16200020, 0, 0x34090555, 0xAD89000C,
                  0x34090008, 0xAD090010, 0x3C0F5357, 0x35EF5031, 0xAC8FFE20,
                  0xDFB20010, 0xDFB30018, 0xDFB00000, 0xDFB10008, 0x03200008, 0x27BD0020])
    words.extend([0] * (0x480 // 4 - len(words)))
    words.extend([0x3A290002, 0x2D290001, 0x00094880, 0x00A99023, 0x1000FEE9, 0x00A99821])
    return struct.pack(f">{len(words)}I", *words).ljust(0x570, b"\0") + ORIGINAL[0x570:]


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("swap", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("swap", check_image)
