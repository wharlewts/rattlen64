#!/usr/bin/env python3
"""Generate the VNULL capture schema and score transport-validated N64P rows."""

import argparse
import json
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile

STAGES = ("fixture_seed", "fixture_vnull", "full_seed", "vnop", "full_vnull", "clear")
FIELDS = ("VD", "ACCHI", "ACCMD", "ACCLO")
OPCODES = (0x4A01003B, 0x4A00003F, 0x4A010005, 0x4A000037, 0x4A00003F, 0x4A010005)
C = (0xFFEEDDCC, 0xBBAA9988, 0x77665544, 0x33221100)
ZERO = (0,) * 16
MASKS = {f"mask_{field}": "0xffffffff" for field in ("expected", "observed", "aux", "detail")}


def cases():
    yield dict(id=5599, index=0, name="vnull::completed", mode="expected", seed=5599,
               inputs={"count": 6}, expected_spec="observed == 6", **MASKS)
    for i, stage in enumerate(STAGES):
        for j in range(16):
            field = f"{FIELDS[j // 4]}_{j % 4}"
            yield dict(id=5500 + i, index=j, name=f"vnull::{stage}_{field}", mode="discovery",
                       seed=5500 + i, inputs={"stage": stage, "word": j}, aux_field=field,
                       detail_field="instruction_word", **MASKS)


def double_lanes(words):
    return tuple((((word >> 16) * 2 & 0xFFFF) << 16) | ((word * 2) & 0xFFFF) for word in words)


def full_acc_seed():
    product = (-32767 * 0x7F11) & ((1 << 48) - 1)
    lanes = [(product >> shift) & 0xFFFF for shift in (32, 16, 0)]
    return tuple((lane << 16) | lane for lane in lanes for _ in range(4))


def retention(before, after):
    if before == after:
        return "retained"
    if not any(after):
        return "cleared"
    return "other"


