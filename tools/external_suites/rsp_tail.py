"""RSP reserved 3C..3F controls after a separate sum and VSAR."""

import argparse
import hashlib
import json
import struct
import tempfile
from pathlib import Path

from rsp_pair import REGS
from rtl_rsp import compile_probe, simulate


def vector(xs):
    return struct.pack(">8H", *xs)


def vectors(seed):
    b = [seed + 0x2222 * i for i in range(8)]
    c = [x ^ 0xFFFF for x in b]
    return b, c


def programs():
    for op in range(60, 64):
        yield f"guest_{op:02x}", task(op)
    for op in range(60, 64):
        yield f"gap_{op:02x}", task(op, gap=3)
    yield "vnull_fields", task(63, vt=1)


def task(op, gap=0, vt=None, seed=17):
    # https://n64brew.dev/wiki/Reality_Signal_Processor/CPU_Core
    # UNPINNED. Prior 38..3B sum with V0=V1=C then VSAR LO -> V0.
    if vt is None:
        vt = 0 if op == 63 else 1
    b, c = vectors(seed)
    zero = [0] * 8
    d = [c, c, zero, b, zero, [0x5555] * 8] + [[0xA55A] * 8] * 6
    w = [0] * 40
    w[:4] = [0xC8042004, 0xC8002000, 0xC8012001, 0xC8022005]
    w[5] = 0x4A042185
    w[7:9] = [0x4A010000 + (op - 4), 0x4B40001D]
    w[11:14] = [13, 0xC8002002, 0xC8012003]
    # SQV keeps the consumer's destination before VSAR reuses V0.
    # Capture the same sequence into non-overlapping output blocks.
    i = 14 + gap
    w[i : i + 8] = [
        0x4A000000 + (vt << 16) + op,
        0xE8002006,
        0x4B00001D,
        0xE8002009,
        0x4B20001D,
        0xE800200A,
        0x4B40001D,
        0xE800200B,
    ]
    w[27:29] = [0xE8012007, 0xE8022008]
    w[35] = w[39] = 13
    return {
        "op": op,
        "gap": gap,
        "vt": vt,
        "seed": seed,
        "dma": False,
        "restart": True,
        "imem": struct.pack(">40I", *w),
        "dmem": b"".join(map(vector, d)),
    }


def expected(t, mode):
    b, c = vectors(t["seed"])
    zero = [0] * 8
    if t["op"] == 63:
        low = zero if mode == "clear" else [(x * 2) & 65535 for x in c]
    elif mode == "delayed" and t["gap"] == 0:
        low = [(x * 3) & 65535 for x in c]
    else:
        low = b
    return dict(zip(REGS, [zero, b, [0x5555] * 8, zero, zero, low]))


def export(out):
    out.mkdir(parents=True)
    data = {}
    for n, t in programs():
        row = dict(t)
        for k in ("imem", "dmem"):
            blob = row.pop(k)
            (out / f"{n}.{k}").write_bytes(blob)
            row[k + "_sha256"] = hashlib.sha256(blob).hexdigest()
        for mode in ("immediate", "delayed", "clear"):
            row[mode] = expected(t, mode)
        data[n] = row
    (out / "tasks.json").write_text(json.dumps(data, indent=2) + "\n")


def run(root, work, ghdl):
    cmd = compile_probe(root, work, ghdl)
    for n, t in programs():
        (work / "task.hex").write_text(
            "".join(f"{b:02x}\n" for b in t["imem"] + t["dmem"])
        )
        rows = simulate(cmd, work, ["-gpaired=true", "-grestart=true"], True, True)
        reg = {
            key: list(struct.unpack(">8H", bytes.fromhex(rows[i + 6])))
            for i, key in enumerate(REGS)
        }
        print(n, json.dumps(reg))
        if reg != expected(t, "immediate"):
            raise ValueError(n)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--rtl", type=Path)
    p.add_argument("--ghdl", default="ghdl")
    args = p.parse_args()
    export(args.out)
    if args.rtl:
        with tempfile.TemporaryDirectory() as tmp:
            run(args.rtl, Path(tmp), args.ghdl)
