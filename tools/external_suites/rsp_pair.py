"""Hand-encoded synthetic SP tasks for the Window 24 loader."""

import argparse
import hashlib
import json
import struct
from pathlib import Path

# https://n64brew.dev/wiki/Reality_Signal_Processor/CPU_Core
# Loaded extents in bytes. SP_PC resumes just after the optional BREAK.
RESUME = 48
SEED = 24  # Fixed table, no PRNG.
REGS = ("v0", "v1", "v2", "hi", "mid", "lo")
OPS = (28, 30, 31, 60, 61, 62, 63)


def cases():
    for name, args in [
        ("continuous", {}),
        ("restart", {"restart": True}),
        ("repeat_mul", {"repeat": True}),
        ("dma", {"dma": True}),
        ("zero_acc", {"zero": True}),
        ("alias_v1", {"dest": 1}),
        ("independent", {"dest": 2}),
        ("gap1", {"gap": 1}),
        ("v30", {"op": 30, "gap": 1, "dest": 1}),
        ("v31", {"op": 31, "dest": 2}),
        ("direct", {"direct": True}),
        ("delayed", {"gap": 4}),
        ("mul_only", {"op": None}),
        ("vinst", {"op": 60}),
        ("vinsq", {"op": 61}),
        ("vinsn", {"op": 62}),
        ("vnull", {"op": 63}),
    ]:
        yield name, task(**args)


def task(
    op=28,
    gap=0,
    dest=0,
    restart=False,
    repeat=False,
    dma=False,
    zero=False,
    direct=False,
):
    # DMEM blocks 0..5 inputs, 6..11 poisoned outputs. VMUDM seeds all
    # three slices independently of any preceding task on this machine.
    data = [
        [1] * 8,
        [8] * 8,
        list(range(4, 12)),
        list(range(32, 40)),
        [0 if zero else 0xFFFD] * 8,
        [0x7001] * 8,
    ] + [[0xA55A] * 8] * 6
    code = [0] * 40
    code[:5] = [0xC8002000, 0xC8012001, 0xC8022000, 0xC8042004, 0xC8052005]
    if direct:
        code[:2] = [0xC8002002, 0xC8012003]
    code[8] = 0x4A052185
    code[10] = code[8] if repeat else 0
    code[11] = 13 if restart else 0
    if not direct and op is not None:
        code[12:14] = [0xC8002002, 0xC8012003]
    if op is not None:
        code[14 + gap] = 0x4A010000 | dest << 6 | op
    code[19:22] = [0x4B00029D, 0x4B2002DD, 0x4B40031D]
    code[26:32] = [
        0xE8002006,
        0xE8012007,
        0xE8022008,
        0xE80A2009,
        0xE80B200A,
        0xE80C200B,
    ]
    code[35] = code[39] = 13
    return {
        "op": op,
        "gap": gap,
        "dest": dest,
        "restart": restart,
        "dma": dma,
        "repeat": repeat,
        "zero": zero,
        "direct": direct,
        "imem": struct.pack(">40I", *code),
        "dmem": b"".join(struct.pack(">8H", *v) for v in data),
    }


def prediction(case, delayed):
    op = case["op"]
    regs = [list(range(4, 12)), list(range(32, 40)), [1] * 8]
    acc = [0, 0, 0] if case["zero"] else [0xFFFF, 0xFFFE, 0xAFFD]
    regs.extend([[word] * 8 for word in acc])
    if op is None:
        regs[:2] = [[1] * 8, [8] * 8]
    elif op != 63:
        old = delayed and not case["direct"] and op in OPS[:3]
        regs[5] = [
            (1 if old and case["gap"] == 0 else a)
            + (8 if old and case["gap"] < 2 else b)
            for a, b in zip(*regs[:2])
        ]
        regs[case["dest"]] = [0] * 8
    return dict(zip(REGS, regs))


def export(out):
    out.mkdir(parents=True, exist_ok=False)
    table = {}
    for name, case in cases():
        meta = dict(
            case,
            seed=SEED,
            immediate=prediction(case, False),
            delayed=prediction(case, True),
        )
        for memory in ("imem", "dmem"):
            data = meta.pop(memory)
            (out / f"{name}.{memory}").write_bytes(data)
            meta[memory + "_sha256"] = hashlib.sha256(data).hexdigest()
        table[name] = meta
    (out / "tasks.json").write_text(json.dumps(table, indent=2) + "\n")


def replay(root, work, ghdl):
    from rtl_rsp import compile_probe, simulate

    cmd = compile_probe(root, work, ghdl)
    for name, case in cases():
        # RSP_core starts with completed memory. The DMA control shares
        # the same bytes as continuous and adds no RTL coverage.
        if case["dma"]:
            continue
        data = case["imem"] + case["dmem"]
        (work / "task.hex").write_text("".join(f"{x:02X}\n" for x in data))
        restart = case["restart"]
        flags = ["-gpaired=true", "-grestart=" + str(restart).lower()]
        rows = simulate(cmd, work, flags, restart, paired=True)
        regs = {
            reg: list(struct.unpack(">8H", bytes.fromhex(rows[i + 6])))
            for i, reg in enumerate(REGS)
        }
        print(name, json.dumps(regs))
        if regs != prediction(case, False):
            raise ValueError(f"unexplained RTL discrepancy at {name}")


if __name__ == "__main__":
    import tempfile

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--rtl", type=Path)
    parser.add_argument("--ghdl", default="ghdl")
    args = parser.parse_args()
    export(args.out)
    if args.rtl:
        with tempfile.TemporaryDirectory() as tmp:
            replay(args.rtl, Path(tmp), args.ghdl)
