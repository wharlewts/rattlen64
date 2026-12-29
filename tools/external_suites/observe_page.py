"""Check warm page trace against all ordinary records and the archived replay projections."""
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

import critical_page as cg
from differential_replay import digest
from masked_capture import require
from timer_prefix import KEYS, LIMIT, parse


OLD = '6478c662263ca20b70180808b806ee7ff33676d22c3f025872d2e25a65c46353'
REBUILT = '33276a3c6688660e99101f94911592f2646a4cd409d1bd2e98c32fb4662fa077'
BASELINE = '1094b8585199ff66f8381d22343427f082ec856aac824bc06d4bbf59ec515d4f'
TRACE = '002989a05149cf422338fa16489d16cfb90795bc95cb795c8140cae6c5b16dff'
LINE = re.compile(
    r'CG_TRACE pc=8000([0-9A-F]{4}) cycles=(\d+) phase=(\d+) count=(\d+) half=(true|false) '
    r't2=([0-9A-F]{8}) decoded=(true|false) i_valid=(true|false) i_tag=(\d+) '
    r'd_valid=(true|false) d_tag=(\d+)')


def replay(args, name, profile, expected):
    payload = (args.images/name/(profile+'.z64')).read_bytes()
    require(sha256(payload).hexdigest() == expected, 'wrong ROM')
    nonce = secrets.token_bytes(8)
    silent = profile == 'next_order-silent'
    outputs = []
    with tempfile.TemporaryDirectory() as tmp:
        cart = Path(tmp)/'boot.z64'
        with cart.open('xb') as stream:
            stream.write(payload)
            stream.seek(0x03f00fc0)
            stream.write(nonce)
        for runner in (args.original, args.runner):
            run = subprocess.run([runner.resolve(), cart, str(LIMIT), '--pipeline'],
                                 capture_output=True, timeout=120, check=True)
            outputs.append(parse(run.stdout, nonce, True, silent, warm=True))
    require(outputs[0] == outputs[1], 'instrumentation changed records')
    return outputs[1], run.stderr.decode().splitlines()


def projection(name, pair):
    samples, differences, unresolved = [], [], []
    for sequence in pair:
        values = dict(zip(KEYS, sequence, strict=True))
        for case in (2011, 2015):
            samples.append([*values[case, 0], *values[case, 1]])
    for key, a, b in zip(KEYS, *pair, strict=True):
        if a == b:
            continue
        if cg.LAYOUTS[name].conflict and key in ((2011, 0), (2015, 0)):
            differences.append(list(key))
        else:
            unresolved.append([list(key), list(a), list(b)])
    return dict(samples=samples, observer_differences=differences, unresolved=unresolved,
                layout=name, pipeline=True, runner_sha256=OLD)


def check(args, name, row, baseline):
    pair, results = [], []
    for profile, key in zip(cg.restore.PROFILES, ('rom_sha256', 'silent_sha256')):
        records, lines = replay(args, name, profile, row[key])
        pair.append(records)
        results.append((name, profile, row[key], records, lines))
    require(projection(name, pair) == baseline, 'unexpected replay projection '+name)
    return results


HEADER = ('layout profile rom_sha256 records_sha256 record65_store_va index196_before index196_after '
          'store_phase store_next_phase store_clocks start_phase body_clocks fetch_phase fetch_next_phase '
          'fetch_clocks start_count fetch_count after_count aux_2020 detail_2020').split()


def event(line, pc):
    match = LINE.fullmatch(line)
    require(match and match[1] == pc and match[7] == 'false', 'missing or predecoded event '+pc)
    return dict(cycle=int(match[2]), phase=int(match[3]), count=int(match[4]), half=match[5],
                t2=int(match[6], 16), ic=int(match[9]) if match[8] == 'true' else -1,
                dc=int(match[11]) if match[10] == 'true' else -1)


