"""Exercise the host arm interlock using an in-memory cart only."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest

import busy_arm as arm


class Cart:
    enabled = 4
    fault = None
    reads = 0

    def __init__(self, image, nonce):
        self.image = image
        self.cells = {arm.NONCE: nonce, arm.MAILBOX: arm.EMPTY}
        self.writes = []

    def config_get(self, key):
        return self.enabled if key == 1 else None

    def mem_read(self, address, size):
        if address < len(self.image):
            return self.image[address:address+size]
        if address == arm.NONCE:
            self.reads += 1
            if self.fault == "nonce" and self.reads == 2:
                return bytes(8)
        return self.cells.get(address, bytes(size))

    def mem_write(self, address, buf):
        self.writes.append((address, buf))
        if len(self.writes) == self.fault:
            return
        i = address - arm.MAILBOX
        old = self.cells[arm.MAILBOX]
        self.cells[arm.MAILBOX] = old[:i] + buf + old[i+len(buf):]


class Arm(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.claim = Path(tmp.name) / "used"
        self.image = bytes.fromhex("80371240") + bytes(0x101000 - 4)
        self.digest = sha256(self.image).hexdigest()
        self.nonce = bytes(range(8))
        self.manifest = dict(profile="next_busy-silent", reset="warm", domain="console",
                             memory_bytes=8 << 20, rom_sha256=self.digest, nonce=self.nonce.hex())

    def stage(self, cart, **changes):
        arm.arm(cart, self.image, self.digest, self.manifest | changes, self.claim)

    def test_magic_last_and_no_second_activation(self):
        cart = Cart(self.image, self.nonce)
        self.stage(cart)
        self.assertEqual(cart.writes[-1], (arm.MAILBOX, b"BUS1"))
        self.assertEqual(cart.cells[arm.MAILBOX], b"BUS1" + self.nonce + bytes.fromhex("bdaaacce"))
        with self.assertRaises(ValueError):
            arm.verify_empty(cart)
        arm.clear(cart)
        with self.assertRaises(FileExistsError):
            self.stage(cart)
        arm.verify_empty(cart)

    def test_no_command_on_unverified_staging(self):
        for change in (dict(profile="next_busy"), dict(domain="model"), dict(reset="cold"),
                       dict(memory_bytes=4 << 20), dict(rom_sha256="0"*64), dict(nonce="00"*8),
                       dict(nonce="ff"*8), dict(nonce="0102030400000000")):
            cart = Cart(self.image, self.nonce)
            with self.assertRaises(ValueError):
                self.stage(cart, **change)
            self.assertFalse(cart.writes)
        for address in (arm.MAILBOX, *arm.SLOTS):
            cart = Cart(self.image, self.nonce)
            cart.cells[address] = b"busy"
            with self.assertRaises(ValueError):
                self.stage(cart)
            self.assertFalse(cart.writes)
        bad = Cart(self.image[:-1] + b"!", self.nonce)
        disabled = Cart(self.image, self.nonce)
        disabled.enabled = 0
        boolean = Cart(self.image, self.nonce)
        boolean.enabled = 1
        for cart in (bad, disabled, boolean):
            with self.assertRaises(ValueError):
                self.stage(cart)
            self.assertFalse(cart.writes)
        self.assertFalse(self.claim.exists())

    def test_failed_arm_is_spent_and_disarmed(self):
        for fault in (1, 2, "nonce"):
            self.claim = self.claim.with_name(str(fault))
            cart = Cart(self.image, self.nonce)
            cart.fault = fault
            with self.assertRaises(ValueError):
                self.stage(cart)
            self.assertTrue(self.claim.exists())
            arm.verify_empty(cart)
