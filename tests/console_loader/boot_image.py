"""Wrap a loader payload using a locally provided libdragon boot image."""
from __future__ import annotations

import hashlib
import struct
from pathlib import Path
from typing import Any, Dict, Tuple

SCRIPT_DIR = Path(__file__).resolve().parent
MKZ64_PY = SCRIPT_DIR.parent / "hw_probes" / "mkz64.py"

N64_Z64_MAGIC = b"\x80\x37\x12\x40"
ENTRY_POINT = 0x80000400
IPL3_OFFSET = 0x0040
IPL3_END = 0x1000
IPL3_SIZE = IPL3_END - IPL3_OFFSET  # 4,032 B
STAGE2_ROM_START = 0x1000
STAGE2_ROM_END = 0x1900
STAGE2_PREFIX_SIZE = STAGE2_ROM_END - STAGE2_ROM_START  # 2,304 B
STAGE2_LEN_OFFSET = 0x1148
EXPECTED_STAGE2_LEN = 0x00000778
EXPECTED_CIC6102_TRAILER = bytes.fromhex("23a66d530235")

ELF_HEADER_TOTAL_SIZE = 0x60  # 52 B Elf32_Ehdr + 12 B pad + 32 B Elf32_Phdr
SENTINEL_OFFSET = 0x10000
SENTINEL_WORDS = (0xCAFEBABE, 0x1337C0DE, 0x0BADF00D, 0xFACEB00C)
SENTINEL_BYTES = struct.pack(">4I", *SENTINEL_WORDS)

MAX_ROM_SIZE_EXCLUSIVE = 0x03000000  # 48 MiB (N64P output begins at 0x03000000)
N64P_OUTPUT_START = 0x03000000
N64P_OUTPUT_END = 0x03006000
HOST_NONCE_OFFSET = 0x03F00FC0
CIC_6102_SEED = 0xF8CA4DDC


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _rol32(val: int, bits: int) -> int:
    bits &= 31
    return ((val << bits) | (val >> (32 - bits))) & 0xFFFFFFFF


def compute_cic6102_crc(rom: bytes) -> Tuple[int, int]:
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
    return (t6 ^ t4 ^ t3) & 0xFFFFFFFF, (t5 ^ t2 ^ t1) & 0xFFFFFFFF


def verify_libdragon_source(rom_path: Path, license_path: Path) -> Dict[str, Any]:
    lic_text = license_path.read_text(encoding="utf-8")
    if "public domain" not in lic_text.lower() or "unlicense.org" not in lic_text.lower():
        raise ValueError(f"Unexpected license content in {license_path}")

    rom_bytes = rom_path.read_bytes()
    if len(rom_bytes) < STAGE2_ROM_END or rom_bytes[:4] != N64_Z64_MAGIC:
        raise ValueError(f"Invalid .z64 reference ROM: {rom_path}")

    ipl3_stage1 = rom_bytes[IPL3_OFFSET:IPL3_END]
    if len(ipl3_stage1) != IPL3_SIZE:
        raise ValueError(f"Unexpected IPL3 Stage 1 length: {len(ipl3_stage1)}")
    if ipl3_stage1[-6:] != EXPECTED_CIC6102_TRAILER:
        raise ValueError(
            f"Unexpected IPL3 CIC-6102 trailer: {ipl3_stage1[-6:].hex()} != "
            f"{EXPECTED_CIC6102_TRAILER.hex()}"
        )

    stage2_len = struct.unpack_from(">I", rom_bytes, STAGE2_LEN_OFFSET)[0]
    if stage2_len != EXPECTED_STAGE2_LEN:
        raise ValueError(
            f"Unexpected libdragon Stage 2 length at 0x{STAGE2_LEN_OFFSET:x}: "
            f"0x{stage2_len:x} != 0x{EXPECTED_STAGE2_LEN:x}"
        )

    stage2_prefix = rom_bytes[STAGE2_ROM_START:STAGE2_ROM_END]
    if rom_bytes[STAGE2_ROM_END : STAGE2_ROM_END + 4] != b"\x7fELF":
        raise ValueError(
            f"Expected reference ELF magic at 0x{STAGE2_ROM_END:x} in {rom_path}"
        )

    return {
        "rom_path": str(rom_path),
        "rom_sha256": sha256_bytes(rom_bytes),
        "license_path": str(license_path),
        "license_sha256": sha256_bytes(lic_text.encode("utf-8")),
        "license_spdx": "Unlicense",
        "ipl3_stage1_bytes": ipl3_stage1,
        "ipl3_stage1_sha256": sha256_bytes(ipl3_stage1),
        "stage2_prefix_bytes": stage2_prefix,
        "stage2_prefix_sha256": sha256_bytes(stage2_prefix),
        "stage2_len": stage2_len,
    }


