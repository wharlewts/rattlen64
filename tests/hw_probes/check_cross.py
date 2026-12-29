"""Reconstruct every linked word, retaining the exact prior phase trials."""
import struct

import check_phase
from cross import EXTRA, INVALIDATE, TRIALS
from ip2_kernel import BASE, check, verify_pair

END = 0x800025B8


def expected_kernel():
    words = [0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x3C0F4352, 0x35EF5331, 0xAC8F0000]
    for base, _, _ in TRIALS:
        words.extend([0x3C058000, 0x34A50000 | (base & 0xFFFF), 0x0C000200, 0])
    words.extend([0x03200008, 0])
    words.extend([0] * (0xF0 // 4 - len(words)))
    words.extend(0xBCB40000 + offset for offset in range(0, 320, 32))
    words.extend([0x03E00008, 0xF])
    words.extend([0] * (0x170 // 4 - len(words)))
    words.append(0x03E03025)
    for extra in EXTRA:
        words.append(0x24AE0030 - 4 * extra)
        for lines in INVALIDATE:
            words.extend([0x0C0001E0, 0])
            words.extend(0xBCB00040 + 32 * i if i in lines else 0 for i in range(3))
            words.extend([0xF, 0x00A0F809, 0, 0xAC820004, 0x24840004])
    words.extend([0x00C00008, 0])
    first = min(address for address, _, _ in TRIALS) - BASE
    return struct.pack(f">{len(words)}I", *words).ljust(first, b"\0") + check_phase.KERNEL[first:]


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("cross", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("cross", check_image)
