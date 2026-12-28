import multiprocessing
import os
from tempfile import TemporaryDirectory
import unittest
from pathlib import Path
from .session import Session, StopQueue, NoData
from .fake_cart import FakeCart
from .evidence import Journal
from . import job as w


def start(root, cart):
    return Session(cart, Journal(root, {'backend':'synthetic'}), lambda: cart, lambda c: True)


def killed(root):
    class KillCart(FakeCart):
        def aux_write(self, word):
            super().aux_write(word)
            os._exit(79)
    start(root, KillCart()).submit(bytes(4), b'old', b'old')


class TransportTests(unittest.TestCase):
    def setup_cart(self, *faults):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.cart = FakeCart(*faults)
        self.session = start(self.root, self.cart)
        self.addCleanup(self.session.journal.close)

    def test_losses(self):
        for fault in ('lost_run', 'lost_accept', 'lost_done', 'repeat'):
            with self.subTest(fault=fault):
                self.setup_cart(fault)
                for value in (b'abc', b'def'):
                    self.assertEqual(self.session.submit(bytes(4), value, value).body, value)
                self.cart.aux_write(w.aux(w.RUN, 2))
                self.assertEqual(len(self.cart.executions), 2)

    def test_stale_corrupt_and_torn(self):
        for fault in ('hang', 'corrupt', 'torn'):
            self.setup_cart()
            self.session.submit(bytes(4), b'previous', b'')
            self.cart.faults.add(fault)
            with self.assertRaises(NoData):
                self.session.submit(bytes(4), b'new', b'')
            self.assertFalse((self.root / '2/seal.json').exists())
            self.assertEqual(self.cart.resets, 1)
            self.assertEqual((self.root / '2/blackbox.bin').stat().st_size, 2048)

    def test_no_completion_after_result(self):
        for fault in ('damaged_loader', 'bad_status'):
            self.setup_cart()
            self.session.submit(bytes(4), b'old', b'')
            self.cart.faults.add(fault)
            with self.assertRaisesRegex(NoData, 'completion'):
                self.session.submit(bytes(4), b'new', b'')
            folder = self.root / '2'
            self.assertFalse((folder / 'seal.json').exists())
            raw = (folder / 'result.bin').read_bytes()
            self.assertEqual(w.Result.decode(self.cart.executions[-1], raw).body, b'new')

    def test_replay_checks_every_artifact(self):
        self.setup_cart()
        journal = self.session.journal
        result = self.session.submit(bytes(4), b'abc', b'abc')
        self.assertEqual(journal.replay(1), (self.cart.executions[0], result))
        for path in (self.root / '1').iterdir():
            with self.subTest(path=path):
                original = path.read_bytes()
                path.write_bytes(original[:-1])
                with self.assertRaises(ValueError):
                    journal.replay(1)
                path.write_bytes(original)
        journal.close()
        reopened = Journal(self.root, {'backend':'synthetic'})
        self.addCleanup(reopened.close)
        self.assertFalse(reopened.interrupted)
        self.assertEqual(reopened.seq, 1)

    def test_dead(self):
        self.setup_cart('hang', 'dead')
        for _ in range(2):
            with self.assertRaises(StopQueue):
                self.session.submit(bytes(4), b'', b'')
        self.assertEqual(self.cart.resets, 3)

    def test_process_death(self):
        with TemporaryDirectory() as root:
            child = multiprocessing.get_context('spawn').Process(target=killed, args=(root,))
            child.start()
            child.join(10)
            self.assertEqual(child.exitcode, 79)
            session = start(root, FakeCart())
            self.addCleanup(session.journal.close)
            self.assertEqual(session.cart.resets, 1)
            self.assertEqual(session.submit(bytes(4), b'new', b'').body, b'new')
            self.assertEqual(session.cart.executions[0].seq, 2)
            self.assertFalse((Path(root) / '1/seal.json').exists())

    def test_no_retry_in_quiet_classes(self):
        for cls in ('T', 'X'):
            self.setup_cart('lost_run')
            with self.assertRaises(NoData):
                self.session.submit(bytes(4), b'', b'', job_class=cls)
            self.assertFalse(self.cart.executions)

    def test_failed_canary_stops_immediately(self):
        self.setup_cart('hang')
        self.session.canary = lambda cart: False
        with self.assertRaises(StopQueue):
            self.session.submit(bytes(4), b'', b'')
        self.assertEqual(self.cart.resets, 1)

    def test_reset_cap(self):
        self.setup_cart('hang')
        self.session.resets = 20
        with self.assertRaises(StopQueue):
            self.session.submit(bytes(4), b'', b'')
        self.assertEqual(self.cart.resets, 0)

    def test_power_cycle_stop_survives_restart(self):
        self.setup_cart('hang', 'dead')
        with self.assertRaises(StopQueue):
            self.session.submit(bytes(4), b'', b'')
        self.session.journal.close()
        journal = Journal(self.root, {'backend':'synthetic'})
        self.addCleanup(journal.close)
        with self.assertRaisesRegex(StopQueue, 'power cycle'):
            Session(self.cart, journal, lambda: self.cart, lambda c: True)
        self.assertEqual(self.cart.resets, 3)