def build_minimal_elf32(payload_bin: bytes, entry: int = ENTRY_POINT) -> bytes:
    """Wrap a raw flat MIPS binary linked at `entry` in a 96-byte big-endian ELF32 image.

    Layout (all offsets 16-byte aligned for PI DMA safety):
      0x00..0x33  Elf32_Ehdr (52 B): EI_CLASS=1 (ELF32), EI_DATA=2 (MSB), e_entry=entry,
                  e_phoff=0x40, e_phentsize=32, e_phnum=1
      0x34..0x3F  Zero padding (12 B)
      0x40..0x5F  Elf32_Phdr (32 B): PT_LOAD, p_offset=0x60, p_vaddr=entry, p_paddr=entry,
                  p_filesz=len(payload_bin), p_memsz=len(payload_bin), p_flags=PF_R|PF_W|PF_X (7)
      0x60..      Untouched payload_bin bytes
    """
    if entry & 0x7 != 0:
        raise ValueError(f"Entry point 0x{entry:08x} must be 8-byte aligned for PI DMA")
    if len(payload_bin) == 0:
        raise ValueError("Empty payload binary")

    e_ident = b"\x7fELF\x01\x02\x01\x00" + (b"\x00" * 8)
    ehdr = e_ident + struct.pack(
        ">HHIIIIIHHHHHH",
        2,              # e_type = ET_EXEC
        8,              # e_machine = EM_MIPS
        1,              # e_version = EV_CURRENT
        entry,          # e_entry
        0x40,           # e_phoff (16-byte aligned)
        0,              # e_shoff
        0x20001101,     # e_flags (MIPS3, o32, noreorder)
        52,             # e_ehsize
        32,             # e_phentsize
        1,              # e_phnum
        0,              # e_shentsize
        0,              # e_shnum
        0,              # e_shstrndx
    )
    assert len(ehdr) == 52
    pad = b"\x00" * (0x40 - len(ehdr))
    phdr = struct.pack(
        ">IIIIIIII",
        1,                      # p_type = PT_LOAD
        ELF_HEADER_TOTAL_SIZE,  # p_offset = 0x60
        entry,                  # p_vaddr
        entry,                  # p_paddr
        len(payload_bin),       # p_filesz
        len(payload_bin),       # p_memsz
        7,                      # p_flags = PF_R | PF_W | PF_X (bit 0x1000 uncompressed = 0)
        0x10,                   # p_align
    )
    assert len(ehdr) + len(pad) + len(phdr) == ELF_HEADER_TOTAL_SIZE
    return ehdr + pad + phdr + payload_bin


def check_payload_envelope(rom: bytes, size: int, expected_sha256: str) -> None:
    """Verify the exact flat ELF format used by these local physical probes."""
    if rom[:4] != N64_Z64_MAGIC or rom[8:12] != ENTRY_POINT.to_bytes(4, "big"):
        raise ValueError("invalid cartridge byte order or entry")
    start = STAGE2_ROM_END + ELF_HEADER_TOTAL_SIZE
    if type(size) is not int or size <= 0 or start + size > min(len(rom), SENTINEL_OFFSET):
        raise ValueError("invalid physical payload bounds")
    payload = rom[start:start+size]
    if sha256_bytes(payload) != expected_sha256:
        raise ValueError("physical payload digest mismatch")
    if rom[STAGE2_ROM_END:start+size] != build_minimal_elf32(payload):
        raise ValueError("unexpected physical ELF header or load segment")


