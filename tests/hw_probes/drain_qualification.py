"""Package, predict or audit next_drain offline. No live dispatch or device access."""
from argparse import ArgumentParser
import re
from pathlib import Path
import struct
import zlib

from audit_pair import digest, require, verify_frame, verify_identity
import drain_ip2 as probe
import drain_qualification_images as images
import drain_qualification_predictions as predictions

SLOTS = ["0x03000000", "0x03002000", "0x03004000"]
STRIDE = 8192


def windows(a, b, nonce, silent):
    require(type(silent) is bool and type(nonce) is int and 0 < nonce < 2**64, "bad nonce or observer")
    require(len(a) == 3*STRIDE and a == b, "need identical dual 24 KiB windows")
    final = a[:int.from_bytes(a[8:12], "big")]
    with probe.registered():
        rows = probe.run.decode_block(probe.GROUP, nonce, final, reset=1, discovery=True)
    require(a[2*STRIDE:2*STRIDE+48] == bytes(48), "unexpected odd checkpoint")
    if silent:
        require(a[STRIDE:STRIDE+48] == bytes(48), "unexpected silent checkpoint")
    else:
        prefix = bytearray(final[:48+50*40])
        struct.pack_into(">I", prefix, 8, len(prefix)+8)
        struct.pack_into(">4I", prefix, 28, 50, 0, 51, 1)
        prefix.extend(b"END!")
        prefix.extend(struct.pack(">I", zlib.crc32(prefix)))
        require(a[STRIDE:STRIDE+len(prefix)] == prefix, "missing or wrong checkpoint prefix")
    return predictions.decode([r[6] for r in rows])


def check_stage(stage):
    require(stage["cleared_slots"] == SLOTS, "wrong cleared slots")
    for field, expected in (("Boot mode", "ROM (direct)"), ("ROM write", "Enabled")):
        entries = re.findall(r"^[ \t]*" + field + r":[ \t]*(.*)$", stage["sc64_info"], re.M)
        require([v.strip() for v in entries] == [expected], "wrong or ambiguous " + field)


def identity(m, stage, report, observer, used):
    name = images.NAMES[observer]
    verify_identity(m, stage, report, name, "warm", used)
    check_stage(stage)
    require(all(type(v) is int for v in (
        m["schema"], m["wire_version"], m["memory_bytes"], stage["nonce_offset"], stage["rom_write_cfg1"],
        report["wire_version"], report["exit_code"], report["mismatch_count"], report["expected_pass_count"],
        report["discovery_count"], report["expected_cases"], report["total"], report["provisional_count"],
        report["capture"]["exit_code"])), "expected integer metadata")
    require(m["schema"] == m["wire_version"] == report["wire_version"] == 1
            and m["domain"] == "console" and m["memory_bytes"] == 8 << 20
            and m["controller_inputs"] == "none" and m["fail_fast"] is False
            and m["boot_path"] == "SC64 direct ROM / libdragon CIC6102"
            and m["rom_sha256"] == images.IMAGES[name]
            and probe.canonical(m["cases"]) == probe.canonical(images.cases()), "wrong console inputs")
    require(type(m["wait_seconds"]) in (int, float) and 0 <= m["wait_seconds"] <= 86400,
            "missing or unbounded host wait")
    require(m["input_sha256"] == digest(probe.canonical([m["rom_sha256"], m["nonce"], 0x03f00fc0]))
            and re.fullmatch("[0-9a-f]{64}", m["runner_sha256"])
            and re.fullmatch("[0-9a-f]{64}", m["sc64raw_sha256"])
            and m["runner_sha256"] == report["runner_sha256"]
            and isinstance(m["toolchain"], str) and m["toolchain"] and m["toolchain"] == report["toolchain"] == stage["toolchain"],
            "wrong host provenance")
    require(report["exit_code"] == report["mismatch_count"] == report["expected_pass_count"] == 0
            and report["discovery_count"] == report["expected_cases"] == 98
            and report["provisional_count"] == (0 if observer else 50)
            and report["capture"]["verdict"] == "pass" and report["capture"]["exit_code"] == 0,
            "wrong report totals")
    return {k: m[k] for k in ("commit", "diff_sha256", "runner_sha256", "sc64raw_sha256", "toolchain")}


