"""Build and audit a single silent SI study offline. No device access."""
from argparse import ArgumentParser
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import zlib

from audit_pair import digest, read, require, verify_frame, verify_identity
import check_busy as check
from physical import HERE, STAGE1, STAGE2, boot

NAME = check.NAME
KEYS = [(cid, i) for cid, n in enumerate([5, 12, 12, 3], 2820) for i in range(n)]
MAGIC = 0x42555331
ADDR = 0x002B0100
IMAGE_SHA256 = "3a2062110a41391f9f294eebe5dcd68ee3794834177afb72d215dfc815883a1a"


def cases():
    masks = {"mask_" + k: "0xffffffff" for k in ("expected", "observed", "aux", "detail")}
    cmd = 'python3 -B tests/hw_probes/busy.py audit "$BUNDLE" "$CAPTURE"'
    return [dict(id=cid, index=i, name=f"next_busy::{cid}.{i}", seed=cid*100+i,
                 inputs={"row": i}, mode="discovery", expected_spec="measurement only",
                 aux_field="observed", detail_field="reserved (zero)", replay_cmd=cmd, **masks)
            for cid, i in KEYS]


def validate_rom(rom, info):
    require(len(rom) == 0x101000 and digest(rom) == info["rom_sha256"] == IMAGE_SHA256,
            "wrong standalone image")
    require(digest(rom[64:4096]) == STAGE1 and digest(rom[4096:0x1900]) == STAGE2,
            "unexpected boot loader")
    require(info["payload_size"] == 6444 and info["payload_sha256"] == check.PAYLOAD_SHA256,
            "wrong linked payload")
    boot.check_payload_envelope(rom, 6444, check.PAYLOAD_SHA256)
    start = 0x1960 + check.BASE - boot.ENTRY_POINT
    require(info["address"] == check.BASE and info["words"] == 693
            and digest(check.KERNEL) == info["kernel_sha256"]
            and rom[start:start+len(check.KERNEL)] == check.KERNEL, "wrong kernel")


def build(reference, license_file, out):
    source = boot.verify_libdragon_source(reference.resolve(), license_file.resolve())
    require(source["ipl3_stage1_sha256"] == STAGE1 and source["stage2_prefix_sha256"] == STAGE2,
            "unexpected boot version")
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        targets = [work / (NAME + ext) for ext in (".dis", ".bin")]
        subprocess.run(["make", "OBSERVE=", "-C", HERE, "BUILD_DIR=" + tmp, *targets],
                       timeout=120, check=True)
        payload = check.check(work).read_bytes()
        staged = work / "staged.bin"
        staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
        rom = out / (NAME + ".z64")
        subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"],
                        "--payload", staged, "--output", rom, "--title", "RN64 " + NAME],
                       timeout=120, check=True)
        info = boot.verify_built_rom(rom, payload, source)
        info.update(address=check.BASE, words=len(check.WORDS), kernel_sha256=digest(check.KERNEL))
        validate_rom(rom.read_bytes(), info)
    report = dict(schema=1, discovery=True, stage1=STAGE1, stage2=STAGE2, profiles={NAME: info},
                  license_sha256=source["license_sha256"])
    (out / (NAME + ".json")).write_text(json.dumps(cases(), indent=2) + "\n")
    (out / "bundle_manifest.json").write_text(json.dumps(report, indent=2) + "\n")


def packet(blob, nonce):
    n = len(KEYS)
    require(len(blob) == 56 + 40*n and blob[-8:-4] == b"END!", "wrong packet size or trailer")
    require(zlib.crc32(blob[:-4]) == int.from_bytes(blob[-4:], "big"), "CRC mismatch")
    require(nonce >> 32 and nonce & 0xffffffff and struct.unpack_from(">3IQ7I", blob) == (
        0x4e363450, 1, len(blob), nonce, 1, 8 << 20, n, 0, n+1, 0, 0), "wrong warm header")
    words = []
    for j, key in enumerate(KEYS):
        row = struct.unpack_from(">8IQ", blob, 48+j*40)
        require(row[:6] == (j+1, *key, 0, 0, 0) and row[7:] == (0, nonce),
                f"wrong discovery schema at {key}")
        words.append(row[6])
    return words


