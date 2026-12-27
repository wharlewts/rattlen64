"""Check the staged Rattle matrix with an independent rational timing calculation."""
import argparse
import csv
from collections import Counter
from fractions import Fraction
from functools import cache
from itertools import product
from pathlib import Path

# Single 8-byte, single 2048-byte, single 4096-byte and eight 8-byte
# rows with an 8-byte skip. All units are RCP clocks.
# https://github.com/hacktarux/n64-systembench/blob/e4ea4d1129c421b8fa2410b4aca995ec4a0f4931/src/main.c#L1600-L1616
REFERENCE = {False: (35, 339, 653, 136), True: (34, 327, 623, 102)}
MODES = ("rows", "pages", "directional")


@cache
def costs(mode, write, size, first):
    short, half, full, strided = REFERENCE[write]
    per_byte = Fraction(full - half, 4096 - 2048)
    repeat = Fraction(strided - short, 7)
    if first:
        if write and mode == "directional":
            short = 25  # Prior outbound estimate, 24 setup ticks + one payload beat.
        return short + per_byte * (size - 8)
    return max(per_byte * size, repeat)


def pieces(length, address, split):
    """Yield byte spans, advancing to the next actual page at each cut."""
    size = ((length & 0xFFF) // 8 + 1) * 8
    rows = 1 + ((length >> 12) & 255)
    gap = (length >> 20) & 0xFF8
    if not split:
        return [size] * rows
    addr = address & 0xFFFFF8
    segments = []
    for _ in range(rows):
        stop = addr + size
        while addr < stop:
            end = min(stop, (addr // 2048 + 1) * 2048)
            segments.append(end - addr)
            addr = end
        addr = (stop + gap) % (1 << 24)
    return segments


def expected(mode, write, length, address):
    split = mode == "pages" or (mode == "directional" and not write)
    sizes = pieces(length, address, split)
    elapsed = costs(mode, write, sizes[0], True)
    for size, count in Counter(sizes[1:]).items():
        elapsed += count * costs(mode, write, size, False)
    # Round once at completion, with ties rounded upward.
    return int(elapsed + Fraction(1, 2))


def requests():
    geometry = product(range(8, 4097, 8), (1, 2, 3, 8, 255, 256),
                       (0, 8, 4088), (0, 2040, 1024, 0xFFFFFFFF))
    for size, rows, gap, address in geometry:
        word = (gap << 20) | ((rows - 1) << 12) | (size - 8)
        yield (word | 0x700007 if address == 0xFFFFFFFF else word), address


def check(mode, lines):
    n = 0
    for (length, address), row in zip(requests(), csv.reader(lines), strict=True):
        want = (length, address, expected(mode, False, length, address),
                expected(mode, True, length, address))
        actual = tuple(map(int, row))
        if actual != want:
            raise ValueError(f"{mode} wrong service at {n}, expected {want}, got {actual}")
        n += 1
    return n


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=MODES)
    parser.add_argument("matrix", type=Path)
    args = parser.parse_args()
    with args.matrix.open() as data:
        print(args.mode, check(args.mode, data), "requests, both directions")
