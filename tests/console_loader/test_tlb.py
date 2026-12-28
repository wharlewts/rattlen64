"""Offline A6 component test. Run with -B and a new private output directory."""
from pathlib import Path
import struct
import subprocess
import sys
import os

from simulate import Machine
from tools.console_loader.test_model import MODEL, ATTRIBUTES

BUFFER = 0x80720000
FIELDS = (10, 5, 2, 3)


class TlbMachine(Machine):
    def __init__(self, code):
        self.mem = {}
        self.cp = {}
        self.tlb = {}
        self.r = [0] * 32
        self.drop = None
        self.load(0, code)

    def step(self):
        word = self.mem[self.pc]
        if word == 0x42000002:
            self.tlb[self.cp[0]] = [self.cp[f] for f in FIELDS]
        elif word == 0x42000001:
            self.cp.update(zip(FIELDS, self.tlb[self.cp[0]]))
        elif word & 0xffe007ff == 0x40800000:
            self.cp[word >> 11 & 31] = self.r[word >> 16 & 31]
        else:
            return super().step()
        assert self.branch is None
        self.pc += 4

    def call(self, offset):
        self.pc, self.branch = offset, None
        self.r[31] = 0x1000
        self.r[4] = BUFFER
        self.load(BUFFER, b'\xff' * 512)
        for _ in range(1200):
            self.step()
            if self.pc == 0x1000:
                return self.r[2]
        raise TimeoutError(offset)

    def inspect(self, difference):
        assert self.call(0x58) == difference
        assert self.cp == {0: 0, 10: 0x80000000, 2: 0, 3: 0, 5: 0}
        assert self.r[4] == BUFFER + 512
        return struct.pack('>128I', *(self.mem[BUFFER + i] for i in range(0, 512, 4)))


def cases(m):
    m.call(0)
    assert len(m.tlb) == 32
    dirty = m.inspect(0x60000000)
    assert dirty == b''.join(struct.pack('>I12x', 0x40000000 + i * 8192) for i in range(32))
    yield dirty, False
    m.call(8)
    clean = m.inspect(0)
    assert clean == b''.join(struct.pack('>I12x', 0x20000000 + i * 8192) for i in range(32))
    yield clean, True
    for index in range(32):
        for field, mask in enumerate((8192, 0x6000, 2, 2)):
            m.tlb[index][field] ^= mask
            yield m.inspect(mask), False
            m.tlb[index][field] ^= mask


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    source = Path(__file__).with_name('clean_tlb.S')
    run = subprocess.check_call
    run(['mips-linux-gnu-as', '-march=vr4300', '-32', '-EB', source, '-o', out/'tlb.o'])
    run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.resident', out/'tlb.o', out/'tlb.bin'])
    code = (out/'tlb.bin').read_bytes()
    assert code[0x34:0x38] == bytes.fromhex('42000002')
    assert code[0x78:0x7c] == bytes.fromhex('42000001')
    assert code[0x88:0x98] == bytes.fromhex('400b5000 400c2800 400d1000 400e1800')
    records, expected = zip(*cases(TlbMachine(code)))
    (out/'receipts.bin').write_bytes(b''.join(records))
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    let bytes = include_bytes!("receipts.bin");
    for record in bytes.chunks_exact(512) {
        println!("{}", clean_tlb_valid(record) as u8);
    }
    assert!(!clean_tlb_valid(&bytes[512..1023]));
    assert!(!clean_tlb_valid(&bytes[512..1025]));
}
""")
    run(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    actual = subprocess.check_output([out/'model']).splitlines()
    assert actual == [b'1' if good else b'0' for good in expected]
    print('TLB low words: skipped, clean, 128 field mutations passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
