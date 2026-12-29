"""Run the paired Count observer and verify its results against the uninstrumented replay."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

import critical_pair as cq
import timer_prefix

LINE = re.compile(r'CQ_SERVICE step=(\d+) cycles=(\d+) pc=FFFFFFFF80000DC0 t0=2048 phase=(\d+) count=(\d+) half=(true|false)')
OLD = '6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353'


def replay(runner, image, digest, silent):
    payload = image.read_bytes()
    if sha256(payload).hexdigest() != digest:
        raise ValueError(image)
    nonce = secrets.token_bytes(8)
    with tempfile.TemporaryDirectory() as tmp:
        cart = Path(tmp) / 'boot.z64'
        with cart.open('xb') as stream:
            stream.write(payload)
            stream.seek(0x03F00FC0)
            stream.write(nonce)
        run = subprocess.run([runner, cart, str(timer_prefix.LIMIT), '--pipeline'],
                             capture_output=True, timeout=120, check=True)
    records = timer_prefix.parse(run.stdout, nonce, True, silent, warm=True)
    lines = run.stderr.decode().splitlines()
    if len(lines) != 2 or not all(map(LINE.fullmatch, lines)):
        raise ValueError(f'{image}: expected two measurements, received {lines}')
    values = [LINE.fullmatch(line).groups() for line in lines]
    if int(values[0][0]) >= int(values[1][0]) or int(values[0][1]) >= int(values[1][1]):
        raise ValueError(f'{image}: measurements out of order')
    return records, lines, values


def check(layout, row, args, baseline):
    records, phases, raw = [], [], []
    for i, (profile, key) in enumerate(zip(cq.restore.PROFILES, ('rom_sha256', 'silent_sha256'))):
        seq, lines, values = replay(args.runner.resolve(), args.images/layout/(profile + '.z64'),
                                    row[key], i == 1)
        records.append(seq)
        raw.extend(lines)
        for case, (step, cycles, phase, count, half) in zip((2011, 2015), values):
            if not (0 <= int(phase) < 1500):
                raise ValueError(f'out-of-range phase {phase}')
            phases.append([layout, ('normal','silent')[i], case, phase, step, cycles, count, half,
                           row[key]])
    samples = cq.inspect(cq.LAYOUTS[layout], records, True)
    current = dict(samples, layout=layout, pipeline=True, runner_sha256=OLD)
    if json.loads(json.dumps(current)) != baseline:
        raise ValueError(f'changed observations {layout}: {current}')
    rows = [phase[:4] + phase[6:] + result for phase, result in zip(phases, samples['samples'], strict=True)]
    return rows, raw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ('runner','images','baseline','out'):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    if sha256(args.baseline.read_bytes()).hexdigest() != '7174979335aa1dce75037bee2ccc1d2c7de9c0dc47ac03d1ce66297aa942ec6e':
        raise ValueError('wrong uninstrumented baseline')
    inventory = cq.inventory()
    baseline = [json.loads(line) for line in args.baseline.read_text().splitlines()]
    if [x['layout'] for x in baseline] != list(inventory):
        raise ValueError('wrong baseline inventory')
    args.out.mkdir()
    with ThreadPoolExecutor(3) as pool:
        jobs = [pool.submit(check, name, row, args, record)
                for (name,row),record in zip(inventory.items(), baseline, strict=True)]
        results = [job.result() for job in jobs]
    with (args.out/'service.csv').open('w',newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow('layout observer visit rdram_service count count_half rom_sha256 total tally marker data'.split())
        for rows, _ in results:
            writer.writerows(rows)
    (args.out/'trace.log').write_text(''.join(s+'\n' for _,lines in results for s in lines))
    print('All 48 measured visits matched the uninstrumented samples and observer differences.')


if __name__ == '__main__':
    main()
