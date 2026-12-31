"""Materialize one unproved VI diagnostic in a new scratch tree."""
import argparse
from hashlib import sha256
from itertools import product
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
BASE = "71740daa7cb05d9901283c2fde2d45b95f1749f9"
ORIGINAL = "afcdc41a3e6d47862e29d934aa468326aa7bd24eeb8140973b2ce2748ce9555c"
PIPE = Path("crates/n64/src/pipeline.rt")
PHASES = (0, 3, 6)
NAMES = tuple("".join(keys) for keys in product("FLM", "BS", "01", "01"))


def variant(src, name, phase):
    if name not in NAMES or phase not in PHASES:
        raise ValueError("invalid schedule")
    timing, address, extra, refresh = name
    changes = dict(DISTRIBUTE=timing != "F", STEP_ADDRESS=address == "S",
                   EXTRA_FETCH=extra == "1", SERVICE_REFRESH=refresh == "1",
                   MIDPOINT=timing == "M")
    for key, value in changes.items():
        prefix = f"const {key}: bool = "
        before = prefix + ("false;" if key == "MIDPOINT" else "true;")
        if src.count(before) != 1:
            raise ValueError("unknown scheduler template")
        src = src.replace(before, prefix + str(value).lower() + ";")
    if src.count("tick_562: 0,") != 1:
        raise ValueError("unknown phase initializer")
    return src.replace("tick_562: 0,", f"tick_562: {phase},")


def prepare(out, event=False):
    out.mkdir()
    with tempfile.TemporaryFile() as f:
        subprocess.run(["git", "archive", BASE, "crates", "tools"],
                       cwd=ROOT, stdout=f, check=True)
        f.seek(0)
        subprocess.run(["tar", "xf", "-"], cwd=out, stdin=f, check=True)
    # Use the timing overlays archived with BASE, before the release contracts changed.
    for p in ("timing_candidate/tandem.patch", "timing_candidate/lane.patch",
              "external_suites/warm-entry.patch"):
        subprocess.run(["git", "apply", "tools/" + p], cwd=out, check=True)
    if sha256((out / PIPE).read_bytes()).hexdigest() != ORIGINAL:
        raise ValueError("unexpected pipeline")
    subprocess.run(["git", "apply", Path(__file__).with_name("schedule.patch").resolve()],
                   cwd=out, check=True)
    if event:
        subprocess.run(["git", "apply", Path(__file__).with_name("event.patch").resolve()],
                       cwd=out, check=True)
    return (out / PIPE).read_text()


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("name", choices=NAMES)
    cli.add_argument("phase", type=int, choices=PHASES)
    cli.add_argument("out", type=Path)
    cli.add_argument("--event", action="store_true", help="recover half-line at each slot")
    args = cli.parse_args()
    source = variant(prepare(args.out, args.event), args.name, args.phase)
    (args.out / PIPE).write_text(source)
    print(sha256(source.encode()).hexdigest())
