"""CPU SP launcher test with scripted BREAK and Rust-subset DMEM snapshots."""
import os
from pathlib import Path
import sys

from test_cop import assemble
from test_sp import BASE, BUFFER, PC, STATUS, TlbMachine
import test_vector

SOURCE = 0x80701000


class Launch(TlbMachine):
    def write(self, addr, value):
        assert self.mem[STATUS] in (1, 3)
        self.writes += 1
        if addr == STATUS:
            assert value == 5 and self.mem[PC] == 0
            assert self.read(BASE, 784) == bytes([255])*784
            assert self.read(BASE+4096, self.size) == self.image
            self.mem[STATUS] = 0
            self.started = True
        else:
            assert (addr == PC or BASE <= addr < BASE+784
                    or BASE+4096 <= addr < BASE+4096+self.size
                    or BUFFER <= addr < BUFFER+576)
            super().write(addr, value)

    def read(self, addr, size):
        return b''.join(self.mem[addr+i].to_bytes(4, 'big') for i in range(0, size, 4))

    def run(self, image, result=0, receipt=b'', status=1, release=1, delta=0, done=3):
        self.image, self.size = image, len(image)
        self.load(SOURCE, image)
        self.load(BASE, bytes(8192))
        self.load(BUFFER, b'\xaa'*576)
        self.mem[STATUS], self.mem[PC] = status, 4
        self.pc, self.branch = 0, None
        self.r[31] = 4096
        self.r[4:7] = [BUFFER+0x20000000, SOURCE+0x20000000, self.size]
        self.started, self.writes, polls = False, 0, 0
        for _ in range(400000):
            if self.pc == 0xd0:
                assert self.started
                polls += 1
                if polls == release:
                    self.mem[STATUS], self.mem[PC] = done, self.size+delta
                    self.load(BASE, receipt)
            self.step()
            if self.pc == 4096:
                assert self.r[2] == result
                if result != 1:
                    assert self.started and polls == release
                    assert self.r[4] == BUFFER+0x20000000+len(receipt)
                    assert self.read(BUFFER, len(receipt)) == receipt
                return polls
        raise TimeoutError()


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    test_vector.check(out/'rsp')
    os.environ['TMPDIR'] = str(out.resolve())
    images = (out/'rsp/vector.bin').read_bytes()
    records = (out/'rsp/receipts.bin').read_bytes()
    dirty, clean, inspect = images[:168], images[168:324], images[324:]
    m = Launch(assemble(out, 'launch'))
    for addr, word in ((0xac, 0xad200000), (0xc0, 0xad0a0010),
                       (0xd0, 0x8d0c0010), (0xf0, 0x8d2a0000)):
        assert m.mem[addr] == word
    m.run(dirty)
    m.run(clean, status=3, release=65536)
    m.run(inspect, 2, records[:576], status=3)
    m.run(inspect, 0, records[576:1152], status=3)
    for bit in set(range(16)) - {1}:
        m.run(clean, 1, status=1 ^ (1 << bit))
        assert not m.writes
    for size in (0, 152, 160, 176, 4100):
        m.run(bytes(size), 1)
        assert not m.writes
    for addr in (BASE, BASE+780, BASE+4096, BASE+4096+168, PC):
        m.drop = addr
        assert m.run(inspect, 1) == 0 and not m.started
    for addr in (BUFFER, BUFFER+572):
        m.drop = addr
        assert m.run(inspect, 1, records[576:1152]) == 1
    m.drop = None
    assert m.run(clean, 1, delta=-4) == 1
    for done in (0, 1, 2, 7):
        assert m.run(clean, 1, done=done) == 65536
    print('SP launcher image, receipt, status, PC and timeout checks passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
