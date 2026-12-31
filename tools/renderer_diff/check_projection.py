"""Check the Rust-dialect arithmetic of every positive-W projection offline.

Compile just the three function bodies as a host diagnostic. This checks
numeric agreement separately from the Rattle release replay and proof runs.
"""

import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import tempfile

KERNEL = Path(__file__).resolve().parents[2] / 'crates/n64/src/rdp_ops.rt'
GLSL = '1fee662ccebb957e9acc638b6cdc531f3f9d05f380a9dda5fd9ba337ba28a086'
C_TABLE = '555202dd3a12dfdc397c13b882da3b8f7e4e4466a0302f58c987b3f918a76805'


def read(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f'unexpected upstream source {path.name}')
    return raw.decode()


def table(upstream):
    """Decode the two pinned ROM representations, including signed gradients."""
    shader = read(upstream / 'parallel-rdp/shaders/perspective.h', GLSL)
    cpu = read(upstream / 'angrylion-rdp-plus/src/core/n64video/rdp/tcoord.c', C_TABLE)
    entries = [(int(a, 16), int(b)) for a, b in
               re.findall(r'i16x2\((0x\w+),\s*(-\d+) \* 4\)', shader)]

    def words(name):
        block = cpu.split(f'norm_{name}_table[64] = {{', 1)[1].split('}', 1)[0]
        return [int(v, 16) for v in re.findall('0x[0-9a-f]+', block)]

    angles = [(a, (b & 1023) - 1023) for a, b in zip(words('point'), words('slope'), strict=True)]
    if len(entries) != 64 or entries != angles:
        raise ValueError('reference ROMs disagree')
    return entries


CHECK = '''
fn main() {
    let rom: [(i32,i32);64] = ROM;
    for (i, &(point, slope)) in rom.iter().enumerate() {
        assert_eq!(reciprocal_point(i as u32) as i32, point);
        assert_eq!(reciprocal_point(i as u32+1) as i32, point+slope);
    }
    for w in 1..=32767i32 {
        let shift = w.leading_zeros() - 17;
        assert_eq!(reciprocal_shift(w as u32), shift);
        let d = (w << shift) - 16384;
        let (base, delta) = rom[(d / 256) as usize];
        let inv = base + (delta * (d % 256)).div_euclid(256);
        for x in -32768..=32767 {
            let wide = (x as i64 * inv as i64) << shift;
            let expected = wide.div_euclid(8192).clamp(-32768,32767) as i32;
            assert_eq!(project_coord(x, w), expected, "x={x}, w={w}");
        }
    }
    for w in -32768..=0 {
        for x in [-32768,-1,0,1,32767] {
            assert_eq!(project_coord(x, w), 32767);
        }
    }
    println!("65 knots, 32767 positive W, 2147418112 signed products, 163845 nonpositive controls OK");
}
'''


def check(upstream, rustc):
    entries = table(upstream)
    source = KERNEL.read_text()
    body = source[source.index('fn reciprocal_point('):source.index('// One cycle with TEXEL0')]
    body = re.sub(r'^    ensures .*\n', '', body, flags=re.MULTILINE)
    with tempfile.TemporaryDirectory() as temp:
        src = Path(temp) / 'arithmetic.rs'
        src.write_text(body + CHECK.replace('ROM', str(entries)))
        exe = src.with_suffix('')
        subprocess.run([rustc, '--version'], check=True)
        subprocess.run([rustc, '--edition=2021', '-O', '-C', 'overflow-checks=yes', src, '-o', exe],
                       check=True)
        print('host source', sha256(src.read_bytes()).hexdigest(), flush=True)
        print('host binary', sha256(exe.read_bytes()).hexdigest(), flush=True)
        subprocess.run([exe], check=True, timeout=120)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('upstream', type=Path)
    parser.add_argument('--rustc', default='rustc')
    args = parser.parse_args()
    check(args.upstream, args.rustc)
