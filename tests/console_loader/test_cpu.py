"""Execute A6 register paths with 64-bit storage and branch delays."""
from pathlib import Path
import os
import struct
import subprocess
import sys

from test_cop import assemble, MODEL, ATTRIBUTES

MASK = (1 << 64) - 1
BASE = 0xffffffffa0720000
RETURN = 0xffffffffa0701234


def extend(value, width):
    return (value - (1 << width) if value >> (width - 1) else value) & MASK


def execute(code, skip=False, flip=None):
    r = [0] + [MASK] * 30 + [RETURN]
    hi = lo = f0 = MASK
    data = bytearray([255] * 280)
    pc, delay = (0 if skip else 0x94), None
    for _ in range(512):
        if pc == 0x1a4 and flip:
            state = r + [hi, lo]
            state[flip[0]] ^= 1 << flip[1]
            r, hi, lo = state[:32], *state[32:]
        w = struct.unpack_from('>I', code, pc)[0]
        op, fn, s, t, d = w >> 26, w & 63, w >> 21 & 31, w >> 16 & 31, w >> 11 & 31
        imm = struct.unpack('>h', struct.pack('>H', w & 65535))[0]
        offset = r[s] + imm - BASE
        target = None
        if w == 0: pass
        elif op == 15: r[t] = (imm << 16) & MASK
        elif op == 9: r[t] = extend((r[s] + imm) & 0xffffffff, 32)
        elif op in (63, 55, 35):
            size = 4 if op == 35 else 8
            assert 0 <= offset <= len(data) - size and offset % size == 0
            if op == 63: struct.pack_into('>Q', data, offset, r[t])
            elif op == 55: r[t] = struct.unpack_from('>Q', data, offset)[0]
            else: r[t] = extend(struct.unpack_from('>I', data, offset)[0], 32)
        elif op in (4, 5):
            if (r[s] == r[t]) == (op == 4):
                target = pc + 4 + imm * 4
        elif w == 0x44280000: r[8] = f0
        elif w in (0x44ba0000, 0x44a00000): f0 = r[t]
        elif w == 15: pass
        elif op: raise AssertionError(hex(w))
        elif fn == 17: hi = r[s]
        elif fn == 19: lo = r[s]
        elif fn == 16: r[d] = hi
        elif fn == 18: r[d] = lo
        elif fn == 37: r[d] = r[s] | r[t]
        elif fn == 8: target = r[s]
        else: raise AssertionError(hex(w))
        assert r[0] == 0 and (delay is None or target is None)
        pc, delay = (pc + 4 if delay is None else delay), target
        if pc == RETURN:
            assert r[4] == BASE + 272 and f0 == 0 and r[31] == RETURN
            assert data[272:] == struct.pack('>Q', RETURN)
            assert r[2] == (MASK if skip else extend(1 << (flip[1] % 32), 32) if flip else 0)
            return data[:272]
    raise AssertionError('instruction limit')


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    code = assemble(out, 'cpu')
    assert struct.unpack_from('>I', code, 0x8c)[0] == 0x10000045
    assert struct.unpack_from('>2I', code, 0x120) == (17, 19)
    assert struct.unpack_from('>31I', code, 0x128) == tuple(i << 11 | 37 for i in range(1, 32))
    assert struct.unpack_from('>31I', code, 0x1ac) == tuple(
        0xff400000 | i << 16 | i * 8 for i in range(32) if i != 26)
    dirty = execute(code, True)
    assert dirty == struct.pack('>34q', *range(0, -32, -1), -30, -31)
    clean = execute(code)
    assert not any(clean)
    receipts = dirty + clean
    for i in range(1, 34):
        for bit in (0, 31, 32, 63):
            result = execute(code, flip=(i, bit))
            assert int.from_bytes(result, 'big') == 1 << ((33 - i) * 64 + bit)
            receipts.extend(result)
    (out/'receipts.bin').write_bytes(receipts)
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    let data = include_bytes!("receipts.bin");
    for (i, r) in data.chunks_exact(272).enumerate() {
        assert_eq!(clean_cpu_valid(r), i == 1);
    }
    for n in [271, 273] { assert!(!clean_cpu_valid(&[0; 273][..n])); }
    let mut bad = [0u8; 272];
    bad[0] = 1;
    assert!(!clean_cpu_valid(&bad));
}
""")
    subprocess.check_call(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    subprocess.check_call([out/'model'])
    print(len(receipts) // 272, 'CPU receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
