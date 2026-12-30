"""Project a scanline burst and bank-conflict candidate against archived warm probes."""

import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools/external_suites'))
import critical_pair
import critical_pair_score
import critical_vi
import critical_vi_score
from critical_phase_score import VISITS, collect_trials

PCLOCK = 6
MCLOCK = 9
LINE_TICKS = 35750
FRAME_LINES = 262
REFRESH_OFFSET = 2958
BURST_OFFSETS = np.array([REFRESH_OFFSET] + [4992 + 2958 * i for i in range(9)])
ORIGIN = 0x00100000
LINE_BYTES = 640
ITERATIONS = 2048
WARMUP = 32


def ceil_ticks(value, unit):
    return ((value + unit - 1) // unit) * unit


def project(prime_address, request_address, *, active):
    """Return measured request stalls across three lines of possible initial phases."""
    prime = np.arange(0, 3 * LINE_TICKS, PCLOCK, dtype=np.int64)
    phases = np.arange(len(prime))
    bus_free = np.zeros_like(prime)
    bank_free = np.zeros((8, len(prime)), dtype=np.int64)
    open_row = np.full_like(bank_free, -1)
    event = np.zeros_like(prime)

    def advance(target):
        while True:
            line, burst = divmod(event, len(BURST_OFFSETS))
            due_at = line * LINE_TICKS + BURST_OFFSETS[burst]
            due = due_at <= target
            if not due.any():
                return
            refresh = due & (burst == 0)
            end = np.maximum(bus_free, ceil_ticks(due_at, MCLOCK)) + 54 * MCLOCK
            bus_free[refresh] = end[refresh]
            bank_free[:, refresh] = np.maximum(bank_free[:, refresh], end[refresh])
            # Guard field blanking and use the byte offset of each burst.
            scanline = line % FRAME_LINES
            service = due & (scanline < 240) if active else np.zeros_like(due)
            address = ORIGIN + scanline * LINE_BYTES + burst * 64
            bank, row = (address >> 20) & 7, (address >> 11) & 511
            start = np.maximum(ceil_ticks(due_at, MCLOCK),
                               np.maximum(bus_free, bank_free[bank, phases]))
            hit = open_row[bank, phases] == row
            bus_free[service] = (start + np.where(hit, 11, 16) * MCLOCK)[service]
            bank_free[bank[service], phases[service]] = (
                start + np.where(hit, 11, 24) * MCLOCK)[service]
            open_row[bank[service], phases[service]] = row[service]
            event[due] += 1

    def fill(now, address):
        bank, row = (address >> 20) & 7, (address >> 11) & 511
        arrival = ceil_ticks(now, MCLOCK) + 6 * MCLOCK
        start = arrival
        while True:
            advance(start)
            available = np.maximum(arrival, np.maximum(bus_free, bank_free[bank]))
            if np.array_equal(start, available):
                break
            start = available
        hit = open_row[bank] == row
        open_row[bank] = row
        bus_free[:] = start + np.where(hit, 6, 10) * MCLOCK
        bank_free[bank] = start + np.where(hit, 6, 24) * MCLOCK
        return ceil_ticks(bus_free + 9 * MCLOCK, PCLOCK) + PCLOCK - now

    measured = np.zeros_like(prime)
    if prime_address // 16 == request_address // 16:
        return measured
    for step in range(WARMUP + ITERATIONS):
        prime_delay = fill(prime, prime_address)
        request = prime + prime_delay + 12 * PCLOCK
        delay = fill(request, request_address)
        if step >= WARMUP:
            measured += delay // PCLOCK
        prime += 44 * PCLOCK + prime_delay + delay
    return measured


def span(values):
    return [int(min(values)), int(max(values))]


def main():
    tables = ROOT / 'docs/validation'
    with (tables / 'critical-vi-observations.csv').open() as src:
        vi = collect_trials(src, critical_vi_score.trials())
    with (tables / 'critical-pair-observations.csv').open() as src:
        pair = collect_trials(src, critical_pair_score.trials(False))

    memo = {}
    def result(prime, request, active):
        key = (prime, request, active)
        if key not in memo:
            memo[key] = project(prime, request, active=active)
        return memo[key]

    contrasts = {}
    for state in ('hot', 'x13', 'x20'):
        layout = critical_vi.LAYOUTS[f'cv-a0-{state}-active']
        args = (layout.prime_pa, layout.request_pa)
        model = span(result(*args, True) - result(*args, False))
        actual = [vi[(f'cv-a0-{state}-active', str(rep))][f'sum_{visit}'] -
                  vi[(f'cv-a0-{state}-blank', str(rep))][f'sum_{visit}']
                  for visit in VISITS for rep in range(1, 4)]
        contrasts[state] = dict(model=model, observed=actual,
                                covered=sum(model[0] <= item <= model[1] for item in actual))

    pairs = {}
    for active in (False, True):
        covered = hot = 0
        bands = {}
        for (name, _), row in pair.items():
            layout = critical_pair.LAYOUTS[name]
            params = layout.parameters()
            base = (10 if layout.kind == 'p' else 9) * ITERATIONS
            if name not in bands:
                stall = result(0x200000 + params['PRIME'], 0x200000 + params['REQUEST'], active)
                bands[name] = span(base + stall)
            lo, hi = bands[name]
            for visit in VISITS:
                inside = lo <= row[f'sum_{visit}'] <= hi
                if layout.conflict:
                    covered += inside
                else:
                    hot += inside
        pairs['active' if active else 'blank'] = dict(
            conflict_covered=covered, conflict_trials=36,
            hot_covered=hot, hot_trials=36, bands=bands)
    print(json.dumps(dict(active_minus_blank=contrasts, paired_conflicts=pairs), indent=2))


if __name__ == '__main__':
    main()
