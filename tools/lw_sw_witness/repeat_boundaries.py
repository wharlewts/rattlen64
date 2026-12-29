"""Check injected Repeat boundaries separately from the guest instruction witnesses."""
from itertools import product
import json

from run_clean_miss import campaign

ROWS = list(product(range(7), range(3), (False, True), (False, True)))
FIELDS = 'pre regs pc code data memory counters wb mode'.split()


def validate(result, expected):
    if result.returncode:
        raise RuntimeError(result.stderr[-4000:])
    rows = result.stdout.splitlines()
    for (k, fetch, store, zero), got in zip(ROWS, rows, strict=True):
        prefix = f'boundary {k} {fetch} {str(store).lower()} {str(zero).lower()}'
        want = prefix + ''.join(f' {field} true' for field in FIELDS)
        if got != want:
            raise ValueError(f'got {got!r}, expected {want!r}')
    return rows


if __name__ == '__main__':
    print(json.dumps(campaign('repeat_boundaries.rt', {}, validate), indent=2))
