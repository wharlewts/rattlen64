"""One-shot mailbox for the guarded SI probe. No device discovery or reset here.

Call clear before upload. Call arm once inside the lab's warm reset hook,
after normal staging and verification, with a unique persistent claim file.
Clear the mailbox in a finally block on any staging or reset error. Verify
consumption before accepting telemetry. Never recreate a spent claim.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import struct

MAILBOX = 0x03F00F80
NONCE = 0x03F00FC0
MAGIC = 0x42555331
EMPTY = bytes(16)
SLOTS = (0x03000000, 0x03002000, 0x03004000)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def verify_empty(cart):
    for _ in range(2):
        require(cart.mem_read(MAILBOX, len(EMPTY)) == EMPTY, "SI mailbox not empty")


def clear(cart):
    cart.mem_write(MAILBOX, EMPTY)
    verify_empty(cart)


def verify_image(cart, image, expected):
    require(len(image) == 0x101000 and image[:4] == bytes.fromhex("80371240"), "invalid image")
    require(sha256(image).hexdigest() == expected, "unexpected image hash")
    check = sha256()
    for address in range(0, len(image), 32768):
        data = cart.mem_read(address, min(32768, len(image) - address))
        require(data == image[address:address+32768], "cart image mismatch")
        check.update(data)
    require(check.hexdigest() == expected, "cart image incomplete")


def arm(cart, image, expected, manifest, claim):
    """Validate cart contents, consume the host claim, then commit magic last."""
    require(manifest["profile"] == "next_busy-silent" and manifest["domain"] == "console"
            and manifest["reset"] == "warm" and manifest["memory_bytes"] == 8 << 20
            and manifest["rom_sha256"] == expected, "wrong hardware scope")
    nonce = bytes.fromhex(manifest["nonce"])
    require(len(nonce) == 8 and any(nonce[:4]) and any(nonce[4:]), "invalid nonce")
    # Firmware v2.20.2 reports SCR bit 2 as a raw mask. See audit_pair.verify_identity.
    require(cart.config_get(1) == 4, "unexpected ROM write mask")
    verify_empty(cart)
    verify_image(cart, image, expected)
    require(all(cart.mem_read(addr, 4) == bytes(4) for addr in SLOTS), "stale telemetry")
    require(cart.mem_read(NONCE, 8) == nonce, "staged nonce mismatch")
    packet = struct.pack(">I", MAGIC) + nonce + struct.pack(">I", MAGIC ^ 0xFFFFFFFF)
    with Path(claim).open("x") as f:
        json.dump(dict(rom_sha256=expected, arm_sha256=sha256(packet).hexdigest()), f)
        f.flush()
        os.fsync(f.fileno())
    try:
        cart.mem_write(MAILBOX + 4, packet[4:])
        require(cart.mem_read(MAILBOX, 16) == bytes(4) + packet[4:], "arm payload mismatch")
        require(cart.mem_read(NONCE, 8) == nonce, "nonce changed during staging")
        cart.mem_write(MAILBOX, packet[:4])
        require(cart.mem_read(MAILBOX, 16) == packet, "arm readback mismatch")
    except BaseException:
        clear(cart)
        raise
