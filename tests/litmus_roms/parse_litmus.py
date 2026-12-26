#!/usr/bin/env python3
"""Parse and verify a big-endian LITM/v1 binary mailbox dump from either:
  - Real N64 SummerCart64 SDRAM (`sc64deployer dump 0x03F00000 0x200 litmus.bin`)
  - Emulator RDRAM dump at physical 0x003F_F000 (512 bytes)
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
import zlib
from pathlib import Path

LITM_MAGIC = 0x4C49544D  # "LITM"
LITM_VERSION = 1
LITM_NUM_TESTS = 10
LITM_HDR_WORDS = 16
LITM_TEST_WORDS = 10
LITM_TOTAL_WORDS = LITM_HDR_WORDS + LITM_NUM_TESTS * LITM_TEST_WORDS  # 116 words = 464 B

TEST_TITLES = [
    "C01 Stale D-cache vs KSEG1 uncached write",
    "C02 Hit_Writeback_D clobbers KSEG1 update",
    "C03 Hit_Invalidate_D drops dirty line",
    "C04 Create_Dirty_Exclusive_D (no RDRAM merge)",
    "C05 Same-index D-cache eviction (index 292)",
    "C06 Non-coherent PI DMA vs dirty D-cache",
    "C07 Bracketed PI DMA with Hit_Invalidate_D",
    "C08 VR4300i FCSR FTZ + subnormal trap + QNaN",
    "C09 TLB 4 KiB remap aliasing + VIPT synonym",
    "C10 Delay-slot SYSCALL (BD/EPC) + LL/SC ERET",
]


def parse_litmus(data: bytes, expected_nonce: int | None = None) -> tuple[dict, list[str]]:
    if len(data) < LITM_TOTAL_WORDS * 4:
        return {}, [f"dump too small: {len(data)} < {LITM_TOTAL_WORDS * 4}"]
    words = struct.unpack_from(f">{LITM_TOTAL_WORDS}I", data, 0)
    errors: list[str] = []

    magic = words[0]
    ver = words[1]
    total = words[2]
    passed = words[3]
    pass_mask = words[4]
    fail_mask = words[5]
    nonce_hi, nonce_lo = words[6], words[7]
    nonce = (nonce_hi << 32) | nonce_lo
    prid = words[8]
    fcr0 = words[9]
    status_boot = words[10]
    count_start = words[11]
    count_end = words[12]
    emux_caps = words[13]
    sc64_pokefail = words[14]
    crc_stored = words[15]

    crc_buf = data[4:60] + data[64:LITM_TOTAL_WORDS * 4]
    crc_calc = zlib.crc32(crc_buf) & 0xFFFFFFFF

    if magic != LITM_MAGIC:
        errors.append(f"bad magic 0x{magic:08X} != 0x{LITM_MAGIC:08X}")
    if ver != LITM_VERSION:
        errors.append(f"bad version {ver} != {LITM_VERSION}")
    if total != LITM_NUM_TESTS:
        errors.append(f"bad total_tests {total} != {LITM_NUM_TESTS}")
    if crc_calc != crc_stored:
        errors.append(f"CRC mismatch: stored=0x{crc_stored:08X} calc=0x{crc_calc:08X}")
    if sc64_pokefail != 0:
        errors.append(f"sc64_pokefail={sc64_pokefail} (rom-write off or PI timeout)")
    if expected_nonce is not None and nonce != expected_nonce:
        errors.append(f"nonce mismatch: echoed=0x{nonce:016X} expected=0x{expected_nonce:016X}")

    tests = []
    for i in range(LITM_NUM_TESTS):
        base = LITM_HDR_WORDS + i * LITM_TEST_WORDS
        tid = words[base]
        ok = words[base + 1]
        obs = list(words[base + 2:base + 10])
        tests.append({
            "id": tid,
            "name": TEST_TITLES[i],
            "passed": bool(ok),
            "obs": [f"0x{x:08X}" for x in obs],
        })
        if not ok:
            errors.append(f"C{i+1:02d} FAILED obs={[f'0x{x:08X}' for x in obs]}")

    rec = {
        "magic": f"0x{magic:08X}",
        "version": ver,
        "total_tests": total,
        "pass_count": passed,
        "pass_mask": f"0x{pass_mask:08X}",
        "fail_mask": f"0x{fail_mask:08X}",
        "host_nonce": f"0x{nonce:016X}",
        "prid": f"0x{prid:08X}",
        "fcr0": f"0x{fcr0:08X}",
        "status_boot": f"0x{status_boot:08X}",
        "count_delta": (count_end - count_start) & 0xFFFFFFFF,
        "emux_caps": f"0x{emux_caps:08X}",
        "sc64_pokefail": sc64_pokefail,
        "crc_stored": f"0x{crc_stored:08X}",
        "crc_calc": f"0x{crc_calc:08X}",
        "ok": len(errors) == 0,
        "errors": errors,
        "tests": tests,
    }
    return rec, errors


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dump", type=Path, help="Binary LITM/v1 mailbox dump (512 bytes)")
    ap.add_argument("--expect-nonce", default=None, help="Expected 64-bit hex nonce (e.g. 0xDEADBEEFCAFE1234)")
    ap.add_argument("--json", action="store_true", help="Emit JSON output")
    args = ap.parse_args()

    exp_nonce = int(args.expect_nonce, 16) if args.expect_nonce is not None else None
    rec, errors = parse_litmus(args.dump.read_bytes(), exp_nonce)
    if args.json:
        print(json.dumps(rec, indent=2))
    else:
        print(f"LITM/v{rec.get('version')}  PASS={rec.get('pass_count')}/{rec.get('total_tests')}  "
              f"PRId={rec.get('prid')} FCR0={rec.get('fcr0')} NONCE={rec.get('host_nonce')} "
              f"CRC={rec.get('crc_stored')}")
        for t in rec.get("tests", []):
            status = "PASS" if t["passed"] else "FAIL"
            print(f"  [{status}] {t['name']}  obs={t['obs'][:4]}")
        if errors:
            print("ERRORS:")
            for e in errors:
                print(f"  - {e}")
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
