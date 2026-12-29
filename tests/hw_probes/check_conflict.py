"""Check the full command dispatch, gate transitions and both late samples."""
import struct
from conflict import TRIALS
from ip2_kernel import BASE, check, verify_pair

END = 0x80001828


def snapshot(shift):
    return [0] * 64 + [
        0x8D89000C, 0x8D8A0008, 0, 0, 0x400B6800, 0, 0x3129003F, 0x314A0001,
        0x000A5180, 0x012A4825, 0x316B0400, 0x000B58C2, 0x012B4825,
        0x00094800 | (shift << 6), 0x00491025,
    ]


def expected_kernel():
    words = [0x03E0C825, 0x3C08A404, 0x3C0CA430, 0x340900AE, 0xAD090010,
             0x3C094346, 0x35294C31, 0xAC890000]
    for initial, mi, sp, reverse, status in TRIALS.values():
        mask, pending = divmod(initial, 2)
        words.extend([0x34050556 if mask else 0x34050555, 0x34060010 if pending else 0x34060008,
                      0x34070000 | status, 0x340E0000 | mi, 0x340F0000 | (sp << 3),
                      0x0C000500, 0x34180000 | int(reverse)])
    words.extend([0x34090555, 0xAD89000C, 0x34090008, 0xAD090010,
                  0x8D890008, 0x3C093400, 0x40896000, 0, 0, 0, 0, 0x03200008, 0])
    words.extend([0] * ((0x80001400 - BASE) // 4 - len(words)))
    words.extend([0x3C093400, 0x01274825, 0x40896000, 0, 0, 0, 0, 0x00001025,
                  0xAD85000C, 0xAD060010, *snapshot(0)])
    words.extend([0x17000005, 0, 0xAD8E000C, 0xAD0F0010, 0x10000003, 0,
                  0xAD0F0010, 0xAD8E000C, *snapshot(8), *snapshot(16)])
    words.extend([0x40096000, 0, 0x312A0003, 0x000A5600, 0x31290400, 0x00094C00,
                  0x00491025, 0x004A1025, 0xAC820004, 0x03E00008, 0x24840004])
    return struct.pack(f">{len(words)}I", *words)


KERNEL = expected_kernel()


def check_image(disassembly, rom):
    return check("conflict", END, KERNEL, disassembly, rom)


if __name__ == "__main__":
    verify_pair("conflict", check_image)
