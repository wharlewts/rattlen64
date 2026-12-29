"""Private offline fault fixtures. Only the original unmodified images reach the model."""
from argparse import ArgumentParser
import json
from pathlib import Path
import secrets
import struct
import zlib

import advance
from advance_qualification import BYTES, RUNNERS, check_log, decode, replay
from advance_qualification_images import PAYLOADS, check_image, check_payload, load
from audit_pair import digest, require
from check_advance import BASE, KERNEL, PAIR
from physical import boot


def reject(fn, *args):
    try:
        fn(*args)
    except ValueError:
        return
    raise ValueError("unexpectedly accepted fault fixture")


def mutations(name, image):
    check_image(name, image)
    size = PAYLOADS[name][0]
    payload = image[0x1960:0x1960+size]
    start = BASE - boot.ENTRY_POINT
    for offset in range(start, start+len(KERNEL), 4):
        corrupt = bytearray(payload)
        corrupt[offset] ^= 1
        reject(check_payload, name, corrupt)
    offsets = (0, 64, 4095, 4096, 0x18ff, 0x1900, 0x195f, 0x1960,
               0x1960+size-1, 0x1960+size, len(image)-1)
    for offset in offsets:
        corrupt = bytearray(image)
        corrupt[offset] ^= 1
        reject(check_image, name, corrupt)
    return len(KERNEL)//4 + len(offsets)


def poisoned(log, nonce):
    """Construct the sole allowed malformed-challenge response independently."""
    check_log(log)
    require(0 < nonce < 2**64 and (nonce >> 32 == 0 or nonce & 0xffffffff == 0),
            "expected a zero challenge half")
    raw = bytes.fromhex(b"".join(row[5:] for row in log.splitlines() if row.startswith(b"N64P ")).decode())
    expected = struct.pack(">3IQ7I", 0x4e363450, 1, BYTES, nonce, 1, 8 << 20, 74, 0, 75, 0, 0)
    for seq, key in enumerate(advance.KEYS, 1):
        expected += struct.pack(">8IQ", seq, *key, 0, 0, 0, 0xdeadbeef, 0, nonce)
    expected += b"END!"
    require(raw == expected+struct.pack(">I", zlib.crc32(expected)), "wrong refusal packet")
    reject(decode, log, nonce)


def negative(bundle, runners):
    data = load(bundle)
    require([digest(p.read_bytes()) for p in runners] == list(RUNNERS.values()), "wrong model pair")
    count = sum(mutations(name, data[name]) for name in PAIR)
    seen = set()
    for runner in runners:
        for name in PAIR:
            for shift in (0, 32):
                nonce = (1+secrets.randbelow(0xffffffff)) << shift
                require(nonce not in seen, "duplicate fixture")
                seen.add(nonce)
                poisoned(replay(runner, data[name], nonce), nonce)
    return dict(rejected_image_and_payload_changes=count, refused_model_inputs=len(seen))


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("runners", type=Path, nargs=2)
    args = parser.parse_args()
    print(json.dumps(negative(args.bundle, args.runners)))
