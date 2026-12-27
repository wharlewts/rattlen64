"""Check the exact guest trace, pixels and negative controls. Never rescore the suite."""

import argparse
import hashlib
import json
import re
from pathlib import Path

from decode import H, W, decode, differences, inputs
from rdram_control import LIMIT
from run_external_suites import capture_result, fb_rgba_to_rgb, sha256_or_none

TILES = {
    "144,24": 15,
    "152,24": 11,
    "160,24": 17,
    "168,24": 17,
    "176,24": 17,
    "216,24": 15,
    "224,24": 18,
    "216,40": 15,
    "224,40": 13,
}
OBS = re.compile(
    r"OBS step=(\d+) pc=([0-9A-F]{8}) address=([0-9A-F]{8}) s0=([0-9A-F]{8}) t0=([0-9A-F]{8}) next=([0-9A-F]{8})"
)
START = 0xA0400000
FIRST = 0xA0800000
END = 0xA3F00000


def fields(count):
    advanced = START + count * 256
    extra = (advanced - START) >> 20
    return [f"{advanced - 256:08X}", f"{extra:02X}", f"{extra + 4:02X}"]


def trace(text, name):
    after = name == "after"
    addresses = [FIRST - 256, FIRST] if after else [FIRST - 256, FIRST, END - 256]
    pcs = [0x80001350, 0x80001354, 0x80001358, 0x8000143C, 0x80001440]
    lines = [line for line in text.splitlines() if line.startswith("OBS")]
    expected = [(a, pc) for a in addresses for pc in pcs]
    seen = []
    steps = []
    for line in lines:
        match = OBS.fullmatch(line)
        if not match:
            raise ValueError("malformed observation")
        step = int(match[1])
        pc, address, s0, t0, next_pc = [int(x, 16) for x in match.groups()[1:]]
        seen.append((address, pc))
        first = address == FIRST
        if first:
            steps.append(step)
        source = int(first and name == "before" and pc == pcs[0])
        read = int(first and after)
        if s0 != source or (pc in pcs[-2:] and t0 != read):
            raise ValueError(f"unexpected comparison in {name} at {step}")
        if pc == pcs[-1] and next_pc != (0x80001448 if read else 0x80001340):
            raise ValueError("branch selected the wrong successor")
    if seen != expected or steps != [56754905, 56754906, 56754907, 56758347, 56758348]:
        raise ValueError("unexpected address, PC, order or step")
    count = (FIRST - START) // 256 + 1 if after else (END - START) // 256
    end = [line for line in text.splitlines() if line.startswith("END")]
    if end != [f"END comparisons={count} bad=0 advance={START + 256 * count:08X}"]:
        raise ValueError("comparison or address progression changed")
    return count


def ordinary_log(text):
    return [line for line in text.splitlines() if not line.startswith(("OBS ", "END "))]


def inspect(folder, mode, glyphs, png):
    expected = decode(png, glyphs)
    captures = {}
    reports = {}
    plain = {}
    for name in ("base", "trace", "before", "after", "xor"):
        text = (folder / (name + ".log")).read_text()
        steps, halt, origin = capture_result(text, LIMIT, mode == "pipeline", True)
        if (halt, origin) != ("self_loop", 0x100000):
            raise ValueError("missing terminal loop or wrong framebuffer")
        plain[name] = ordinary_log(text)
        count = trace(text, name) if name in ("trace", "before", "after") else None
        raw = (folder / (name + ".rgba")).read_bytes()
        if len(raw) != 4 * W * H:
            raise ValueError("wrong frame size")
        captures[name] = raw
        rgb = fb_rgba_to_rgb(raw, W, H)
        labels = decode(rgb, glyphs)
        mismatch = differences(rgb, png)
        stop = name in ("after", "xor")
        if mismatch != ({} if stop else TILES) or labels[3:] != expected[3:]:
            raise ValueError("pixel distribution or register output changed")
        if count is not None and labels[:3] != fields(count):
            raise ValueError("display differs from observed guest loop")
        reports[name] = {
            "steps": steps,
            "comparisons": count,
            "fields": labels[:3],
            "mismatches": sum(mismatch.values()),
            "rgba": hashlib.sha256(raw).hexdigest(),
        }
    for a, b in [("trace", "base"), ("before", "base"), ("after", "xor")]:
        if captures[a] != captures[b] or plain[a] != plain[b]:
            raise ValueError(f"control failed in {mode}: {a} vs {b}")
    return reports


def run(folder, binaries, records):
    glyphs, png = inputs(folder)
    reference = decode(png, glyphs)
    reports = {
        mode: inspect(records / mode, mode, glyphs, png)
        for mode in ("default", "pipeline")
    }
    if reports["default"] != reports["pipeline"]:
        raise ValueError("mode discrepancy")
    runners = {k: sha256_or_none(binaries / k) for k in ("base", "trace")}
    if not all(runners.values()) or runners["base"] == runners["trace"]:
        raise ValueError("two different runners required")
    return {
        "runners": runners,
        "reference": reference[:3],
        "registers": dict(zip(reference[3::2], reference[4::2], strict=True)),
        "mismatch_tiles": TILES,
        "both_modes": reports["default"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "binaries", "records"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    print(json.dumps(run(args.folder, args.binaries, args.records), indent=2))
