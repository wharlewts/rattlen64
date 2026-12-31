"""Summarize private events without copying guest memory, code, task pointers or logs."""
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

from tools.sp_progress.run import BUDGETS, CASES, PANEL, compare, digest, require


class Summary:
    def __init__(self):
        self.pending = []
        self.tasks = []
        self.first = {}
        self.count = Counter()
        self.output = {}
        self.ai = 0
        self.read_totals = None
        self.dma = {}
        self.task_sources = set()
        self.linked = set()
        self.grouped = set()
        self.descriptors = hashlib.sha256()
        self.last = 0

    def descriptor(self, cycle, pc, fetch, index, value):
        if not self.pending:
            self.start = cycle, pc, fetch
        require(self.start == (cycle, pc, fetch) and index == len(self.pending), "descriptor order")
        self.pending.append(value)
        self.descriptors.update(value.to_bytes(4, "big"))
        if index != 15:
            return
        self.first.setdefault("launch", cycle)
        kind = self.pending[0]
        self.tasks.append(kind)
        if kind in (1, 2):
            self.first.setdefault(f"type{kind}", cycle)
        if self.dma.get(0xFC0, (0, 0))[0] == 63:
            self.count["descriptor_dma"] += 1
        if self.dma.get(0x1000) == (self.pending[3] - 1, self.pending[2] & 0xFFFFF8):
            self.count["boot_dma"] += 1
        self.dma.clear()
        self.current = self.pending
        self.pending = []
        self.task_sources.clear()

    def transfer(self, reg, value, mem, dram):
        if not self.tasks:
            return
        if reg == 2:
            for name, idx, imem in (("code", 4, True), ("data", 6, False), ("input", 12, False)):
                if bool(mem & 4096) == imem and self.current[idx] and dram == self.current[idx] & 0xFFFFF8:
                    if name not in self.task_sources:
                        self.task_sources.add(name)
                        self.count[name + "_dma"] += 1
            return
        require(reg == 3, "unexpected SP DMA register")
        self.write_output(value, dram, len(self.tasks))

    def write_output(self, value, dram, task):
        # Both paths align and wrap between rows. Bytes beyond 8 MiB are dropped.
        size = (value & 0xFF8) + 8
        stride = size + ((value >> 20) & 0xFF8)
        for row in range(1 + ((value >> 12) & 255)):
            base = (dram + stride * row) & 0xFFFFF8
            for block in range(base, min(base + size, 0x800000), 8):
                if task is None:
                    self.output.pop(block, None)
                else:
                    self.output[block] = task

    def audio(self, reg, value):
        if reg == 0:
            self.ai = value & 0xFFFFF8
        else:
            require(reg == 4, "unexpected AI register")
            size = value & 0x3FFF8
            self.count["ai_pairs"] += 1
            if size:
                self.count["ai_nonempty"] += 1
            writers = {self.output.get(i) for i in range(self.ai, self.ai + size, 8)}
            if writers and all(t and self.tasks[t-1] == 2 for t in writers):
                if len(writers) == 1:
                    self.count["ai_ranges"] += 1
                    self.linked.update(writers)
                else:
                    self.count["ai_grouped"] += 1
                    self.grouped.update(writers)

    def event(self, cycle, pc, tag, fetch, reg, value, mem, dram):
        require(self.last <= cycle and all(0 <= x < 2**32 for x in (pc, fetch, reg, value, mem, dram)),
                "SP event out of range")
        self.last = cycle
        require(not self.pending or tag == 9, "interrupted descriptor")
        if tag == 9:
            self.descriptor(cycle, pc, fetch, reg, value)
        elif tag in (1, 5):
            self.count["cpu_samples" if tag == 1 else "rsp_samples"] += 1
        elif tag in (2, 6):
            origin = "cpu" if tag == 2 else "rsp"
            offset = reg if tag == 2 else (reg - 8) * 4
            self.count[f"{origin}_dp_{offset}"] += 1
            self.first.setdefault(f"{origin}_dp_{offset}", cycle)
        elif tag == 3:
            self.audio(reg, value)
        elif tag == 4:
            if reg == 8:
                self.dma[mem] = value, dram
            else:
                require(reg == 12, "unexpected CPU SP DMA register")
                self.write_output(value, dram, None)
        elif tag == 7:
            self.transfer(reg, value, mem, dram)
        else:
            require(tag == 8 and value in (0, 1), "unexpected SP event")
            self.count["halts"] += 1
            self.count["breaks"] += value

    def finish(self, launches, cycles):
        require(not self.pending and self.last <= cycles and len(self.tasks) == launches, "bad launch count")
        require(self.read_totals is not None and len(self.read_totals) == 2, "missing DP counts")
        for actor, total in zip(("cpu", "rsp"), self.read_totals):
            require(self.count[actor + "_samples"] == min(64, total), "bad read count")
        return dict(first=self.first, events=dict(self.count), reads=self.read_totals,
                    descriptors=self.descriptors.hexdigest(), types=dict(Counter(str(x) if x in (1, 2) else "other" for x in self.tasks)),
                    linked_type2=len(self.linked), grouped_type2=len(self.grouped))


def inspect(path):
    data = Summary()
    end = None
    with path.open("rb") as stream:
        for line in stream:
            if line.startswith(b"SP "):
                data.event(*map(int, line.split()[1:]))
            elif line.startswith(b"READS "):
                require(data.read_totals is None, "duplicate DP counts")
                data.read_totals = list(map(int, line.split()[1:]))
            elif line.startswith(b"END "):
                end = list(map(int, line.split()[1:]))
    require(end is not None, "no end")
    return data.finish(end[4], end[0])


def summarize(folder, panel):
    require(digest(panel / "subset.json") == PANEL, "changed C1 subset")
    rows = json.loads((panel / "subset.json").read_bytes())["rows"]
    result = {}
    for slug in CASES:
        for budget, label in zip(BUDGETS, ("short", "full"), strict=True):
            path = folder / f"{slug}.{budget}"
            require(digest(panel / path.name) == rows[slug][label]["log"], "changed C1 log")
            compare(path, panel / path.name)
            result[path.name] = dict(raw=digest(path), **inspect(path))
    return dict(freeze=digest(folder / "freeze.json"), runs=result)


if __name__ == "__main__":
    print(json.dumps(summarize(*map(Path, sys.argv[1:])), indent=2, sort_keys=True))
