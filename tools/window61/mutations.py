"""One source mutation at a time, each with a fixed finite witness."""

import argparse
import json
import tempfile
from pathlib import Path

from check import MODES, actual, compile_driver, sources, witness
from oracle import DOUBLE, SINGLE

# name, file stem, original fragment, replacement, width, a, b, (sub, rm, fs)
CASES = [
    (
        "nearest-parity",
        "lib",
        "sticky != 0 || lsb != 0",
        "sticky != 0 || lsb == 0",
        SINGLE,
        0x3F800000,
        0x33800000,
        (False, 0, False),
    ),
    (
        "wide-sticky",
        "lib",
        "if val != 0 { 1 } else { 0 }",
        "if val == 0 { 1 } else { 0 }",
        DOUBLE,
        0x3FF0000000000000,
        1,
        (False, 0, False),
    ),
    (
        "alignment-tail",
        "lib",
        "shifted | sticky",
        "shifted & !sticky",
        DOUBLE,
        0x3FF0000000000000,
        0x3CA0000000000001,
        (False, 0, True),
    ),
    (
        "subtrahend-sign",
        "lib",
        "f32_add_ex(a, b ^ 0x8000_0000, rm, fs)",
        "f32_add_ex(a, b, rm, fs)",
        SINGLE,
        0x3F800000,
        0x40000000,
        (True, 0, False),
    ),
    (
        "cancellation-sign",
        "f64",
        "(if (rm & 3) == 3 { 0x8000_0000_0000_0000 } else { 0 }, 0)",
        "(if (rm & 3) == 2 { 0x8000_0000_0000_0000 } else { 0 }, 0)",
        DOUBLE,
        0x3FF0000000000000,
        0xBFF0000000000000,
        (False, 3, True),
    ),
    (
        "flush",
        "f64",
        "if fs { f64_flush_tiny(sign, rm)",
        "if !fs { f64_flush_tiny(sign, rm)",
        DOUBLE,
        0x0010000000000000,
        0x000FFFFFFFFFFFFF,
        (True, 2, True),
    ),
    (
        "tiny-cause",
        "lib",
        "(res, FP_EXC_U | FP_EXC_I)",
        "(res, FP_EXC_U)",
        SINGLE,
        0x00800001,
        0x00800000,
        (True, 0, False),
    ),
    (
        "zero-shortcut-cause",
        "lib",
        "return (true, f32_flush_underflow(b, rm, fs), 0);",
        "return (true, f32_flush_underflow(b, rm, fs), FP_EXC_U | FP_EXC_I);",
        SINGLE,
        0,
        1,
        (False, 1, True),
    ),
    (
        "rounding-carry",
        "f64",
        "let exp_out = exp_in.wrapping_add(1);",
        "let exp_out = exp_in;",
        DOUBLE,
        0x3FFFFFFFFFFFFFFF,
        0x3CA0000000000000,
        (False, 0, False),
    ),
    (
        "overflow-limit",
        "lib",
        "let max_fin = s | 0x7F7F_FFFF;",
        "let max_fin = s | 0x7F7F_FFFE;",
        SINGLE,
        0x7F7FFFFF,
        0x7F7FFFFF,
        (False, 1, False),
    ),
    (
        "renormalize",
        "f64",
        "let exp = exp_in.wrapping_sub(shift as i32);",
        "let exp = exp_in.wrapping_sub(shift as i32).wrapping_add(1);",
        DOUBLE,
        0x3FF0000000000001,
        0x3FF0000000000000,
        (True, 0, False),
    ),
    (
        "directed-sign",
        "lib",
        "if sign == 0 && inexact",
        "if sign != 0 && inexact",
        SINGLE,
        0xBF800000,
        0xB3800000,
        (False, 2, True),
    ),
]


def one(binary, fmt, a, b, mode):
    return list(actual(binary, fmt, [(a, b)]))[MODES.index(mode)]


def mutate(tmp, source):
    clean = tmp / "clean"
    clean.mkdir()
    baseline = compile_driver(clean, source)
    results = {}
    for name, stem, before, after, fmt, a, b, mode in CASES:
        expected = fmt.evaluate(a, b, *mode)
        if one(baseline, fmt, a, b, mode) != expected:
            raise ValueError("baseline failed: " + name)
        if source[stem].count(before) != 1:
            raise ValueError("mutation anchor changed: " + name)
        changed = source.copy()
        changed[stem] = changed[stem].replace(before, after)
        destination = tmp / name
        destination.mkdir()
        binary = compile_driver(destination, changed)
        result = one(binary, fmt, a, b, mode)
        if result == expected:
            raise ValueError("mutation survived: " + name)
        results[name] = witness(fmt, a, b, mode, expected, result)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pinned", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        print(json.dumps(mutate(Path(d), sources(args.pinned)), indent=2))
