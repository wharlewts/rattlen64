"""Recheck recorded private outputs against a sanitized digest and telemetry list."""
from hashlib import sha256
import json
from pathlib import Path
import sys

from tools.rom_runner.c1 import parse, require
from tools.rom_runner.stalls import compare_prefix, tree_digest
from tools.save_experiment.controls import verify
from tools.save_experiment.extend import BINARY, METRICS, PANEL
from tools.save_experiment.replay import LABEL, TAGS
from tools.save_trace.check import verify as check_baseline

HERE = Path(__file__).resolve().parent


def digest(path):
    h = sha256()
    with path.open("rb") as stream:
        for data in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(data)
    return h.hexdigest()


def closure(build):
    h = sha256()
    for path in sorted(build.rglob("*")):
        rel = path.relative_to(build)
        if not path.is_file() or "target" in rel.parts:
            continue
        h.update(rel.as_posix().encode() + b"\0" + bytes.fromhex(digest(path)))
    return h.hexdigest()


def extract(path, mode, budget):
    c1 = path.with_name(path.name + ".c1")
    h = sha256()
    labels = 0
    with path.open("rb") as stream:
        for line in stream:
            if line == LABEL:
                labels += 1
            elif not line.startswith(TAGS):
                h.update(line)
    require(labels == int(mode == "mx29l1100") and digest(c1) == h.hexdigest(),
            "invalid projection")
    row = parse(c1, budget, 1, 4, 0)
    require(row["cic_seed"] == 63, "wrong CIC")
    if mode == "c1" and budget == 1_000_000_000:
        require(digest(c1) == PANEL, "ordinary panel mismatch")
    return row, dict(raw=digest(path), projection=digest(c1),
                     telemetry={name: row[name] for name in METRICS})


# Preserve the original receipt verbatim. Only these reviewed host tools
# changed. Validate their current hashes separately before comparing outputs.
REVIEWED = {
    "controls.py": "0c84f243beac736ab31bf9c3fd286577211a33946ff77806bbd0ab12262c0405",
    "replay.py": "acc8c48b896a51906e6e09a6204a0452d60c837298c7f429dc8113c8a427f6c0",
    "extend.py": "ccd65ae306065bace54f545d11e2cc41104bb81ced5d925070ac61676111c7f4",
}


def receipt(build, binary, initial, extended):
    require(digest(binary) == BINARY, "wrong executable")
    check_baseline(initial)
    controls = verify(initial / "controls")
    files = ("controls.py", "controls.rt", "flash.rt", "protocol.md", "replay.py",
             "stage.py", "extension.md", "extend.py")
    record = dict(binary=BINARY, console=tree_digest(build / "crates"), source=closure(build),
                  tools={name: digest(HERE / name) for name in files},
                  controls=controls, initial_summary=digest(initial / "summary.json"), rows={})
    for mode in ("c1", "mx29l1100"):
        previous = None
        for budget in (20_000_000, 43_748_391, 100_000_000, 1_000_000_000):
            root = extended if budget >= 100_000_000 else initial
            path = root / f"{mode}.{budget}"
            row, item = extract(path, mode, budget)
            if previous:
                compare_prefix(previous, row)
            if root == extended:
                report = path.with_name(path.name + ".json")
                fields = json.loads(report.read_bytes())
                require(fields["log"] == item["raw"] and fields["projection"] == item["projection"]
                        and fields["metrics"] == item["telemetry"], "extension summary changed")
                item.update(summary=digest(report), transactions=fields["counts"])
            record["rows"][path.name] = item
            previous = row
    return json.dumps(record, sort_keys=True, indent=2) + "\n"


if __name__ == "__main__":
    frozen = HERE / "receipt.json"
    require(digest(frozen) == "4bc8410be8980d822ac5bab87d7ebcbd5847a9c44173601a1ca3cafcca9d7fda",
            "original receipt changed")
    expected = json.loads(frozen.read_bytes())
    expected["tools"].update(REVIEWED)
    actual = receipt(*map(Path, sys.argv[1:]))
    require(json.loads(actual) == expected, "reviewed tools or frozen observation differ")
    print("original", digest(frozen), "reviewed", sha256(actual.encode()).hexdigest())
