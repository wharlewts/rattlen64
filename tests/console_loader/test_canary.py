"""A6 fixed-answer execution and receipt corruption tests, offline only."""
import os
from pathlib import Path
import struct
import subprocess
import sys

from test_cop import assemble, CoreMachine, MODEL, ATTRIBUTES
from test_tlb import BUFFER


class Canary(CoreMachine):
    def step(self):
        word = self.mem[self.pc]
        if self.pc == 0x60 and self.flip is not None:
            self.mem[BUFFER + 4 * (self.flip // 32)] ^= 1 << (self.flip % 32)
        if word == 0x01090019:
            self.product = self.r[8] * self.r[9]
        elif word == 0x4010:
            self.r[8] = self.product >> 32
        elif word == 0x4812:
            self.r[9] = self.product & 0xffffffff
        elif word == 0x448a0000:
            self.left = self.r[10]
        elif word == 0x448b1000:
            self.right = self.r[11]
        elif word == 0x46020100:
            assert (self.left, self.right) == (0x3fc00000, 0xbf000000)
            self.result = 0x3f800000  # fixed oracle for 1.5 + (-0.5)
        elif word == 0x440b2000:
            self.r[11] = self.result
        elif word == 0x444cf800:
            self.r[12] = self.fcsr
        else:
            return super().step()
        assert self.branch is None
        self.pc += 4


def cases(code):
    expected = struct.pack('>QIII', 0x12345678 * 0xabcdef01, 6, 0x3f800000, 0)
    for flip in [None, *range(160)]:
        m = Canary(code)
        m.flip, m.fcsr = flip, 0
        mask = 0 if flip is None else 1 << (flip % 32)
        got = m.execute(0, 20, mask)
        diff = int.from_bytes(expected, 'big') ^ int.from_bytes(got, 'big')
        assert diff == (0 if flip is None else mask << (32 * (4 - flip // 32)))
        yield got
    m = Canary(code)
    m.flip, m.fcsr = None, 1
    yield m.execute(0, 20, 1)


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    code = assemble(out, 'canary')
    assert len(code) == 216
    assert struct.unpack_from('>6I', code, 0x1c) == (
        0x448a0000, 0x448b1000, 0, 0, 0x46020100, 0x4010)
    receipts = b''.join(cases(code))
    (out/'receipts.bin').write_bytes(receipts)
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    let data = include_bytes!("receipts.bin");
    for (i, r) in data.chunks_exact(20).enumerate() {
        assert_eq!(canary_valid(r), i == 0);
    }
    for n in [19, 21] { assert!(!canary_valid(&data[..n])); }
}
""")
    subprocess.check_call(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    subprocess.check_call([out/'model'])
    print(len(receipts) // 20, 'canary receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
