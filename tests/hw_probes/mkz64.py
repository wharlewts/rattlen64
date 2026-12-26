#!/usr/bin/env python3
"""Assemble and CIC-6102-sign a big-endian N64 .z64 ROM image for the
rattlen64 freestanding hardware probe suite.

ROM layout (big-endian .z64, padded to 0x101000 = 1 MiB + 4 KiB):
  0x0000..0x003F  Canonical 64-byte N64 ROM header (PI Dom1 config, entry
                  0x8000_0400, CIC-6102 CRC1/CRC2, title, country 'E')
  0x0040..0x0FFF  IPL3 bootcode (clean-room ipl3_stub.bin by default, or
                  optional --ipl3 <file> such as libdragon ipl3_prod.z64)
  0x1000..0xFFFF  Linked freestanding MIPS payload (<= 60 KiB = 0xF000 B)
  0x10000..0x1000F Fixed 16-byte PI DMA sentinel:
                  [0xCAFEBABE, 0x1337C0DE, 0x0BADF00D, 0xFACEB00C]
  0x10010..0x100FFF Zero-filled to full 1 MiB CIC-6102 checksum span.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

ROM_TOTAL_SIZE = 0x101000  # 4 KiB header+IPL3 + 1 MiB canonical CIC-6102 region
ENTRY_POINT = 0x80000400
SENTINEL_OFFSET = 0x10000  # 60 KiB max payload (0x1000..0xFFFF)
SENTINEL_WORDS = (0xCAFEBABE, 0x1337C0DE, 0x0BADF00D, 0xFACEB00C)

# Standard CIC-NUS-6102 checksum seed (public N64brew / n64crc specification)
CIC_6102_SEED = 0xF8CA4DDC


def _rol32(val: int, bits: int) -> int:
    bits &= 31
    return ((val << bits) | (val >> (32 - bits))) & 0xFFFFFFFF


def compute_cic6102_crc(rom: bytes) -> tuple[int, int]:
    """Compute official N64 CIC-6102 CRC1 and CRC2 over rom[0x1000:0x101000]."""
    if len(rom) < ROM_TOTAL_SIZE:
        raise ValueError(f"ROM too small for CIC-6102 CRC: {len(rom)} < {ROM_TOTAL_SIZE}")
    t1 = t2 = t3 = t4 = t5 = t6 = CIC_6102_SEED
    for off in range(0x1000, 0x101000, 4):
        d = struct.unpack_from(">I", rom, off)[0]
        if ((t6 + d) & 0xFFFFFFFF) < t6:
            t4 = (t4 + 1) & 0xFFFFFFFF
        t6 = (t6 + d) & 0xFFFFFFFF
        t3 ^= d
        r = _rol32(d, d & 0x1F)
        t5 = (t5 + r) & 0xFFFFFFFF
        if t2 > d:
            t2 ^= r
        else:
            t2 ^= t6 ^ d
        t1 = (t1 + (t5 ^ d)) & 0xFFFFFFFF
    crc1 = (t6 ^ t4 ^ t3) & 0xFFFFFFFF
    crc2 = (t5 ^ t2 ^ t1) & 0xFFFFFFFF
    return crc1, crc2


def load_ipl3(path: Path) -> bytes:
    raw = path.read_bytes()
    if len(raw) == 0x0FC0:
        return raw
    if len(raw) >= 0x1000 and raw[:4] == b"\x80\x37\x12\x40":
        # Extract IPL3 region [0x40:0x1000] from a .z64 image (e.g. libdragon ipl3_prod.z64)
        return raw[0x40:0x1000]
    if len(raw) < 0x0FC0:
        return raw + b"\x00" * (0x0FC0 - len(raw))
    raise ValueError(f"Unexpected IPL3 size {len(raw)} bytes in {path}")


def main() -> int:
    default_ipl3 = Path(__file__).resolve().parent / "build" / "ipl3_stub.bin"
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "--ipl3",
        type=Path,
        default=default_ipl3,
        help="IPL3 binary (0x0FC0 B) or .z64 image with IPL3 at 0x40 (default: build/ipl3_stub.bin)",
    )
    ap.add_argument("--payload", type=Path, required=True, help="Raw linked payload binary at 0x8000_0400")
    ap.add_argument("--output", type=Path, required=True, help="Output .z64 ROM path")
    ap.add_argument("--title", default="RATTLEN64 HWPROBE", help="20-byte ASCII ROM title")
    args = ap.parse_args()

    ipl3 = load_ipl3(args.ipl3)
    payload = args.payload.read_bytes()
    max_payload = SENTINEL_OFFSET - 0x1000
    if len(payload) > max_payload:
        sys.exit(f"ERROR: payload ({len(payload)} B) exceeds {max_payload} B (sentinel at 0x{SENTINEL_OFFSET:X})")

    rom = bytearray(ROM_TOTAL_SIZE)

    # 64-byte N64 big-endian ROM header
    struct.pack_into(">I", rom, 0x00, 0x80371240)  # PI BSD Domain 1 config (big-endian .z64 magic)
    struct.pack_into(">I", rom, 0x04, 0x0000000F)  # Clock rate
    struct.pack_into(">I", rom, 0x08, ENTRY_POINT) # Program counter / boot entry
    struct.pack_into(">I", rom, 0x0C, 0x00001444)  # Release
    # 0x10..0x17: CRC1, CRC2 filled after assembling payload
    title_bytes = args.title.encode("ascii")[:20].ljust(20, b" ")
    rom[0x20:0x34] = title_bytes
    rom[0x3B:0x3F] = b"NHP\x45"                    # Game code "NHPE" (NTSC / USA)
    rom[0x3F] = 0x01                               # Version 1

    # IPL3 [0x40..0x1000]
    rom[0x40:0x1000] = ipl3

    # Payload [0x1000..]
    rom[0x1000:0x1000 + len(payload)] = payload

    # Fixed 16-byte PI DMA sentinel at ROM offset 0x10000 (PI 0x1001_0000)
    struct.pack_into(">4I", rom, SENTINEL_OFFSET, *SENTINEL_WORDS)

    # Compute and write official CIC-6102 CRC1/CRC2
    crc1, crc2 = compute_cic6102_crc(bytes(rom))
    struct.pack_into(">II", rom, 0x10, crc1, crc2)

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(rom)
    print(
        f"BUILT {args.output} size={len(rom)} payload={len(payload)} "
        f"entry=0x{ENTRY_POINT:08X} crc1=0x{crc1:08X} crc2=0x{crc2:08X}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
