"""A6 synthetic MI sources, idle gates and timing registers."""
import os
from pathlib import Path
import struct
import subprocess
import sys

from test_cop import assemble, MODEL, ATTRIBUTES
from test_tlb import BUFFER, TlbMachine

MI, VI, AI, PI, SI = (0xa4000000 + (i << 20) for i in (3, 4, 5, 6, 8))
REGS = [MI+12, PI+16, SI+24, AI+12, VI, VI+12, *range(PI+20, PI+52, 4), MI+8]
TARGET = [0, 0, 0, 0, 0, 1023, 64, 18, 7, 3, 255, 255, 15, 3, 0]
MASKS = [63, 15, 0x100b, 0xc0000000, 3, 1023, 255, 255, 15, 3, 255, 255, 15, 3, 63]
ACK = {MI: (2048, 32), VI+16: (0, 8), PI+16: (2, 16), SI+24: (0, 2), AI+12: (0, 4)}


class Io(TlbMachine):
    def __init__(self, code):
        super().__init__(code)
        self.mem.update(zip(REGS, TARGET))
        self.writes = []
        self.release = None

    def write(self, addr, value):
        if BUFFER <= addr < BUFFER + 60:
            return super().write(addr, value)
        self.writes.append((addr, value))
        if addr == self.drop:
            return
        if addr in ACK:
            command, source = ACK[addr]
            assert command == value
            self.mem[MI+8] &= ~source
            if addr in (PI+16, SI+24):
                self.mem[addr] &= ~(8 if addr == PI+16 else 4096)
        elif addr == MI+12:
            self.mem[addr] = {0x555: 0, 0xaaa: 63}[value]
        else:
            assert addr in [VI, VI+12, AI+8, *REGS[6:14]]
            self.mem[addr] = value

    def run(self, pc, valid):
        self.pc, self.branch = pc, None
        self.r[31], self.r[4] = 4096, BUFFER + 0x20000000
        polls = 0
        for _ in range(200 + 11 * 65536):
            if self.pc == 52:
                polls += 1
                if polls == self.release:
                    for reg in REGS[1:4]:
                        self.mem[reg] = 0
            self.step()
            if self.pc == 4096:
                assert (self.r[2] == 0) == valid
                assert self.r[4] == BUFFER + 0x20000000 + 60 * (pc == 16)
                return polls
        raise TimeoutError(pc)

    def inspect(self, valid):
        self.run(16, valid)
        words = [self.mem[BUFFER+i] for i in range(0, 60, 4)]
        assert words == [self.mem[r] for r in REGS]
        return struct.pack('>15I', *words), str(int(valid))


def cases(m):
    assert m.run(0, True) == 1
    assert [m.mem[r] for r in (MI+12, PI+20, PI+36, VI+12)] == [63, 65, 65, 65]
    yield m.inspect(False)
    m.mem.update({MI+8: 62, PI+16: 8, SI+24: 4096, VI: 3})
    m.drop = PI+20
    m.run(8, True)
    yield m.inspect(False)
    m.drop = None
    m.run(8, True)
    yield m.inspect(True)
    for reg, mask in zip(REGS, MASKS):
        for bit in range(32):
            if mask & (1 << bit):
                m.mem[reg] ^= 1 << bit
                yield m.inspect(False)
                m.mem[reg] ^= 1 << bit
    for reg, busy in ((PI+16, 1), (SI+24, 2), (AI+12, 0x40000000)):
        m.mem[reg] = busy
        n = len(m.writes)
        m.release = None
        assert m.run(8, False) == 65536 and len(m.writes) == n
        m.release = 65536
        assert m.run(8, True) == 65536
        yield m.inspect(True)


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    code = assemble(out, 'io')
    assert code[52:64] == bytes.fromhex('8d2e0010 8d4f0018 8d78000c')
    records, expected = zip(*cases(Io(code)))
    (out/'receipts.bin').write_bytes(b''.join(records))
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    for r in include_bytes!("receipts.bin").chunks_exact(60) {
        println!("{}", clean_io_valid(r) as u8);
        assert!(!clean_io_valid(&r[..59]));
    }
}
""")
    subprocess.check_call(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    assert subprocess.check_output([out/'model'], text=True).split() == list(expected)
    print(len(records), 'IO receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
