"""Check Rattle point-sampling diagnostic against both verified upstream RGB images."""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import subprocess
import tempfile
from inventory import vi, HERE
from compare_vi import summarize


def run(binary, data, folder, reject=False):
    source, image = folder / 'input', folder / 'image'
    source.write_bytes(data)
    image.unlink(missing_ok=True)
    reply = subprocess.check_output([binary, source, image])
    if reject:
        if reply or image.exists():
            raise ValueError('accepted malformed or unsupported input')
        return
    if reply != b'RGB\n' or image.stat().st_size != 640*240*3:
        raise ValueError('missing or incomplete point field')
    return image.read_bytes()


def check(binary, panel, suite, digest, scratch):
    folder = panel / suite['name']
    summary = summarize(folder, suite, digest)
    regs = [0]*14
    for event in suite['events']:
        if event.startswith('reg '):
            _, index, value = event.split()
            regs[int(index)] = int(value)
    header = struct.pack('>14I', *regs)
    matches = []
    for field in range(summary['fields']):
        prefix = folder / 'fields' / str(field)
        data = header + prefix.with_suffix('.parallel.ram').read_bytes()
        output = run(binary, data, scratch)
        for renderer in ['parallel','angrylion']:
            rgba = prefix.with_suffix(f'.{renderer}.rgba').read_bytes()
            expected = bytearray(len(rgba)//4*3)
            for c in range(3):
                expected[c::3] = rgba[c::4]
            if output != expected:
                offset = next(i for i,(x,y) in enumerate(zip(output,expected)) if x != y)
                raise ValueError(f'{field=} {renderer=} {offset=} {output[offset]} vs {expected[offset]}')
        if not field:
            run(binary, data[:-1], scratch, True)
            run(binary, data + b'\0', scratch, True)
            run(binary, bytes(4) + data[4:], scratch, True)
            changed = bytearray(data)
            bpp = 2 if regs[0] == 0x302 else 4
            changed[56 + (((regs[1] & -bpp) + 8*bpp) ^ 3)] ^= 128
            if run(binary, changed, scratch) == output:
                raise ValueError('missed one-bit RGB fault')
        matches.append(hashlib.sha256(output).hexdigest())
    return dict(suite=suite['name'], binary=vi.fingerprint(binary), receipt=digest, rgb=matches)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('binary', type=Path)
    parser.add_argument('panel', type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in (args.panel / 'panel.jsonl').read_text().splitlines()]
    suites = json.loads((HERE / 'video.json').read_text())['vi']
    with tempfile.TemporaryDirectory() as scratch:
        for suite in suites[:2]:
            row, = [r for r in rows if r['name'] == suite['name']]
            print(json.dumps(check(args.binary.resolve(), args.panel, suite,
                                   row['receipt_sha256'], Path(scratch))))
