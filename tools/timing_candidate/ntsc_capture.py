"""Replay the two NTSC images in software with prebuilt, isolated runners."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/external_suites"))
from run_external_suites import TIMING_IMAGES, capture_result, timing_counts

REVISION = "0091d7af6ed1d68b3e07af519871b87e374ed70a"
LIMIT = 180_000_000
FONT = "ffe17229abdb8352297c4f8a71a8bc623cb8eef7ab60f5e9fe03f384eb2c7fcf"
RUNNERS = {
    "baseline": "5a7a18f5203d68f91540ab76e1e822282fd39a59024beb42738bceb45962a4ec",
    "cadence": "2d41b95082ff2e9cdc8367d0bcc7ef6e9334a05eb61d00c1e13f3daea6390389",
    "contention": "cb4ce176b5ba0f88ad1cd39d91b4cd446cc739509ae3fd1076eb8dc9961b28a6",
}
TREES = {
    "baseline": "da94ab1afba57e938a2fa5a59f401aef62de5247d2394900febcc675102b10b2",
    "cadence": "7f94a9163034c3030a24d71de82ea5593ea2a0601aab7932b2d83b1f64370371",
    "contention": "8c99a221bcbad47265029e36f2f9e09e8e4c2dd2d342d8dd839c6867b0955141",
}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


WARM_TREES = {
    "baseline": "46c16ad9edc80a25663ec2745363bcc6d4f744495b1c3880681b8150e115d8dd",
    "cadence": "b417f1beed8ebea82d7a973d0219aba11ddc45a0453ace99177f5a4fd5f9ce87",
    "contention": "c8157d58597d767e8521e451565d02517d0690815c099d9b8a0f76a03bb3e4ec",
}


def sources(root, runner):
    yield Path("maraca.toml")
    for folder in ("crates", runner):
        for p in (root / folder).rglob("*"):
            name = p.relative_to(root)
            if "target" not in name.parts and (p.suffix in (".rt", ".antt") or p.name == "Rattle.json"):
                yield name


def tree_hash(root, runner):
    h = sha256()
    for name in sorted(sources(root, runner)):
        h.update(name.as_posix().encode() + b"\0" + bytes.fromhex(digest(root / name)))
    return h.hexdigest()


def check_sources(root):
    """Reconstruct both overlays without modifying a checkout or Git index."""
    for runner, hashes in (("tools/rom_runner", TREES), ("tools/nemu64_runner", WARM_TREES)):
        with tempfile.TemporaryDirectory() as tmp:
            reconstruct(root, runner, hashes, Path(tmp))


def reconstruct(root, runner, hashes, work):
    if root is None:
        archive = subprocess.check_output(
            ["git", "archive", REVISION, "maraca.toml", "crates", runner], cwd=ROOT)
        subprocess.run(["tar", "xf", "-"], input=archive, cwd=work, check=True)
    else:
        for name in sources(root, runner):
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / name, work / name)
    if runner == "tools/nemu64_runner":
        subprocess.run(["git", "apply", "--no-index", HERE / "ntsc-warm.patch"], cwd=work, check=True)
    for model, expected in hashes.items():
        if model != "baseline":
            patch = HERE / f"ntsc-{model}.patch"
            subprocess.run(["git", "apply", "--no-index", patch], cwd=work, check=True)
        if tree_hash(work, runner) != expected:
            raise ValueError(f"{model} source digest mismatch")


def capture(runner, images, image):
    suite, _ = TIMING_IMAGES[image]
    folder = images / suite / "TIMINGNTSC"
    rom = folder / f"{suite}TIMINGNTSC.N64"
    font = folder / "FontBlack8x8.bin"
    if digest(rom) != image or digest(font) != FONT:
        raise ValueError(f"unexpected {suite} inputs")
    with tempfile.TemporaryDirectory() as tmp:
        frame = Path(tmp) / "frame.rgba"
        args = [runner, rom, str(LIMIT), frame, "640", "480", "--pipeline"]
        result = subprocess.run(args, capture_output=True, text=True, check=True, timeout=120)
        _, halt, address = capture_result(result.stdout, LIMIT, True)
        if halt != "vi_loop" or address != 0x100000 or result.stderr:
            raise ValueError(f"invalid {suite} run")
        rows = timing_counts(frame.read_bytes(), font, image)
        return dict(rom_sha256=image, font_sha256=FONT, frame_sha256=digest(frame),
                    stdout=result.stdout, iterations={x["op"]: x["actual"] for x in rows})


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("images", type=Path, help="local PeterLemon CPUTest directory")
    cli.add_argument("--source-root", type=Path, help="explicit historical checkout instead of Git archive")
    for model in TREES:
        cli.add_argument("--" + model, type=Path, required=True, help="rom_runner binary")
    args = cli.parse_args()
    check_sources(args.source_root)
    runs = {}
    for model, tree in TREES.items():
        runner = getattr(args, model).resolve()
        binary = digest(runner)
        if binary != RUNNERS[model]:
            cli.error(f"{model} runner digest mismatch")
        cases = {suite: capture(runner, args.images, image)
                 for image, (suite, _) in TIMING_IMAGES.items()}
        if binary != digest(runner):
            raise ValueError("runner changed during capture")
        runs[model] = dict(source_sha256=tree, runner_sha256=binary, cases=cases)
    print(json.dumps(runs, indent=2))


if __name__ == "__main__":
    main()
