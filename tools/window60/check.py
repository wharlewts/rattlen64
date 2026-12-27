"""Local diagnostics for the V073 guest conflict. Never modifies inputs or scores."""
import argparse
import hashlib
import json
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "external_suites"))
import rsp_rows

ROWS = list(rsp_rows.rows(59))
MARKER = 0x1CC08
PCS = (0x8001249C, 0x80015B88, 0x80019274, 0x8001C960)
MODES = ("default", "pipeline")
PHASES = (8, 12, 36, 40, 68)
PROBE = "ba151bd260e03e9c77d8589af0688527febe0691aced2ba36d1e076285a042f6"
SEALS = (
    "a176a0f416dc8510067385df0313ac20bf20ec2f9ffb000d5269dfb4a1d125c3",
    "9c47b2e8ad841f43c976e1839e60d348fcb7ecb018825a19aaaac0311e40e198",
    "109b4bbb3c1427262f6c825ffb05ad7c461b0c33a0e39fd8b10c9293d4a2d9b0",
)


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_image(rom):
    require(digest(rom) == rsp_rows.ROMS["V073"], "guest hash")
    for i, (name, op, _, _, dest, _, guest) in enumerate(ROWS):
        program = MARKER + 0x290 + 72 * (i // 4)
        require(rom[program:program + 68] == rsp_rows.words(op), name)
        vd = MARKER + 32 + 16 * i
        require(rom[vd:vd + 16] == rsp_rows.vector(dest), name)
        acc = MARKER + 160 + 48 * i
        require(rom[acc:acc + 48] == bytes(32) + rsp_rows.vector(guest), name)
    for pc in PCS:
        # LD t0,32(a0) and LD t1,32(a0) use separate bases.
        pos = pc & 0x1FFFFFFF
        require(rom[pos - 16:pos - 12] == bytes.fromhex("dc880020"), "actual load")
        require(rom[pos - 4:pos + 4] == bytes.fromhex("dc890020 15090033"), "comparison")


def read_event(lines, kind, count):
    parts = next(lines, "").split()
    require(len(parts) == count + 1 and parts[0] == kind, f"expected {kind}")
    return [int(x) for x in parts[1:]]


def lane_phase(lines, row, phase, prev, last_step):
    _, op, x, y, dest, low, _ = ROWS[row]
    stored = []
    for lane in range(8):
        fields = read_event(lines, "lane", 14)
        i, p, step, j, fn, v0, v1, hi, mid, lo, store, co, cc, ce = fields
        where = f"row {row} pc {phase:#x} lane {lane}"
        require((i, p, j, fn) == (row, phase, lane, op), where)
        if lane == 0:
            require(step > last_step, where)
            last_step = step
        require(step == last_step, where)
        require((hi, mid, co, cc, ce) == (0, 0, 0, 0, 0), where)
        expected = x if phase == 8 else (dest if phase == 12 else low)
        require((v0, v1) == (expected[lane], y[lane]), where + " vectors")
        require(lo == (prev if phase == 8 else low)[lane], where + " ACC_LO")
        if phase >= 40:
            require(store == low[lane], where + " DMEM")
        stored.append(store)
    return last_step, stored


def cpu_checks(lines, row, stored, last_step):
    failures = []
    for k in range(10 if row < 4 else 7):
        i, step, pc, ptr, actual, ref = read_event(lines, "compare", 6)
        require(i == row + 1 and step > last_step, "CPU comparison order")
        last_step = step
        if actual != ref:
            failures.append((k, step, pc, ptr, actual, ref))
    if row < 4:
        require(not failures, "unexpected 3B failure")
        return last_step, None
    require(len(failures) == 1, "expected one VNULL failure")
    k, step, pc, ptr, actual, ref = failures[0]
    addr = 0x80000000 + MARKER + 160 + 48 * row + 32
    require(k == 6 and pc == PCS[row - 4], "first failed BNE")
    require((ptr & 0xFFFFFFFF) + 32 == addr, "expected table address")
    require(actual == int.from_bytes(rsp_rows.vector(stored)[:8], "big"), "CPU read")
    require(ref == 0, "guest expects zero")
    destination = read_event(lines, "target", 3)
    require(destination == [row + 1, step + 2, pc + 4 + 4 * 0x33], "branch target")
    return step + 2, (step, pc, addr, actual, ref)


def check_trace(text, mode):
    # A CPU step can cross several RSP instructions in pipeline mode.
    # Check all visible boundaries and require both endpoints on every row.
    events = text.splitlines()
    seen = [[] for _ in ROWS]
    for line in events:
        fields = line.split()
        if fields[:1] == ["lane"] and len(fields) == 15 and fields[4] == "0":
            row, pc = map(int, fields[1:3])
            require(0 <= row < len(ROWS), "row outside trace")
            seen[row].append(pc)
    lines = iter(events)
    last_step = 0
    vectors, failures = [], []
    for i in range(8):
        prev = vectors[-1] if vectors else [0] * 8
        phases = seen[i]
        require(8 in phases and 68 in phases, "missing RSP endpoints")
        require([p for p in PHASES if p in phases] == phases, "phase order")
        if mode == "default":
            require(phases == list(PHASES), "incomplete scalar trace")
        for phase in phases:
            last_step, stored = lane_phase(lines, i, phase, prev, last_step)
        vectors.append(stored)
        last_step, failure = cpu_checks(lines, i, stored, last_step)
        if failure:
            failures.append(failure)
    count, end = read_event(lines, "end", 2)
    require(count == 8 and last_step < end <= 20_000_000, "incomplete guest")
    require(next(lines, None) is None, "trailing data")
    return vectors, failures, end


def captured(root, seal):
    data = (root / "evidence.json").read_bytes()
    require(digest(data) == seal, "unrecognized evidence")
    evidence = json.loads(data)
    require(evidence["rom_sha256"] == PROBE and evidence["reset"] == "warm", "probe")
    require(evidence["status"] == "pass" and evidence["backend"] == "hardware", "backend")
    for name, pin in evidence["artifacts"].items():
        require(digest((root / name).read_bytes()) == pin, name)
    cases = json.loads((root / "manifest.json").read_bytes())["cases"]
    records = [json.loads(s) for s in (root / "records.jsonl").read_text().splitlines()]
    require(len(records) == len(cases) == 128, "capture count")
    for i, r in enumerate(records):
        require(r["nonce"] == evidence["nonce"] and r["seq"] == i + 1, "capture identity")
        require((r["id"], r["index"]) == (3020 + i // 4, i % 4), "capture order")
        require(r["domain"] == "console" and not r["failed"], "capture status")
    vectors = []
    for i, (name, op, x, y, _, _, _) in enumerate(ROWS):
        base = 96 + 4 * i
        inputs = dict(task=name, imem=digest(rsp_rows.words(op) + bytes(92)),
                      dmem=digest(rsp_rows.vector(x) + rsp_rows.vector(y) + bytes.fromhex("a55a") * 80))
        require(all(c["inputs"] == inputs for c in cases[base:base + 4]), name)
        guard, flags, a, b = records[base:base + 4]
        require(guard["verified_assertion"] and guard["observed"] == 0, name)
        require((flags["aux"], flags["detail"]) == (0, 0x005AA55A), name)
        low = struct.pack(">4I", a["aux"], a["detail"], b["aux"], b["detail"])
        vectors.append(list(struct.unpack(">8H", low)))
    return vectors


def run(args):
    verify_image(args.rom.read_bytes())
    args.out.mkdir(parents=True)
    def invoke(*opts):
        return subprocess.check_output([args.observer, *opts], text=True, timeout=90)
    result = invoke("--reduced")
    require(result.strip() == "paired 65536", "reduction failed")
    (args.out / "reduced.log").write_text(result)
    for mode in MODES:
        (args.out / (mode + ".log")).write_text(invoke(args.rom, mode))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("--observer", type=Path)
    parser.add_argument("--rom", type=Path)
    parser.add_argument("--hardware", type=Path, help="private archive parent (offline only)")
    args = parser.parse_args()
    if bool(args.rom) != bool(args.observer):
        parser.error("use --rom and --observer together or omit both to read saved logs")
    if args.rom:
        run(args)
    require((args.out / "reduced.log").read_text().strip() == "paired 65536", "reduction")
    captures = []
    if args.hardware:
        for i, seal in enumerate(SEALS, 1):
            captures.append(captured(args.hardware / f"reservedrows-{i}", seal))
    for mode in MODES:
        vectors, failures, end = check_trace((args.out / (mode + ".log")).read_text(), mode)
        require(all(vectors == observed for observed in captures), "console ACC_LO mismatch")
        print(f"{mode} steps={end} rows=8 guest_failures=4 warm_captures={len(captures)}")
        for step, pc, addr, actual, ref in failures:
            print(f"step={step} pc={pc:08X} t0={actual:016X} t1={ref:016X} expected_at={addr:08X}")


if __name__ == "__main__":
    main()
