"""Replay the observed guest scheduling transfers from stage two."""
from pathlib import Path
import sys

from tools.sp_progress.run import CASES, require


def observe(path, through):
    rows = {}
    with path.open("rb") as stream:
        for line in stream:
            if line.startswith(b"SP "):
                t, pc, tag, aux, reg, val, mem, dram = map(int, line.split()[1:])
                if t > through:
                    break
                rows.setdefault(t, []).append((tag, pc, aux, reg, val, mem, dram))
    return rows


def at(rows, cycle, *expected):
    require(any(row[:len(expected)] == expected for row in rows.get(cycle, [])),
            f"changed event at {cycle}")


def stores(rows, address):
    return [(t, row[4]) for t, events in rows.items() for row in events
            if row[0] == 11 and row[3] == address]


def gt(now, deferred):
    at(now, 23464528, 12, 0x80055EBC, 0, 0x1A10B0)
    at(now, 23464754, 11, 0x80051CB4, 0x80051CB0, 0xA9C00, 0x800F1458)
    at(now, 23464826, 10, 0x80051E1C, 0x80055EC0, 0x800F3538)
    at(deferred, 23605615, 12, 0x80055EBC, 0, 0x1A10B0)
    at(deferred, 23605722, 11, 0x80051C88, 0x80051C44, 0xF1368, 0x800F1458)
    at(deferred, 23605724, 11, 0x80051C90, 0x80051C44, 0xF1460, 0x800F1368)
    at(deferred, 23605735, 11, 0x80051CB4, 0x80051CB0, 0xA9C00, 0x800C6ED0)
    at(deferred, 23605825, 10, 0x80051E1C, 0x80048534, 0x800CD108)
    at(deferred, 23800842, 11, 0x80048918, 0x80048874, 0xDB314, 0x800EEDE8)
    at(deferred, 23800851, 11, 0x8004894C, 0x80048874, 0xDB304, 1)
    at(deferred, 23800904, 11, 0x80051C88, 0x80048454, 0xA9BF8, 0x800F1160)
    at(deferred, 23801227, 11, 0x80051CB4, 0x80051CB0, 0xA9C00, 0x800F1160)
    at(deferred, 23801299, 10, 0x80051E1C, 0x80048778, 0x800F0D80)
    at(deferred, 23801313, 11, 0x800487AC, 0x80048778, 0xF0DEC, 0x800EEDE8)
    at(deferred, 23801329, 11, 0x800487FC, 0x80048778, 0xDB304, 0)
    at(deferred, 23801402, 11, 0x80056670, 0x8004BC18, 0x1A1070, 1)
    at(deferred, 23801749, 4, 0x80056924, 0, 8, 63, 0xFC0, 0x1A1070)
    at(deferred, 23801863, 9, 0x80056548, 0, 0, 1)
    require(stores(now, 0xF1338) == [] and stores(deferred, 0xF1338) == [(24399956, 1)],
            "unexpected count change")


def nightmare(now, deferred):
    at(now, 30006517, 12, 0x800885B4, 0, 0x12EA00)
    at(now, 30006844, 10, 0x80081144, 0x800885B8, 0x8012CFE0)
    at(deferred, 30162125, 12, 0x800885B4, 0, 0x12EA00)
    at(deferred, 30162333, 10, 0x80081144, 0x80081F68, 0x800C1F48)
    require(not stores(now, 0x9FF40) and stores(deferred, 0x9FF40) == [(30415366, 0x800B93E0)],
            "different callback write")


def check(root):
    for slug, test, stop in ((CASES[0], nightmare, 31000000), (CASES[1], gt, 24400000)):
        test(*(observe(root / f"{slug}.250000000.{mode}.log", stop) for mode in ("now", "defer")))
        print(slug, "matched")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
