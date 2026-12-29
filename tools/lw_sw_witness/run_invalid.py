"""Invalid lines must miss even on a matching tag, without evicting stale data."""
import json

from run_clean_miss import DC, FAULTS as LW, campaign
from run_clean_store import FAULTS as SW

FIELDS = 'pre regs pc tag mask bytes others memory fill wb'.split()
# Case bits 0, 1 and 2 select SW, a stale dirty bit and a matching tag.
FAULTS = {
    'accept-invalid': (
        DC, 'if existing.valid && existing.tag == tag {', 'if existing.tag == tag {',
        [''] * 4 + ['regs tag mask bytes fill', 'tag mask bytes fill'] * 2),
    'evict-invalid': (
        DC, 'if existing.valid && existing.dirty {', 'if existing.dirty {',
        ['', '', 'memory wb', 'memory wb', '', '', 'regs bytes memory wb', 'bytes memory wb']),
    'zero-extend': (*LW['zero-extend'][:3], ['regs', ''] * 4),
    'high-half': (*SW['high-half'][:3], ['', 'bytes'] * 4),
    'drop-mask': (*SW['drop-mask'][:3], ['', 'mask'] * 4),
    'fill-dirty': (*LW['dirty'][:3], ['tag', ''] * 4),
    'skip-pc': (*LW['skip-pc'][:3], ['pc'] * 8),
    'tail-byte': (*LW['tail-byte'][:3], ['bytes'] * 8),
    'neighbor': (*LW['neighbor'][:3], ['others'] * 8),
    'ram': (*LW['ram'][:3], ['memory'] * 8),
    'double-fill': (*LW['double-fill'][:3], ['fill'] * 8),
}


def check_invalid(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    rows = []
    for k in range(8):
        failed = expected[k].split() if expected else []
        values = ['invalid', str(k)]
        for field in FIELDS:
            values.extend([field, 'false' if field in failed else 'true'])
        rows.append(' '.join(values))
    if result.stdout.splitlines() != rows:
        raise ValueError(f'unexpected invalid-line output: {result.stdout!r}, expected: {rows!r}')
    return rows


if __name__ == '__main__':
    print(json.dumps(campaign('invalid.rt', FAULTS, check_invalid), indent=2))