def verify_built_rom(
    rom_path: Path,
    payload_bin: bytes,
    src_info: Dict[str, Any],
) -> Dict[str, Any]:
    rom = rom_path.read_bytes()
    if len(rom) >= MAX_ROM_SIZE_EXCLUSIVE:
        raise ValueError(
            f"{rom_path.name}: size {len(rom)} >= 0x{MAX_ROM_SIZE_EXCLUSIVE:08x} (48 MiB limit)"
        )
    if rom[:4] != N64_Z64_MAGIC:
        raise ValueError(f"{rom_path.name}: bad .z64 magic {rom[:4].hex()}")

    header_entry = struct.unpack_from(">I", rom, 0x08)[0]
    if header_entry != ENTRY_POINT:
        raise ValueError(
            f"{rom_path.name}: header entry 0x{header_entry:08x} != 0x{ENTRY_POINT:08x}"
        )

    if rom[IPL3_OFFSET:IPL3_END] != src_info["ipl3_stage1_bytes"]:
        raise ValueError(f"{rom_path.name}: IPL3 Stage 1 bytes mismatch")
    if rom[STAGE2_ROM_START:STAGE2_ROM_END] != src_info["stage2_prefix_bytes"]:
        raise ValueError(f"{rom_path.name}: IPL3 Stage 2 prefix bytes mismatch")

    elf_off = STAGE2_ROM_END
    if rom[elf_off : elf_off + 4] != b"\x7fELF":
        raise ValueError(f"{rom_path.name}: missing ELF32 magic at 0x{elf_off:x}")
    payload_off = elf_off + ELF_HEADER_TOTAL_SIZE
    if payload_off + len(payload_bin) > SENTINEL_OFFSET:
        raise ValueError(
            f"{rom_path.name}: staged ELF payload end 0x{payload_off + len(payload_bin):x} "
            f"overlaps sentinel at 0x{SENTINEL_OFFSET:x}"
        )
    if rom[payload_off : payload_off + len(payload_bin)] != payload_bin:
        raise ValueError(f"{rom_path.name}: embedded .bin payload mismatch")

    check_payload_envelope(rom, len(payload_bin), sha256_bytes(payload_bin))
    if rom[SENTINEL_OFFSET : SENTINEL_OFFSET + 16] != SENTINEL_BYTES:
        raise ValueError(f"{rom_path.name}: PI DMA sentinel mismatch at 0x{SENTINEL_OFFSET:x}")

    crc1_stored, crc2_stored = struct.unpack_from(">II", rom, 0x10)
    crc1_calc, crc2_calc = compute_cic6102_crc(rom)
    if (crc1_stored, crc2_stored) != (crc1_calc, crc2_calc):
        raise ValueError(
            f"{rom_path.name}: CIC-6102 CRC mismatch stored=({crc1_stored:08x},{crc2_stored:08x}) "
            f"calc=({crc1_calc:08x},{crc2_calc:08x})"
        )

    return {
        "rom_size": len(rom),
        "rom_sha256": sha256_bytes(rom),
        "crc1": f"0x{crc1_stored:08x}",
        "crc2": f"0x{crc2_stored:08x}",
        "header_entry": f"0x{header_entry:08x}",
        "elf_rom_offset": f"0x{elf_off:08x}",
        "payload_rom_offset": f"0x{payload_off:08x}",
        "payload_size": len(payload_bin),
        "payload_sha256": sha256_bytes(payload_bin),
        "under_48mib": len(rom) < MAX_ROM_SIZE_EXCLUSIVE,
        "n64p_window_clear": len(rom) <= N64P_OUTPUT_START,
        "host_nonce_clear": len(rom) <= HOST_NONCE_OFFSET,
        "pi_sentinel_verified": True,
    }
