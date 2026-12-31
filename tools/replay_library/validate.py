"""Build or recheck a private D1 input receipt. Run from an indexed candidate root."""
import argparse
from collections import Counter
from hashlib import sha1, sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile
from zipfile import ZipFile
import zlib

HISTORY = "de755822f672f135eb981ed6dadb98803fa4103e"
MANIFEST = "consoles/n64/manifest.jsonl"
CATALOG = "c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd"
DAM = "007_dam_agent_baseline_4398"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def digest(data):
    return sha256(data).hexdigest()


def candidate():
    # Hash the exact index, including paths and modes. Require matching disk bytes.
    files = subprocess.check_output(["git", "ls-files", "-s", "-z"]).split(b"\0")[:-1]
    source = sha256()
    paths = set()
    for entry in files:
        meta, path = entry.split(b"\t", 1)
        mode, blob, stage = meta.split()
        file = Path(os.fsdecode(path))
        data = file.read_bytes()
        require(not file.is_symlink() and (mode == b"100755") == bool(file.stat().st_mode & 0o100),
                "candidate file mode mismatch")
        require(stage == b"0" and sha1(b"blob %d\0" % len(data) + data).hexdigest().encode() == blob,
                "candidate differs from index")
        source.update(mode + b" " + path + b"\0" + sha256(data).digest())
        paths.add(path)
    require(os.fsencode(Path(__file__).resolve().relative_to(Path.cwd())) in paths,
            "validator missing from candidate index")
    return source.hexdigest()


def manifest(data):
    rows = {}
    for line in data.splitlines():
        row = json.loads(line)
        key = row["id"] + "." + row["format"]
        require(key not in rows and row["path"] == f"consoles/n64/{row['format']}/{key}"
                and Path(key).name == key, "duplicate or relabeled stream")
        rows[key] = row
    return rows


def cartridges(folder, catalog):
    data = catalog.read_bytes()
    require(digest(data) == CATALOG, "wrong authorized catalog")
    expected = {r["rom"]: r for r in json.loads(data)}
    found = {}
    for path in folder.glob("*.z64"):
        require(not path.is_symlink() and path.is_file(), "unexpected ROM entry")
        image = path.read_bytes()
        key = digest(image)
        require(key in expected and key not in found, "unexpected or repeated ROM")
        row = expected[key]
        require(len(image) == row["size"] and image[:4].hex() == row["format"] == "80371240"
                and image[16:20].hex() == row["header"], "ROM header mismatch")
        found[key] = {"sha256": key, "sha1": sha1(image).hexdigest(),
                      "crc1_country_revision": (image[16:20] + image[62:64]).hex()}
    require(len(found) == 317 and found.keys() == expected.keys(), "incomplete ROM library")
    return found


def le(data):
    return int.from_bytes(data, "little")


def m64(data):
    version = le(data[4:8])
    offset = 1024 if version == 3 else 512
    require(len(data) >= offset and data[:4] == b"M64\x1a" and version in (1, 2, 3),
            "invalid M64 header")
    flags = le(data[32:36])
    ports = [p + 1 for p in range(4) if flags & (1 << p)]
    count = le(data[24:28])
    require(1 in ports and len(ports) == data[21] and count and count % len(ports) == 0,
            "invalid M64 controller groups")
    stream = data[offset:offset + count * 4]
    require(len(stream) == count * 4, "truncated M64")
    meta = dict(ports=ports, flags=flags, samples=count, start_type=le(data[28:30]),
                version=version)
    if version == 3:
        meta["crc1_country_revision"] = data[228:234].hex()
    return stream, meta


def bk2(data):
    with ZipFile(BytesIO(data)) as z:
        require(len(z.namelist()) == len(set(z.namelist())), "duplicate BK2 member")
        header = z.read("Header.txt")
        stream = z.read("Input Log.txt")
        sync = digest(z.read("SyncSettings.json")) if "SyncSettings.json" in z.namelist() else None
        state = any(name.startswith(("MovieSaveRam", "CoreState")) for name in z.namelist())
    keys = re.findall(rb"^LogKey:([^\r\n]+)", stream, re.M)
    ids = [line for line in header.splitlines() if line.lstrip().upper().startswith(b"SHA1")]
    require(len(keys) == 1, "invalid BK2 input log")
    require(len(ids) <= 1 and all(re.fullmatch(rb"SHA1 [0-9a-fA-F]{40}", line) for line in ids),
            "invalid or repeated BK2 SHA1")
    ports = sorted(set(map(int, re.findall(rb"P([1-4]) ", keys[0]))))
    frames = sum(line.startswith(b"|") for line in stream.splitlines())
    require(ports and frames, "empty BK2")
    meta = dict(ports=ports, frames=frames, log_key_sha256=digest(keys[0]),
                sync_sha256=sync, state_member=state)
    if ids:
        meta["sha1"] = ids[0][5:].decode().lower()
    return stream, meta


