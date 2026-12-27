"""Build or check pinned n64-systemtest images without distributing any ROMs.

Use a trusted local checkout of the matching upstream revision for offline
builds. All source edits happen in disposable copies. The historical group
intentionally retains the standalone COP0 suite's leaked timer interrupt.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

from run_external_suites import systemtest_counts

SOURCE = "f53165dafa82e8fccf516527f797e8a7a9e4988d"
# Features, per-image step limit, category totals, SHA-256.
QUICK = "base,timing,cycle,cop0hazard,poorly_understood_quirk"
QUICK_TOTALS = {"Base": 4746, "Timing": 1630, "Cycle": 9, "CP0-hazards": 5,
                "Poorly-understood-quirk": 5}
IMAGES = {
    "all-quick": (QUICK, 2_000_000_000, QUICK_TOTALS,
                  "b2e4c04c46bf1ea230e91c17345893a1a588bdf6f0047d76bb8e132f812d8899"),
    "quirks": ("poorly_understood_quirk", 200_000_000, {"Poorly-understood-quirk": 5},
               "efb2669e34eba933768fd9d04a73ad57ba8e0ad31f0800ea224c0b0ea70b2573"),
    "all-rdp": (QUICK + ",experimental_rdp", 2_000_000_000, dict(QUICK_TOTALS, Base=4758),
                "a34d60fe5958b1b3f9abdf9ab0ccab9515c23de0c4c7bad05fce2cc077d8366f"),
    "triangles": ("base,experimental_rdp", 200_000_000, {"Base": 12},
                  "846c4a10b5f81947a6968962555b926abf5f5fa0a8f8ae853ac46ce40e9c9945"),
    "triangles-rgba": ("base,experimental_rdp", 200_000_000, {"Base": 12},
                       "33e02fe6a9c79f10d6b612b0610da411bb88b8072c8af89f4e5224899b69ad03"),
    "triangles-clipped": ("base,experimental_rdp", 200_000_000, {"Base": 12},
        "647275933ffece85434fa67b28162b343544d2a2c5cfba1086e1b6c876ebb96a"),
    "triangles-ordered": ("base,experimental_rdp", 200_000_000, {"Base": 12},
        "6e18940f55c079444998ab756785a292f56edd75decc8d1c98231710d9e92d7e"),
    "triangles-samples": ("base,experimental_rdp", 200_000_000, {"Base": 12},
        "99a3239b5d9b09b5c4c58c27d25e4c320f1ff4a92b15168577c2687bb26027cb"),
    "triangles-samples1000": ("base,experimental_rdp", 200_000_000, {"Base": 12},
        "c5f96b0a3c51168568929c7c9f0ed14db919466432df92e4b0b8ac57120ac627"),
    "all": ("base,timing,cycle,cop0hazard", 2_000_000_000,
            {"Base": 4746, "Timing": 1630, "Cycle": 9, "CP0-hazards": 5},
            "8536e9b93e62408fe88e377407610e6e93c9f9c11bd7f0e172d50d191a4d3072"),
    "fulltiming": ("timing", 1_000_000_000, {"Timing": 1630},
                   "9369078195ec0ae5125054a982bbe93e237d5206dbcbe2a29751b19bc1ada4c8"),
    "timing_no_cmp2": ("timing", 1_000_000_000, {"Timing": 1623},
                       "9aae0df021593e88f64c5e0a8377bdf2c6e0e7a9c157a2626ee8c1f0077ffa5e"),
    "cycle_only": ("cycle", 200_000_000, {"Cycle": 9},
                   "5f6ed5342daee31832ec9a65ad0277c58ff2c96129655509a1b868522c561f40"),
    "cop0hazard_only": ("cop0hazard", 200_000_000, {"CP0-hazards": 5},
                        "9298a22dd6ac0a24d3bfa01197a8ad1c0cf4d9af94d0d31b41a9671a83525ad0"),
    "restore-compare": ("cop0hazard", 200_000_000, {"CP0-hazards": 5},
                        "9e24c99e30368f19b7e55116cbc2ac468a1e5ece8ef2f3c2ebbff3fba77d3b97"),
    "base,cop0hazard": ("base,cop0hazard", 500_000_000, {"Base": 4746, "CP0-hazards": 5},
                        "51e222854a675417c6aa8af49f78f277dfe3de175c8bcaa23200c694069cdb77"),
}
GROUPS = {
    "quick": ("all-quick",),
    "quirks": ("quirks",),
    "triangle-controls": ("triangles-clipped", "triangles-ordered",
                          "triangles-samples", "triangles-samples1000"),
    "experimental": ("all-rdp", "triangles", "triangles-rgba"),
    "combined": ("all",),
    "historical": ("cycle_only", "cop0hazard_only", "timing_no_cmp2"),
    "controls": ("fulltiming", "restore-compare", "base,cop0hazard"),
    "everything": tuple(IMAGES),
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def triangle_source(tree, rgba):
    """Isolate the experimental suite. Optionally repack the test color type."""
    tests = tree / "src/tests/testlist.rs"
    old = "let mut result = default_tests();"
    if (digest(tests) != "c2f1405e390979d6eb189110b7b98d65ebfdffa7ac66adb722657c30ecff21d2"
            or tests.read_text().count(old) != 1):
        raise ValueError("unexpected triangle test list")
    tests.write_text(tests.read_text().replace(old, "let mut result = Vec::new();"))
    if not rgba:
        return
    color = tree / "src/graphics/color.rs"
    if digest(color) != "8eae1bef4007aa5c368741e44915b0699797a3ba02bad068a9ed0a6dbc3ce1b4":
        raise ValueError("unexpected test color layout")
    text = color.read_text()
    start = text.index("pub struct ARGB8888 {")
    end = text.index("}", start)

    def rotate(match):
        lo = (int(match[1]) + 8) % 32
        return f"bits({lo}..={lo + 7},"

    body, count = re.subn(r"bits\((\d+)\.\.=[0-9]+,", rotate, text[start:end])
    if count != 4:
        raise ValueError("expected four color channels")
    color.write_text(text[:start] + body + text[end:])


def triangle_control(tree, name):
    """Separate out-of-order Y, subpixel coverage and color packing effects."""
    path = tree / "src/tests/rdp/filled_triangle.rs"
    if digest(path) != "c40643bb8a05a005c9b51ebc8ff06f56cf36a025335c1888ff17dd13f7a52544":
        raise ValueError("unexpected triangle reference")
    text = path.read_text()
    if name == "triangles-clipped":
        path.write_text(text.replace("while y < y_target {", "while y < y_target && y < yl {"))
        return
    anchor = "            let yl = I12_2::new_with_raw_value(y_min + (random.rand_range(0..y_range) as i32));"
    text = text.replace(anchor, anchor + """
            let mut ordered = [yh.raw_value(), ym.raw_value(), yl.raw_value()];
            ordered.sort_unstable();
            let [yh, ym, yl] = ordered.map(I12_2::new_with_raw_value);""")
    if name == "triangles-ordered":
        path.write_text(text)
        return
    # Only the randomized test has this fixed 8x8, zero-slope input domain.
    # Sample each position directly, without generating horizontal spans.
    # https://hcs64.com/files/RDP_COMMANDS.pdf#page=13
    start = text.index("let expected =", text.index("let mut ordered"))
    end = text.index(";", start) + 1
    text = text[:start] + """let mut expected = [[ARGB8888::BLACK; 8]; 8];
            for sy in 0i32..32 {
                if sy < yh.raw_value() || sy >= yl.raw_value() { continue; }
                let minor = if sy < ym.raw_value() { xm } else { xl };
                let (a,b) = if triangle.is_right_major() { (xh,minor) } else { (minor,xh) };
                for sx in 0i32..32 {
                    if (sx ^ sy) & 1 != 0 { continue; }
                    let x_fixed = sx << 14;
                    if x_fixed >= (a.raw_value() & !1) && x_fixed < (b.raw_value() & !1) {
                        expected[(sy/4) as usize][(sx/4) as usize] = color.with_alpha(0xE0);
                    }
                }
            }""" + text[end:]
    if name == "triangles-samples1000":
        text = text.replace("for _ in 0..100 {", "for _ in 0..1000 {")
    path.write_text(text)


def prepare_source(tree, name):
    """Edit only the explicitly labelled diagnostic variants."""
    if name in GROUPS["triangle-controls"]:
        triangle_source(tree, True)
        triangle_control(tree, name)
        return
    if name in ("triangles", "triangles-rgba"):
        triangle_source(tree, name == "triangles-rgba")
        return
    if name == "restore-compare":
        path = tree / "src/tests/cop0/mod.rs"
        expected = "0e30ad6caf4ed73984cc1b0f323c5c12d0cfe6dca1e2327150667a5fc2a3c1c5"
        before = "                set_count(backup_count);"
        # CountHazards crosses zero. Restore the unchanged Compare register
        # to acknowledge IP7 before tests that assert the complete Cause.
        after = before + "\n                crate::cop0::set_compare(crate::cop0::compare());"
    elif name == "timing_no_cmp2":
        path = tree / "src/tests/testlist.rs"
        expected = "c2f1405e390979d6eb189110b7b98d65ebfdffa7ac66adb722657c30ecff21d2"
        before = "Box::new(super::cop0::compare::CompareInterruptSignalling2 {}),"
        after = "// FILTERED by nemu64_levels.py: " + before
    else:
        return
    text = path.read_text()
    if digest(path) != expected or text.count(before) != 1:
        raise ValueError(f"{name} requires the unmodified {SOURCE} source tree")
    path.write_text(text.replace(before, after))


def build(source, dest, names):
    if dest == source or source in dest.parents:
        raise ValueError("keep built images outside the source tree")
    dest.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "target"
        for name in names:
            tree = Path(tmp) / name
            shutil.copytree(source, tree, ignore=shutil.ignore_patterns(".git", "target"))
            prepare_source(tree, name)
            features, _, _, expected = IMAGES[name]
            cmd = ["cargo", "run", "--offline", "--locked", "--release",
                   "--no-default-features", "--features", features]
            image = target / "mips-nintendo64-none/release/n64-systemtest.z64"
            image.unlink(missing_ok=True)
            print(f"Building {name}", flush=True)
            with (dest / f"{name}.build.log").open("wb") as log:
                subprocess.run(cmd, cwd=tree, check=True, stdout=log, stderr=subprocess.STDOUT,
                               env=dict(os.environ, CARGO_TARGET_DIR=str(target)))
            if digest(image) != expected:
                raise ValueError(f"unexpected image for {name}, got {digest(image)}")
            shutil.copyfile(image, dest / f"{name}.z64")


def outcome(name, log):
    _, limit, totals, _ = IMAGES[name]
    counts = systemtest_counts(log)
    done = re.findall(r"^NEMU64_DONE reason=emux_exit steps=(\d+) ", log, re.M)
    failures = re.findall(r"^Test .+? failed(?: with exception)?:.*$", log, re.M)
    if (not log.startswith("RATTLEN64_PIPELINE enabled\n") or "NEMU64_ERROR" in log
            or len(done) != 1 or not 0 < int(done[0]) <= limit
            or {c: row["total"] for c, row in counts.items()} != totals
            or sum(row["failed"] for row in counts.values()) != len(failures)):
        raise ValueError(f"invalid, incomplete or inconsistent run for {name}")
    return dict(status="FAIL" if failures else "PASS", counts=counts,
                steps=int(done[0]), failed_lines=len(failures))


def run(runner, roms, out, names):
    out.mkdir(parents=True, exist_ok=False)
    summary = dict(source=SOURCE, runner_sha256=digest(runner), pipeline=True, domain="I_boot",
                   reset="cold IPL3", memory_bytes=8 << 20, controllers="none",
                   timing="UNPINNED", results={})
    for name in names:
        _, limit, _, expected = IMAGES[name]
        path = roms / f"{name}.z64"
        if digest(path) != expected:
            raise ValueError(f"unexpected ROM hash for {path}")
        item = dict(rom_sha256=expected, max_steps=limit, status="INCOMPLETE")
        summary["results"][name] = item
        report = out / "summary.json"
        report.write_text(json.dumps(summary, indent=2) + "\n")
        log = out / f"{name}.log"
        with log.open("wb") as stream:
            subprocess.run([runner, path, str(limit), "--pipeline"], check=True,
                           stdout=stream, stderr=subprocess.STDOUT, timeout=900)
        item.update(outcome(name, log.read_text()))
        report.write_text(json.dumps(summary, indent=2) + "\n")
        print(name, item["status"], item["counts"], flush=True)
    return all(item["status"] == "PASS" for item in summary["results"].values())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group", choices=GROUPS, default="quick")
    parser.add_argument("--roms", required=True, type=Path)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--build-from", type=Path, help="Local source tree containing Cargo.toml")
    action.add_argument("--runner", type=Path, help="Built nemu64_runner executable")
    parser.add_argument("--out", type=Path, help="New directory for raw logs and summary")
    args = parser.parse_args()
    names = GROUPS[args.group]
    if args.build_from:
        build(args.build_from.resolve(), args.roms.resolve(), names)
    elif not args.out:
        parser.error("running requires --out")
    elif not run(args.runner.resolve(), args.roms.resolve(), args.out, names):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
