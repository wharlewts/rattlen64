"""Reduce warm SP polling probes into a public, data-only timing table."""
import argparse
import csv
import json
from hashlib import sha256
from pathlib import Path
import sys

RUNNER = '06ac1541ff91115dde3244e57daf2a9ddd2ae7f08bda3d58d006b0754ccfe454'
IMAGES = {
    'dma48': '7f97a5649de3beb406f1c9b798c3e54913caddcdbe8eaa91cc4ee43954351d5e',
    'dma52': '5ebfe76b56cfe744d42f315a5f03ea2d7ca1615ccc36f7bf871ab038cb182713',
    'dma32': 'e267e70945e9b1b7b8e4ead69cfeb21dea1c3b436cfb2d75250b971d8af38cdd',
    'dma49': 'af6a2590720371c3893af3aa2491d2f674927c94164369e7e2baf6cbf0458951',
    'wait0': 'cea566046481d51ff7a642b8959892bb26e91e212fe2d9622d5dc4b40e50e1d7',
    'wait8': '8cffeab8dba23432e6a027a4845faca130a816eaeebbbb6b43ba3887109f1e4b',
    'wait16': 'f1bf3b2d185fd3791e1f28c5a58133722b4dcc0be9ed28a5088b1646f34701f7',
    'wait32': '8010904d5dc6cbff5f8534bfab165f263df14c5cc77b8c68a96eb05437c0156d',
    'wait64': '37b09757c8ec2828d944e1de1eb09bdfedd34d4513e5dd3a90f9c1a51f514cd0',
}


def records(root, profile, mode, seen, *, images=IMAGES, runner=RUNNER, engine=None, width=9):
    if width not in (3, 9):
        raise ValueError("unknown record layout")
    cases = 108 // width
    name = f'{profile}-{mode}'
    path = root/name
    m = json.loads((path/'manifest.json').read_text())
    report = json.loads((path/'run_report.json').read_text())
    if (m['rom_sha256'] != images[profile] or m['reset'] != 'warm'
            or m['memory_bytes'] != 8388608 or m['controller_inputs'] != 'none'
            or report['nonce'] != m['nonce'] or report['verdict'] != 'pass' or m['nonce'] in seen):
        raise ValueError(f'invalid trial {name}')
    seen.add(m['nonce'])
    if mode.isdigit():
        seal = json.loads((root/(name+'-seal')).read_text())
        if (seal['backend'] != 'hardware' or seal['status'] != 'pass'
                or seal['profile'] != profile or seal['observation_count'] != 108
                or not m['commit'] or not m['diff_sha256']):
            raise ValueError(f'invalid hardware seal {name}')
        for k in ('nonce', 'rom_sha256', 'commit', 'diff_sha256', 'reset', 'memory_bytes', 'input_sha256'):
            if m[k] != seal[k]:
                raise ValueError(f'seal mismatch {name} {k}')
        for file in ('manifest.json', 'run_report.json', 'records.jsonl', 'window-a.bin', 'window-b.bin'):
            if sha256((path/file).read_bytes()).hexdigest() != seal['artifacts'][file]:
                raise ValueError(f'artifact mismatch {name} {file}')
        if (not seal['expansion_pak'] or seal['unresolved_count'] or report['expected_pass_count'] != cases
                or report['discovery_count'] != 108 - cases or report['domain'] != 'console'):
            raise ValueError(f'invalid capture {name}')
    elif (report['mode'] != (engine or mode) or report["runner_sha256"] != runner
          or report['max_steps'] != 50000000 or report['domain'] != 'emulator'):
        raise ValueError(f'invalid emulator mode {name}')
    rows = list(map(json.loads, (path/'records.jsonl').read_text().splitlines()))
    if len(rows) != 108:
        raise ValueError(f'incomplete trial {name}')
    for j, r in enumerate(rows):
        if (r['failed'] or r['nonce'] != m['nonce'] or
                (r['seq'], r['id'], r['index']) != (j+1, 3200+j//width, j%width)):
            raise ValueError(f'invalid record {j} in {name}')
    return rows


def summarize(root):
    seen = set()
    modes = ['default', 'pipeline', '1', '2', '3']
    data = {p: [records(root, p, m, seen) for m in modes] for p in IMAGES}
    output = [['profile', 'id', 'transfer'] +
              [m+'_'+field for m in modes for field in ('polls', 'count')]]
    for profile, runs in data.items():
        for j, group in enumerate(zip(*runs, strict=True)):
            ref = data['dma48' if profile in ('dma48', 'dma52') else 'dma32'][0][j]
            fields = ['id', 'index', 'name', 'expected', 'observed']
            if j%9 != 2:
                fields += ['aux', 'detail']
            if any(r[k] != ref[k] for r in group for k in fields):
                raise ValueError(f'non-timing mismatch {profile} record {j}')
            if j%9 == 2:
                output.append([profile, ref['id'], ref['name'].split('::')[0]] +
                              [r[k] for r in group for k in ('aux', 'detail')])
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    csv.writer(sys.stdout, lineterminator='\n').writerows(summarize(parser.parse_args().root))