def diagnose(words):
    require(len(words) == len(KEYS) and all(type(w) is int and 0 <= w < 2**32 for w in words),
            "invalid observation")
    ctrl, trial = words[5:17], words[17:29]
    clean = words[29] == words[31] == 0 and words[30] in (0, 8)
    base = [ADDR, 1, 0, 1, 4096, 2, 0x1357, 0x2468, 0, ADDR, 0, 0]
    predicted = [MAGIC, 0, 0, 0, 0] + base + [ADDR, 1, 1, 9, 4104, 2, 0x1357, 0x2468,
                                             0, ADDR, 8, 0] + [0, 8, 0]
    differences = [dict(id=k[0], index=k[1], predicted=p, observed=w)
                   for k, p, w in zip(KEYS, predicted, words) if p != w]
    control = ((ctrl[1], ctrl[3]) in ((1, 1), (1, 4096), (4096, 4096))
               and ctrl == [ADDR, ctrl[1], 0, ctrl[3], *base[4:]])
    issued = (trial[1:3] == [1, 1] and trial[3] in (1, 9, 4096, 4104)
              and trial[4] in (4096, 4104) and trial[10] in (0, 8)
              and trial == [ADDR, *trial[1:5], *base[5:10], trial[10], 0])
    valid = clean and control and words[:5] == [MAGIC, 0, 0, 0, 0] and issued
    reissue_observed = {1: True, 0: False}.get(trial[2])
    return dict(stage=words[0], words=words, cleanup=clean, control=control, issued=issued,
                reissue_observed=reissue_observed,
                valid=valid, differences=differences, unresolved=len(differences))


def audit(bundle, path):
    report = read(bundle / "bundle_manifest.json")
    require(report["schema"] == 1 and report["discovery"] is True and report["stage1"] == STAGE1
            and report["stage2"] == STAGE2 and list(report["profiles"]) == [NAME]
            and read(bundle / (NAME + ".json")) == cases(), "unexpected bundle")
    validate_rom((bundle / (NAME + ".z64")).read_bytes(), report["profiles"][NAME])
    manifest, run = read(path / "manifest.json"), read(path / "run_report.json")
    verify_identity(manifest, read(path / "stage.json"), run, NAME, "warm", set())
    require(manifest["domain"] == "console" and manifest["memory_bytes"] == 8 << 20
            and manifest["controller_inputs"] == "none" and manifest["rom_sha256"] == IMAGE_SHA256
            and manifest["cases"] == cases(), "wrong source or cases")
    cap = run["capture"]
    blobs = []
    for filename in ("window-a.bin", "window-b.bin", "screen.png"):
        blob = (path / filename).read_bytes()
        require(digest(blob) == cap["sha256"][filename], "changed " + filename)
        blobs.append(blob)
    a, b, screen = blobs
    verify_frame(screen, cap["frame_dimensions"])
    require(len(a) == 24576 and a == b, "need identical dual reads")
    words = packet(a[:int.from_bytes(a[8:12], "big")], int(manifest["nonce"], 16))
    return dict(profile=NAME, domain=manifest["i_boot"], controllers="none", rom_sha256=IMAGE_SHA256,
                commit=manifest["commit"], diff_sha256=manifest["diff_sha256"],
                frames=cap["frame_dimensions"], nonce=manifest["nonce"], **diagnose(words))


def main():
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    pkg = actions.add_parser("build")
    pkg.add_argument("reference", type=Path)
    pkg.add_argument("license", type=Path)
    pkg.add_argument("bundle", type=Path)
    verify = actions.add_parser("audit")
    verify.add_argument("bundle", type=Path)
    verify.add_argument("capture", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        build(args.reference, args.license, args.bundle.resolve())
    else:
        result = audit(args.bundle, args.capture)
        print(json.dumps(result, indent=2))
        raise SystemExit(int(not result["valid"] or result["unresolved"] > 0))


if __name__ == "__main__":
    main()
