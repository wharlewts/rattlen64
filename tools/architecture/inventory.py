"""Reproducible draft v1. Never awards credit or closes a release gate."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'renderer_diff'))
import vi_oracle as vi

PIN = '1001f5a4cd608f2b339e045f2d69f9947f310c02c2eb3febf0815a15c6e9ef30'
LEVELS = 'specified implemented exercised differential silicon refinement composition'.split()
MODELS = 'RattleN64 ares MiSTer gopher64 CEN64 ParaLLEl-RDP Angrylion'.split()
# Review leads only. Entries refer to the NEC seventh edition, August 2000.
PAGES = {
    'VR4300-001': '196', 'VR4300-002': '94', 'VR4300-003': '194',
    'COP0-001': '154,452-455,469,619-625', 'COP0-002': '354',
    'COP0-003': '356-357', 'COP0-004': '171',
    'COP1-001': '215,240', 'COP1-002': '235-245', 'COP2-001': '193,470-471',
    'MMU-001': '143,155', 'MMU-002': '187-189',
    'RESET-001': '183', 'RESET-002': '184-185',
}
OPEN = ('revision timing_bounds unchanged_fields dependencies witness '
        'negative_control lemma assumptions software_receipt silicon_receipt reviewer disputes').split()


def requirements():
    raw = (HERE / 'requirements.psv').read_bytes()
    if sha256(raw).hexdigest() != PIN:
        raise ValueError('review ID stability before updating v1')
    counts = Counter()
    for line in raw.decode().splitlines():
        domain, group, name, entry, observation = line.split('|')
        counts[domain] += 1
        key = f'{domain}-{counts[domain]:03}'
        source = f'NEC U10504EJ7V0UMJ1 pp. {PAGES[key]}' if key in PAGES else None
        yield dict(id='N64-' + key, domain=domain, group=group, source_pinpoint=source,
                   name=name, entry=entry, observation=observation,
                   scope='optional' if domain == 'EXPANSION' else 'unresolved',
                   **dict.fromkeys(OPEN), evidence=dict.fromkeys(LEVELS, 'unknown'),
                   comparisons=dict.fromkeys(MODELS, 'unknown'))


def manifest():
    rows = list(requirements())
    return dict(version='draft-1', review='pending', source=PIN, requirements=rows,
                domains=dict(Counter(r['domain'] for r in rows)),
                profiles={'memory_mib': [4, 8], 'region': ['NTSC', 'PAL', 'MPAL'],
                          'reset': ['cold', 'warm'], 'revisions': None,
                          'cartridges': ['SRAM', 'EEPROM4', 'EEPROM16', 'FlashRAM'],
                          'peripherals': ['controller', 'controller pak', '64DD']})


def validate(candidate):
    # Exact closed schema for a review draft. Evidence promotion needs a new version.
    if json.dumps(candidate, sort_keys=True) != json.dumps(manifest(), sort_keys=True):
        raise ValueError('draft inventory differs from reviewed input format')
    rows = candidate['requirements']
    if len(candidate['domains']) != 18 or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('domain or ID mismatch')


def compare(ours, theirs):
    """One prevalidated profile and level. No unknown may establish a win."""
    if not ours or ours.keys() != theirs.keys():
        raise ValueError('unmatched population')
    allowed = {'pass', 'fail', 'unknown'}
    if not (set(ours.values()) | set(theirs.values())) <= allowed:
        raise ValueError('invalid verdict')
    pairs = {(ours[k], theirs[k]) for k in ours}
    if ('fail', 'pass') in pairs:
        return 'counterexample'
    if any('unknown' in p for p in pairs):
        return 'inconclusive'
    return 'strict' if ('pass', 'fail') in pairs else 'tie'


def video(out=None):
    doc = vi.inventory()
    suites = []
    for index, name in enumerate(doc['vi']):
        analytic = name.startswith('per-scanline-')
        fields = 1 if analytic else 33
        vi.check_request(name, fields)
        events = vi.registers(index)
        if analytic:
            inputs, w, h, phase = vi.analytic_inputs(name, events)
            del inputs['analytic.rgba']
        else:
            inputs, w, h, phase = vi.dual_inputs(index, 0, vi.generator(), events)
        if out:
            folder = out / name
            folder.mkdir()
            for key, value in inputs.items():
                (folder / key).write_bytes(value)
            (folder / 'events.txt').write_text('\n'.join(events) + '\n')
        suites.append(dict(name=name, fields=fields, events=events, dimensions=[w,h],
                           phase=phase, native=not ('crop' in name or 'upscale' in name),
                           field_zero={k: sha256(v).hexdigest() for k,v in inputs.items()}))
    return dict(version=1, source=vi.INVENTORY_SHA, parallel=vi.REVISION,
                angrylion=vi.ANGRYLION_REVISION, rdp=doc['rdp'], vi=suites)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', type=Path, help='new scratch folder for field zero')
    args = parser.parse_args()
    validate(json.loads((HERE / 'draft.json').read_text(), object_pairs_hook=vi.unique_keys))
    if args.export:
        args.export.mkdir()
    if video(args.export) != json.loads((HERE / 'video.json').read_text(), object_pairs_hook=vi.unique_keys):
        raise ValueError('video input drift')
    print('Draft and video input identities match. No verification credit.')
