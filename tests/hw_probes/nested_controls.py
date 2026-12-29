"""Exercise the nested exception abort path on emulator-only images.

Run python3 -B tests/hw_probes/nested_controls.py /path/to/nemu64_runner
from the repository root. This builds a temporary normal discovery image,
checks its original kernel and runs the unchanged control first. Each
deliberately damaged image must stop at the first affected trial without
reporting a later recovery. Emits one JSON receipt per timing mode and
mutation. Never use these images on a physical console.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct
import subprocess
import sys
import tempfile

from check_nested import BASE, KERNEL, check_image
from run import decode_block, run

HERE = Path(__file__).resolve().parent
PROFILE = "next_nested"
# Name, linked PC low bits, replacement instruction, stopped ID, entries.
MUTATIONS = (
    ("skip-first-load", 0xAA8, 0, 1701, 0),
    ("refill-to-xtlb-tag", 0xAC4, 0x341A0080, 1702, 1),
    ("syscall-instead-of-adel", 0xB64, 12, 1705, 2),
    ("unexpected-second-entry", 0xC00, 12, 1701, 2),
    ("third-entry", 0xB88, 12, 1705, 3),
    ("poison-after-eret", 0xC10, 0x34090001, 1701, 1),
    ("wrong-outer-epc", 0xA84, 0x24A50A8C, 1705, 1),
    ("skip-inner-load", 0xB64, 0, 1705, 1),
    ("general-to-xtlb-tag", 0xACC, 0x341A0080, 1701, 1),
)


def check_stop(rows, cid, entries):
    observed = [row[6] for row in rows]
    if observed[:4] != [cid, 0, 0x34000000, 0x80000000]:
        raise ValueError("wrong abort ID or cleanup")
    first = 4 + (cid - 1701)*12
    if observed[4:first] != [row[7] for row in rows[4:first]]:
        raise ValueError("an earlier trial already differed")
    if observed[first] != entries or any(observed[first+12:]):
        raise ValueError("unexpected handler count or later trial activity")
    return hashlib.sha256(struct.pack(">124I", *observed)).hexdigest()


def exercise(runner, out, pipeline, nonce, cid, entries):
    try:
        run(runner, PROFILE, "", out, nonce, pipeline, out, discovery=True)
    except ValueError as exc:
        # run.decode has already verified transport, prediction and checkpoint.
        if not str(exc).startswith("model disagrees with prediction at (1700, 0):"):
            raise
    else:
        raise ValueError("corrupted probe passed")
    lines = (out / "next_nested.log").read_bytes().splitlines()
    blob = bytes.fromhex(b"".join(x[5:] for x in lines if x.startswith(b"N64P ")).decode("ascii"))
    digest = check_stop(decode_block(PROFILE, nonce, blob, 0, True), cid, entries)
    receipt = json.loads((out / "next_nested.json").read_text())
    done = next(line for line in lines if line.startswith(b"NEMU64_DONE"))
    steps = int(re.search(rb"steps=(\d+)", done)[1])
    receipt.update(output_sha256=digest, stopped=cid, entries=entries, steps=steps,
                   unresolved=0, scope="abort, cleanup and entry count only")
    return receipt


def campaign(runner, out):
    image = out / "next_nested.z64"
    subprocess.run(["make", "-s", "-C", HERE, "OBSERVE=-DN64P_OBSERVE",
                    "BUILD_DIR=" + str(out), image, image.with_suffix(".dis")],
                   stdout=sys.stderr, check=True)
    original = image.read_bytes()
    check_image(image.with_suffix(".dis").read_text(), original)
    payload = image.with_suffix(".bin").read_bytes()
    used = {0}

    def fresh_nonce():
        nonce = secrets.randbits(64)
        while nonce in used:
            nonce = secrets.randbits(64)
        used.add(nonce)
        return nonce

    for pipeline in (False, True):
        run(runner, PROFILE, "", out, fresh_nonce(), pipeline, out, discovery=True)
    for name, pc, replacement, cid, entries in MUTATIONS:
        candidate = bytearray(payload)
        struct.pack_into(">I", candidate, pc - 0x400, replacement)
        start = BASE & 0xFFFF
        if candidate == payload or pc % 4 or not start <= pc < start + len(KERNEL):
            raise ValueError("mutation failed to change the intended kernel")
        changed = out / "changed.bin"
        changed.write_bytes(candidate)
        subprocess.run([sys.executable, HERE / "mkz64.py", "--ipl3", out / "ipl3_stub.bin",
                        "--payload", changed, "--output", image, "--title", "RN64 next_nested"],
                       stdout=sys.stderr, check=True)
        for pipeline in (False, True):
            receipt = exercise(runner, out, pipeline, fresh_nonce(), cid, entries)
            receipt.update(mutation=name, base_sha256=hashlib.sha256(original).hexdigest())
            print(json.dumps(receipt, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        campaign(args.runner.resolve(), Path(tmp))
