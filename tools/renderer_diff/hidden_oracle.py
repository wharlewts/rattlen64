"""Validate the frozen RDP inventory and every dual-renderer capture."""

import argparse
import json
import re
from pathlib import Path
import subprocess

from draws import digest, unique_keys
import sampling
import seeded
from upstream_fill import ANGRYLION_REVISION, HERE, REVISION

INVENTORY = HERE / 'upstream-inventory.json'
INVENTORY_SHA = 'fca66470937d903d8806bd2cb70460d63663e382549d931ac404c96f23139b3b'
MANIFEST = HERE / 'upstream-hidden.json'
MANIFEST_SHA = '8b5eaadaa2d8ebb1cea39e2ebf54907cd4dc8a526e70edd188436140ffef778b'
SIZES = dict(rdram=4 << 20, tmem=4096, hidden=2 << 20)
SIZES.update({'init_' + key: value for key, value in SIZES.copy().items()})


def inventory():
    raw = INVENTORY.read_bytes()
    doc = json.loads(raw, object_pairs_hook=unique_keys)
    if (digest(raw) != INVENTORY_SHA or doc['revision'] != REVISION or
            doc['angrylion_revision'] != ANGRYLION_REVISION or
            len(set(doc['rdp'])) != 235 or len(set(doc['vi'])) != 24 or
            len(set(doc['cases'])) != 445 or
            {n.rsplit('-', 1)[0] for n in doc['cases']} != set(doc['rdp'])):
        raise ValueError('unexpected frozen suite inventory')
    return doc


def check_suites(binary, expected):
    result = subprocess.run([binary, '--list-suites'], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=60, check=True)
    if result.stdout.splitlines() != [b'[INFO]: Suite: ' + name.encode() for name in expected]:
        raise ValueError('upstream suite listing differs from the freeze')


def load_manifest():
    raw = MANIFEST.read_bytes()
    doc = json.loads(raw, object_pairs_hook=unique_keys)
    frozen = inventory()
    if (digest(raw) != MANIFEST_SHA or doc['inventory_sha256'] != INVENTORY_SHA or
            doc['revision'] != REVISION or doc['angrylion_revision'] != ANGRYLION_REVISION or
            list(doc['inputs']) != frozen['cases']):
        raise ValueError('unexpected dual-renderer manifest')
    return doc


def log_name(name):
    suite = name.rsplit('-', 1)[0]
    return (suite if suite.startswith('texture-load-') else name) + '.log'


def check_log(folder, name):
    log = (folder / log_name(name)).read_bytes()
    running = [line for line in log.splitlines() if b'Running suite:' in line]
    suite = name.rsplit('-', 1)[0]
    if (running != [b'[INFO]: Running suite: ' + suite.encode()] or
            log.splitlines().count(b'[INFO]: ====== PASSED ======') != 1 or
            b'[ERROR]' in log or b'====== FAILED' in log):
        raise ValueError('missing upstream agreement')
    return digest(log)


def request_id(name):
    suite = name.rsplit('-', 1)[0]
    return suite + '-0' if suite.startswith('texture-load-') else name


def receipt(folder):
    raw = (folder.parent / 'receipt.json').read_bytes()
    doc = json.loads(raw, object_pairs_hook=unique_keys)
    if not isinstance(doc, dict) or not isinstance(doc.get('identity'), dict):
        raise ValueError('invalid generator receipt')
    identity = doc['identity']
    if (identity.get('revision') != REVISION or identity.get('angrylion_revision') != ANGRYLION_REVISION or
            identity.get('inventory_sha256') != INVENTORY_SHA):
        raise ValueError('wrong generator identity')
    expected = {request_id(n) for n in inventory()['cases']}
    results = doc.get('results')
    if not isinstance(results, dict) or set(results) != expected:
        raise ValueError('incorrect generator request inventory')
    for entry in results.values():
        if (not isinstance(entry, dict) or set(entry) != {'exit_code', 'log_sha256'} or
                type(entry['exit_code']) is not int or entry['exit_code'] != 0 or
                not isinstance(entry['log_sha256'], str) or
                not re.fullmatch('[0-9a-f]{64}', entry['log_sha256'])):
            raise ValueError('missing or unsuccessful generator request')
    return digest(raw), results


