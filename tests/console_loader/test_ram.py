"""A6 payload RAM, synthetic direct aliases."""
import os
from pathlib import Path
import struct
import subprocess
import sys

from test_cop import assemble, MODEL, ATTRIBUTES
from test_tlb import BUFFER, TlbMachine

START = 0x80000400
MAX = 0x3ffc00
MASK = 0xffffffff


class Ram(TlbMachine):
    def call(self, pc, size, expected):
        self.pc, self.branch = pc, None
        self.r[31], self.r[4], self.r[5] = 4096, BUFFER + 0x20000000, size
        for _ in range(40 + 7 * min(size // 4, MAX // 4)):
            self.step()
            if self.pc == 4096:
                assert self.r[2] == expected
                receipt = pc == 16 and 0 < size <= MAX and not size % 4
                assert self.r[4] == BUFFER + 0x20000000 + 12 * receipt
                if receipt:
                    raw = struct.pack('>3I', *(self.mem[BUFFER+i] for i in (0, 4, 8)))
                    assert raw == struct.pack('>3I', size, 0xa0000400 + size, expected)
                    return raw
                return
        raise TimeoutError(pc)


def cases(code, size):
    m = Ram(code)
    addresses = range(START, START + size, 4)
    m.call(0, size, 0)
    assert all(m.mem[a] == (a + 0x20000000) ^ MASK for a in addresses)
    yield m.call(16, size, MASK)
    m.call(8, size, 0)
    assert all(m.mem[a] == a + 0x20000000 for a in addresses)
    yield m.call(16, size, 0)
    assert len(m.mem) == len(code)//4 + size//4 + 3
    if size <= 4096:
        for a in (addresses[0], addresses[len(addresses)//2], addresses[-1]):
            m.mem[a] ^= 0x80000001
            m.drop = a
            m.call(8, size, 0)
            yield m.call(16, size, 0x80000001)
            m.mem[a] ^= 0x80000001


def check(out):
    out.mkdir()
    os.environ['TMPDIR'] = str(out.resolve())
    code = assemble(out, 'ram')
    m = Ram(code)
    for size in (0, 1, 2, 3, MAX-1, MAX+4, 0x80000000, MASK):
        for pc in (0, 8, 16):
            m.call(pc, size, MASK)
            assert m.mem == Ram(code).mem
    data = b''.join(r for size in (4, 4096, MAX) for r in cases(code, size))
    (out/'receipts.bin').write_bytes(data)
    model = MODEL.read_text()
    assert model.startswith(ATTRIBUTES)
    (out/'model.rs').write_text(model[len(ATTRIBUTES):] + """
fn main() {
    let data = include_bytes!("receipts.bin");
    for (i, r) in data.chunks_exact(12).enumerate() {
        let n = [4,4096,0x3ffc00][i / 5];
        assert_eq!(clean_ram_valid(r, n), i % 5 == 1);
        assert!(!clean_ram_valid(r, n + 4));
        assert!(!clean_ram_valid(&r[..11], n));
        if i % 5 == 1 {
            for j in 0..12 {
                let mut bad = r.to_vec();
                bad[j] ^= 1;
                assert!(!clean_ram_valid(&bad, n));
            }
        }
    }
}
""")
    subprocess.check_call(['rustc', '--edition=2021', out/'model.rs', '-o', out/'model'])
    subprocess.check_call([out/'model'])
    print(len(data)//12, 'RAM receipts passed')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
