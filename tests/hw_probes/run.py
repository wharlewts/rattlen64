#!/usr/bin/env python3
"""Run paired N64P v1 probes against the local headless emulator."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import secrets
import struct
import subprocess
import tempfile
import zlib

import fp
import sp
import vi

BUILD = Path(__file__).resolve().parent / "build"
LIMIT = 50_000_000
# Preflight ID, first discovery ID, records per ID including the preflight.
GROUPS = {
    "next_tc": (1000, 1001, [2, 15, 6, 6, 4, 7, 10, 6]),
    "next_ch": (1080, 1008, [1, 3, 16, 4, 9]),
    "next_tm": (1081, 1012, [1, 5, 12, 5, 4, 14, 3]),
    "next_cf": (1082, 1018, [2, 8, 24, 26]),
    "next_fp": fp.GROUP,
    "next_sp": sp.GROUP,
    "next_vi": vi.GROUP,
    "next_rg": (1083, 1021, [1, 4, 8, 9]),
}
# Expected words are already masked by the guest. All other rows are discovery.
EXPECTED = {
    (1000, 0): 0x12345678, (1000, 1): 0x21, (1080, 0): 0x21,
    (1081, 0): 1, (1082, 0): 0xA00, (1082, 1): 0x01000000,
    (1020, 0): 0x7FC00000, (1020, 1): 0x7FF80000, (1020, 16): 0x01000000,
    (1020, 20): 0x113E0000, (1020, 21): 0x103E0000, (1020, 22): 0,
    (1020, 23): 0x103E0000, (1020, 24): 0,
}


# Every regression word is independently asserted here, including the
# KSEG0 hit after writeback and the refill after writeback-invalidate.
REGRESSION = {
    1083: [0x52473031],
    1021: [1, 3, 1, 2],
    1022: [0xFFFFFF89, 0x89, 0xFFFF89AB, 0x89AB, 0x89ABCDEF,
           0x8957CDEF, 0x89571357, 0x57571357],
    1023: [0x1111, 0x1111, 0x3333, 0x2222, 0x3333, 0x3333, 0x4444, 0x5555, 0x6666],
}
EXPECTED.update({(cid, i): w for cid, words in REGRESSION.items() for i, w in enumerate(words)})


PLATFORM = ("next_rg", "next_fp", "next_sp", "next_vi")
for profile in (fp, sp, vi):
    EXPECTED.update(profile.EXPECTED)


def check_repeat(index, crc, detail):
    """Reconstruct T19 bytes using the emulator's MI repeat model (no silicon claim)."""
    if index < 16:
        op, off = divmod(index, 8)  # SDL, SDR
    else:
        op, off = divmod(index - 16, 4)
        op += 2  # SWL, SWR
    # Guards intact, MI_MODE 0x8f armed, 0x0f consumed, then opcode and offset.
    if detail != (0x018F0F00 | (op << 4) | off):
        raise ValueError(f"T19[{index}] guard, mode or lane error: {detail:#x}")
    data = bytearray(struct.pack(">8I", *(0xAA000000 + index*8 + i for i in range(8))))
    pattern = bytes.fromhex("c1c2c3c4d5d6d7d8")
    width = 8 if op < 2 else 4
    right = op in (1, 3)
    start = 0 if right else off
    end = off + 1 if right else width
    if end - start == 8:
        data[:16] = pattern * 2
    else:
        shifted = ((pattern + bytes(width - end))[-8:] if right
                   else (bytes(off) + pattern)[:8])
        word = shifted[:4] if width == 8 and start < 4 else shifted[4:]
        data[start:16] = (word * 4)[start:]
        # Only the first transfer consumes Repeat. The next writes ordinary lanes.
        if start < 4 < end:
            data[4:end] = shifted[4:end]
    if zlib.crc32(data) != crc:
        raise ValueError(f"T19[{index}] unexpected window CRC {crc:#x}")


def decode(group, nonce, log):
    """Require one complete final block and a clean emulator exit."""
    lines = log.splitlines()
    done = [i for i, line in enumerate(lines) if line.startswith(b"NEMU64_DONE")]
    parts = [i for i, line in enumerate(lines) if line.startswith(b"N64P ")]
    if len(done) != 1 or not parts or done[0] <= parts[-1] or b"NEMU64_ERROR" in log:
        raise ValueError("missing, repeated or misordered session")
    end = re.match(rb"NEMU64_DONE reason=emux_exit steps=(\d+) ", lines[done[0]])
    if not end or not 0 < int(end[1]) <= LIMIT:
        raise ValueError("incomplete or over-budget run")
    if parts != list(range(parts[0], parts[-1] + 1)):
        raise ValueError("fragmented final block")
    blob = bytes.fromhex(b"".join(lines[i][5:] for i in parts).decode("ascii"))
    return int(end[1]), decode_block(group, nonce, blob, 0)