def check_screen(screen, dimensions):
    verify_frame(screen, dimensions)
    pos, data = 8, False
    while pos+12 <= len(screen):
        length, kind = struct.unpack_from(">I4s", screen, pos)
        end = pos + 8 + length
        require(end+4 <= len(screen) and zlib.crc32(screen[pos+4:end]) ==
                int.from_bytes(screen[end:end+4], "big"), "bad PNG chunk")
        pos = end+4
        if kind == b"IEND":
            require(not length and data and pos == len(screen), "incomplete PNG")
            return
        data |= kind == b"IDAT" and length > 0
    raise ValueError("missing PNG end")


def capture(path, observer, used):
    m, stage, report = [probe.read_report(path / (s + ".json")) for s in ("manifest", "stage", "run_report")]
    source = identity(m, stage, report, observer, used)
    cap = report["capture"]
    names = ("window-a.bin", "window-b.bin", "screen.png")
    blobs = [(path / key).read_bytes() for key in names]
    require(cap["sha256"] == {n: digest(b) for n, b in zip(names, blobs, strict=True)},
            "changed window or frame")
    a, b, screen = blobs
    check_screen(screen, cap["frame_dimensions"])
    row = windows(a, b, int(m["nonce"], 16), bool(observer))
    return source, row, dict(observer=predictions.OBSERVERS[observer], frames=cap["frame_dimensions"],
                             input_sha256=m["input_sha256"], window_sha256=digest(a))


def assess(row, fixed):
    comparisons = {kind: predictions.compare(row, fixed[kind]) for kind in probe.KINDS}
    a, b = (comparisons[k]["unresolved_primary"] for k in probe.KINDS)
    return dict(comparisons=comparisons, outside_both_primary=sorted(set(a) & set(b)),
                interactions=predictions.vector(row, "interaction"))


def audit(bundle, paths):
    require(len(paths) == 6, "expected three normal then three silent resets")
    images.load(bundle)
    used, rows, runs = set(), [], []
    fixed = predictions.frozen()
    for i, path in enumerate(paths):
        source, row, info = capture(path, i//3, used)
        if not i:
            origin = source
        require(source == origin, "mixed source or toolchain")
        rows.append(row)
        runs.append(dict(**info, **assess(row, fixed[info["observer"]])))
    pairs = ((0, 1), (0, 2), (3, 4), (3, 5), (0, 3), (1, 4), (2, 5))
    drift = {f"{a+1}-{b+1}": probe.differences(rows[a], rows[b]) for a, b in pairs}
    compatible = [k for k in probe.KINDS if all(not any(run["comparisons"][k]["misses"].values())
                                               for run in runs)]
    return dict(compatible=compatible, profile=probe.GROUP, domain="I_boot:ipl3_warm_8mb",
                controllers="none", trials_per_reset=96, source=origin, rom_sha256=images.IMAGES,
                runs=runs, drift=drift,
                frozen_sha256=digest(probe.canonical(fixed)), invalid_controls=0)


def main():
    parser = ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("ranges")
    build = actions.add_parser("build")
    for key in ("reference", "license", "bundle"):
        build.add_argument(key, type=Path)
    model = actions.add_parser("predict")
    model.add_argument("bundle", type=Path)
    model.add_argument("output", type=Path)
    model.add_argument("runners", type=Path, nargs=6, help="overlap 0/3/6 then wait-first 0/3/6")
    actions.add_parser("verify").add_argument("output", type=Path)
    actions.add_parser("archive").add_argument("batches", type=Path, nargs=3)
    score = actions.add_parser("audit")
    score.add_argument("bundle", type=Path)
    score.add_argument("captures", type=Path, nargs=6)
    args = parser.parse_args()
    failed = False
    if args.action == "ranges":
        report = dict(primary=predictions.PRIMARY, intervals=predictions.frozen(),
                      frozen_sha256=predictions.FROZEN_SHA256, historical_sha256=predictions.HISTORICAL)
    elif args.action == "build":
        report = images.build(args.reference, args.license, args.bundle.resolve())
    elif args.action == "archive":
        report = predictions.check_freeze(*args.batches)
    elif args.action == "audit":
        report = audit(args.bundle, args.captures)
        failed = not report["compatible"] or any(any(d.values()) for d in report["drift"].values())
    else:
        if args.action == "verify":
            report = predictions.verify(args.output)[0]
        else:
            report = predictions.predict(args.bundle, args.output, [p.resolve() for p in args.runners])
        failed = any(r["unresolved_trials"] or r["unresolved_contrasts"]
                     for runs in report["comparisons"].values() for r in runs)
    print(probe.canonical(report).decode())
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
