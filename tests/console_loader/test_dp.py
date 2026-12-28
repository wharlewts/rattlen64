"""A6 synthetic DPC status register, no command processing."""
import os
from pathlib import Path
import struct
import subprocess
import sys

from test_cop import assemble, MODEL, ATTRIBUTES
from test_tlb import BUFFER, TlbMachine

STATUS = 0xa410000c


class Dp(TlbMachine):
    def __init__(self, code):
        super().__init__(code)
        self.mem[STATUS] = 0x80
        self.written = []
        self.release = None

    def write(self, addr, value):
        if addr == BUFFER:
            return super().write(addr, value)
        assert addr == STATUS and not self.mem[STATUS] & 0x778
        self.written.append(value)
        assert value in (2, 0x3d5)
        if self.drop != addr:
            self.mem[STATUS] = (self.mem[STATUS] & ~7) | int(value == 2)

    def run(self, pc, expected):
        self.pc, self.branch = pc, None
        self.r[31], self.r[4] = 4096, BUFFER + 0x20000000
        polls = 0
        for _ in range(20 + 7 * 65536):
            if self.pc == 32:
                polls += 1
                if polls == self.release:
                    self.mem[STATUS] &= ~0x778
            self.step()
            if self.pc == 4096:
                assert self.r[2] == expected
                assert self.r[4] == BUFFER + 0x20000000 + 4 * (pc == 16)
                return polls
        raise TimeoutError(pc)

    def inspect(self, expected):
        self.run(16, expected)
        assert self.mem[BUFFER] == self.mem[STATUS]
        return struct.pack('>I', self.mem[BUFFER])


def cases(m):
    assert m.run(0, 0) == 1
    yield m.inspect(1)
    m.drop = STATUS
    m.run(8, 0)
    yield m.inspect(1)
    m.drop = None
    m.mem[STATUS] |= 6
    m.run(8, 0)
    yield m.inspect(0)
    assert m.written == [2, 0x3d5, 0x3d5]
    for bit in range(11):
        mask = 1 << bit
        m.mem[STATUS] = mask
        yield m.inspect(mask & 0x77f)
        if mask & 0x778:
            n = len(m.written)
            m.release = 65537
            assert m.run(8, mask) == 65536 and len(m.written) == n
            m.release = 65536
            assert m.run(8, 0) == 65536 and len(m.written) == n + 1
            yield m.inspect(0)


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    code = assemble(out, 'dp')
    assert struct.unpack_from('>I', code, 32)[0] == 0x8d0a000c
    assert struct.unpack_from('>I', code, 68)[0] == 0xad0b000c
    data = b''.join(cases(Dp(code)))
    (out/'receipts.bin').write_bytes(data)
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    for r in include_bytes!("receipts.bin").chunks_exact(4) {
        assert_eq!(clean_dp_valid(r), r == [0,0,0,0] || r == [0,0,0,128]);
        assert!(!clean_dp_valid(&r[..3]));
    }
}
""")
    subprocess.check_call(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    subprocess.check_call([out/'model'])
    print(len(data)//4, 'DP receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
