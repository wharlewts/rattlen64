"""Reconstruct both fills of each MB116 case 2925 iteration from one entry state."""
from argparse import ArgumentParser
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
from struct import pack

from audit_pair import require
import position_loads as loads
import refresh_crossover as split


ARCHIVE = loads.TOOL/"vi-service.json"
BINARIES = {
    "00": "5701989087f2eac15444ce08abd812b4e10e1bb71fa196f0baf81c86e1b2cd1a",
    "01": "e04ee10bafc7b3388a099d4d845f6844c46a9dd2d830077cb3d145d448433c62",
    "10": "a1c0e67389f10e8d4d3562712bab4de3e3cb049a3fd66fa39a9fb20c24513f2d",
    "11": "6ed37d327f5b757104410c670ec73b4867920182a29b88ffd7831b5aa1b512ca",
}
LINE = 35750
HALF = LINE//2
# H_VIDEO 268..748, X_SCALE 0x200. Eight midpoints and two inactive tail slots.
OFFSETS = (2958,13773,16546,19319,22093,24866,27639,30412,33185,34572,34572,0)
FIXED = [0x320e, 320, 0x300000, 0x010c02ec, 0x200, 0x002501ff, 525, 3093]
FIELDS = ("refresh", "video", "vi_row", "alignment")
LOADS = 2048


def ceil9(ticks):
    return ticks+(-ticks % 9)


