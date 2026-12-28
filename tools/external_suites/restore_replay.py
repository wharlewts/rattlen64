"""Replay the masked Count experiments, retaining observer and clock drift."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

from differential_replay import digest
from restore import CLOCKS, LAYOUTS, NESTED, PROFILES, TABLES, VARIABLE, inventory
from timer_prefix import KEYS, replay

MODELS = ('original', 'sample', 'short', 'stall')
PREDICTIONS = 'c4c0b23fd1e5161f03cd4f271749718d4fe7a4e9e8d8809562adc036b71b70d2'
TRANSLATED = '7de4da6e89fef85f3f244e84d451ca81a5ccb4aa7c8f815401188fcc3b7c7081'
VISIBILITY = '1f92f6e1ace7dd3de846ac3af14887dfc80311443716864a1c9244f0c1624f54'
CLOCK_ROWS = {(2011, 0), (2015, 0)}


def pinned(path, sha):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError('frozen predictions changed')
    return list(csv.DictReader(data.decode().splitlines()))


def predictions(images, path=TABLES/'restore-predictions.csv'):
    result = {}
    rows = pinned(path, PREDICTIONS) + pinned(TABLES/'restore-translated.csv', TRANSLATED)
    rows += pinned(TABLES/'restore-visibility.csv', VISIBILITY)
    for row in rows:
        name, model = row['layout'], row['model']
        if row['rom_sha256'] != images[name]['rom_sha256'] or (name, model) in result:
            raise ValueError('prediction image or identity mismatch')
        result[name, model] = row
    expected = {(n, m) for n in LAYOUTS if n not in VARIABLE for m in MODELS}
    if result.keys() != expected:
        raise ValueError('incomplete prediction grid')
    return result


def clocks(pair):
    # NTSC VI initialized with V_SYNC=525. No field parity correction.
    # This modulo delta assumes one burst is shorter than a field (UNPINNED).
    vi, dp = pair
    start, end = vi >> 16, vi & 0xffff
    if max(start, end) >= 525:
        raise ValueError('VI_CURRENT out of NTSC range')
    return dict(start=start, end=end, vi_delta=(end - start) % 525,
                dpc_delta=dp & 0xffffff, dpc_raw=dp)


def nested(pair):
    # DPC_CLOCK wraps after 24 bits. Each interval is shorter than one wrap.
    outer, inner = (v & 0xffffff for v in pair)
    if inner > outer:
        raise ValueError('nested reads out of order')
    return dict(outer=outer, inner=inner, excess=outer-inner, raw=pair)


def inspect(name, normal, silent):
    if len(normal) != len(KEYS) or len(silent) != len(KEYS):
        raise ValueError('incomplete observer pair')
    differences = [key for key, a, b in zip(KEYS, normal, silent) if a != b]
    allowed = CLOCK_ROWS if name in VARIABLE else set()
    if set(differences) - allowed:
        raise ValueError(f'{name} observer drift at {differences}')
    out = dict(layout=name, digest=digest(normal), silent_digest=digest(silent),
               observer_differences=differences)
    for profile, rows in zip(PROFILES, (normal, silent)):
        values = dict(zip(KEYS, rows))
        if name in CLOCKS:
            out[profile] = {case: clocks(values[case, 0]) for case in (2011, 2015)}
        elif name in NESTED:
            out[profile] = {case: nested(values[case, 0]) for case in (2011, 2015)}
        else:
            out[profile] = {case: values[case, 0] for case in (2011, 2015)}
        out[profile]['compare'] = values[2015, 1][1]
        out[profile]['epc'] = [values[2015, i][1] for i in (2, 5)]
    return out


def check_rate(layout, model, pipeline, values):
    # UNPINNED emulator prediction. Four instructions per iteration plus
    # the MTC0 issue cost. The stall experiment adds one more for Count.
    clocks_per_loop = 4 + int(layout.target != 0) + int(model == 'stall' and layout.target == 9)
    ticks = 2 * layout.iterations * clocks_per_loop // 3
    allowed = (ticks + 1, ticks + 2) if pipeline else (0,)
    if values[2015]['dpc_delta'] not in allowed:
        raise ValueError('hot DPC interval disagrees with runner model')


def check(out, image, frozen, model, warm, pipeline):
    name = out['layout']
    if name in CLOCKS:
        for profile in PROFILES:
            check_rate(CLOCKS[name], model, pipeline, out[profile])
    if name in VARIABLE:
        return  # Absolute VI phase and DPC edge alignment vary between runs.
    if warm and pipeline:
        expected = frozen[name, model]
        values = out['next_order']
        if 'compare' in expected and int(expected['compare'], 16) != values['compare']:
            raise ValueError(f'{name} Compare changed')
        fields = [*values[2015], *values['epc']]
        for key, observed in zip(('before', 'cause', 'epc1', 'epc2'), fields):
            if int(expected[key], 16) != observed:
                raise ValueError(f'{name} {model} {key} prediction changed')
        if out['digest'] != expected['records_sha256']:
            raise ValueError(f'{name} {model} warm digest changed')
    if model == 'original':
        key = ('warm_' if warm else 'cold_') + ('pipeline' if pipeline else 'default')
        if out['digest'] != image[key]:
            raise ValueError(f'{name} {key} baseline changed')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('runner', type=Path)
    parser.add_argument('images', type=Path)
    parser.add_argument('--warm', action='store_true')
    parser.add_argument('--pipeline', action='store_true')
    parser.add_argument('--model', choices=MODELS, default='original')
    args = parser.parse_args()
    if args.model != 'original' and not (args.warm and args.pipeline):
        parser.error('alternate predictions require --warm --pipeline')
    images = inventory()
    frozen = predictions(images)
    runner = args.runner.resolve()
    runner_sha256 = hashlib.sha256(runner.read_bytes()).hexdigest()
    for name, image in images.items():
        rows = [replay(runner, args.images/name/(profile+'.z64'), image[field],
                       args.pipeline, silent, warm=args.warm)
                for profile, field, silent in zip(PROFILES, ('rom_sha256', 'silent_sha256'),
                                                  (False, True))]
        out = inspect(name, *rows)
        check(out, image, frozen, args.model, args.warm, args.pipeline)
        out.update(runner_sha256=runner_sha256, model=args.model,
                   warm=args.warm, pipeline=args.pipeline)
        print(json.dumps(out), flush=True)


if __name__ == '__main__':
    main()
