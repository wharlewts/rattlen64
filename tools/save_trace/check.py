"""Validate private trace transport and compare C1 output without reclassifying."""
from hashlib import sha256
from pathlib import Path
import sys

from tools.rom_runner.c1 import parse, require, unpack
from tools.save_trace.run import LIMIT


def transaction(line):
    if line.startswith("SAVE "):
        cycle, pc, kind, phys, width, value, status, page = unpack(line, "SAVE", 8)
        require(kind in (0, 1, 2) and width in (1, 2, 4) and value < 1 << (8 * width),
                "invalid CPU access")
    else:
        (cycle, pc, direction, phys, dram, raw, page, status,
         cart_end, dram_end, high, low) = unpack(line, "DMA", 12)
        require(direction in (0, 1) and dram < 1 << 24 and not dram & 1
                and raw < 1 << 32 and max(high, low) < 1 << 32, "invalid PI DMA")
        require(cart_end == phys + ((raw & 0xFFFFFF) | 1) + 1 and not dram_end & 7,
                "invalid PI progression")
    require(not pc & 3 and 0x08000000 <= phys < 0x10000000 and page <= 15
            and status < 1 << 32, "invalid Domain 2 event")
    return cycle


def compare(baseline, trace):
    original, save, dma, uses = [], [], [], []
    last = 0
    for raw in trace.splitlines(keepends=True):
        line = raw.decode("ascii").removesuffix("\n")
        require(not line.startswith("AMBIGUOUS_PI "), "multiple PI transfers in a step")
        if line.startswith(("SAVE ", "DMA ")):
            cycle = transaction(line)
            require(last <= cycle, "transaction reordering")
            last = cycle
            (save if line.startswith("SAVE ") else dma).append(line)
        elif line.startswith("USE "):
            row = unpack(line, "USE", 10)
            require(dma and row[0] == int(dma[0].split()[1]) + len(uses)
                    and row[0] >= last, "broken CPU window")
            last = row[0]
            uses.append(row)
        else:
            original.append(raw)
    require(b"".join(original) == baseline, "C1 output changed")
    require(len(uses) == 100001 and dma and save and last <= LIMIT, "incomplete trace")
    return save, dma, uses


def witness(save, dma, uses):
    """Check the previously recorded diagnostic, never a future device candidate."""
    require(len(save) == 74258 and len(dma) == 513, "missing transfer")
    cpu = [unpack(line, "SAVE", 8) for line in save]
    commands = [0xD2, None, 0xD2, None, 0xE1] + [0xF0] * 512 + [0x4B, 0x78]
    for index, (cycle, pc, kind, addr, width, value, status, page) in enumerate(cpu):
        cmd = commands[index] if index < len(commands) else None
        expected = ((0x8005BFBC, 0, 0x08000000, 0xFFFFFFFF) if cmd is None
                    else (0x8005C188, 1, 0x08010000, cmd << 24))
        require((pc & 0xFFFFFFFF, kind, addr, value) == expected and
                (width, status, page) == (4, 0, 15), "unexpected access")
    for index, line in enumerate(dma):
        cycle, pc, direction, cart, dram, raw, page, status, end, dest, hi, lo = unpack(line, "DMA", 12)
        offset = ((index - 1) % 128) * 128 if index else 0
        expected = (0x243740 + offset, 127) if index else (0xEBD80, 7)
        require(cpu[index+4][0] < cycle < cpu[index+5][0] and
                (pc & 0xFFFFFFFF, direction, cart, page, status) ==
                (0x8005D968, 1, 0x08000000 + offset, 15, 0) and
                (dram, raw) == expected and dest == dram + raw + 1, "unexpected transfer")
        if not index:
            require((cycle, hi, lo) == (26051743, 0xFFFFFFFF, 0xFFFFFFFF), "wrong ID")
    for i, phys, op, reg in ((835, 0xEBD80, 35, 2), (836, 0xC9EA8, 43, 2),
                             (837, 0xEBD84, 35, 2), (838, 0xC9EAC, 43, 2),
                             (849, 0xC9EAC, 35, 3)):
        row = uses[i]
        require(row[3] == phys and row[2] >> 26 == op and (row[2] >> 16) & 31 == reg
                and row[5 if op == 43 else 6] == 2**64 - 1, "lost ID operand")
    for i, pc, rhs in ((850, 0x80057384, 0), (854, 0x80057394, 0x00C2001E)):
        row = uses[i]
        require(row[1] & 0xFFFFFFFF == pc and row[2] >> 26 == 4 and (row[2] >> 21) & 31 == 3
                and row[4:6] == [2**64 - 1, rhs] and row[9] == row[1] + 8, "wrong ID branch")


def verify(folder):
    for budget in (20_000_000, LIMIT):
        path = folder / f"baseline.{budget}"
        baseline = parse(path, budget, 1, 4, 0)
        require(baseline["cic_seed"] == 63, "unexpected boot")
        trace = (folder / f"trace.{budget}").read_bytes()
        if budget != LIMIT:
            require(trace == path.read_bytes() and sha256(trace).hexdigest() ==
                    "111cb57434b5f1ce87ad843d3ab0a883ae576599a58b61d140c7cbe034fc9b49",
                    "unexpected early event")
    save, dma, uses = compare(path.read_bytes(), trace)
    witness(save, dma, uses)
    require(sha256(trace).hexdigest() ==
            "3b4f24ec0f144b5858bcafa059a747eae26fdc174d35ee3d0b95f468fc210517",
            "recorded trace changed")
    print(len(save), "CPU events,", len(dma), "PI transfers,", len(uses), "CPU steps")


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
