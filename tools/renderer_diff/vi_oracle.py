"""Independently check raw VI captures from one uninterrupted upstream run."""

import argparse
from datetime import datetime, timedelta
import hashlib
import json
from pathlib import Path
import random
import re

from draws import unique_keys
from hidden_oracle import inventory, INVENTORY_SHA
from upstream_fill import HERE, REVISION, ANGRYLION_REVISION


def fingerprint(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def tool_hashes():
    # Use the same dependency set in both entry points, independent of import order.
    renderer = ('vi_capture.py', 'vi_oracle.py', 'vi_export.hpp', 'hidden_capture.py',
                'hidden_oracle.py', 'draws.py', 'upstream_fill.py', 'first_texel.py',
                'seeded.py', 'check_seeded_cli.py', 'loads.py', 'verify_seeded.py',
                'sampling_trace.py', 'transfers.py', 'sampling.py')
    files = [HERE / name for name in renderer]
    files.extend(HERE.parent / 'verify_cleanroom' / name for name in ('audit_proofs.py', 'replay_core.py'))
    return {str(path.relative_to(HERE.parent)): fingerprint(path) for path in files}


def check_request(suite, fields):
    if suite not in inventory()['vi'] or type(fields) is not int or not 1 <= fields <= 33:
        raise ValueError('expected pinned VI suite and a field prefix of length 1..33')
    if suite.startswith('per-scanline-') and fields != 1:
        raise ValueError('analytic suite produces a single field')


# Control words in frozen inventory order. Randomized controls start at index 8.
CONTROLS = (0x302, 0x303, 0x300, 0x301, 2, 0x102, 0x202, 0x302,
            0x10102, 0x112, 0x10112, 0x10a, 0x10e, 0x106, 0x302, 0x202,
            0x102, 0x202, 0x202, 0x242, 0x203, 0x203, 0x203, 0x203)
MASK = bytes(i & 3 for i in range(256))
SEED = 1337


def generator():
    # Python uses MT19937 with different integer seeding from std::mt19937.
    state = [SEED]
    for i in range(1, 624):
        prev = state[-1]
        state.append((1812433253 * (prev ^ (prev >> 30)) + i) & 0xffffffff)
    rng = random.Random(0)
    rng.setstate((3, tuple(state + [624]), None))
    return rng


def registers(index):
    h, v, sync = (128, 44, 625) if index == 18 else (108, 34, 525)
    x, y = (1198, 1234) if 4 <= index < 8 else (1024, 1024)
    # The generator initializes both combined and scaled drivers before the first field.
    return [f'reg 0 {CONTROLS[index]}', 'reg 1 567123', 'reg 2 100', f'reg 6 {sync}',
            f'reg 10 {(v << 16) + v + 448}', f'reg 12 {x}', f'reg 13 {y}',
            'reg 9 41943040', 'reset', f'reg 9 {(h << 16) + h + 640}'] * 2


def dual_inputs(index, field, rng, events):
    ram = rng.randbytes(4 << 20)
    hidden = rng.randbytes(4 << 20).translate(MASK)
    phase = field % 2 if index == 19 else 0
    events.append(f'reg 4 {phase}')
    if 8 <= index <= 18:
        x, y, bx, by = [rng.getrandbits(32) & 4095 for _ in range(4)]
        events.extend([f'reg 12 {(bx << 16) | x}', f'reg 13 {(by << 16) | y}'])
    blank = index in (2, 3)
    if index in (17, 18):
        h, v, he, ve = [rng.getrandbits(32) & 1023 for _ in range(4)]
        events.extend([f'reg 9 {(h << 16) | he}', f'reg 10 {(v << 16) | ve}'])
        offset = 128 if index == 18 else 108
        blank = max(h, offset) >= min(he, offset + 640)
    width, height = (0, 0) if blank else (640, {18: 288, 19: 480}.get(index, 240))
    return {'angrylion.ram': ram, 'parallel.ram': ram, 'angrylion.hidden': hidden,
            'parallel.hidden': hidden[:2 << 20]}, width, height, phase


def analytic_inputs(suite, events):
    scale = 2 if 'upscale' in suite else 1
    cropped = suite.endswith('-crop')
    left, right, top, bottom = (9, 10, 11, 12) if cropped else (0, 0, 0, 0)
    events.extend(['reg 1 4096', 'reg 2 200', 'reg 10 4850098', 'line 34 7078316 256',
                   'line 134 7078636 13107440', 'line 234 6554356 26214620',
                   'line 334 7602932 39321810'])
    if cropped:
        events.append('crop 9 10 11 12')
    ram = bytearray(4 << 20)
    ram[4099:4096 + 240 * 800:4] = bytes(range(200)) * 240
    width, height = (640 - left - right) * scale, (240 - top - bottom) * scale
    expected = bytearray(width * height * 4)
    # A linear red ramp rounds to the nearest sample before integer downscaling.
    # Independent bounds in visible pixels, including left/right blanking.
    for lo, hi, start, end, base, step, bias in (
            (20, 50, 8, 313, 0, 256, 0), (50, 100, 8, 633, 0, 240, 200),
            (100, 150, 0, 640, -8, 220, 400), (150, 200, 16, 640, 8, 210, 600)):
        row = bytearray(width * 4)
        for x in range(left * scale, (640 - right) * scale):
            if start * scale <= x < end * scale:
                sample = (x - base * scale) * step + bias * scale
                row[4 * (x - left * scale)] = (sample + 512) // (1024 * scale)
        pos = (lo - top) * scale * width * 4
        expected[pos:(hi - top) * scale * width * 4] = row * ((hi - lo) * scale)
    return {'parallel.ram': ram, 'parallel.hidden': b'\x03' * (2 << 20),
            'analytic.rgba': expected}, width, height, None


def compare_images(reference, parallel, width, height):
    if len(reference) != width * height * 4 or len(parallel) != len(reference):
        raise ValueError('image length mismatch')
    if any(reference[c::4] != parallel[c::4] for c in range(3)):
        raise ValueError('RGB disagreement')
    nonblack = sum(1 for r, g, b in zip(reference[::4], reference[1::4], reference[2::4]) if r or g or b)
    alpha = sum(a != b for a, b in zip(reference[3::4], parallel[3::4]))
    return dict(width=width, height=height, pixels=width * height, nonblack_pixels=nonblack,
                alpha_differences=alpha,
                rgba_equal=reference == parallel, rgb_equal=True)


def check_field(folder, index, suite, field, rng, events, names):
    analytic = index >= 20
    if analytic:
        inputs, width, height, phase = analytic_inputs(suite, events)
    else:
        inputs, width, height, phase = dual_inputs(index, field, rng, events)
    for key, expected in inputs.items():
        name = f'{field}.{key}'
        names.add(name)
        if (folder / name).read_bytes() != expected:
            raise ValueError('invalid VI input or analytic reference ' + name)
    events.append(f'field {field}')
    images = []
    for renderer in ('analytic' if analytic else 'angrylion', 'parallel'):
        stem = f'{field}.{renderer}'
        events.append(f'image {stem} {width} {height}')
        names.add(stem + '.rgba')
        images.append((folder / (stem + '.rgba')).read_bytes())
    result = compare_images(*images, width, height)
    result.update(field=field, v_current_line=phase)
    if not analytic:
        result['dual_nonempty_raw_equal'] = bool(width and height and result['rgba_equal'])
    return result


def validate(out, suite, fields):
    check_request(suite, fields)
    lines = (out / 'capture.log').read_bytes().splitlines()
    if ([line for line in lines if b'Running suite:' in line] != [b'[INFO]: Running suite: ' + suite.encode()]
            or lines.count(b'[INFO]: ====== PASSED ======') != 1
            or any(b'[ERROR]' in line or b'failed' in line.lower() for line in lines)
            or [line.split(b'GPU: ')[-1].split(b' ')[0] for line in lines
                if b'Using Vulkan GPU:' in line] != [b'llvmpipe']):
        raise ValueError('expected one successful software-only VI run')
    folder = out / 'fields'
    suites = inventory()['vi']
    if (out / 'suites.log').read_bytes().splitlines() != [b'[INFO]: Suite: ' + n.encode() for n in suites]:
        raise ValueError('suite listing changed')
    index = suites.index(suite)
    events = registers(index)
    names = {'events.txt'}
    rng = generator()
    rows = [check_field(folder, index, suite, i, rng, events, names) for i in range(fields)]
    if (folder / 'events.txt').read_bytes() != ('\n'.join(events) + '\n').encode():
        raise ValueError('register, phase, frame boundary or image dimension mismatch')
    if {p.name for p in folder.iterdir()} != names or any(p.is_symlink() for p in folder.iterdir()):
        raise ValueError('unexpected or missing capture files')
    artifacts = ['vi.cpp', 'vi_utils.hpp', 'vi_export.hpp', 'vi-conformance', 'commands.log',
                 'capture.log', 'suites.log', 'lvp.json']
    return dict(suite=suite, fields=rows, reference='analytic' if index >= 20 else 'angrylion',
                seed=None if index >= 20 else SEED, revision=REVISION, angrylion_revision=ANGRYLION_REVISION,
                inventory_sha256=INVENTORY_SHA, files={name: fingerprint(folder / name) for name in names},
                artifacts={name: fingerprint(out / name) for name in artifacts},
                tools=tool_hashes())


def verify(out, digest):
    raw = (out / 'receipt.json').read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('unexpected VI receipt digest')
    receipt = json.loads(raw, object_pairs_hook=unique_keys)
    if receipt['upstream'] != {
            'vi_conformance.cpp': '6c86eb5fcc8b8f45819265cd867629569ebd9920c0f4309999bd18656d70e249',
            'conformance_utils.hpp': 'd46fa90ed1a8e3b18fb57ddcc3ccd4b9ae2490558d477d5a0f8ed2eade2dc02d'}:
        raise ValueError('unknown upstream VI sources')
    count = len(receipt['fields'])
    command = receipt['command']
    if (Path(command[0]).name != 'vi-conformance' or
            command[1:] != ['--suite', receipt['suite'], '--range', '0', str(count - 1)]):
        raise ValueError('wrong VI invocation')
    if datetime.fromisoformat(receipt['utc']).utcoffset() != timedelta(0):
        raise ValueError('missing UTC capture time')
    libraries = receipt['libraries']
    if (not {'libalp-core.a', 'librdp-utils.a', 'parallel-rdp/libparallel-rdp.a'} <= libraries.keys()
            or any(not re.fullmatch('[a-f0-9]{64}', sha) for sha in [receipt['driver'], *libraries.values()])):
        raise ValueError('missing VI build identities')
    observed = validate(out, receipt['suite'], count)
    if set(receipt) != set(observed) | {'command', 'upstream', 'utc', 'driver', 'libraries'}:
        raise ValueError('unexpected VI receipt fields')
    for key, value in observed.items():
        if json.dumps(receipt[key], sort_keys=True) != json.dumps(value, sort_keys=True):
            raise ValueError('receipt differs for ' + key)
    return observed


def require_raw(observed):
    if observed['reference'] != 'angrylion' or not observed['fields']:
        raise ValueError('analytic reference cannot establish dual-renderer agreement')
    for row in observed['fields']:
        if not row['dual_nonempty_raw_equal']:
            raise ValueError(f"empty or unequal raw images at field {row['field']}")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('receipt_sha256')
    parser.add_argument('--require-dual-raw', action='store_true',
                        help='reject analytic, empty or byte-unequal image pairs')
    args = parser.parse_args()
    checked = verify(args.folder, args.receipt_sha256)
    print(checked['suite'], checked['reference'], json.dumps(checked['fields']))
    if args.require_dual_raw:
        require_raw(checked)
