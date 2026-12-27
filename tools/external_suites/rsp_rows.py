"""Verify pinned reserved CP2 inputs and independently construct isolated SP rows."""

import argparse
import hashlib
import itertools
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

from rtl_rsp import compile_probe

ROMS = {
    "VEXTT": "d1dd6494102c433e07536a574921de13717dd38d78756544ab42b0e66886730c",
    "VEXTQ": "16fafc6927d1ce9a71a2ab6d5536ec7d43fd2f878ce0860647f63d1855f6b924",
    "VEXTN": "e6f063fb980aed273dd71cc63dcfa01573e98313b92a040a385d05f602c03940",
    "V073": "228a3323a0b9d9ca5c97a3e57ecbe56753c73f3c25e461afd17eae704ecc273c",
}


def vector(values):
    return struct.pack(">8H", *values)


def words(op):
    # LQV pair, consumer, SQV and VSAR for three slices, CFC2 for
    # VCO/VCC/VCE and stores. https://n64brew.dev/wiki/Reality_Signal_Processor/CPU_Core
    result = [
        0xC8002000,
        0xC8012001,
        (0x4A000000 if op == 63 else 0x4A010000) | op,
        0xE8002000,
    ]
    for i in range(3):
        result.extend([0x4B00001D + (i << 21), 0xE8002001 + i])
    for i in range(3):
        result.extend(
            [0x48480000 + (i << 11), (0xA0080040 if i == 2 else 0xA4080040) + 2 * i]
        )
    return struct.pack(">17I", *result, 13)


def add(x, y):
    return [(a + b) & 65535 for a, b in zip(x, y)]


def rows(base):
    zero = [0] * 8
    b = [0x11 + 0x2222 * i for i in range(8)]
    c = [x ^ 65535 for x in b]
    prev = last = low = zero
    for op in (base, base + 4):
        for i, (x, y) in enumerate(((zero, b), (b, b), (b, c), (c, c))):
            current = add(x, y)
            if op != 63:
                low = current
            table = current if op < 60 else (zero if op == 63 else add(prev, last))
            yield f"f{op:02x}_{i}", op, x, y, x if op == 63 else zero, low, table
            prev, last = table, y


def export(out, root=None):
    out.mkdir(parents=True)
    tasks = {}
    for base, (stem, pin) in enumerate(ROMS.items(), 56):
        if root:
            rom = (root / stem / f"RSPCP2{stem}.N64").read_bytes()
            if hashlib.sha256(rom).hexdigest() != pin:
                raise ValueError(stem)
            marker = 0x1CC08 if base == 59 else 0x1CC10
        for i, (name, op, x, y, vd, lo, guest) in enumerate(rows(base)):
            program = words(op)
            if root:
                pc = marker + 0x290 + 72 * (i // 4)
                acc = marker + 160 + 48 * i
                dest = marker + 32 + 16 * i
                if (
                    rom[pc : pc + 68] != program
                    or rom[acc : acc + 48] != bytes(32) + vector(guest)
                    or rom[dest : dest + 16] != vector(vd)
                ):
                    raise ValueError(name)
                for v in (x, y):
                    if vector(v) not in (
                        rom[marker + j : marker + j + 16] for j in (-16, 0, 16)
                    ):
                        raise ValueError("source")
            meta = {
                "op": op,
                "dma": True,
                "restart": False,
                "immediate": lo,
                "table": guest,
            }
            for k, data in (
                ("imem", program + bytes(92)),
                ("dmem", vector(x) + vector(y) + bytes.fromhex("a55a") * 80),
            ):
                meta[k + "_sha256"] = hashlib.sha256(data).hexdigest()
                (out / f"{name}.{k}").write_bytes(data)
            tasks[name] = meta
    (out / "tasks.json").write_text(json.dumps(tasks, indent=2) + "\n")


def expected_events():
    yield "ROW 0"
    n = 0
    for base in range(56, 60):
        for _, _, _, _, vd, lo, _ in rows(base):
            for i, v in enumerate([vd, [0] * 8, [0] * 8, lo]):
                yield f"STORE {i:02X} FFFF {vector(v).hex().upper()}"
            for mask in (3, 12, 16):
                yield f"STORE 04 {mask:04X} {'0' * 32}"
            n += 1
            yield f"ROW {n}"


def check(log):
    events = []
    for line in log.splitlines():
        if "assertion warning" in line and not re.search(
            r"@(3|27|33)ns:.*NUMERIC_STD.*metavalue", line
        ):
            raise ValueError(line)
        if "(report note): " in line:
            events.append(line.split("(report note): ")[1])
    for actual, want in itertools.zip_longest(events, expected_events()):
        if actual != want:
            raise ValueError(f"{actual} differs from {want}")
    return events


def replay(out, root, ghdl):
    # Zero flags and accumulator without resetting the core across rows.
    data = struct.pack(
        ">13I",
        0x48C00000,
        0x48C00800,
        0x48C01000,
        0xC8042000,
        0,
        0,
        0,
        0,
        0x4A042185,
        0,
        0,
        0,
        13,
    ) + bytes(300)
    table = json.loads((out / "tasks.json").read_bytes())
    for name, case in table.items():
        for key in ("imem", "dmem"):
            blob = (out / f"{name}.{key}").read_bytes()
            if hashlib.sha256(blob).hexdigest() != case[key + "_sha256"]:
                raise ValueError(name)
            data += blob
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        (work / "task.hex").write_text("".join(f"{x:02x}\n" for x in data))
        cmd = compile_probe(root, work, ghdl)
        args = [
            "-gtasks=33",
            "-gpaired=true",
            "--ieee-asserts=disable-at-0",
            "--assert-level=error",
        ]
        run = subprocess.run(
            cmd + args,
            cwd=work,
            timeout=40,
            check=True,
            stdout=subprocess.PIPE,
            text=True,
        )
        print("\n".join(check(run.stdout)))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    p.add_argument("--verify", type=Path)
    p.add_argument("--rtl", type=Path)
    p.add_argument("--ghdl", default="ghdl")
    a = p.parse_args()
    export(a.out, a.verify)
    if a.rtl:
        replay(a.out, a.rtl, a.ghdl)