def n64r(data):
    require(len(data) >= 224 and data[:12] == b"N64RPLAY\x02\0\xe0\x01"
            and zlib.crc32(data[:220]) == le(data[220:224]), "bad N64R header")
    stream = data[224:]
    require(stream and len(stream) == le(data[12:16]) * 4
            and zlib.crc32(stream) == le(data[16:20]), "invalid N64R payload")
    return stream, dict(ports=[1], samples=len(stream) // 4, sha256=data[64:96].hex())


def identify(meta, roms):
    for field in ("sha256", "sha1", "crc1_country_revision"):
        if field in meta:
            hits = [key for key, rom in roms.items() if rom[field] == meta[field]]
            if len(hits) == 1:
                return hits[0], "unrun"
            break
    return None, "blocked"


def inventory(root, rows, history, roms):
    require(len(history) == 101 and history.keys() <= rows.keys(), "missing historical stream")
    results = {}
    for key, row in rows.items():
        data = (root / row["path"]).read_bytes()
        require(row["sha256"] == digest(data) and len(data) == row["size_bytes"],
                "stream identity mismatch")
        if key in history:
            require(history[key]["sha256"] == digest(data), "changed historical stream")
        if row["format"] == "pad":
            require(data and len(data) % 4 == 0, "invalid PAD length")
            stream, meta = data, dict(ports=[1], samples=len(data) // 4)
            partner = rows.get(row["id"] + ".n64r")
            if partner:
                payload, binding = n64r((root / partner["path"]).read_bytes())
                require(payload == stream, "PAD differs from N64R P1")
                meta.update(binding)
        else:
            parser = {"m64": m64, "bk2": bk2, "n64r": n64r}[row["format"]]
            stream, meta = parser(data)
        rom, status = identify(meta, roms)
        results[key] = dict(file_sha256=digest(data), stream_sha256=digest(stream),
                            historical=key in history, controller=meta, rom_sha256=rom,
                            playback=status)
    return results


def controls(root, rows):
    payload, _ = n64r((root / rows[DAM + ".n64r"]["path"]).read_bytes())
    pad = (root / rows[DAM + ".pad"]["path"]).read_bytes()
    # Prefix length is in P1 samples. Mission ticks require a separate replay.
    require(payload[:4398*4] == pad[:4398*4] and len(pad) == 6394*4 and payload == pad,
            "Dam Agent P1 mismatch")
    # The two Dam files are N64R/PAD. Exercise the actual M64 converter separately.
    movie = rows["yoshi_s_story_pub1982.m64"]["path"]
    data = (root / movie).read_bytes()
    expected, meta = m64(data)
    require(meta["version"] == 3 and meta["ports"] == [1], "expected single player")
    command = [sys.executable, "-B", "scripts/m64_to_pad.py"]
    subprocess.run([*command, movie, "test.pad"], cwd=root, check=True)
    require((root / "test.pad").read_bytes() == expected, "P1 extraction failed")
    (root / "short.m64").write_bytes(data[:1024 + len(expected) - 1])
    bad = subprocess.run([*command, "short.m64", "bad.pad"], cwd=root, capture_output=True)
    require(bad.returncode == 1 and b"truncated M64 input stream" in bad.stderr
            and not (root / "bad.pad").exists(), "converter accepted truncated stream")
    return dict(dam_prefix_sha256=digest(pad[:4398*4]), dam_p1_sha256=digest(pad),
                m64_p1_sha256=digest(expected), truncation_stderr_sha256=digest(bad.stderr))


def report(args, root):
    env = os.environ.copy()
    env.pop("GIT_INDEX_FILE", None)

    def read(*cmd):
        return subprocess.check_output(["git", "-C", args.library, *cmd], env=env)

    pin = read("rev-parse", "HEAD").decode().strip()
    baseline = read("show", HISTORY + ":" + MANIFEST)
    archive = read("archive", pin)
    with tarfile.open(fileobj=BytesIO(archive)) as tar:
        tar.extractall(root, filter="data")
    log = subprocess.check_output([sys.executable, "scripts/validate.py"], cwd=root,
                                  env=dict(env, PYTHONDONTWRITEBYTECODE="1"))
    print(log.decode().strip())
    current = (root / MANIFEST).read_bytes()
    rows = manifest(current)
    roms = cartridges(args.roms, args.catalog)
    entries = inventory(root, rows, manifest(baseline), roms)
    counts = Counter((key.split(".")[-1], r["playback"]) for key, r in entries.items())
    print(len(entries), "streams", sorted(counts.items()))
    return dict(source_sha256=candidate(), binary_sha256=digest(Path(sys.executable).read_bytes()),
                revision=pin, archive_sha256=digest(archive), manifest_sha256=digest(current),
                historical_revision=HISTORY, historical_manifest_sha256=digest(baseline),
                catalog_sha256=CATALOG, validator_log_sha256=digest(log), gate="open",
                controls=controls(root, rows), streams=entries)


def emit(receipt, path, verify):
    data = (json.dumps(receipt, sort_keys=True, indent=2) + "\n").encode()
    if verify:
        require(path.read_bytes() == data, "missing or mismatched evidence")
    else:
        with path.open("xb") as output:
            output.write(data)
    print("Receipt SHA-256", digest(data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("library", "roms", "catalog", "receipt"):
        parser.add_argument(arg, type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        emit(report(args, Path(directory)), args.receipt, args.verify)
