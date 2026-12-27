"""Rebuild the Window 28 and 29 images from two local lab controls."""
import argparse
import csv
import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
TABLES = HERE.parents[1]/'docs/validation'


def hashes(window):
    with (TABLES/f'window{window}.csv').open() as f:
        return {r['layout']:r['rom_sha256'] for r in csv.DictReader(f)}


def rebuild(control, window):
    base = {28:'base',29:'twide'}[window]
    if hashlib.sha256(control).hexdigest() != hashes(window-6)[base]:
        raise ValueError(f'expected Window {window-6} {base} control')
    expected = hashes(window)
    images = {name:bytearray(control) for name in expected}
    seen = set()
    with (HERE/'probe_words.csv').open() as f:
        for row in csv.DictReader(f):
            if int(row['window']) != window:
                continue
            name = row['layout']
            addr = int(row['offset'],16)
            if addr % 4 or (name,addr) in seen or not (
                addr in (16,20) or 32 <= addr < 52 or 0x1960 <= addr < 0x2800
            ):
                raise ValueError('unexpected word location')
            seen.add((name,addr))
            if control[addr:addr+4].hex() != row['original']:
                raise ValueError('original word changed')
            images[name][addr:addr+4] = bytes.fromhex(row['replacement'])
    for name, image in images.items():
        if hashlib.sha256(image).hexdigest() != expected[name]:
            raise ValueError(f'{name} failed image validation')
    return images


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('window',type=int,choices=(28,29))
    parser.add_argument('control',type=Path)
    parser.add_argument('output',type=Path)
    args = parser.parse_args()
    data = rebuild(args.control.read_bytes(),args.window)
    args.output.mkdir()
    for name, image in data.items():
        directory = args.output/name
        directory.mkdir()
        stem = 'next_order' if args.window == 28 else 'cop2-'+name
        (directory/(stem+'.z64')).write_bytes(image)
    print(len(data),'verified images')