def reduce_trace(name, profile, image, records_hash, sample, lines):
    events = [event(line, pc) for line, pc in zip(lines, ('161C', '1620', '0734', '0780', '0784'),
                                                  strict=True)]
    store, next_pc, start, fetch, after = events
    silent = profile == 'next_order-silent'
    require(all(0 <= x['phase'] < 1500 for x in events), 'service phase')
    require(store['t2'] == (0x80002c40 if silent else 0x80003990), 'record 65 address')
    miss = silent and cg.LAYOUTS[name].kind == 'a'
    if silent:
        require(store['dc'] == (512 if miss else 2) and next_pc['dc'] == 2, 'index 196')
    store_clocks = next_pc['cycle'] - store['cycle']
    require(store_clocks == (41 if miss else 1) and
            next_pc['phase'] == store['phase'] + store_clocks - 1, 'record store cost')
    body = fetch['cycle'] - start['cycle']
    require(body == 9 + 2 + 4096*8 + 3 and fetch['phase'] == start['phase'], 'timer body')
    require(fetch['ic'] == -1 and after['ic'] == 0, 'expected cold fetch')
    delay = 46 + 60*int(fetch['phase'] >= 1454)
    clocks = after['cycle'] - fetch['cycle']
    require(clocks == delay+1 and after['phase'] == (fetch['phase']+46) % 1500, 'fetch cost')
    require(start['half'] == fetch['half'] == 'true' and after['half'] == 'false', 'phase of Count')
    require(fetch['t2'] == start['count'] and fetch['count'] == start['count'] + body//2 and
            after['count'] == fetch['count'] + delay//2 + 1, 'timer samples')
    require(sample == [0x80001000, (body+delay)//2], 'record 2020')
    return [name, profile, image, records_hash, f"{store['t2']:08x}", store['dc'], next_pc['dc'],
            store['phase'], next_pc['phase'], store_clocks, start['phase'], body, fetch['phase'],
            after['phase'], clocks, start['count'], fetch['count'], after['count'], *sample]


def summarize(out):
    with (out/'trace.jsonl').open() as stream:
        rows = [reduce_trace(*json.loads(line)) for line in stream]
    with (out/'trace.csv').open('x', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow(HEADER)
        writer.writerows(rows)
    require(sha256((out/'trace.csv').read_bytes()).hexdigest() == TRACE, 'trace evidence differs')
    print(f'{len(rows)} profiles matched all 92 records. {sum(r[-1] == 16444 for r in rows)} extra charges.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('original', 'runner', 'images', 'baseline', 'out'):
        parser.add_argument(key, type=Path)
    parser.add_argument('--rebuild', action='store_true',
                        help='allow relocated builds, still require identical trace and record digests')
    args = parser.parse_args()
    original = sha256(args.original.read_bytes()).hexdigest()
    observer = sha256(args.runner.read_bytes()).hexdigest()
    require(original != observer, 'identical runner inputs')
    require(args.rebuild or original in (OLD, REBUILT), 'wrong uninstrumented runner')
    print(f'ordinary={original} instrumented={observer}')
    require(sha256(args.baseline.read_bytes()).hexdigest() == BASELINE, 'wrong baseline')
    table = cg.inventory()
    baseline = [json.loads(line) for line in args.baseline.read_text().splitlines()]
    require([row['layout'] for row in baseline] == list(table), 'wrong baseline order')
    args.out.mkdir()
    with ThreadPoolExecutor(4) as pool:
        jobs = [pool.submit(check, args, name, row, original)
                for (name, row), original in zip(table.items(), baseline, strict=True)]
        for job in jobs:
            for name, profile, image, records, lines in job.result():
                with (args.out/'trace.jsonl').open('a') as stream:
                    print(json.dumps([name, profile, image, digest(records),
                                      dict(zip(KEYS, records))[2020, 0], lines]), file=stream)
    summarize(args.out)


if __name__ == '__main__':
    main()
