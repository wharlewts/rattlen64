"""Exercise linked A1 instructions from probe_main. No timing or cache model."""
import json
import struct
from pathlib import Path
import subprocess
import sys
from zlib import crc32

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from tools.console_loader import a1, a2, job

CART = 0xb0000000
SC = 0xbfff0000
SID = 0xf2345678
NONCE = 0x9876543210abcdef


class Machine:
    def __init__(self, out, ram=0x800000):
        gate = json.loads((out / 'build.json').read_text()).get('gate', 'a1')
        nm = subprocess.check_output(['mips-linux-gnu-nm', out / f'{gate}.elf'], text=True)
        self.sym = {name: int(value, 16) for value, _, name in
                    (line.split() for line in nm.splitlines() if len(line.split()) == 3)}
        self.pc = self.sym['probe_main']
        self.branch = None
        self.r = [0] * 32
        self.r[4:7] = [0x34000000, 1, ram]
        self.mem = {0xa4600010: 0, SC: 0}
        self.messages = []
        self.writes = []
        self.keys = []
        self.calls = 0
        self.cp = {12: 0x34000000, 8: 0}
        self.snapshot = None
        self.drop = None
        self.load(job.ENTRY, (out / f'{gate}.bin').read_bytes())
        self.load(CART + a1.CHALLENGE, a1.challenge(SID, NONCE))

    def load(self, addr, data):
        assert len(data) % 4 == 0
        for i in range(0, len(data), 4):
            self.mem[addr + i] = int.from_bytes(data[i:i+4], 'big')

    def record(self, offset, size=40):
        return b''.join(self.mem[CART + offset + i].to_bytes(4, 'big')
                        for i in range(0, size, 4))

    def write(self, addr, value):
        if addr == SC + 16:
            self.keys.append(value)
            if self.keys == [0, 0x5f554e4c, 0x4f434b5f]:
                self.mem[SC + 12] = 0x53437632
        elif addr == SC + 20:
            assert value == 1 << 28
            self.mem[SC] = 0
        elif addr == SC + 24:
            self.messages.append(value)
        elif addr != self.drop:
            if addr >= CART:
                self.writes.append((addr - CART, value))
            self.mem[addr] = value

    def step(self):
        pc = self.pc
        w = self.mem[pc]
        op, fn = w >> 26, w & 63
        t, d, sh = (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31
        r = self.r
        a, b = r[(w >> 21) & 31], r[t]
        u = w & 65535
        i = (u ^ 32768) - 32768
        self.pc, self.branch = self.branch or pc + 4, None
        faults = {0x8c020001: 4, 0x8c020000: 2, 0x3d: 10}
        if pc == job.ENTRY and w in faults:
            code = faults[w]
            assert self.cp[12] == 0x34000000
            self.snapshot = tuple(self.r)
            self.cp.update({12: 0x34000002, 13: code << 2, 14: pc})
            if code != 10:
                self.cp[8] = w & 1
            self.pc = 0x80000000 if code == 2 else 0x80000180
        elif w == 0x42000018:
            self.pc = self.cp[14]
            self.cp[12] &= ~2
        elif op == 16 and w >> 21 & 31 == 0:
            r[t] = self.cp[d]
        elif w == 0x409b7000:
            self.cp[14] = b
        elif w == 0x445bf800:
            r[t] = 0x1000000
        elif op == 63:
            assert (a + i) % 8 == 0
            self.write(a + i, job.U32 if b >> 31 else 0)
            self.write(a + i + 4, b)
        elif op == 0:
            if fn == 8:
                self.branch = a
            elif fn != 15:
                r[d] = {0: b << sh, 2: b >> sh, 33: a + b, 35: a - b,
                        16: 123, 18: 456, 43: int(a < b), 36: a & b, 37: a | b, 38: a ^ b, 39: ~(a | b)}[fn] & job.U32
        elif op in (2, 3):
            self.branch = (pc & 0xf0000000) | ((w & 0x3ffffff) << 2)
            if op == 3:
                r[31] = pc + 8
                self.calls += self.branch == job.ENTRY
        elif op in (4, 5):
            if (a == b) == (op == 4):
                self.branch = pc + 4 + 4 * i
        elif op in (9, 11, 12, 13, 15):
            r[t] = {9: a + i, 11: int(a < (i & job.U32)), 12: a & u,
                    13: a | u, 15: u << 16}[op] & job.U32
        elif op in (35, 36, 43):
            addr = (a + i) & job.U32
            if 0xa0000000 <= addr < 0xa0800000:
                addr -= 0x20000000
            if op == 36:
                r[t] = self.mem[addr & ~3] >> (24 - 8 * (addr & 3)) & 255
            else:
                assert addr % 4 == 0
                if op == 35:
                    r[t] = self.mem[addr]
                else:
                    self.write(addr, b)
        elif op != 47:
            raise ValueError(hex(pc), hex(w))
        r[0] = 0

    def until(self, label='poll'):
        for _ in range(250000):
            self.step()
            if self.pc == self.sym[label]:
                return
        raise TimeoutError(hex(self.pc), label)

    def run(self, task, label='poll', descriptor=None, payload=None):
        self.load(CART + job.DESC, descriptor or task.descriptor())
        self.load(CART + job.PAYLOAD, payload or task.payload)
        self.mem[SC] = 1 << 23
        self.mem[SC + 24] = job.aux(job.RUN, task.seq)
        self.messages.clear()
        self.writes.clear()
        self.until(label)
        assert self.mem[SC] == 0


def check(out):
    small = Machine(out, 0x400000)
    small.until('probe_exc_handler')
    assert not small.messages and not small.writes
    m = Machine(out)
    m.until()
    code = json.loads((out / 'build.json').read_text())['resident_crc32']
    assert m.messages == [job.aux(job.HELLO, 0)]
    assert a1.verify_hello(m.record(job.STATUS), SID, NONCE, code) == 0x34000000
    first, second = [a1.empty_job(SID, n, NONCE + n) for n in (1, 2)]
    for task, changes in [(second, {}), (first, dict(payload=bytes(8))),
                          (first, dict(descriptor=bytes(80)))]:
        m.run(task, **changes)
        assert m.messages == [job.aux(job.REJECT, task.seq)]
        assert not m.calls and not m.writes
    for task in (first, second):
        m.run(task)
        assert m.messages == [job.aux(k, task.seq) for k in (job.ACCEPT, job.DONE)]
        raw = job.Result(b'').encode(task)
        assert m.record(job.RESULTS) == raw
        assert m.record(job.STATUS) == job.completion(task.descriptor(), raw)
        running = b'RUN1' + raw[4:-4]
        assert m.record(job.BLACK_BOX) == running + crc32(running).to_bytes(4, 'big')
        assert [a for a, _ in m.writes] == [
            base + i for base in (job.BLACK_BOX, job.RESULTS, job.STATUS)
            for i in (0, *range(4, 40, 4), 0)]
        m.run(task)
        assert m.messages == [job.aux(job.DONE, task.seq)]
        assert m.calls == task.seq and not m.writes
    m.run(a1.empty_job(SID, 2, NONCE))
    assert m.messages == [job.aux(job.REJECT, 2)] and m.calls == 2
    # Changing the CRC routine before descriptor validation corrupts JOB1
    # verification itself. Expect REJECT, never a completed observation.
    m.mem[m.sym['_end'] - 4] ^= 1  # nor -> xor in the return delay slot
    m.run(a1.empty_job(SID, 3, NONCE))
    assert m.messages == [job.aux(job.REJECT, 3)] and not m.writes and m.calls == 2
    for damaged in (False, True):
        m = Machine(out)
        m.until()
        boot = m.record(job.STATUS)
        if damaged:
            m.mem[m.sym['_begin']] ^= 1
        else:
            m.drop = CART + job.RESULTS
            m.mem[m.drop] = 42
        m.run(first, 'stop')
        assert m.messages == [job.aux(job.ACCEPT, 1)] and m.record(job.STATUS) == boot
        if damaged:
            assert m.record(job.RESULTS) == job.Result(b'').encode(first)
    print('A1 linked instruction checks passed')


class LinkedCart(Machine):
    def mem_write(self, offset, data):
        self.load(CART + offset, data)

    def mem_read(self, offset, length):
        return self.record(offset, length)

    def config_get(self, ident):
        assert ident == 1
        return 4

    def recv_aux(self, timeout):
        return self.messages.pop(0) if self.messages else None

    def aux_write(self, word):
        assert word == job.aux(job.RUN, 1)
        self.mem[SC] = 1 << 23
        self.mem[SC + 24] = word
        self.until()


def check_campaign(out):
    from contextlib import closing
    from tempfile import TemporaryDirectory
    from tools.console_loader import campaign
    from tools.console_loader.evidence import Journal
    code = json.loads((out / 'build.json').read_text())['resident_crc32']
    for number, cause in enumerate((4, None, 10, None, 2, None), 2):
        meta = dict(boot_nonce=NONCE + number * 2, job_nonce=NONCE + number * 2 + 1,
                    reset_number=number, resident_crc32=code, cause=cause)
        cart = LinkedCart(out)
        with TemporaryDirectory(dir=out.parent) as root:
            with closing(Journal(root, meta)) as journal:
                campaign.run_a2(cart, journal, cart.until, lambda: None)
            with closing(Journal(root, meta)) as journal:
                report = campaign.audit_a2(journal)
                assert report['terminal_aux'] and report['hello_aux']
                assert cart.calls == 1 and not cart.messages
    print('A2 linked campaign checks passed')


def check_faults(out):
    for code in a2.WORDS:
        m = Machine(out)
        m.until()
        task = a2.fault_job(SID, 1, NONCE + 1, code)
        other = a2.fault_job(SID, 1, NONCE + 1, 4 if code != 4 else 2)
        from dataclasses import replace
        m.run(replace(task, payload=other.payload))
        assert m.messages == [job.aux(job.REJECT, 1)] and not m.calls
        m.run(task)
        assert m.messages == [job.aux(k, 1) for k in (job.ACCEPT, job.FAULT)]
        frame = m.record(a2.FRAME, a2.SIZE)
        assert a2.verify_frame(frame, task)['fcsr'] == 0x1000000
        regs = struct.unpack_from('>34q', frame, 40)
        assert regs == tuple((x ^ 2**31) - 2**31 for x in m.snapshot) + (123, 456)
        assert m.cp[12] == 0x34000000
        raw = job.Result(b'', job.FAULT, code).encode(task)
        assert m.record(job.RESULTS) == raw
        assert m.record(job.STATUS) == job.completion(task.descriptor(), raw)
        m.run(task)
        assert m.messages == [job.aux(job.FAULT, 1)] and m.calls == 1 and not m.writes
        follow = a1.empty_job(SID, 2, NONCE + 2)
        m.run(follow)
        assert m.messages == [job.aux(k, 2) for k in (job.ACCEPT, job.DONE)]
        assert m.record(job.RESULTS) == job.Result(b'').encode(follow)
    print('A2 linked instruction checks passed')


class HangingCart(LinkedCart):
    def aux_write(self, word):
        assert word == job.aux(job.RUN, 1)
        self.mem[SC] = 1 << 23
        self.mem[SC + 24] = word
        self.sym['entry'] = job.ENTRY
        self.until('entry')
        assert self.cp[12] == 0x34000000 and self.calls == 1
        if 'marker' in self.sym:
            marker = self.sym['marker']
            assert self.mem[marker] == 0x13579bdf and self.r[24] == marker + 0x20000000
            assert self.mem[self.pc] == 0x03e00008 and self.mem[self.pc + 4] == 0xaf000000
            self.step()
            self.step()
            assert self.mem[marker] == 0 and self.pc == self.sym['finish_job']
            self.until('stop')
            return
        for _ in range(512):
            assert self.pc == job.ENTRY
            self.step()
            assert self.pc == job.ENTRY + 4
            self.step()
        assert self.pc == job.ENTRY


def check_hang(out):
    from contextlib import closing
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    from tools.console_loader import a3, campaign
    from tools.console_loader.evidence import Journal
    from tools.console_loader.session import NoData
    code = json.loads((out / 'build.json').read_text())['resident_crc32']
    cart = HangingCart(out)
    cart.mem_write(job.BLACK_BOX, bytes(range(256)) * 8)
    cart.mem_write(job.RESULTS, bytes(40))
    meta = dict(boot_nonce=NONCE, job_nonce=NONCE + 1, reset_number=8, resident_crc32=code)
    if 'marker' in cart.sym:
        build = json.loads((out / 'build.json').read_text())
        meta.update(gate='A5', damaged_crc32=build['damaged_crc32'])
        for raw in ('03e00008 af010000', '00000000 af000000'):
            bad = Machine(out)
            bad.until()
            bad.run(job.Job(SID, 1, bytes.fromhex(raw), nonce=NONCE + 1,
                            job_class='X', clean_profile=0, result_max=0))
            assert not bad.calls and bad.messages == [job.aux(job.REJECT, 1)]
    with TemporaryDirectory(dir=out.parent) as root:
        folder = Path(root) / 'hang'
        with closing(Journal(folder, meta)) as journal:
            with patch.object(campaign, 'monotonic_ns', side_effect=[0, 1, 2, 3, 4, 5, 3000000003]):
                a3.run(cart, journal, cart.until, lambda: None)
        with closing(Journal(folder, meta)) as journal:
            assert a3.audit(journal)['outcome'] == 'no data'
            assert not (folder / '1/seal.json').exists()
        box = cart.mem_read(job.BLACK_BOX, a3.SIZE)
        for damaged in (True, False):
            after = LinkedCart(out)
            after.mem_write(job.BLACK_BOX, box[:-1] + bytes([box[-1] ^ damaged]))
            follow = dict(meta, boot_nonce=NONCE + 2, job_nonce=NONCE + 3, reset_number=9, cause=None)
            path = Path(root) / str(damaged)
            with closing(Journal(path, follow)) as journal:
                try:
                    a3.recover(after, journal, after.until, lambda: None, box)
                except NoData:
                    assert damaged and not after.calls and not journal.seq
                    continue
                assert not damaged and after.calls == 1
            with closing(Journal(path, follow)) as journal:
                assert campaign.audit_a2(journal)['terminal_aux']
    print('A5 linked' if 'marker' in cart.sym else 'A3/A4 linked', 'synthetic deadline and retention checks passed')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('assertions required')
    out = Path(sys.argv[1])
    gate = json.loads((out / 'build.json').read_text()).get('gate')
    if gate in ('a3', 'a5'):
        check_hang(out)
    elif gate == 'a2':
        check_faults(out)
        check_campaign(out)
    else:
        check(out)
