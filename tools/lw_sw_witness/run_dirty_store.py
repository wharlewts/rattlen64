"""Validate ordinary dirty SW writeback and the exact newly allocated bytes."""
import json

from run_clean_miss import campaign
from run_clean_store import FAULTS as STORE_FAULTS
from run_dirty_load import FAULTS as LOAD_FAULTS

FIELDS = 'pre payload refill regs pc tag mask others memory counters last'.split()
# Only the synthetic tag alias should propagate a bad copy into the new line.
BAD_COPY = ['memory', 'refill memory', 'memory', '']
FAULTS = {
    **{k: (*LOAD_FAULTS[k][:3], BAD_COPY) for k in ('repeat-byte', 'first-lane-only', 'next-address')},
    **{k: (*LOAD_FAULTS[k][:3], LOAD_FAULTS[k][-1][:4]) for k in ('wb-count', 'wb-valid', 'wb-address')},
    **{k: (*STORE_FAULTS[k][:3], [' '.join(STORE_FAULTS[k][-1])] * 4)
       for k in ('high-half', 'next-word', 'clobber-rt', 'drop-dirty', 'drop-mask',
                 'stale-refill', 'skip-pc', 'neighbor', 'ram', 'double-fill')},
}


def check_store(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-2000:])
    rows = []
    for k in range(4):
        failed = expected[k].split() if expected else []
        values = ['dirty_sw', str(k)]
        for field in FIELDS:
            values.extend([field, 'false' if field in failed else 'true'])
        rows.append(' '.join(values))
    if result.stdout.splitlines() != rows:
        raise ValueError(f'unexpected dirty SW output: {result.stdout!r}, expected: {rows!r}')
    return rows


if __name__ == '__main__':
    print(json.dumps(campaign('dirty_store.rt', FAULTS, check_store), indent=2))
