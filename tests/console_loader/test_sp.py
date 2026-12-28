"""Offline SP register and memory model. No RSP execution."""
from pathlib import Path
import os
import struct
import subprocess
import sys

from test_cop import assemble, MODEL, ATTRIBUTES
from test_tlb import BUFFER, TlbMachine

STATUS, PC, SEM, BASE = 0xa4040010, 0xa4080000, 0xa404001c, 0xa4000000


class Sp(TlbMachine):
    def __init__(self, code):
        super().__init__(code)
        self.mem[STATUS] = 0xff62
        self.mem[SEM] = 1

    def write(self, addr, value):
        self.trace.append((addr, value))
        if addr == STATUS and value == 2:
            self.mem[STATUS] |= 1
            return
        assert self.mem[STATUS] & 29 == 1
        if addr == STATUS:
            assert value in (1024, 0xaaaaae)
            self.mem[STATUS] = 1 if value == 0xaaaaae else self.mem[STATUS] | 128
        else:
            assert (addr in (PC, SEM) or BASE <= addr < BASE+8192
                    or BUFFER <= addr < BUFFER+16)
            super().write(addr, value)

    def run(self, pc, expected=0, release=None, size=0):
        self.pc, self.branch = pc, None
        self.trace = []
        self.r[31], self.r[4] = 4096, BUFFER+0x20000000
        polls = 0
        for _ in range(470000):
            if self.pc == 0x30:
                polls += 1
                if polls == release:
                    self.mem[STATUS] &= ~28
            self.step()
            if self.pc == 4096:
                assert self.r[2] == expected
                assert self.r[4] == BUFFER+0x20000000+size
                return polls
        raise TimeoutError(pc)

    def inspect(self, d=0, i=0):
        s, p = self.mem[STATUS], self.mem[PC]
        self.run(16, (s & 0xfffe) | p | d | i, size=16)
        assert self.trace == list(zip(range(BUFFER, BUFFER+16, 4), (s, p, d, i)))
        return struct.pack('>4I', s, p, d, i)


def cases(m):
    m.run(8)  # Establish the same halted baseline as the A6 skipped control.
    m.run(0)
    assert m.mem[PC] == 4092 and m.mem[STATUS] & 128
    assert all(m.mem[a] == 0xffffffff for a in range(BASE, BASE+8192, 4))
    yield m.inspect(0xffffffff, 0xffffffff)
    m.run(8)
    assert m.mem[SEM] == 0
    yield m.inspect()
    for off in (0, 4092, 4096, 8188):
        m.drop = BASE+off
        m.mem[m.drop] = 0x80000000
        m.run(8)
        yield m.inspect(*((0, 0x80000000) if off >= 4096 else (0x80000000, 0)))
        m.mem[m.drop] = 0
    m.drop = None
    for bit in range(16):
        m.mem[STATUS] = 1 ^ (1 << bit)
        if bit in (0, 2, 3, 4):
            m.run(16, 1)
            assert not m.trace
            if bit:
                assert m.run(8, 1) == 65536 and m.trace == [(STATUS, 2)]
                assert m.run(8, release=65536) == 65536
                yield m.inspect()
        else:
            yield m.inspect()
    m.mem[STATUS] = 1
    for bit in range(2, 12):
        m.mem[PC] = 1 << bit
        yield m.inspect()


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    code = assemble(out, 'sp')
    for off, word in ((32, 0xad090010), (48, 0x8d0a0010), (132, 0xad090010),
                      (144, 0xad2c0000), (232, 0x8d2b0000)):
        assert struct.unpack_from('>I', code, off)[0] == word
    data = b''.join(cases(Sp(code)))
    (out/'receipts.bin').write_bytes(data)
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    for r in include_bytes!("receipts.bin").chunks_exact(16) {
        assert_eq!(clean_sp_valid(r), r == 1u128.wrapping_shl(96).to_be_bytes());
        assert!(!clean_sp_valid(&r[..15]));
    }
}
""")
    subprocess.check_call(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    subprocess.check_call([out/'model'])
    print(len(data)//16, 'SP receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
