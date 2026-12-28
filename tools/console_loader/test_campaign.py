from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
from unittest import TestCase
from zlib import crc32

from . import a1, campaign as c, job as w
from .evidence import Journal
from .fake_cart import FakeCart


class Fixture(FakeCart):
    def pulse(self):
        self.reset()
        body = b'HEL1' + pack('>I', 1) + self.mem_read(a1.CHALLENGE, 4) + bytes(4)
        body += self.mem_read(a1.CHALLENGE + 4, 8) + pack('>III', 123, 0, 1)
        self.mem_write(w.STATUS, body + pack('>I', crc32(body)))

    def config_get(self, ident):
        return 4

    def aux_write(self, word):
        super().aux_write(word)
        if self.executions:
            self.mem_write(w.BLACK_BOX, c.intent(w.Result(b'').encode(self.executions[-1])))


class CampaignTest(TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.meta = dict(boot_nonce=7, resident_crc32=123, reset_number=2)
        self.journal = Journal(self.root, self.meta)
        self.addCleanup(self.journal.close)

    def test_partial(self):
        cart = Fixture('lost_done', 'lost_accept')
        c.boot(cart, self.journal, 7, cart.pulse)
        c.submit(cart, self.journal, 8)
        self.assertFalse(c.audit_aux(self.root / '1', 1))
        self.journal.replay(1)
        with self.assertRaises(c.NoData):
            c.audit(self.journal)
        with self.assertRaises(c.NoData):
            c.boot(cart, self.journal, 7, cart.pulse)
        self.assertEqual(cart.resets, 1)

    def test_failure(self):
        for fault in ('lost_run', 'corrupt', 'damaged_loader', 'bad_status', 'fault', 'hang'):
            cart = Fixture(fault)
            with self.subTest(fault=fault), self.assertRaises(c.NoData):
                c.submit(cart, self.journal, 8)
            folder = self.root / str(self.journal.seq)
            self.assertFalse((folder / 'seal.json').exists())
            self.assertTrue((folder / 'result.bin').exists())
            self.assertEqual(cart.resets, 0)
            self.assertLessEqual(len(cart.executions), 1)


class FaultFixture(Fixture):
    def aux_write(self, word):
        super().aux_write(word)
        task = self.executions[-1]
        if task.expect_cause is None:
            return
        raw = w.Result(b'', w.FAULT, task.expect_cause).encode(task)
        self.events[-1] = w.aux(w.FAULT, 1)
        self.mem_write(w.RESULTS, raw)
        self.mem_write(w.STATUS, w.completion(task.descriptor(), raw))
        regs = [0] * 34
        regs[29] = 0xffffffff807fffe0
        body = b'EXC1' + raw[4:-4] + bytes(4) + pack('>34Q5I', *regs,
            task.expect_cause << 2, w.ENTRY, 0x34000002, int(task.expect_cause == 4), 0)
        self.mem_write(c.a2.FRAME, body + pack('>I', crc32(body)))
        if 'bad_frame' in self.faults:
            self.mem_write(c.a2.FRAME, bytes(4))


class FaultTest(TestCase):
    def test_replay(self):
        from contextlib import closing
        for cause in (4, 10, 2, None):
            with self.subTest(cause=cause), TemporaryDirectory() as root:
                meta = dict(boot_nonce=7, job_nonce=8, resident_crc32=123,
                            reset_number=2, cause=cause)
                cart = FaultFixture()
                with closing(Journal(root, meta)) as journal:
                    c.run_a2(cart, journal, cart.pulse, lambda: None)
                with closing(Journal(root, meta)) as journal:
                    report = c.audit_a2(journal)
                    self.assertTrue(report['terminal_aux'])
                    if cause:
                        self.assertEqual(report['frame']['cause'], cause << 2)
                        (Path(root) / '1/frame.bin').write_bytes(bytes(c.a2.SIZE))
                        with self.assertRaises(w.ProtocolError):
                            c.audit_a2(journal)

    def test_bad_frame(self):
        from contextlib import closing
        meta = dict(boot_nonce=7, job_nonce=8, resident_crc32=123, reset_number=2, cause=4)
        cart = FaultFixture('bad_frame')
        with TemporaryDirectory() as root, closing(Journal(root, meta)) as journal:
            with self.assertRaises(w.ProtocolError):
                c.run_a2(cart, journal, cart.pulse, lambda: None)
            self.assertFalse((Path(root) / '1/seal.json').exists())
