"""Serial byte stream tests only. No pyserial or hardware required."""
from struct import pack
import unittest

from .cart import Cart, CartError
from . import job


def frame(header, data=b""):
    return header + pack(">I", len(data)) + data


def aux(word):
    return frame(b"PKTX", pack(">I", word))


class Stream:
    closed = False
    dtr = False
    fragment = 3
    short = False

    def __init__(self):
        self.data = bytearray()
        self.writes = []
        self.resets = []

    @property
    def dsr(self):
        return self.dtr

    def reset_output_buffer(self):
        self.resets.append(("out", self.dtr))

    def reset_input_buffer(self):
        self.resets.append(("in", self.dtr))

    def close(self):
        self.closed = True

    def write(self, data):
        assert not self.closed and not self.dtr
        self.writes.append(data)
        return len(data) - self.short

    def read(self, n):
        assert not self.closed
        count = min(n, self.fragment)
        data = self.data[:count]
        del self.data[:count]
        return bytes(data)


class CartTests(unittest.TestCase):
    def setUp(self):
        self.stream = Stream()
        self.cart = Cart(stream_factory=lambda *_: self.stream)
        self.addCleanup(self.cart.close)

    def test_handshake_and_memory(self):
        self.assertEqual(self.stream.resets, [("out", False), ("in", True)])
        self.stream.data.extend(frame(b"CMPc", pack(">I", 1)) + frame(b"CMPM")
                                + frame(b"CMPm", b"abc"))
        with self.cart as cart:
            self.assertEqual(cart.config_get(1), 1)
            cart.mem_write(job.PAYLOAD, b"abc")
            self.assertEqual(cart.mem_read(job.PAYLOAD, 3), b"abc")
        self.assertTrue(self.stream.closed)
        self.assertEqual(self.stream.writes, [
            b"CMDc" + pack(">II", 1, 0), b"CMDM" + pack(">II", 0x02010000, 3) + b"abc",
            b"CMDm" + pack(">II", 0x02010000, 3)])

    def test_accept_and_done_before_completion(self):
        self.stream.data.extend(aux(0x21000001) + frame(b"PKTB") + aux(0x23000001)
                                + frame(b"CMPX") + frame(b"PKTI", b"hi") + aux(0x23000001))
        self.cart.aux_write(0x10000001)
        self.assertEqual(self.cart.recv_aux(0), 0x21000001)
        self.assertEqual(self.cart.recv_aux(0), 0x23000001)
        self.assertEqual(self.cart.recv_aux(1), 0x23000001)
        self.assertIsNone(self.cart.recv_aux(1))
        self.assertEqual(list(self.cart.packets), [(b"B", b""), (b"I", b"hi")])
        self.assertEqual(self.stream.writes, [b"CMDX" + pack(">II", 0x10000001, 0)])

    def test_timeout_and_stale_completion(self):
        with self.assertRaises(CartError):
            self.cart.mem_read(0, 4)
        self.stream.data.extend(frame(b"CMPm", b"late"))
        with self.assertRaises(CartError):
            self.cart.mem_read(0, 4)
        self.assertEqual(len(self.stream.writes), 1)
        self.assertTrue(self.stream.closed)

    def test_bad_frame_aborts_link(self):
        for data in [frame(b"ERRm"), b"CM", frame(b"CMPM"), frame(b"CMPm", b"1"),
                     frame(b"BUGm"), frame(b"PKTX", b"abc"), aux(5)[:-1],
                     b"PKTU" + bytes.fromhex("ffffffff"), aux(3) * 257]:
            with self.subTest(prefix=data[:8]):
                stream = Stream()
                stream.data.extend(data)
                with Cart(stream_factory=lambda *_: stream) as cart, self.assertRaises(CartError):
                    cart.mem_read(0, 4)
                self.assertTrue(stream.closed)

    def test_idle_and_partial(self):
        self.assertIsNone(self.cart.recv_aux(1))
        self.stream.data.extend(aux(0x20000000))
        self.assertEqual(self.cart.recv_aux(1), 0x20000000)
        self.stream.data.extend(b"PK")
        with self.assertRaises(CartError):
            self.cart.recv_aux(1)
        self.assertTrue(self.stream.closed)

    def test_short_write(self):
        self.stream.short = True
        with self.assertRaises(CartError):
            self.cart.aux_write(0x10000001)
        self.assertTrue(self.stream.closed)

    def test_bounds(self):
        for address in [-1, 0, job.STATUS - 3, job.BLACK_BOX, job.RESULTS, 0x4000000]:
            with self.assertRaises(ValueError):
                self.cart.mem_write(address, b"abcd")
        with self.assertRaises(ValueError):
            self.cart.mem_read(0x03fffffe, 4)
        with self.assertRaises(ValueError):
            self.cart.aux_write(0xff000002)
        self.cart.mem_write(job.INPUTS, b"")
        self.assertEqual(self.cart.mem_read(job.INPUTS, 0), b"")
        self.assertEqual(self.stream.writes, [])

    def test_reset_checks_config_and_drops_old_packets_first(self):
        first, second = Stream(), Stream()
        first.data.extend(aux(0x23000001) + frame(b"PKTB") + frame(b"CMPX"))
        second.data.extend(frame(b"CMPc", pack(">I", 4)))
        ports = iter([first, second])

        def pulse():
            self.assertTrue(first.closed)
            self.assertFalse(second.closed)
            self.assertEqual(second.writes, [b"CMDc" + pack(">II", 1, 0)])
            second.data.extend(aux(0x20000000))

        with Cart(stream_factory=lambda *_: next(ports), reset_callback=pulse) as cart:
            cart.aux_write(0x10000001)
            cart.reset()
            self.assertFalse(cart.packets)
            self.assertEqual(cart.recv_aux(1), 0x20000000)

    def test_reset_recovers_broken_link(self):
        first, second = Stream(), Stream()
        ports = iter([first, second])
        second.data.extend(frame(b"CMPc", pack(">I", 1)))
        pulses = []
        with Cart(stream_factory=lambda *_: next(ports),
                  reset_callback=lambda: pulses.append(1)) as cart:
            with self.assertRaises(CartError):
                cart.mem_read(0, 4)
            cart.reset()
            self.assertEqual(pulses, [1])
            self.assertFalse(second.closed)

    def test_no_pulse_if_rom_writes_disabled(self):
        first, second = Stream(), Stream()
        ports = iter([first, second])
        second.data.extend(frame(b"CMPc", pack(">I", 0)))
        with Cart(stream_factory=lambda *_: next(ports), reset_callback=self.fail) as cart:
            with self.assertRaisesRegex(CartError, "ROM writes disabled"):
                cart.reset()
            self.assertTrue(second.closed)
