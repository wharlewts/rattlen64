"""Check N64 invariant record names and simple range-loop fields before proving."""

from collections import Counter
from pathlib import Path
import re

from audit_proofs import scan_functions, strip_rust_comments_and_strings

CRATE = Path(__file__).resolve().parents[2] / "crates" / "n64"
RECORD = re.compile(r"^(?P<name>[\w-]+)\s*=\s*record\s*\{(?P<body>.*?)^\}", re.M | re.S)
FIELD = re.compile(r"^\s*(loop-[\w-]+)\s*=", re.M)
RANGE = re.compile(r"\bfor\s+([A-Za-z_]\w*)\s+in\s+[^;{}\n]+\.\.[^;{}\n]+\{")
GIVEN_IMPORT = re.compile(r"^from Rattle\.rattlen64_n64\.crate\.given use\s+(.+?)(?=^from|^\s*$)", re.M | re.S)


def check(crate):
    sources = {}
    for path in sorted((crate / "src").glob("*.rt")):
        code = strip_rust_comments_and_strings(path.read_text())
        lines = code.splitlines()
        for fn in scan_functions(code):
            name = fn["name"] if path.stem == "lib" else f"{path.stem}-{fn['name']}"
            body = "\n".join(lines[fn["end_line"] - fn["body_lines"]:fn["end_line"]])
            sources.setdefault(name, []).append(body)

    path = crate / "proofs" / "Invariants.antt"
    text = re.sub(r"--[^\n]*", "", path.read_text())
    given = GIVEN_IMPORT.search(text)
    if given is None:
        raise ValueError(f"{path}: generated given imports not found")

    errors = []
    for name in re.findall(r"([\w-]+)-given\b", given.group(1)):
        if name not in sources:
            errors.append(f"stale generated import {name}-given")

    for record in RECORD.finditer(text):
        name = record["name"]
        bodies = sources.get(name, [])
        if len(bodies) != 1:
            continue
        loops = Counter(RANGE.findall(bodies[0]))
        fields = set(FIELD.findall(record["body"]))
        # Duplicated variables and compiler-generated measure fields depend on
        # lowering rules. Leave those checks to the compiler.
        for variable, count in loops.items():
            if count == 1 and f"loop-{variable}" not in fields:
                errors.append(f"{name}: missing loop-{variable} invariant")
    return errors


if __name__ == "__main__":
    try:
        errors = check(CRATE)
    except (OSError, ValueError) as error:
        raise SystemExit(str(error)) from error
    if errors:
        raise SystemExit("\n".join(errors))
    print("N64 invariant source preflight passed")
