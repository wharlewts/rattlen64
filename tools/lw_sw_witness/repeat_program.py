"""Independently encode the guest words in repeat_paths.rt and hash the 24 inputs."""
from hashlib import sha256
import json
from struct import pack_into

from run_repeat_paths import ROWS


def immediate(op, base, dest, lo):
    return op << 26 | base << 21 | dest << 16 | lo


def lui(reg, hi):
    return immediate(15, 0, reg, hi)


def ori(reg, base, low):
    return immediate(13, base, reg, low)


def jr(reg):
    return reg << 21 | 8


def store(reg, base, addr):
    return immediate(43, base, reg, addr)


def program(fetch, lane, sw):
    hit = fetch == 1
    op = 43 if sw else 35
    lo = 0x27f0 + 4 * lane
    opposite = immediate(op ^ 8, 9, 8, 0) >> 16
    sequence = [
        lui(9, 0x8000), lui(12, 0xa430), lui(15, 0xa000), ori(15, 15, 0x1024),
        ori(14, 9, 0x47e0), lui(16, 0xa000), ori(16, 16, 0x47fc),
        jr(14 if hit else 15), 0, lui(11, opposite), ori(11, 11, lo),
        store(11, 16, 0) if hit else 0, lui(8, 0xcafe), ori(8, 8, 0xbabe),
        lui(10, 0x7654), ori(10, 10, 0x3210), store(10, 9, 0x47fc),
        ori(13, 0, 0x51f), store(13, 12, 0), ori(14, 9, 0x47fc),
        jr(14 if fetch else 16), 0]
    image = bytearray(0x4804)
    pack_into('>22I', image, 0x1000, *sequence)
    image[0x27f0:0x2800] = bytes.fromhex('8123456701abcdfe9032547618badcfe')
    pack_into('>I', image, 0x47e0, jr(15))
    pack_into('>III', image, 0x47f8, 0x420198fa, immediate(op, 9, 8, lo), immediate(35, 12, 14, 0))
    return image


def manifest():
    return [dict(fetch=fetch, lane=lane, store=sw, steps=26 if fetch == 1 else 24,
                 sha256=sha256(program(fetch, lane, sw)).hexdigest()) for fetch, lane, sw in ROWS]


if __name__ == '__main__':
    print(json.dumps(manifest(), indent=2))