def score(rows):
    metadata = tuple(cases())
    if len(rows) != len(metadata):
        raise ValueError("expected exactly 97 records")
    nonce = rows[0]["nonce"]
    for seq, (row, case) in enumerate(zip(rows, metadata), 1):
        mode = "expected" if row["mode"] == "assert" else row["mode"]
        if (row["seq"], row["id"], row["index"], mode, row["nonce"]) != (
            seq, case["id"], case["index"], case["mode"], nonce
        ) or row["failed"]:
            raise ValueError(f"invalid record identity or guest failure at {seq}")
        if seq == 1:
            if (row["expected"], row["observed"]) != (6, 6):
                raise ValueError("incomplete RSP launch control")
        elif (row["expected"], row["observed"], row["detail"]) != (0, 0, OPCODES[(seq - 2) // 16]):
            raise ValueError(f"invalid observation metadata at {seq}")

    values = [tuple(row["aux"] for row in rows[start:start + 16]) for start in range(1, 97, 16)]
    fixture_seed, fixture_vnull, full_seed, vnop, full_vnull, clear = values
    full = full_acc_seed()
    if fixture_seed != ZERO[:12] + double_lanes(C):
        raise ValueError("fixture seed control did not produce the expected V073 accumulator")
    if full_seed != full[4:8] + full or vnop != C + full or clear != ZERO:
        raise ValueError("full-accumulator, VNOP, or explicit clearing control failed")
    return {
        "fixture_vnull_accumulator": retention(fixture_seed[4:], fixture_vnull[4:]),
        "fixture_vnull_destination": "zero" if fixture_vnull[:4] == ZERO[:4] else "nonzero",
        "full_vnull_accumulator": retention(full, full_vnull[4:]),
        "full_vnull_destination": "retained" if full_vnull[:4] == C else "changed",
        "observations": {stage: [f"{word:08X}" for word in stage_words]
                         for stage, stage_words in zip(STAGES, values)},
    }


def build(reference, license_file, out):
    from physical import HERE, STAGE1, STAGE2, boot

    source = boot.verify_libdragon_source(reference, license_file)
    if (source["ipl3_stage1_sha256"], source["stage2_prefix_sha256"]) != (STAGE1, STAGE2):
        raise ValueError("unexpected libdragon version")
    out.mkdir(parents=True, exist_ok=False)
    profiles = {}
    with tempfile.TemporaryDirectory(prefix="vnull-build-") as temp:
        directory = Path(temp)
        names = ("next_vnull", "next_vnull-silent")
        subprocess.run(["make", "-C", HERE, "-f", "Makefile", "-f", "Makefile.vnull",
                        f"BUILD_DIR={directory}", *(directory / f"{name}.bin" for name in names)],
                       check=True)
        for name in names:
            payload = (directory / f"{name}.bin").read_bytes()
            staged = directory / "staged.bin"
            staged.write_bytes(source["stage2_prefix_bytes"] + boot.build_minimal_elf32(payload))
            rom = out / f"{name}.z64"
            subprocess.run([sys.executable, boot.MKZ64_PY, "--ipl3", source["rom_path"],
                            "--payload", staged, "--output", rom, "--title", f"RN64 {name}"],
                           check=True)
            profiles[name] = boot.verify_built_rom(rom, payload, source)
            (out / f"{name}.json").write_text(json.dumps(list(cases()), indent=2) + "\n")
    report = dict(schema=1, discovery=True, stage1=STAGE1, stage2=STAGE2,
                  profiles=profiles, license_sha256=source["license_sha256"])
    (out / "bundle_manifest.json").write_text(json.dumps(report, indent=2) + "\n")


def model(runner, images):
    import run

    group = "next_vnull"
    control = (5599, 0)
    if group in run.GROUPS or control in run.EXPECTED:
        raise ValueError("VNULL probe collides with another profile")
    run.GROUPS[group] = (5599, 5500, [1] + [16] * len(STAGES))
    run.EXPECTED[control] = 6
    try:
        results = []
        for suffix in ("", "-silent"):
            for pipeline in (False, True):
                nonce = secrets.randbits(64) or 1
                with tempfile.TemporaryDirectory(prefix="vnull-run-") as tmp:
                    rows = run.run(runner, group, suffix, Path(tmp), nonce, pipeline, images)
                fields = ("seq", "id", "index", "failed", "expected", "observed", "aux", "detail")
                report = score([dict(zip(fields, row, strict=True),
                                     mode="expected" if row[0] == 1 else "discovery", nonce=nonce)
                                for row in rows])
                comparisons = {key: value for key, value in report.items() if key != "observations"}
                if comparisons != dict(fixture_vnull_accumulator="retained",
                                       fixture_vnull_destination="zero",
                                       full_vnull_accumulator="retained",
                                       full_vnull_destination="retained"):
                    raise ValueError(f"VNULL differs from silicon in {group}{suffix}, pipeline={pipeline}")
                results.append(dict(profile=group + suffix, pipeline=pipeline, **comparisons))
        return results
    finally:
        del run.GROUPS[group], run.EXPECTED[control]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("records", nargs="?", type=Path, help="validated capture records JSONL")
    parser.add_argument("--cases", action="store_true", help="print case manifest JSON")
    parser.add_argument("--build", nargs=3, type=Path, metavar=("REFERENCE", "LICENSE", "OUT"),
                        help="package the verified libdragon IPL3 and ELF payload for hardware")
    parser.add_argument("--model", nargs=2, type=Path, metavar=("RUNNER", "IMAGES"),
                        help="run both ROMs in both modes and assert the silicon result")
    args = parser.parse_args()
    if sum(map(bool, (args.cases, args.records, args.build, args.model))) != 1:
        parser.error("provide one of validated records JSONL, --cases, --build or --model")
    if args.build:
        build(*(path.resolve() for path in args.build))
        return
    if args.model:
        result = model(*(path.resolve() for path in args.model))
    elif args.cases:
        result = list(cases())
    else:
        try:
            result = score([json.loads(line) for line in args.records.read_text().splitlines()])
        except (ValueError, KeyError) as exc:
            parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
