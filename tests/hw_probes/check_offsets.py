"""Reconstruct the offset sweep using the prior gap kernel as control."""
import struct

from check_gap import trial
from ip2_kernel import BASE, check, verify_pair
from offsets import TRIALS, INVALIDATE

END = 0x80002FD8


def expected_kernel():
    words = [0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x3C0F4F46, 0x35EF5331,
             0xAC8F0000, 0x3C058000, 0x34A51100]
    for offset, _ in TRIALS:
        words.extend([0x0C000240, 0x24AE0028 + offset])
    words.extend([0x03200008, 0])
    words.extend([0] * (0x170 // 4 - len(words)))
    words.extend(0xBCB40000 + offset for offset in range(0, 320, 32))
    words.extend([0x03E00008, 0xF])
    words.extend([0] * (0x270 // 4 - len(words)))
    words.append(0x03E03025)
    for lines in INVALIDATE:
        words.extend([0x0C000200, 0])
        words.extend(0xBCB00040 + 32 * i if i in lines else 0 for i in (1, 2))
        words.extend([0xF, 0x00A0F809, 0, 0xAC820004, 0x24840004])
    words.extend([0x00C00008, 0x24A50140])
    for n, (offset, gap) in enumerate(TRIALS):
        start = (0x80001100 + 320 * n - BASE) // 4
        words.extend([0] * (start - len(words)))
        old = trial(gap, False, 8)
        words.extend(old[:8])
        words.append(0x01C00008)  # JR t6 and its delay slot
        words.extend([0] * (4 + offset // 4))
        words.extend(old[15:])   # pre-read through JR ra and its delay slot
    return struct.pack(f">{len(words)}I", *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("offsets", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("offsets", check_image)