def capture_bytes(folder, name):
    _, results = receipt(folder)
    if name not in inventory()['cases'] or check_log(folder, name) != results[request_id(name)]['log_sha256']:
        raise ValueError('upstream log differs from generator receipt')
    data = {key: (folder / f'{name}.{key}').read_bytes() for key in (*SIZES, 'dpc')}
    if any(len(data[key]) != size for key, size in SIZES.items()):
        raise ValueError('incorrect capture length')
    if any(data[key].translate(None, bytes(range(4))) for key in ('hidden', 'init_hidden')):
        raise ValueError('hidden value outside two-bit range')
    if not data['dpc'] or len(data['dpc']) % 8:
        raise ValueError('malformed command data')
    return data


def read_case(folder, name, hashes):
    data = capture_bytes(folder, name)
    if {key: digest(buf) for key, buf in data.items()} != hashes:
        raise ValueError('capture identity mismatch')
    return data


def prior_panels():
    def cases(kind, expected):
        raw = (HERE / f'upstream-{kind}.json').read_bytes()
        if digest(raw) != expected:
            raise ValueError('changed prior panel')
        return json.loads(raw, object_pairs_hook=unique_keys)['cases']
    fill = cases('fill', 'e992591ead22c930ca4333f2e4a07f865799a028f5cec6ec616e3077017a7b75')
    loads = cases('loads', 'f0faa25f3592f1ae021a7b72272b7980a6cf422c1c8dac0eec52708bdfc01651')
    return (sampling.load_manifest()['inputs'], {f"{r['suite']}-{r['iteration']}": r for r in fill},
            {'texture-load-' + r['case']: r for r in loads})


def verify_prior(name, data, prior, archive):
    expanded, fill, loads = prior
    if name in expanded:
        raw = sampling.read_case(archive, name, expanded[name])
        if raw[:4] != (data['dpc'], data['init_rdram'], seeded.logical_tmem(data['init_tmem']), data['rdram']):
            raise ValueError('expanded panel mismatch')
    if name in fill:
        row = fill[name]
        if row['commands'] != data['dpc'].hex() or row['rdram_sha256'] != digest(data['rdram']):
            raise ValueError('fill panel mismatch')
    if name in loads:
        row = loads[name]
        if (row['commands'] != data['dpc'].hex() or
                row['tmem_sha256'] != digest(seeded.logical_tmem(data['tmem']))):
            raise ValueError('transfer panel mismatch')


def inspect(folder, archive):
    start, _ = receipt(folder)
    cases = inventory()['cases']
    prior = prior_panels()
    if [len(set(panel).intersection(cases)) for panel in prior] != [72, 20, 84]:
        raise ValueError('missing historical inputs')
    rows, failures = {}, {}
    for name in cases:
        try:
            data = capture_bytes(folder, name)
            verify_prior(name, data, prior, archive)
            rows[name] = {key: digest(buf) for key, buf in data.items()}
        except OSError:
            failures[name] = 'inaccessible capture'
        except ValueError as exc:
            failures[name] = str(exc)
    if receipt(folder)[0] != start:
        raise ValueError('generator receipt changed during intake')
    return dict(revision=REVISION, angrylion_revision=ANGRYLION_REVISION,
                inventory_sha256=INVENTORY_SHA, inputs=rows, blocked=failures)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('archive', type=Path)
    parser.add_argument('--report', type=Path, help='save the raw intake report to a new file')
    args = parser.parse_args()
    observed = inspect(args.folder, args.archive)
    raw = (json.dumps(observed, indent=2) + '\n').encode()
    if args.report:
        with args.report.open('xb') as output:
            output.write(raw)
    print(json.dumps(dict(verified=len(observed['inputs']), blocked=observed['blocked'], sha256=digest(raw))))
    if observed['blocked'] or digest(raw) != MANIFEST_SHA or load_manifest() != observed:
        raise SystemExit('oracle intake gate open')


if __name__ == '__main__':
    main()
