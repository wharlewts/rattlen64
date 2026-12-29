"""Independently check linked instructions, the entire resident pad and paired payloads."""
from pathlib import Path
import re
import struct
import sys

from audit_pair import require

GROUPS = tuple("next_aioff"+str(i) for i in range(44))
INDICES = {"initial": range(8), "phase": range(8,32), "target": range(32,44)}
BASE = 0x80000690
TRIGGER = 0x800007F4
FIRST = 0x80000854
IRQ = 0x8D2E0008
STATUS = 0x8D0B000C
LEN = 0x8D0D0004
SUBMIT = 0xAD060004
ENABLE = 0xAD070008


def idle(delta):
    return [0x27390001, 0x3C0D0010, STATUS, 0x016C7024, 0x11C00005,
            0x25ADFFFF, 0x15A0FFFB, 0, 0x10000000 | delta, 0]


def snapshot(offset, swapped=False):
    return [*([LEN, STATUS] if swapped else [STATUS, LEN]), IRQ,
            *([0x1825] if offset == 12 else []),
            0x016C5824, 0x31CE0004, 0x016E5825, 0x000D68C0, 0x016D5825, 0xAC8B0000 | offset]


def kernel(index):
    require(type(index) is int and index in range(44), "unknown AI offset profile")
    pre, trigger = (SUBMIT, ENABLE) if index & 2 else (ENABLE, SUBMIT)
    phase = index//8 - 1
    block = [] if phase < 0 else [0, 0, 0, 0, 0x10000003-phase, 0, 0, 0]
    local = index >= 32
    if local:
        block = [0x34034149, 0x38AE000F, 0x01CF7025, 0x15C0000B, 0, 0x10000009-(index-32)//4, *([0]*9)]
    shift = len(block)+int(local)
    words = [
        0x00801025, 0x3C08A450, 0x3C09A430, 0x3C0CC000, 0x358C0001, 0x0000C825,
        *idle(135+shift), 0xAD000008, 0xAD00000C, 0x016C5824, 0xAC4B0004, 0x8D2B0008,
        0x316B0004, 0xAC4B0008, 0x3C0AA02A, 0x3C0D0001, 0xAD400000, 0x25ADFFFF,
        0x15A0FFFD, 0x254A0004, 0xF, 0x3C0A002A, 0x340B05EF, 0xAD0B0010, 0x340B000F,
        0xAD0B0014, 0x24440010, *([0x38AF0001] if local else []), 0x2825, 0x340D2000, 0x25ADFFFF, 0x15A0FFFE, 0,
        0xAD00000C, *snapshot(0), 0xAD0A0000, 0x34060008, 0x34070001, pre, *snapshot(4),
        0x340D2000 if index & 4 and not local else 0x340D0040, 0x25ADFFFF, 0x15A0FFFE, 0, *snapshot(8),
        0xAD00000C, 0x3C188000, 0x27180854+4*shift, 0xBF14FFA4, 0xBF14FFC4, 0xBF14FFE4, 0xBF140004,
        0xF, *block, 0x56880, 0x030DC023, 0 if local else 0x34034149, 0x03000008, trigger, *([0]*23),
        *snapshot(12, index & 1), *idle(18), 0xAD000008, 0xAD00000C, *snapshot(16),
        0x24A50001, 0x2CAB0018, 0x1560FF92-len(block), 0x24840014, 0x3C194149, 0x37394F31,
        0xAD00000C, STATUS, 0x016C5824, 0xAC4B000C, 0x03E00008, 0xAC590000,
    ]
    return struct.pack(f">{156+shift}I", *words)


def check_image(i, dis, rom):
    end = BASE+len(kernel(i))
    labels = re.findall(r"^([0-9a-f]{8}) <(probe_aioff(?:_end)?)>:$", dis, re.M)
    require(labels == [("80000690", "probe_aioff"), (f"{end:08x}", "probe_aioff_end")],
            "wrong kernel boundary")
    require(rom[:4] == bytes.fromhex("80371240") and len(rom) == 0x101000 and
            rom[0x1290:0x1290+len(kernel(i))] == kernel(i), "kernel instruction drift")


def images(root, study="initial"):
    indices = INDICES[study]
    data = {}
    for suffix in ("", "-silent"):
        for i in indices:
            group = GROUPS[i]
            path = root/(group+suffix)
            rom = path.with_suffix(".z64").read_bytes()
            check_image(i, path.with_suffix(".dis").read_text(), rom)
            data[i, bool(suffix)] = rom
            if i != indices.start:
                ref = data[indices.start, bool(suffix)]
                end = 0x1290+len(kernel(i))
                require(rom[64:0x1290] == ref[64:0x1290] and rom[end:] == ref[end:],
                        "unmatched observer payload")
            if 16 <= i < 32 or i >= 36:
                first = data[(8+i%8 if i < 32 else 32+i%4), bool(suffix)]
                branch = 0x1000+(0x7f4 if i < 32 else 0x7fc)-0x400
                require(first[64:branch+3] == rom[64:branch+3] and
                        first[branch+3] != rom[branch+3] and first[branch+4:] == rom[branch+4:],
                        "pre-trigger treatment must change only one branch byte")
    return data


if __name__ == "__main__":
    option = sys.argv[2:]
    study = {(): "initial", ("--phase",): "phase", ("--target",): "target"}[tuple(option)]
    print("Checked", len(images(Path(sys.argv[1]), study)), "AI offset images")
