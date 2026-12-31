"""Offline, non-scoring trueN64 checkpoint preflight. Requires a fresh output path."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PIN = "7ca736c4ac395fd6f3030fe0aea5ac8a399ded92"
CANDIDATE = "c3da77ff40daea70402345b7e8dc4c5a4e5a344e"
# Reference host files from trueN64 144697b830358e4594532036b0e49dca9452e10d.
HOST = "2a0b3463d931ef4349ecbc69724e0b1321f55db34473107ceefc07980be51c87"
PIN_FILE = "b63d3b8390a8008a3656ebd0530a2f8b22d2bd55e1b680bc4298964d83394f3a"
# All .rt files under crates/, followed by all generated core/crates files.
REFERENCE = {
    "pin": ("dc8475e53e28bbdcd048a23745c88a5d10f2c79a47bc7063f0eb3ba522f35014",
            "8f23e7e5731d18483cd8034f5b67c279ef65366fe842e204d35a5592a39826fc"),
    "candidate": ("ba58008da93d517cbe0fff1418ecdb7b1100cf6eed20873260fd14f23818b21d",
                  "2f3db59bf04fb09f7533afc43843c84fe5fbd109e227c03f439b404a606f23ef"),
}
GENERATOR = "scripts/sync_core.py"
LIB = "core/crates/n64/src/lib.rs"
ANCHOR = b"        self.bus.sram.copy_from_slice(&base.bus.sram);\n"
INSERT = b"        self.bus.rdram_hidden.copy_from_slice(&base.bus.rdram_hidden);\n"


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(files):
    return digest(json.dumps({k: digest(v) for k, v in files.items()}, sort_keys=True).encode())


def read_files(root, *, host_only=False):
    files = {}
    for path in root.rglob("*"):
        name = path.relative_to(root).as_posix()
        require(not path.is_symlink() and path.name != ".git", "need a plain archive")
        if path.is_dir() or (host_only and name.startswith("core/crates/")):
            continue
        require(path.is_file(), "unexpected file type")
        files[name] = path.read_bytes()
    return files


def host_files(archive):
    files = read_files(archive, host_only=True)
    pin = files.pop("core/PIN.json")
    require(digest(pin) == PIN_FILE, "wrong original PIN.json")
    require(manifest(files) == HOST, "wrong trueN64 host or generator")
    return files, json.loads(pin)


def git_env():
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_NO_REPLACE_OBJECTS="1", GIT_NO_LAZY_FETCH="1")
    objects = subprocess.check_output(
        ["git", "rev-parse", "--path-format=absolute", "--git-path", "objects"],
        cwd=ROOT, env=env, text=True).strip()
    env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = objects
    return env


def sources(repo, env, rev, role):
    def git(*args):
        return subprocess.check_output(["git", *args], cwd=repo, env=env)

    require(re.fullmatch("[0-9a-f]{40}", rev), "use a full Git object id")
    kind = git("cat-file", "-t", rev).decode().strip()
    require(kind in ("tree", "commit"), "need a tree or commit")
    # Git quotes unusual paths in line-oriented output, hiding the .rt suffix.
    paths = git("ls-tree", "-rz", "--name-only", rev, "crates").decode().split("\0")
    files = {p: git("cat-file", "blob", f"{rev}:{p}") for p in paths if p.endswith(".rt")}
    require(manifest(files) == REFERENCE[role][0], f"unexpected {role} Rattle sources")
    print(role, kind, rev, len(files), "crates/**/*.rt", manifest(files), flush=True)
    return {k: digest(v) for k, v in files.items() if k not in {
        "crates/bits/tests/softfloat_selftest.rt", "crates/loader_protocol/src/lib.rt"}}


def insert_copy(data):
    require(data.count(ANCHOR) == 1 and INSERT not in data, "unexpected restore template")
    return data.replace(ANCHOR, INSERT + ANCHOR)


def verify_delta(before, after):
    expected = before.copy()
    for name in (GENERATOR, LIB):
        expected[name] = insert_copy(expected[name])
    require(expected == after, "unexpected change beyond generator and restore_from")


def sync(folder, archive, rev, role, original=None):
    host, pin = archive
    env = git_env()
    folder.mkdir()
    repo = folder / "rattlen64"
    subprocess.run(["git", "init", "--quiet", "--template=", str(repo)], env=env, check=True)
    hashes = sources(repo, env, rev, role)
    root = folder / "trueN64"
    copied = dict(host)
    if original is not None:
        copied[GENERATOR] = insert_copy(host[GENERATOR])
    for name, data in copied.items():
        dest = root / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    pin_path = root / "core/PIN.json"
    pin_path.write_text(json.dumps(dict(pin, rattlen64_commit=rev), sort_keys=True, indent=2) + "\n")
    subprocess.run([sys.executable, "-IB", GENERATOR], cwd=root, env=env, check=True)
    expected = dict(pin, rattlen64_commit=rev, source_sha256=hashes)
    require(json.loads(pin_path.read_bytes()) == expected, "PIN.json differs from Git sources")
    if role == "pin":
        require(digest(pin_path.read_bytes()) == PIN_FILE, "original pin changed")
    files = read_files(root)
    generated = {n: b for n, b in files.items() if n.startswith("core/crates/")}
    if original is None:
        require(manifest(generated) == REFERENCE[role][1], "unexpected generated crates")
        require(files == {**copied, **generated, "core/PIN.json": pin_path.read_bytes()},
                "unexpected host edit during sync")
    else:
        verify_delta(original, files)
    print("generated", len(generated), manifest(generated))
    for name in (GENERATOR, LIB, "core/PIN.json"):
        print(name, digest(files[name]))
    return root, files


def probe(root, files, role, expectation, data):
    example = "crates/truen64-core/examples/restore_probe.rs"
    (root / example).parent.mkdir()
    (root / example).write_bytes(data)
    env = os.environ.copy()
    env.pop("CARGO_ENCODED_RUSTFLAGS", None)
    env.update(CARGO_TARGET_DIR=str(root.parent / "target"), CARGO_NET_OFFLINE="true",
               CARGO_BUILD_JOBS="2", CARGO_PROFILE_DEV_OPT_LEVEL="1", CARGO_PROFILE_DEV_DEBUG="0",
               RUSTFLAGS="--check-cfg=cfg(candidate)" + (" --cfg candidate" if role != "pin" else ""))
    command = ["cargo", "build", "--offline", "--locked", "-p", "truen64-core",
               "--example", "restore_probe", "--message-format=json"]
    output = subprocess.check_output(command, cwd=root, env=env, text=True)
    binary, = [Path(obj["executable"]) for obj in map(json.loads, output.splitlines())
               if obj.get("executable") and obj["target"]["name"] == "restore_probe"]
    print("binary", digest(binary.read_bytes()), expectation, flush=True)
    results = subprocess.check_output([binary, expectation], cwd=root, env=env, text=True)
    print(results, end="", flush=True)
    require(read_files(root) == {**files, example: data}, "build altered inputs")
    snapshots = re.findall(r"^([48]MiB) snapshot ([0-9a-f]{64})$", results, re.M)
    require([m for m, _ in snapshots] == ["4MiB", "8MiB"], "incomplete snapshots")
    for size, state in snapshots:
        for diff in ("false", "true"):
            stale = "true" if expectation == "stale" else "false"
            line = f"{size} diff={diff} stale={stale} "
            match = re.search("^" + line + "([0-9a-f]{64})$", results, re.M)
            require(match and (match[1] == state) == (expectation == "exact"), "wrong restore result")
    return snapshots


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True, help="unpacked pinned trueN64")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--candidate", default=CANDIDATE, help="tree or commit with identical .rt inputs")
    parser.add_argument("--try-fix", action="store_true", help="also patch a private generator and retest")
    args = parser.parse_args()
    archive = host_files(args.archive)
    out = args.out.resolve()
    require(not out.is_relative_to(ROOT) and not out.is_relative_to(args.archive.resolve()),
            "choose scratch outside the source directories")
    out.mkdir(mode=0o700)
    data = (HERE / "probe.rs").read_bytes()
    print("probe.rs", digest(data))
    root, files = sync(out / "pin", archive, PIN, "pin")
    probe(root, files, "pin", "exact", data)
    root, files = sync(out / "candidate", archive, args.candidate, "candidate")
    snapshots = probe(root, files, "candidate", "stale", data)
    print("Reproduced stale hidden memory in both unmodified candidate restore modes.")
    if not args.try_fix:
        return 1
    root, updated = sync(out / "adapted", archive, args.candidate, "candidate", files)
    repaired = probe(root, updated, "candidate", "exact", data)
    require(snapshots == repaired, "candidate bincode snapshots changed")
    print("Disposable adaptation restored exact snapshots. No consumer signoff.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