def decode_block(group, nonce, blob, reset):
    """Check the complete final block, independently of transport framing."""
    if reset not in (0, 1):
        raise ValueError("unknown reset class")
    control, first, counts = GROUPS[group]
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, count in zip(ids, counts) for i in range(count)]
    count = len(keys)
    if len(blob) != 56 + 40 * count or blob[-8:-4] != b"END!":
        raise ValueError("truncated or oversized block")
    if zlib.crc32(blob[:-4]) != int.from_bytes(blob[-4:], "big"):
        raise ValueError("invalid block CRC")
    header = struct.unpack_from(">3IQ7I", blob)
    if not nonce or header != (0x4E363450, 1, len(blob), nonce, reset, 8 << 20, count, 0, count+1, 0, 0):
        raise ValueError("unexpected header, boot state, nonce or record count")
    rows = []
    for seq, key in enumerate(keys, 1):
        row = struct.unpack_from(">8IQ", blob, 48 + 40 * (seq - 1))
        if row[:3] != (seq, *key) or row[-1] != nonce:
            raise ValueError(f"invalid sequence, ID or nonce at record {seq}")
        expected = EXPECTED[key] if group in PLATFORM else EXPECTED.get(key, 0)
        if row[3:6] != (0, expected, expected):
            raise ValueError(f"case {key} failed, expected {expected:#x}, got {row[3:6]}")
        if group in PLATFORM and row[6:8] != (0, 0):
            raise ValueError(f"unexpected regression metadata at record {seq}")
        if key[0] == 1019:
            check_repeat(key[1], row[6], row[7])
        rows.append(row[:-1])
    return rows


def run(runner, group, suffix, out, nonce, pipeline=False):
    name = group + suffix
    rom = (BUILD / (name + ".z64")).read_bytes()
    if rom[:4] != bytes.fromhex("80371240") or len(rom) != 0x101000:
        raise ValueError(f"invalid probe image {name}")
    with tempfile.TemporaryDirectory() as tmp:
        boot = Path(tmp) / "boot.z64"
        with boot.open("wb") as f:
            f.write(rom)
            f.seek(0x03F00FC0)
            f.write(nonce.to_bytes(8, "big"))
        meta = dict(profile=name, pipeline=pipeline, nonce=f"{nonce:016x}", domain="I_boot", reset="cold",
                    memory_bytes=8 << 20, controllers="none", max_steps=LIMIT,
                    runner_sha256=hashlib.sha256(runner.read_bytes()).hexdigest(),
                    rom_sha256=hashlib.sha256(rom).hexdigest())
        (out / (name + ".json")).write_text(json.dumps(meta, indent=2) + "\n")
        cmd = [runner, boot, str(LIMIT)]
        if pipeline:
            cmd.append("--pipeline")
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, timeout=120)
        (out / (name + ".log")).write_bytes(proc.stdout)
        proc.check_returncode()
        if proc.stdout.startswith(b"RATTLEN64_PIPELINE enabled\n") != pipeline:
            raise ValueError(f"{name} runner timing mode mismatch")
        steps, rows = decode(group, nonce, proc.stdout)
    meta.update(steps=steps, records=rows)
    (out / (name + ".json")).write_text(json.dumps(meta, indent=2) + "\n")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--pipeline", action="store_true", help="Use experimental PClock timing")
    selected = parser.add_mutually_exclusive_group()
    selected.add_argument("--platform", action="store_true", help="Run all fully asserted platform pairs")
    selected.add_argument("--group", choices=GROUPS, help="Run one pair (default: all pairs)")
    args = parser.parse_args()
    out = Path(tempfile.mkdtemp(dir=BUILD, prefix="runs-"))
    print(f"Evidence directory {out}", flush=True)
    used = {0}
    mismatches = []
    groups = PLATFORM if args.platform else GROUPS
    for group in ([args.group] if args.group else groups):
        variants = []
        for suffix in ("", "-silent"):
            nonce = secrets.randbits(64)
            while nonce in used:
                nonce = secrets.randbits(64)
            used.add(nonce)
            variants.append(run(args.runner.resolve(), group, suffix, out, nonce, args.pipeline))
        drift = [(a, b) for a, b in zip(*variants, strict=True) if a != b]
        for normal, silent in drift:
            mismatches.append(f"{group} observer drift {normal} vs {silent}")
        print(f"{group} matched {len(variants[0]) - len(drift)}/{len(variants[0])} records")
    if mismatches:
        raise ValueError("\n".join(mismatches))


if __name__ == "__main__":
    main()