class Service:
    """Ticks relative to a common 18-tick boundary at the first setup load."""

    def __init__(self, seed):
        (self.t, self.bus, self.cpu_free, self.cpu_row, self.line, self.slot,
         self.vi_free, self.vi_row, elapsed, early) = seed
        require(all(type(n) is int for n in seed) and self.t in (0,6,12) and 0 <= elapsed < HALF
                and 0 <= self.slot <= 11 and self.cpu_row == 257 and self.vi_row < 512
                and self.bus % 9 == self.cpu_free % 9 == self.vi_free % 9 == 0
                and self.vi_free <= self.bus < self.cpu_free and early in (0,1), "entry state")
        self.early = early
        self.epoch = self.t-elapsed

    def snapshot(self):
        return self.t, self.bus, self.cpu_free, self.cpu_row, self.line, self.slot

    def background(self, arb):
        """Charge the part of each successive service interval exposed after arbitration."""
        refresh = vi = row = 0
        while self.line + OFFSETS[self.slot] <= arb:
            slot = self.slot
            at = self.line + OFFSETS[slot]
            self.slot += 1
            if slot == 10:
                self.line += LINE
                self.slot = 11 if self.early else 0
            if slot == 11:
                self.slot = 0
            if slot in (9,10):
                continue
            due = max(ceil9(at), self.bus)
            require(due <= arb, "overlapping deadlines")
            if slot == (11 if self.early else 0):
                self.bus = due+486
                self.cpu_free = max(self.cpu_free, self.bus)
                self.vi_free = max(self.vi_free, self.bus)
                refresh += max(0, self.bus-arb)
            if slot == 11:
                continue
            # The model evaluates the scanline at CPU dispatch, not the VI request time.
            hl = 81+(self.t-self.epoch)//HALF
            require(37 <= hl < 511, "outside the active window")
            target = ((hl-37)//2*640)//2048
            base = max(due, self.bus, self.vi_free)
            hit = base+99
            self.bus = hit+(45 if self.vi_row != target else 0)
            vi += max(0,hit-arb)-max(0,base-arb)
            row += max(0,self.bus-arb)-max(0,hit-arb)
            self.vi_free, self.vi_row = self.bus, target
        require(self.line+OFFSETS[self.slot] > max(arb,self.bus), "second arbitration required")
        return refresh, vi, row

    def fill(self, target):
        before = self.t
        arb = ceil9(before)+54
        require(self.cpu_row != target and max(self.bus,self.cpu_free,self.vi_free) <= arb,
                "wrong CPU row or inherited wait")
        refresh, vi, row = self.background(arb)
        start = max(arb,self.bus,self.cpu_free)
        require(start-arb == refresh+vi+row, "unattributed bus time")
        self.bus = start+99
        self.cpu_free = start+216
        self.cpu_row = target
        done = self.bus+81
        self.t = done+(-done % 6)+12
        align = ceil9(before)-before+(-done % 6)
        require(self.t-before == 246+refresh+vi+row+align, "unattributed clock time")
        return refresh, vi, row, align


def stream(state):
    """Alternating cache conflicts. Only the second fill contributes to the guest sum."""
    for _ in range(LOADS):
        for target, gap in ((261,10),(257,33)):
            entry = state.snapshot()
            parts = state.fill(target)
            yield entry, state.snapshot(), parts
            state.t += gap*6


def trace_hash(rows):
    h = sha256()
    for row in rows:
        h.update(pack(">6i", *row))
    return h.hexdigest()


def replay(seed):
    setup, measured = [], []
    snapshots = []
    for i, (before, after, parts) in enumerate(stream(Service(seed))):
        (measured if i % 2 else setup).append(parts)
        snapshots.extend((before,after))
    return trace_hash(snapshots), setup, measured


def guest(parts):
    ticks = sum(map(sum, parts))
    require(ticks % 6 == 0 and len(parts) == LOADS, "partial load clock")
    return LOADS*49+ticks//6


def reduce_trace(path, marker, order):
    label, *fields = marker.read_bytes().split()
    data = list(map(int,fields))
    early = int(order[1])
    require(label == b"VISEED" and len(data) == 16 and data[0] == 81 and
            data[2:10] == FIXED and data[12:14] == [early,early] and
            data[14] & 0x20000 and data[15] == LOADS, "wrong video or refresh state")
    snapshots = []
    total = 0
    raw = b"\n".join(line for line in path.read_bytes().splitlines() if line.startswith(b"VIP 152 "))
    rows = loads.points(raw)
    for index in range(LOADS):
        six = [next(rows) for _ in range(6)]
        total += loads.step(six, 2925, index, total)+8
        if not index:
            zero = six[0][10]//18*18
        for r in six[:4]:
            t,bus,free,row,line,slot = r[10:16]
            snapshots.append([t-zero, bus-zero, free-zero, row, line-zero, slot])
    require(next(rows,None) is None, "extra loads")
    seed = snapshots[0]+[data[10]-zero, data[11], data[1], early]
    return [seed,trace_hash(snapshots),total]


def inventory():
    for order, (corner, observer), i in product(BINARIES, split.KEYS, range(3)):
        key = corner+"-"+observer
        suffix = "-silent" if observer == "silent" else ""
        yield order, key, i, f"{order}-{corner}-next_vipos240{suffix}-{i}"


def build(traces, seeds):
    entries = {}
    for order, key, i, name in inventory():
        entries[name] = reduce_trace(traces/name,seeds/name,order)
    return dict(parent=sha256(split.ARCHIVE.read_bytes()).hexdigest(), runners=BINARIES, entries=entries)


def totals(parts):
    return list(map(sum, zip(*parts, strict=True)))


def check(doc):
    require(doc["parent"] == sha256(split.ARCHIVE.read_bytes()).hexdigest()
            and doc["runners"] == BINARIES, "wrong panel")
    parent = loads.read(split.ARCHIVE)
    split.score(parent)
    require(set(doc["entries"]) == {name for *_,name in inventory()}, "missing or extra job")
    output = {}
    for order,key,i,name in inventory():
        (seed, expected, total) = doc["entries"][name]
        target, start = parent["records"][order][key][i]
        require(seed[9] == int(order[1]) and [seed[0]-seed[4],seed[5]] == start, "wrong anchor")
        actual, a, b = replay(seed)
        require(expected == actual and guest(b) == total == target[2], "trace or guest mismatch")
        output[order,key,i] = totals(b)
    return output


def contrasts(rows):
    result = {}
    for order, observer in product(BINARIES, ("normal","silent")):
        cases = []
        for i in range(3):
            corners = [rows[order, k+"-"+observer, i] for k in loads.CORNERS]
            cases.append([d-c-b+a for a,b,c,d in zip(*corners, strict=True)])
        result[order+"-"+observer] = cases
    return result


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path, nargs=2, metavar=("TRACES","SEEDS"))
    args = parser.parse_args()
    panel = build(*args.build) if args.build else loads.read(ARCHIVE)
    values = contrasts(check(panel))
    print(json.dumps(panel if args.build else values,separators=(",", ":")))
