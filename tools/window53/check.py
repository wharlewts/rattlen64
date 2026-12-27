"""Replay synthetic transitions as host Rust from this checkout or the pinned baseline."""

import argparse
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PIN = "d0ff092d6f6e353d72c4977f0fc3c39bea46f1b1"


def git(*args):
    return subprocess.check_output(
        ["git", "--no-replace-objects", *args], cwd=HERE.parents[1]
    ).decode()


def rust(text):
    text = re.sub(
        r"(?m)^#!\[(?:dialect\(Rust\)|targets\(\"x86_64-linux\"\)|total)\]\n", "", text
    )
    text = re.sub(r"(?m)^ *ghost \{[^{}]*\};\n", "", text)
    text = re.sub(r"(?m)^ *(?:ensures|requires) \{[^{}]*\}\n", "", text)
    return text.replace("#[derive(Drop)]", "")


def prepare(tmp, baseline):
    crates = []
    root = HERE.parents[1]
    if baseline:
        paths = git("ls-tree", "-r", "--name-only", PIN, "crates").splitlines()
    else:
        paths = sorted(
            f.relative_to(root).as_posix()
            for pattern in ("*/Rattle.json", "*/src/**/*.rt")
            for f in (root / "crates").glob(pattern)
        )
    for path in paths:
        parts = path.split("/")
        name = parts[1]
        if name == "history":
            continue
        dest = tmp / name
        if parts[2] == "Rattle.json":
            info = json.loads(
                git("show", f"{PIN}:{path}") if baseline else (root / path).read_text()
            )
            pkg = info["name"]
            deps = info["crates"][pkg]["deps"]
            dest.mkdir(exist_ok=True)
            crates.append(name)
            cargo = f'[package]\nname="{pkg}"\nversion="0.0.0"\nedition="2021"\n[dependencies]\n'
            for dep in deps:
                if dep == "std":
                    continue
                assert dep.startswith("rattlen64_")
                cargo += f'{dep}={{path="../{dep.removeprefix("rattlen64_")}"}}\n'
            (dest / "Cargo.toml").write_text(cargo)
        elif parts[2] == "src" and path.endswith(".rt"):
            file = dest / Path(*parts[2:]).with_suffix(".rs")
            file.parent.mkdir(exist_ok=True, parents=True)
            text = rust(
                git("show", f"{PIN}:{path}")
                if baseline
                else (HERE.parents[1] / path).read_text()
            )
            if name == "n64" and file.name == "lib.rs":
                text += "\n#[cfg(test)]\nmod review;\n"
            file.write_text(text)
    (tmp / "Cargo.toml").write_text(
        '[workspace]\nresolver="2"\nmembers=' + json.dumps(crates) + "\n"
    )
    (tmp / "n64/src/review.rs").write_bytes((HERE / "review.rs").read_bytes())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--baseline",
        action="store_true",
        help="Use historical source and expect SP regression failures",
    )
    opts = parser.parse_args()
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        prepare(tmp, opts.baseline)
        result = subprocess.run(
            [
                os.environ.get("CARGO", "cargo"),
                "test",
                "--offline",
                "-q",
                "-p",
                "rattlen64_n64",
                "--lib",
                "--",
                "--test-threads=1",
            ],
            cwd=tmp,
            check=False,
            stdout=subprocess.PIPE,
            text=True,
        )
        print(result.stdout)
        if not opts.baseline:
            raise SystemExit(result.returncode)
        failed = set(re.findall(r"(?m)^    review::(\w+)$", result.stdout))
        expected = {
            "combined_halt_commands",
            "pending_sp_target_across_dma",
            "simultaneous_cpu_halt_and_single_step",
        }
        if (
            result.returncode == 0
            or failed != expected
            or "21 passed; 3 failed" not in result.stdout
        ):
            raise SystemExit("Unexpected baseline outcome")
        print("Reproduced all three expected baseline failures.")


if __name__ == "__main__":
    main()
