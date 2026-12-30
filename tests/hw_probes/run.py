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

import ai
import ai_queue
import alu64
import blind
import burst
import conflict
import cpu
import cross
import edge
import edges
import exc
import fifo
import fill
import fine
import flush
import fp
import fpext
import gap
import ip
import irq
import join
import latch
import line
import markdma
import marker
import maskall
import multi
import nested
import offsets
import order
import paused
import phase
import pi
import post
import predict
import regs
import retained
import rspvu
import si
import sibits
import silicon
import silicon2
import siword
import repeat
import swap
import progress
import terminal
import earlyack
import sled
import sp
import tlbext
import tones
import zero
import wave4_discovery
import vi

BUILD = Path(__file__).resolve().parent / "build"
LIMIT = 50_000_000
# Preflight ID, first discovery ID, records per ID including the preflight.
GROUPS = {
    "next_tc": (1000, 1001, [2, 15, 6, 6, 4, 7, 10, 6]),
    "next_ch": (1080, 1008, [1, 3, 16, 4, 9]),
    "next_tm": (1081, 1012, [1, 5, 12, 5, 4, 14, 3]),
    "next_cf": (1082, 1018, [2, 8, 24, 26]),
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


PROFILES = (
    ai, ai_queue, alu64, blind, burst, conflict, cpu, cross, edge, edges, exc, fifo, fill, fine, flush,
    fp, fpext, gap, ip, irq, join, latch, line, markdma, marker, maskall, multi, nested, offsets,
    order, paused, phase, pi, post, predict, regs, retained, rspvu, si, sibits, silicon, silicon2, siword, repeat, swap, progress, terminal, earlyack, sled, sp,
    tlbext, tones, vi, zero,
)
PLATFORM = ("next_rg", *("next_" + p.__name__.removeprefix("ai_") for p in PROFILES))
GROUPS.update({"next_" + p.__name__.removeprefix("ai_"): p.GROUP for p in PROFILES})
SI_PROFILES = {"next_si": si, "next_retained": retained,
               "next_marker": marker, "next_markdma": markdma, "next_sibits": sibits,
               "next_siword": siword}
for profile in PROFILES:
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


CHECKPOINTS = {
    "next_retained": (37,),
    "next_cross": (61,),
    "next_multi": (51,),
    "next_edges": (61,),
    "next_predict": (49,),
    "next_tones": (42,),
    "next_marker": (16,),
    "next_markdma": (22,),
    "next_offsets": (51,),
    "next_nested": (52,),
    "next_flush": (25,),
    "next_post": (61,),
    "next_repeat": (41,),
    "next_swap": (41,),
    "next_progress": (61,),
    "next_terminal": (63,),
    "next_earlyack": (63,),
    "next_sled": (61,),
    "next_blind": (58,),
    "next_sibits": (49,),
    "next_conflict": (65,),
    "next_siword": (49,),
    "next_latch": (58,),
    "next_order": (61,),
    "next_maskall": (64,),
    "next_zero": (84,),
    "next_paused": (76,),
    "next_phase": (31,),
    "next_queue": (67,),
    "next_irq": (51,),
    "next_line": (11,),
    "next_fine": (37,),
    "next_fifo": (8,),
    "next_exc": (51,),
    "next_burst": (61,),
    "next_fill": (61,),
    "next_gap": (33,),
    "next_pi": (19,),
    "next_ai": (7,),
    "next_cpu": (1,5,9,16,20,23,27,31,35,41,),
    "next_regs": (35,67,),
    "next_ip": (53,),
    "next_rg": (1, 5, 13), "next_fp": (1, 7, 13, 17, 22, 34),
    "next_sp": (18, 30), "next_vi": (11, 23), "next_join": (61,),
    "next_edge": (17, 33, 57, 81, 97), "next_si": (32,),
    "next_alu64": alu64.CHECKPOINTS,
    "next_fpext": fpext.CHECKPOINTS,
    "next_tlbext": tlbext.CHECKPOINTS,
    "next_rspvu": rspvu.CHECKPOINTS,
    "next_silicon": silicon.CHECKPOINTS,
    "next_silicon2": silicon2.CHECKPOINTS,
    **wave4_discovery.CHECKPOINTS,
}


def check_prefixes(group, lines, first, blob, silent, failed_at=None):
    """Each checkpoint must exactly reproduce a prefix of the final observations."""
    found = bytearray()
    for idx, line in enumerate(lines):
        if not line.startswith(b"N64C"):
            continue
        if idx >= first or not re.fullmatch(rb"N64C (?:[a-fA-F0-9]{2}){1,32}", line):
            raise ValueError("misordered or malformed checkpoint")
        found.extend(bytes.fromhex(line[5:].decode()))
    required = bytearray()
    for count in (() if silent else CHECKPOINTS[group]):
        if failed_at is not None and count >= failed_at:
            continue
        prefix = bytearray(blob[:48 + count*40])
        struct.pack_into(">I", prefix, 8, len(prefix)+8)
        struct.pack_into(">4I", prefix, 28, count, 0, count+1, 1)
        prefix.extend(b"END!")
        required.extend(prefix + struct.pack(">I", zlib.crc32(prefix)))
    if found != required:
        raise ValueError(f"{group} checkpoint stream differs from required final prefixes")


def _decode_session(group, nonce, log, warm, silent, discovery):
    """Validate transport and guest schema before comparing auxiliary values."""
    lines = log.splitlines()
    primers = [line for line in lines if line.startswith(b"RATTLEN64_WARM_PRIMER")]
    if len(primers) != int(warm):
        raise ValueError("unexpected reset path")
    if warm:
        primer = re.fullmatch(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", primers[0])
        if not primer or not 0 < int(primer[1]) <= LIMIT:
            raise ValueError("invalid warm primer")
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
    try:
        rows = decode_block(group, nonce, blob, int(warm), discovery)
    except FailedObservation as error:
        if silent is not None:
            check_prefixes(group, lines, parts[0], blob, silent, error.sequence)
        raise
    if silent is not None and (group in PLATFORM or group in wave4_discovery.GROUPS):
        check_prefixes(group, lines, parts[0], blob, silent)
    return int(end[1]), rows


def decode(group, nonce, log, warm=False, silent=None, discovery=False, fixture=None):
    """Require one complete final block and a clean emulator exit."""
    steps, rows = _decode_session(group, nonce, log, warm, silent, discovery)
    if discovery and group not in wave4_discovery.GROUPS:
        for row in rows:
            prediction = (SI_PROFILES[group].predicted(row[1], row[2], row[7], fixture)
                          if group in SI_PROFILES else row[7])
            if row[6] != prediction:
                raise ValueError(f"model disagrees with prediction at {row[1:3]}: {row[6:8]}")
    return steps, rows


class FailedObservation(ValueError):
    """A validated fail-fast record. The run still fails."""

    def __init__(self, seq, key, expected, observed):
        self.sequence = seq
        self.key = key
        self.expected = expected
        self.observed = observed
        super().__init__(f"case {key} failed, expected {expected:#x}, observed {observed:#x}")


def decode_block(group, nonce, blob, reset, discovery=False):
    """Check the complete final block, independently of transport framing."""
    if reset not in (0, 1):
        raise ValueError("unknown reset class")
    historical = group in wave4_discovery.GROUPS
    if historical and not discovery:
        raise ValueError("Wave 4 discovery profiles require --discovery")
    control, first, counts = (wave4_discovery.GROUPS if historical else GROUPS)[group]
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, count in zip(ids, counts) for i in range(count)]
    count = len(keys)
    if group in PLATFORM and not discovery and 56 < len(blob) < 56 + count*40:
        count = (len(blob) - 56) // 40
    if len(blob) != 56 + 40 * count or blob[-8:-4] != b"END!":
        raise ValueError("truncated or oversized block")
    if zlib.crc32(blob[:-4]) != int.from_bytes(blob[-4:], "big"):
        raise ValueError("invalid block CRC")
    header = struct.unpack_from(">3IQ7I", blob)
    if not nonce or header != (0x4E363450, 1, len(blob), nonce, reset, 8 << 20, count, 0, count+1, 0, 0):
        raise ValueError("unexpected header, boot state, nonce or record count")
    predictions = wave4_discovery.predictions(group) if historical else EXPECTED
    rows = []
    for seq, key in enumerate(keys[:count], 1):
        row = struct.unpack_from(">8IQ", blob, 48 + 40 * (seq - 1))
        if row[:3] != (seq, *key) or row[-1] != nonce:
            raise ValueError(f"invalid sequence, ID or nonce at record {seq}")
        expected = predictions[key] if historical or group in PLATFORM else predictions.get(key, 0)
        if discovery:
            if row[3:6] != (0, 0, 0) or row[7] != expected or (not historical and group not in PLATFORM):
                raise ValueError(f"wrong discovery schema or model prediction at {key}")
        elif (group in PLATFORM and seq == count and row[3:5] == (1, expected)
              and row[5] != expected and row[6:8] == (0, 0)):
            raise FailedObservation(seq, key, expected, row[5])
        elif row[3:6] != (0, expected, expected):
            raise ValueError(f"case {key} failed, expected {expected:#x}, got {row[3:6]}")
        elif group in PLATFORM and row[6:8] != (0, 0):
            raise ValueError(f"unexpected regression metadata at record {seq}")
        if key[0] == 1019:
            check_repeat(key[1], row[6], row[7])
        rows.append(row[:-1])
    if count != len(keys):
        raise ValueError("short block without a failing observation")
    return rows


def run(runner, group, suffix, out, nonce, pipeline=False, images=BUILD, warm=False, discovery=False, fixture=None):
    if fixture and (group not in SI_PROFILES or not warm or not discovery or fixture not in ("pak", "sticky", "both")):
        raise ValueError("SI fixture requires warm SI discovery")
    name = group + suffix
    rom = (images / (name + ".z64")).read_bytes()
    if rom[:4] != bytes.fromhex("80371240") or len(rom) != 0x101000:
        raise ValueError(f"invalid probe image {name}")
    with tempfile.TemporaryDirectory() as tmp:
        boot = Path(tmp) / "boot.z64"
        with boot.open("wb") as f:
            f.write(rom)
            f.seek(0x03F00FC0)
            f.write(nonce.to_bytes(8, "big"))
        meta = dict(profile=name, pipeline=pipeline, nonce=f"{nonce:016x}", domain="I_boot", reset="warm" if warm else "cold",
                    memory_bytes=8 << 20, controllers="neutral channel 0, no Pak" if group in SI_PROFILES else "none",
                    discovery=discovery, max_steps=LIMIT,
                    runner_sha256=hashlib.sha256(runner.read_bytes()).hexdigest(),
                    rom_sha256=hashlib.sha256(rom).hexdigest())
        if fixture:
            meta["si_fixture"] = fixture
            meta["controllers"] = "neutral channel 0, " + ("Pak" if fixture != "sticky" else "no Pak")
        (out / (name + ".json")).write_text(json.dumps(meta, indent=2) + "\n")
        cmd = [runner, boot, str(LIMIT)]
        if pipeline:
            cmd.append("--pipeline")
        if fixture:
            cmd.append("--" + fixture)
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, timeout=120)
        (out / (name + ".log")).write_bytes(proc.stdout)
        proc.check_returncode()
        if proc.stdout.startswith(b"RATTLEN64_PIPELINE enabled\n") != pipeline:
            raise ValueError(f"{name} runner timing mode mismatch")
        steps, rows = decode(group, nonce, proc.stdout, warm, bool(suffix), discovery, fixture)
    meta.update(steps=steps, records=rows)
    (out / (name + ".json")).write_text(json.dumps(meta, indent=2) + "\n")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", type=Path, required=True)
    parser.add_argument("--pipeline", action="store_true", help="Use experimental PClock timing")
    parser.add_argument("--discovery", action="store_true", help="Require observed and predicted words in aux/detail")
    parser.add_argument("--warm", action="store_true", help="Require the experimental same-image primer runner")
    parser.add_argument("--images", type=Path, default=BUILD, help="Directory containing the requested image pairs")
    selected = parser.add_mutually_exclusive_group()
    selected.add_argument("--platform", action="store_true", help="Run all fully asserted platform pairs")
    selected.add_argument("--group", choices=sorted(GROUPS.keys() | wave4_discovery.GROUPS.keys()),
                          help="Run one pair (default: all standard pairs)")
    args = parser.parse_args()
    if args.group in wave4_discovery.GROUPS and not args.discovery:
        parser.error("Wave 4 discovery profiles require --discovery")
    BUILD.mkdir(exist_ok=True)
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
            variants.append(run(args.runner.resolve(), group, suffix, out, nonce, args.pipeline, args.images, args.warm, args.discovery))
        drift = [(a, b) for a, b in zip(*variants, strict=True) if a != b]
        for normal, silent in drift:
            mismatches.append(f"{group} observer drift {normal} vs {silent}")
        print(f"{group} matched {len(variants[0]) - len(drift)}/{len(variants[0])} records")
    if mismatches:
        raise ValueError("\n".join(mismatches))


if __name__ == "__main__":
    main()
