"""Offline SummerCart64 direct-ROM staging checks for the N64P lab."""
import argparse
import json
from pathlib import Path
import re

# https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/docs/01_memory_map.md
SLOTS = (0x03000000, 0x03002000, 0x03004000)
NONCE = 0x03F00FC0
SHADOW = 0x03FE0000


def layout(slots, nonce, size):
    if tuple(slots) != SLOTS or nonce != NONCE or size != 0x6000:
        raise ValueError("unexpected N64P cart offsets")
    if slots[0] + size > nonce or nonce + 8 > SHADOW:
        raise ValueError("overlapping slots or ROM shadow")


def field(info, key):
    values = re.findall(r"^[ \t]*" + re.escape(key) + r":[ \t]*(.*)$", info, re.M)
    if len(values) != 1:
        raise ValueError("missing or duplicate " + key)
    return values[0].strip()


def configuration(info, raw):
    # Firmware returns the raw SCR & (1 << 2) mask.
    # https://github.com/Polprzewodnikowy/SummerCart64/blob/v2.20.2/sw/controller/src/cfg.c#L323-L325
    if field(info, "Firmware version") == "v2.20.2" and raw != 4:
        raise ValueError("unexpected v2.20.2 write mask")
    if raw not in (1, 4) or field(info, "ROM write") != "Enabled":
        raise ValueError("ROM write readback disagrees")
    if field(info, "Boot mode") != "ROM (direct)":
        raise ValueError("direct boot required")


def check(stage):
    configuration(stage["sc64_info"], stage["rom_write_cfg1"])
    layout([int(s, 16) for s in stage["cleared_slots"]], stage["nonce_offset"], 0x6000)
    if not all(stage[k] is True for k in ("staged", "info_confirmed", "nonce_verified")):
        raise ValueError("incomplete staging")
    nonce = stage["nonce"]
    if not re.fullmatch("[0-9a-fA-F]{16}", nonce) or not int(nonce, 16):
        raise ValueError("invalid nonce")
    return int(nonce, 16)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", type=Path, nargs="+")
    args = parser.parse_args()
    unique = {check(json.loads(p.read_bytes())) for p in args.files}
    if len(unique) != len(args.files):
        parser.error("duplicate staging nonce")
    print(len(unique), "distinct staging records checked")
