"""Audit two sets of three private console captures. Never contacts hardware."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

from physical import CHECKS, STAGE1, STAGE2, boot, check_capture


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(blob):
    return sha256(blob).hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def validate_rom(rom, info, group):
    require(len(rom) == 0x101000 and digest(rom) == info["rom_sha256"], "image changed")
    require(digest(rom[64:4096]) == STAGE1 and digest(rom[4096:0x1900]) == STAGE2,
            "unexpected boot loader")
    boot.check_payload_envelope(rom, info["payload_size"], info["payload_sha256"])
    addr = info["address"]
    words = CHECKS[group].KERNEL
    if group in ("next_pi", "next_burst", "next_irq"):
        CHECKS[group].check_sentinel(rom)
    require(0x80000400 <= addr < 0x8000f400 and addr % 16 == 0, "invalid kernel address")
    pos = 0x1960 + addr - 0x80000400
    require(rom[pos:pos+len(words)] == words and digest(words) == info["kernel_sha256"],
            "wrong measured instructions")


def verify_identity(manifest, stage, report, name, reset, used):
    nonce = manifest["nonce"]
    require(re.fullmatch("[0-9a-f]{16}", nonce) and int(nonce, 16) and nonce not in used,
            "zero, malformed or repeated nonce")
    require(manifest["profile"] == name and manifest["reset"] == stage["boot_mode"] == reset
            and manifest["i_boot"] == f"I_boot:ipl3_{reset}_8mb", "wrong image or reset")
    require(re.fullmatch("[0-9a-f]{40}", manifest["commit"]) and
            re.fullmatch("[0-9a-f]{64}", manifest["diff_sha256"]), "missing source identity")
    require(stage["nonce"] == nonce == report["nonce"] and stage["nonce_offset"] == 0x03f00fc0
            and all(stage[k] is True for k in ("nonce_verified", "info_confirmed", "staged"))
            and stage["rom_write_cfg1"] == 4, "staging or nonce mismatch")
    capture = report["capture"]
    require(capture["offline_replay_rejected"] is True and report["verdict"] == "pass"
            and report["domain"] == "console" and report["early_stop"] is False
            and report["total"] == len(manifest["cases"]), "incomplete or invalid transport")
    require(re.fullmatch(r"[1-9]\d*x[1-9]\d*", capture["frame_dimensions"]), "missing frame dimensions")
    used.add(nonce)


def verify_frame(screen, dimensions):
    require(len(screen) >= 33 and screen[:16] == b"\x89PNG\r\n\x1a\n\x00\x00\x00\x0dIHDR",
            "missing PNG header")
    width, height = struct.unpack_from(">II", screen, 16)
    require(dimensions == f"{width}x{height}", "frame dimensions disagree with PNG")


def check_one(path, name, rom, reset, used, discovery):
    manifest = read(path / "manifest.json")
    report = read(path / "run_report.json")
    verify_identity(manifest, read(path / "stage.json"), report, name, reset, used)
    capture = report["capture"]
    a, b, screen = [(path / item).read_bytes() for item in ("window-a.bin", "window-b.bin", "screen.png")]
    for item, blob in zip(("window-a.bin", "window-b.bin", "screen.png"), (a, b, screen)):
        require(capture["sha256"][item] == digest(blob), f"changed {item}")
    verify_frame(screen, capture["frame_dimensions"])
    rows = check_capture(name.removesuffix("-silent"), manifest, rom, a, b, discovery)
    return rows, capture["frame_dimensions"], (manifest["commit"], manifest["diff_sha256"])


def summarize(rows, discovery):
    words = [r[6] if discovery else r[5] for r in rows]
    differences = [dict(id=r[1], index=r[2], model=r[7], hardware=r[6])
                   for r in rows if discovery and r[6] != r[7]]
    return dict(records=len(rows), digest=digest(b"".join(v.to_bytes(4, "big") for v in words)),
                differences=differences)


def compare_repeats(samples, discovery, diagnose):
    """Keep a drifting pair separate. Never substitute a vote for agreement."""
    baseline = samples[0]
    if all(s == baseline for s in samples):
        return summarize(baseline, discovery)
    require(diagnose, "observer or repeat drift")
    field = 6 if discovery else 5
    varying = []
    for column in zip(*samples, strict=True):
        if len(set(r[field] for r in column)) > 1:
            varying.append(dict(id=column[0][1], index=column[0][2],
                                values=[r[field] for r in column]))
    return dict(drift=True, varying=varying,
                runs=[summarize(s, discovery) for s in samples])


def audit(bundle, group, reset, captures, used, *, diagnose=False):
    require(len(captures) == 6, "supply three normal then three silent captures")
    info = read(bundle / "bundle_manifest.json")
    # Initial v1 bundles support assertions only.
    discovery = info.get("discovery", False)
    require(type(discovery) is bool, "missing capture mode")
    samples = []
    source = None
    frames = []
    hashes = []
    for variant, name in enumerate((group, group + "-silent")):
        rom = (bundle / (name + ".z64")).read_bytes()
        validate_rom(rom, info["profiles"][name], group)
        hashes.append(digest(rom))
        for path in captures[3*variant:3*variant+3]:
            rows, frame, identity = check_one(path, name, rom, reset, used, discovery)
            if source is None:
                source = identity
            require(source == identity, f"mixed capture sources in {path.name}")
            samples.append(rows)
            frames.append(frame)
    require(len(set(hashes)) == 2, "duplicate profiles")
    return dict(group=group, reset=reset, captures=6, frames=frames, hashes=hashes,
                discovery=discovery, **compare_repeats(samples, discovery, diagnose))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("bundle", type=Path)
    parser.add_argument("group", choices=CHECKS)
    parser.add_argument("reset", choices=["warm", "cold"])
    parser.add_argument("captures", type=Path, nargs=6)
    parser.add_argument("--diagnose-drift", action="store_true",
                        help="print per-run digests and varying words on drift, still exit nonzero")
    args = parser.parse_args()
    result = audit(args.bundle, args.group, args.reset, args.captures, set(), diagnose=args.diagnose_drift)
    print(json.dumps(result, indent=2))
    raise SystemExit(int(bool(result.get("drift") or result["differences"])))
