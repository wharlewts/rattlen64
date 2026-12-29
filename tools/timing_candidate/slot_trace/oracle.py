"""Verify every decimal field, order and case end in 48 synthetic slot logs."""
import argparse
from fractions import Fraction
from hashlib import sha256
from itertools import product, zip_longest
import json
from pathlib import Path

NAMES = tuple(mode + "-" + "".join(flags)
              for mode in ("legacy", "event")
              for flags in product("FLM", "BS", "01", "01"))
SLOT = "case line_tick offset index slots refresh_start refresh_end enabled half_line active address bank row hit start end bus_free"


def cases():
    # One line, three ways to request the same nominal source span.
    for pixels in (160, 240):
        for left, right in ((108, 748), (108, 108 + 2 * pixels), (748 - 2 * pixels, 748)):
            yield 35004, 38, 17129, left, right, pixels, 0x300000 - 64, True
    for tick, half, sub, origin, refresh in (
        (70650, 40, 17025, 0x300000 - 64, True),
        (18000, 37, 125, 0x200000, False),
        (18000, 511, 125, 0x200000, False),
        (18000, 81, 125, 0x200200, False),
        (4938, 36, 17826, 0x200000, False),
        (6414, 36, 17826, 0x200000, False),
        (2904, 38, 2904, 0x200000, False),
        (2904, 38, 2904, 0x200000, True),
    ):
        yield tick, half, sub, 108, 428, 160, origin, refresh


def offsets(schedule, left, right, count):
    yield 2958
    for i in range(10):
        if schedule == "F":
            yield 4992 + 2958 * i
        else:
            index = min(count, i + Fraction(schedule == "M", 2))
            x = left + Fraction(right - left, count) * index
            yield int(x * Fraction(2958, 64) + Fraction(1, 2))


def clock(tick):
    return -(-tick // 9) * 9


def predict_case(name, case, params):
    mode, (schedule, address, extra, service) = name.split("-")
    tick, hl, sub, left, right, pixels, origin, ri = params
    count = -(-pixels // 32)
    arb = clock(tick) + 54
    bus = cursor = 0
    rows = {2: 65535, 3: 65535}
    line_offsets = tuple(offsets(schedule, left, right, count))
    # Each VI reservation and refresh releases its bank(s) by global bus
    # release, so the bank clocks cannot add another wait here.
    for _ in range(2):
        limit = max(arb, bus)
        while True:
            line, i = divmod(cursor, 11)
            base = line * 35750
            nominal = base + line_offsets[i]
            if nominal > limit:
                break
            refresh_a = refresh_b = 0
            if not i and ri and service == "1":
                refresh_a = max(bus, clock(nominal))
                bus = refresh_b = refresh_a + 486
            enabled = int(extra) if not i else int(i <= count)
            half = 1024
            if enabled:
                delta = (sub + nominal - tick) // 17875 if mode == "event" else 0
                half = (hl + delta) % 525
            active = int(37 <= half < 511)
            pa = bank = row = hit = start = finish = 0
            if active:
                burst = max(0, i - 1) if address == "S" else 0
                pa = origin + 640 * ((half - 37) // 2) + 64 * burst
                bank, byte = divmod(pa, 2**20)
                row = byte // 2048
                hit = int(rows[bank] == row)
                rows[bank] = row
                start = max(bus, clock(nominal))
                bus = finish = start + (99 if hit else 144)
            yield ("S", case, base, line_offsets[i], i, count, refresh_a, refresh_b,
                   enabled, half, active, pa, bank, row, hit, start, finish, bus)
            cursor += 1
    yield ("E", case, cursor, 0x13572468, max(bus, arb) + 99, rows[2], rows[3])


def predict(name):
    if name not in NAMES:
        raise ValueError("unknown schedule")
    return "".join(" ".join(map(str, row)) + "\n"
                   for case, params in enumerate(cases(), 1)
                   for row in predict_case(name, case, params)).encode("ascii")


def check(name, data):
    expected = predict(name)
    if data != expected:
        lines = zip_longest(data.splitlines(True), expected.splitlines(True))
        line = next(i for i, (actual, want) in enumerate(lines, 1) if actual != want)
        raise ValueError(f"{name} diverges at log line {line}")
    total = active = refresh = hit = 0
    examples = []
    for line in data.decode("ascii").splitlines():
        if line.startswith("S "):
            slot = dict(zip(SLOT.split(), map(int, line.split()[1:]), strict=True))
            total += 1
            active += slot["active"]
            refresh += int(slot["refresh_end"] > 0)
            hit += slot["hit"]
            if (name == "event-LS11" and slot["case"] == 7) or (
                    name.endswith("-LS11") and slot["case"] in (8, 9, 10, 11) and slot["index"] == 1):
                examples.append([name, *slot.values()])
    return [name, total, active, hit, refresh, sha256(data).hexdigest()], examples


def report(folder=None):
    if folder is not None and {p.name for p in folder.glob("*.log")} != {f"{n}.log" for n in NAMES}:
        raise ValueError("need exactly the 48 named logs")
    records, examples = [], []
    for name in NAMES:
        raw = predict(name) if folder is None else (folder / f"{name}.log").read_bytes()
        stats, sample = check(name, raw)
        records.append(stats)
        examples.extend(sample)
    return {
        "domain": "I_synthetic", "rom_sha256": sha256(b"").hexdigest(),
        "controller": "none", "memory_bytes": 4194304, "k": 1,
        "timing": "UNPINNED NTSC, static registers, model only", "new_axioms": [],
        "variants": len(records), "cases_per_variant": len(tuple(cases())),
        "silicon_unresolved_cases": len(tuple(cases())),
        "slot_records": sum(r[1] for r in records), "trace_mismatches": 0,
        "columns": "variant slots active hits refresh sha256",
        "traces": records, "sample_columns": "variant " + SLOT, "sample": examples,
    }


def verify(path):
    def unique(items):
        result = dict(items)
        if len(result) != len(items):
            raise ValueError("duplicate report key")
        return result

    actual = json.loads(path.read_text(), object_pairs_hook=unique)
    if json.dumps(actual, sort_keys=True) != json.dumps(report(), sort_keys=True):
        raise ValueError("reduced report disagrees with oracle")


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_mutually_exclusive_group(required=True)
    modes.add_argument("folder", type=Path, nargs="?")
    modes.add_argument("--expected", choices=NAMES, help="print one predicted log")
    modes.add_argument("--verify", type=Path, help="check reduced report against predictions")
    args = cli.parse_args()
    if args.expected:
        print(predict(args.expected).decode("ascii"), end="")
    elif args.verify:
        verify(args.verify)
        print("Reduced report matches predictions for all 48 variants")
    else:
        print(json.dumps(report(args.folder), separators=(",", ":")))


if __name__ == "__main__":
    main()
