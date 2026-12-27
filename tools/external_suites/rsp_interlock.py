"""Window 30 synthetic controls for RSP register order and flag transfers."""

import argparse
import hashlib
import json
import struct
from pathlib import Path

from rsp_pair import task

# https://n64brew.dev/wiki/Reality_Signal_Processor/CPU_Core
# UNPINNED. All REGS, VSAR outputs, and initial LQV values are controlled.


def interlock():
    for gap in range(4):
        yield f"ins_gap{gap}", task(op=60, gap=gap)
    yield "ins_distinct", task(op=60, dest=2)
    for name in ("swap_fields", "swap_loads", "ctc2", "ctc2_both"):
        t = task(op=60, dest=2 if name == "ctc2_both" else 0)
        w = list(struct.unpack(">40I", t["imem"]))
        if name == "swap_loads":
            w[12], w[13] = w[13], w[12]
        if name in ("swap_fields", "ctc2_both"):
            w[14] ^= 0x10800
        if name.startswith("ctc2"):
            w[11] = 0x48C01000
        t["imem"] = struct.pack(">40I", *w)
        yield name, t


def quick():
    """V2,V4,V5 layout with flag transfers, using synthetic 3*7 sentinel."""
    for name, op in [(f"quick_{op:02x}", op) for op in range(60, 64)] + [
        ("no_ctc", 60),
        ("no_cfc", 60),
        ("neither", 60),
        ("earlier", 60),
        ("element", 60),
    ]:
        w = [0] * 40
        w[:6] = [0xC8042004, 0xC8052005, 0xC8002000, 0xC8012001, 0x4A000887, 0x4A00088E]
        if name not in ("no_ctc", "neither"):
            for i in range(3):
                w[6 + 2 * i : 8 + 2 * i] = [0x34010000, 0x48C10000 + (i << 11)]
        w[12:15] = [0xC8042002, 0xC8052003, 0x4A042880 + op]
        if name == "element":
            w[14] |= 15 << 21
        if name == "earlier":
            w[11:15] = w[12:15] + [0]
        if name not in ("no_cfc", "neither"):
            w[15:18] = [0x48500000, 0x48510800, 0x48521000]
        w[18:21] = [0x4B0000DD, 0x4B20011D, 0x4B40015D]
        w[26:32] = [
            0xE8002006,
            0xE8012007,
            0xE8022008,
            0xE8032009,
            0xE804200A,
            0xE805200B,
        ]
        w[35] = w[39] = 13
        d = [
            [3] * 8,
            [7] * 8,
            list(range(4, 12)),
            list(range(32, 40)),
            [1] * 8,
            [8] * 8,
        ] + [[0xA55A] * 8] * 6
        yield (
            name,
            {
                "op": op,
                "imem": struct.pack(">40I", *w),
                "dmem": b"".join(struct.pack(">8H", *v) for v in d),
                "restart": False,
                "dma": False,
            },
        )


def following():
    for name, op, word in (
        ("after_cfc", 60, 0x48500000),
        ("after_ctc", 60, 0x48C00000),
        ("after_mfc", 60, 0x48100000),
        ("after_mtc", 60, 0x48803800),
        ("after_lqv", 60, 0xC8072000),
        ("after_addiu", 60, 0x24100001),
        ("after_vnop", 60, 0x4A000037),
        ("sum_cfc", 28, 0x48500000),
        ("sum_mfc", 28, 0x48100000),
    ):
        t = task(op=op)
        w = list(struct.unpack(">40I", t["imem"]))
        w[15] = word
        t["imem"] = struct.pack(">40I", *w)
        yield name, t


def readback():
    c, x, e = 0x48500000, 0x48510800, 0x48521000
    for name, post in (
        ("first", [c, 0, 0]),
        ("second", [0, x, 0]),
        ("third", [0, 0, e]),
        ("first_two", [c, x, 0]),
        ("last_two", [0, x, e]),
        ("same", [c, c, c]),
        ("scalar", [0x24100001, 0x24110002, 0x24120003]),
        ("other_regs", [c, x, e]),
        ("vsum", [c, x, e]),
    ):
        t = next(quick())[1]
        w = list(struct.unpack(">40I", t["imem"]))
        w[15:18] = post
        if name == "vsum":
            w[14] = 0x4A04289C
        if name == "other_regs":
            t = task(op=60)
            w = list(struct.unpack(">40I", t["imem"]))
            w[15:18] = post
        t["imem"] = struct.pack(">40I", *w)
        t["op"] = w[14] & 63
        yield f"read_{name}", t


