"""Validate symbol placement and measured code at its ROM offset."""
from pathlib import Path
import re

BASE = 0x80000690


def check(name, end, kernel, disassembly, rom):
    pattern = rf"^([0-9a-f]{{8}}) <(probe_{name}(?:_end)?)>:$"
    symbols = re.findall(pattern, disassembly, re.M)
    expected = [(f"{BASE:08x}", f"probe_{name}"), (f"{end:08x}", f"probe_{name}_end")]
    if symbols != expected or len(kernel) != end - BASE:
        raise ValueError(f"missing, duplicate or relocated {name} kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(kernel)] != kernel:
        raise ValueError(f"{name} kernel machine words changed")
    return BASE


def verify_pair(name, checker):
    for suffix in ("", "-silent"):
        path = Path(__file__).resolve().parent / "build" / f"next_{name}{suffix}"
        checker(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_{name} pair verified at {BASE:#x}")
