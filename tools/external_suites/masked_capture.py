"""Reduce sealed warm N64P captures of the 92-record Count restore probe."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from differential_replay import digest
from timer_prefix import KEYS, decode

FILES = ('manifest.json', 'run_report.json', 'stage.json', 'window-a.bin',
         'window-b.bin', 'screen.png', 'records.jsonl', 'provisional.jsonl')
FIELDS = ('prefix_cause', 'prefix_count', 'before2011', 'cause2011',
          'before', 'cause', 'final', 'compare', 'sw1', 'epc1', 'sw2', 'epc2')


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sealed(path):
    evidence = json.loads((path / 'evidence.json').read_bytes())
    seal = evidence.pop('evidence_sha256')
    canonical = json.dumps(evidence, sort_keys=True, separators=(',', ':')).encode()
    require(sha256(canonical).hexdigest() == seal, 'invalid evidence digest')
    names = FILES if 'provisional.jsonl' in evidence['artifacts'] else FILES[:-1]
    blobs = {name: (path / name).read_bytes() for name in names}
    for name, data in blobs.items():
        require(sha256(data).hexdigest() == evidence['artifacts'][name], name)
    return evidence, blobs


def verify(evidence, blobs, image, profile, keys=KEYS):
    manifest, report, stage = [json.loads(blobs[key + '.json'])
                               for key in ('manifest', 'run_report', 'stage')]
    nonce = manifest['nonce']
    require(re.fullmatch('[0-9a-f]{16}', nonce) and int(nonce, 16), 'nonce')
    for obj in (evidence, report, stage):
        require(obj['nonce'] == nonce, 'run identity')
    for obj in (manifest, evidence):
        require(obj['rom_sha256'] == image and obj['profile'] == profile and
                obj['reset'] == 'warm' and obj['memory_bytes'] == 8388608 and
                obj['i_boot'] == 'I_boot:ipl3_warm_8mb' and
                obj['controller_inputs'] == 'none', 'scope')
    for key, size in [('commit', 40), ('diff_sha256', 64), ('input_sha256', 64)]:
        require(evidence[key] == manifest[key] and
                re.fullmatch('[0-9a-f]{%d}' % size, manifest[key]), key)
    require(evidence['backend'] == 'hardware' and evidence['status'] == 'pass'
            and manifest['domain'] == report['domain'] == 'console', 'backend')
    require(stage['staged'] is True and stage['nonce_verified'] is True and
            stage['boot_mode'] == 'warm' and stage['rom_write_cfg1'] == 4, 'stage')
    require(report['verdict'] == 'pass' and report['total'] == len(keys) and
            report['capture']['offline_replay_rejected'] is True, 'capture')
    require([(r['id'], r['index']) for r in manifest['cases']] == keys, 'cases')
    require(evidence['bounds'] == {'seconds': 3.0, 'steps': None}
            and manifest['wait_seconds'] == 3, 'horizon')
    return nonce


def wire(blobs, nonce, keys=KEYS):
    a, b = (blobs['window-' + k + '.bin'] for k in 'ab')
    require(len(a) == 24576 and a == b, 'dual capture')
    rows = decode(a[:56 + 40 * len(keys)], bytes.fromhex(nonce), warm=True,
                  records=[(case, index, 0) for case, index in keys])
    records = [json.loads(line) for line in blobs['records.jsonl'].splitlines()]
    require(len(records) == len(keys), 'record count')
    for seq, (key, row, record) in enumerate(zip(keys, rows, records), 1):
        require((record['id'], record['index']) == key and
                record['seq'] == seq and record['nonce'] == nonce and
                (record['aux'], record['detail']) == row, 'record identity')
    return rows


def reduce_runs(root, images):
    seen = set()
    yield ['layout', 'rom_sha256', 'repeat', 'digest', *FIELDS]
    for name, image in images.items():
        profile = 'next_order-silent' if name.endswith('-silent') else 'next_order'
        for repeat in range(1, 4):
            evidence, blobs = sealed(root / f'{name}-{repeat}')
            nonce = verify(evidence, blobs, image, profile)
            require(nonce not in seen, 'replayed nonce')
            seen.add(nonce)
            rows = wire(blobs, nonce)
            pairs = dict(zip(KEYS, rows))
            selected = [(2000, 0), (2011, 0), (2015, 0), (2015, 1), (2015, 2), (2015, 5)]
            yield [name, image, repeat, digest(rows),
                   *(f'{v:08x}' for key in selected for v in pairs[key])]


def inventory(lines):
    images = {}
    for item in csv.DictReader(lines):
        name, image = item['layout'], item['rom_sha256']
        require(re.fullmatch('[a-z0-9-]+', name) and name not in images, 'layout')
        require(re.fullmatch('[0-9a-f]{64}', image), 'ROM identity')
        images[name] = image
    require(images, 'empty inventory')
    return images


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', type=Path)
    parser.add_argument('inventory', type=argparse.FileType('r'))
    args = parser.parse_args()
    checked = list(reduce_runs(args.root, inventory(args.inventory)))
    csv.writer(sys.stdout, lineterminator='\n').writerows(checked)