def aliases():
    for name, dest, post in (
        ("vs", 0, 0x48500800),
        ("vt", 1, 0x48500000),
        ("free", 2, 0x48500000),
        ("free_vce", 2, 0x48501000),
        ("free_mfc", 2, 0x48100000),
        ("free_ctc", 2, 0x48C00000),
        ("free_mtc", 2, 0x48803800),
        ("swap", 2, 0x48500000),
        ("high", 0, 0x48500000),
    ):
        t = task(op=60, dest=dest)
        w = list(struct.unpack(">40I", t["imem"]))
        w[15] = post
        if name == "swap":
            w[14] ^= 0x10800
        if name == "high":
            t = next(quick())[1]
            w = list(struct.unpack(">40I", t["imem"]))
            w[14] = 0x4A04293C
            w[26] = 0xE8042006
            w[18:21] = [0x4B00029D, 0x4B2002DD, 0x4B40031D]
            w[29:32] = [0xE80A2009, 0xE80B200A, 0xE80C200B]
        t["imem"] = struct.pack(">40I", *w)
        yield f"alias_{name}", t


def register_order():
    for mode in (
        "swap_c",
        "swap_d",
        "swap_e",
        "loads",
        "both",
        "shared",
        "target",
        "mfc",
        "nop",
    ):
        t = next(quick())[1]
        w = list(struct.unpack(">40I", t["imem"]))
        if mode.startswith("swap_") or mode in ("both", "target", "nop"):
            w[14] = 0x4A052080 + (
                int(mode[-1], 16) + 48 if mode.startswith("swap_") else 60
            )
        if mode in ("loads", "both"):
            w[12], w[13] = w[13], w[12]
        if mode == "shared":
            w[12] = 0
            w[14] = 0x4A0528BC
        if mode == "target":
            w[14] = 0x4A05217C
        if mode == "mfc":
            w[15] = 0x48100000
        if mode == "nop":
            w[15] = 0
        t["op"] = w[14] & 63
        t["imem"] = struct.pack(">40I", *w)
        yield f"order_{mode}", t


def holdout():
    # Fixed after candidate commit c9170d9. Seed 5+17, fresh 16+i and 144+i.
    for name, op, gap, after, swapped in [
        ("insert_d", 61, 0, 0x48530800, False),
        ("insert_e", 62, 0, 0x48130000, False),
        ("reverse_d", 61, 0, 0x48530800, True),
        ("reverse_e", 62, 0, 0x48130000, True),
        ("alu_d", 61, 1, 0x24100001, False),
        ("alu_e", 62, 2, 0x24100001, False),
        ("late_d", 61, 3, 0x24100001, True),
        ("late_e", 62, 3, 0x24100001, True),
        ("sum", 30, 0, 0x48530800, False),
    ]:
        t = task(op=op, dest=2, gap=gap)
        w = list(struct.unpack(">40I", t["imem"]))
        if not swapped:
            w[14 + gap] ^= 0x10800
        w[15 + gap] = after
        t["imem"] = struct.pack(">40I", *w)
        d = [[5] * 8, [17] * 8, list(range(16, 24)), list(range(144, 152))]
        t["dmem"] = b"".join(struct.pack(">8H", *v) for v in d) + t["dmem"][64:]
        yield f"hold_{name}", t


GROUPS = {
    "inshold": holdout,
    "insorder": interlock,
    "insflags": quick,
    "insafter": following,
    "insread": readback,
    "insalias": aliases,
    "insports": register_order,
}


def export(out, gen):
    out.mkdir(parents=True)
    table = {}
    for n, t in gen():
        row = {key: t[key] for key in ("dma", "restart", "op")}
        for k in ("imem", "dmem"):
            data = t[k]
            row[k + "_sha256"] = hashlib.sha256(data).hexdigest()
            (out / f"{n}.{k}").write_bytes(data)
        table[n] = row
    (out / "tasks.json").write_text(json.dumps(table, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    for profile, gen in GROUPS.items():
        export(a.out / profile, gen)
