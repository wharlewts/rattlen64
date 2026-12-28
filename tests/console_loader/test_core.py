"""A6 CP0 and primary cache component tests, no device access."""
from pathlib import Path
import os
import struct
import subprocess
import sys

from test_tlb import TlbMachine, BUFFER, MODEL, ATTRIBUTES

BASE = 0x80200000
REGS = (12, 13, 11, 18, 19, 10, 5, 6, 28)
CLEAN = (0x34000000, 0, 0, 0, 0, 0x80000000, 0, 0, 0)
DIRTY = (0x14000000, 0x300, 1, 8, 1, 0x6000, 0x6000, 1, 0x6000)


class CoreMachine(TlbMachine):
    def __init__(self, code):
        super().__init__(code)
        self.tags = [0] * 1024
        self.pending = {}

    def write(self, addr, value):
        if BASE <= self.store_address < BASE + 8192:
            assert addr == self.store_address
            assert addr % 16 == 0
            slot = (addr - BASE) // 16
            self.pending[slot] = (addr, value)
            self.tags[2 * slot] = (addr & 0x1ffff000) >> 4 | 0xc0
        else:
            super().write(addr, value)

    def step(self):
        word = self.mem[self.pc]
        if word >> 26 == 43:
            # Preserve the original segment before Machine folds KSEG1.
            imm = ((word & 65535) ^ 32768) - 32768
            self.store_address = (self.r[word >> 21 & 31] + imm) & 0xffffffff
        if word >> 26 != 47:
            return super().step()
        assert self.branch is None and word & 65535 == 0
        addr = self.r[word >> 21 & 31]
        op = word >> 16 & 31
        data = op & 1
        index = (addr // (16 if data else 32)) % 512
        slot = index * 2 + (1 - data)
        if op == 20:
            assert BASE + 16384 <= addr < BASE + 32768
            self.tags[slot] = (addr & 0x1ffff000) >> 4 | 0x80
        elif op in (4, 5):
            self.cp[28] = self.tags[slot]
        elif op in (0, 1):
            if data and index in self.pending:
                dest, value = self.pending.pop(index)
                self.mem[dest] = value
            self.tags[slot] &= ~0xc0
        else:
            raise AssertionError(op)
        self.pc += 4

    def execute(self, offset, size=0, difference=None):
        self.pc, self.branch = offset, None
        self.r[31] = 0x1000
        self.r[4] = BUFFER + 0x20000000
        self.load(BUFFER, b'\xff' * size)
        for _ in range(12000):
            self.step()
            if self.pc == 0x1000:
                assert self.r[4] == BUFFER + 0x20000000 + size
                if difference is not None:
                    assert self.r[2] == difference
                return b''.join(self.mem[BUFFER+i].to_bytes(4, 'big')
                                for i in range(0, size, 4))
        raise TimeoutError(offset)


def cp_cases(m):
    m.execute(0)
    assert tuple(m.cp[i] for i in REGS) == DIRTY
    dirty = m.execute(0x7c, 36)
    assert m.r[2] and dirty == struct.pack('>9I', *DIRTY)
    yield dirty, False
    m.execute(0x44)
    clean = m.execute(0x7c, 36, 0)
    assert clean == struct.pack('>9I', *CLEAN)
    yield clean, True
    for i, reg in enumerate(REGS):
        m.cp[reg] = DIRTY[i]
        yield m.execute(0x7c, 36, CLEAN[i] ^ DIRTY[i]), False
        m.cp[reg] = CLEAN[i]
    m.cp[13] = 0x80000028
    yield m.execute(0x7c, 36, 0), True
    for bit in range(8, 16):
        m.cp[13] = 1 << bit
        yield m.execute(0x7c, 36, 1 << bit), False


def cache_cases(m):
    m.execute(0x150)
    assert len(m.pending) == 512 and BASE not in m.mem
    dirty = m.execute(0x1b4, 4096, 0xc0)
    expected = [(0x20000 + (i // 256) * 256, 0x20400 + (i // 128) * 256)
                for i in range(512)]
    assert dirty == b"".join(struct.pack(">II", d | 192, i | 128) for d, i in expected)
    yield dirty, False
    m.execute(0x180)
    assert not m.pending
    assert all(m.mem[a] == a for a in range(BASE, BASE + 8192, 16))
    clean = m.execute(0x1b4, 4096, 0)
    assert clean == b"".join(struct.pack(">II", d, i) for d, i in expected)
    yield clean, True
    for slot in (0, 1, 510, 511, 1022, 1023):
        for state in (0x40, 0x80, 0xc0):
            m.tags[slot] |= state
            yield m.execute(0x1b4, 4096, state), False
            assert m.cp[28] == 0
            m.tags[slot] &= ~state


def writeback_cases(m):
    lines = range(BASE, BASE + 8192, 16)
    m.mem.update((addr, addr) for addr in lines)
    m.execute(0x180)
    for index in (0, 255, 511):
        addr = lines[index]
        m.mem[addr] = addr
        m.drop = addr
        m.execute(0x22c, difference=addr)
        m.drop = None
        m.execute(0x22c, difference=0)
        assert not m.pending and all(m.mem[a] == 0 for a in lines)
        m.execute(0x150)
        m.pending.pop(index)
        m.execute(0x180)
        m.execute(0x254, difference=addr)
    m.execute(0x22c, difference=0)
    m.execute(0x150)
    m.execute(0x254, difference=0x80201ff0)
    m.execute(0x180)
    m.execute(0x254, difference=0)


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    run = subprocess.check_call
    source = Path(__file__).with_name('clean_core.S')
    run(['mips-linux-gnu-as', '-march=vr4300', '-32', '-EB', source, '-o', out/'core.o'])
    run(['mips-linux-gnu-objcopy', '-O', 'binary', '-j', '.resident', out/'core.o', out/'core.bin'])
    code = (out/'core.bin').read_bytes()
    words = [w for w, in struct.iter_unpack('>I', code)]
    assert [w for w in words if w >> 26 == 47] == [
        0xbd340000, 0xbd010000, 0xbd200000, 0xbd050000, 0xbd240000]
    assert [w for w in words if w >> 21 == 0x200] == [
        0x40080000 | reg << 11 for reg in REGS] + [0x400be000] * 2
    m = CoreMachine(code)
    writeback_cases(CoreMachine(code))
    cp, cp_ok = zip(*cp_cases(m))
    cache, cache_ok = zip(*cache_cases(m))
    (out/'cp.bin').write_bytes(b''.join(cp))
    (out/'cache.bin').write_bytes(b''.join(cache))
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    let cp = include_bytes!("cp.bin");
    let cache = include_bytes!("cache.bin");
    for r in cp.chunks_exact(36) { println!("{}", clean_cp0_valid(r) as u8); }
    for r in cache.chunks_exact(4096) { println!("{}", clean_cache_valid(r) as u8); }
    for n in [35, 37] { assert!(!clean_cp0_valid(&cp[36..36+n])); }
    for n in [4095, 4097] { assert!(!clean_cache_valid(&cache[4096..4096+n])); }
}
""")
    run(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    actual = subprocess.check_output([out/'model']).splitlines()
    assert actual == [b'1' if good else b'0' for good in cp_ok + cache_ok]
    print(len(cp), 'CP0 and', len(cache), 'cache receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
