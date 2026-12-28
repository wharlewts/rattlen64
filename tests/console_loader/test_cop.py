"""A6 raw register transfer simulation. No floating point operations."""
import os
from pathlib import Path
import struct
import subprocess
import sys

from test_core import CoreMachine, MODEL, ATTRIBUTES


class CopMachine(CoreMachine):
    def __init__(self, code):
        super().__init__(code)
        self.cp[12] = 0x34000000
        self.fields = [0] * 34

    def step(self):
        w = self.mem[self.pc]
        op, rt, rd = w >> 26, w >> 16 & 31, w >> 11 & 31
        if op not in (17, 18, 61, 63):
            return super().step()
        assert self.branch is None and self.cp[12] == 0x74000000
        if op in (61, 63):
            addr = self.r[4] + (w & 65535) - 0x20000000
            value = self.fields[rt] if op == 61 else self.r[rt]
            self.write(addr, value >> 32)
            self.write(addr + 4, value & 0xffffffff)
        elif w >> 21 in (0x225, 0x245):
            v = self.r[rt]
            self.fields[rd if op == 17 else 32] = v | (0xffffffff00000000 if v >> 31 else 0)
        elif w in (0x44c9f800, 0x44c0f800):
            self.fields[33] = self.r[rt]
        elif w in (0x48284800, 0x4449f800):
            self.r[rt] = self.fields[32 if op == 18 else 33]
        else:
            raise AssertionError(hex(w))
        self.pc += 4

    def inspect(self, difference):
        receipt = self.execute(0x210, 272, difference)
        assert self.cp[12] == 0x34000000
        assert receipt == struct.pack('>33QI4x', *self.fields)
        return receipt


def cases(m):
    m.execute(0)
    assert m.cp[12] == 0x34000000
    assert m.fields == [(1 << 64) + i for i in range(-32, 0)] + [(1 << 64) - 33, 1]
    yield m.inspect(0xffffffff)
    m.execute(0x148)
    assert m.cp[12] == 0x34000000 and not any(m.fields)
    yield m.inspect(0)
    for i in range(34):
        for shift in ([0] if i == 33 else [0, 63]):
            m.fields[i] = 1 << shift
            yield m.inspect(1 << (shift % 32))
            m.fields[i] = 0


class LinkMachine(CoreMachine):
    def step(self):
        w = self.mem[self.pc]
        addr = self.r[5]
        if w == 0xc0a80000:
            self.link = addr
            self.r[8] = self.mem[addr]
        elif w == 0xe0a90000:
            if self.link == addr:
                self.write(addr, self.r[9])
            self.r[9] = int(self.link == addr)
        elif w >> 26 == 14:
            self.r[w >> 16 & 31] = self.r[w >> 21 & 31] ^ (w & 65535)
        else:
            if w == 0x42000018:
                assert self.cp[12] == 0x34000002
                if not self.broken:
                    self.link = None
            return super().step()
        assert self.branch is None
        self.pc += 4


def link_cases(m):
    m.r[5] = 0x80500000
    m.cp[12] = 0x34000000
    for skip, m.broken in [(True, False), (False, False), (False, True)]:
        m.execute(0)
        assert m.link == m.r[5]
        if not skip:
            m.execute(0x18)
        assert m.cp[12] == 0x34000000
        live = skip or m.broken
        receipt = m.execute(0x40, 12, 0x444d if live else 0)
        assert receipt == struct.pack('>III', 0x1234, live, 0x5678 if live else 0x1234)
        yield receipt


def assemble(out, name):
    source = Path(__file__).with_name('clean_' + name + '.S')
    obj = out / (name + '.o')
    binary = out / (name + '.bin')
    subprocess.check_call(['mips-linux-gnu-as', '-march=vr4300', '-32', '-EB', source, '-o', obj])
    subprocess.check_call(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.resident', obj, binary])
    return binary.read_bytes()


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    run = subprocess.check_call
    code = assemble(out, 'link')
    assert struct.unpack_from('>I', code, 0xc)[0] == 0xc0a80000
    assert struct.unpack_from('>2I', code, 0x20) == (0x409f7000, 0x40896000)
    assert struct.unpack_from('>I', code, 0x38)[0] == 0x42000018
    assert struct.unpack_from('>I', code, 0x44)[0] == 0xe0a90000
    (out/'link_cases.bin').write_bytes(b''.join(link_cases(LinkMachine(code))))
    code = assemble(out, 'cop')
    words = [w for w, in struct.iter_unpack('>I', code)]
    assert [w for w in words if w >> 26 == 18] == [0x48a84800, 0x48a04800, 0x48284800]
    assert [w for w in words if w >> 21 == 0x225] == [
        base | i << 11 for base in (0x44a80000, 0x44a00000) for i in range(32)]
    assert [w for w in words if w >> 26 in (61, 63)] == [
        0xfc880100] + [0xf4800000 | i << 16 | i * 8 for i in range(32)]
    receipts = list(cases(CopMachine(code)))
    (out/'receipts.bin').write_bytes(b''.join(receipts))
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    let links = include_bytes!("link_cases.bin");
    for (i, r) in links.chunks_exact(12).enumerate() {
        assert_eq!(clean_link_valid(r), i == 1);
    }
    for i in 0..12 {
        let mut r = links[12..24].to_vec();
        r[i] ^= 1;
        assert!(!clean_link_valid(&r));
    }
    let data = include_bytes!("receipts.bin");
    for (i, r) in data.chunks_exact(272).enumerate() {
        assert_eq!(clean_cop_valid(r), i == 1);
    }
    for n in [271, 273] { assert!(!clean_cop_valid(&data[272..272+n])); }
    let mut bad = [0u8; 272];
    bad[271] = 1;
    assert!(!clean_cop_valid(&bad));
}
""")
    run(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    run([out/'model'])
    print(len(receipts), 'COP1/COP2 and 3 LL/SC receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
