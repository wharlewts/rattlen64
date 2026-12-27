"""Check the complete synthetic matrix and emit a JSON trace for each track."""
import argparse
import json
import subprocess
from pathlib import Path


def check(rows):
    expected = {}
    for ym, yl, clip in [(42, 21, 32), (21, 42, 32), (42, 43, 32), (42, 21, 0)]:
        # Direct enumeration in eighth-sample bit order, two bits per quarter-row.
        masks = []
        for pixel in range(64):
            y, x = divmod(pixel, 8)
            bits = 0
            for bit in range(8):
                q = 4*y + bit//2
                left = -124888 if q < ym else 725860
                sample = (4*x + (q & 1) + 2*(bit & 1)) << 14
                if 1 <= q < min(yl, clip) and left <= sample < 919850:
                    bits |= 1 << bit
            masks.append(bits)
        occupied = sum(1 << i for i, mask in enumerate(masks) if mask & 1)
        expected['rdp', ym, yl, clip] = dict(
            words=[occupied, 65504 if masks[48] & 1 else 0], first_column_masks=masks[::8])

    for lead in (1, 2, 3):
        for gap in (0, 1, 2):
            for op, stall in [(0x012A4820, 0), (0x46000005, 0), (0x46200020, 1)]:
                retired = 46 + lead + stall + 1
                issue = retired + gap
                for load in ('false', 'true'):
                    start = issue + int(issue % 3 == 1) if load == 'true' else None
                    end = start + 22 if start is not None else issue + 1
                    pc = 0xffffffff80000000 + 4*(lead + gap + 2)
                    expected['cpu', op, lead, gap, load] = dict(
                        words=[retired, issue, end, pc], inferred_service=start,
                        inferred_sample=None if start is None else start+21)
    sentinel = 0x13579bdf
    for off, length, bank, result in [
            (8, 7, 0, 0x55555555), (8, 15, 0, 0x55555555),
            (8, 7, 4096, 0x77777777), (16, 0x1007, 0, 0x55555555),
            (16, 0x801007, 0, sentinel), (0, 7, 0, sentinel)]:
        expected['dma', 0x400000-off, length, bank] = dict(
            words=[sentinel, sentinel, result, result, 0, 0x76543210])
    results = dict(cpu=[], rdp=[], dma=[])
    for row in rows:
        name, *data = row.split(',')
        args = [int(v) for v in data[:3]]
        if name == 'cpu':
            args.append(data[3])
        record = expected.pop((name, *args))
        actual = [int(v) for v in data[len(args):]]
        if record['words'] != actual:
            raise ValueError((name, args, actual, record))
        results[name].append(dict(args=args, **record))
    if expected:
        raise ValueError(f"missing {len(expected)} cases")
    return results


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('track', choices=['rdp', 'cpu', 'dma', 'all'])
    args = parser.parse_args()
    binary = Path(__file__).resolve().parent / 'target/release/window25'
    data = subprocess.check_output([binary], text=True, timeout=60)
    results = check(data.splitlines())
    print(json.dumps(results if args.track == 'all' else results[args.track], indent=2))
