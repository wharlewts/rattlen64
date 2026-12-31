#!/usr/bin/env python3
"""Generate `suite_manifest.json` for external N64 conformance suites.

Catalogs:
  1. `peterlemon`         (125 core CPUTest/ + CP1/ ROMs from peterlemon_catalog.json)
  2. `peterlemon_extra`   (65 additional PeterLemon hardware test ROMs: COP1FullMode,
                           RSPTest[56], RDPTest[2], RDRAMTest[1], Interrupt[3], RCP[2])
  3. `nemu64`             (1 unified n64-systemtest v3.0.0 ROM with 118+ subtests)
  4. `n64-tests`          (26 standard-boot + 26 simpleboot = 52 ROMs built from source)
  5. `n64-systembench`    (1 full unmodified upstream ROM + 5 subsystem slice ROMs = 6 ROMs)
  6. `rasky-pi-dma`      (1 hardware-golden Peripheral Interface DMA test)

Also records the full top-level inventory of a local `PeterLemon-N64` checkout.
"""

from __future__ import annotations

import argparse
import csv
import sys
import hashlib
import json
import os
import re
import struct
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path


PI_DMA_SHA256 = "1d2c999c42baa57b9c16a21c0bd75b984901ee615ab30482fdec6ed7fcf156cb"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_rom_entry_point(path: Path) -> str:
    hdr = path.read_bytes()[:16]
    if len(hdr) < 12:
        return "0x00000000"
    if hdr[0] == 0x37 and hdr[1] == 0x80:  # byte-swapped .v64
        b = bytes([hdr[i ^ 1] for i in range(12)])
    elif hdr[0] == 0x40 and hdr[1] == 0x12:  # word-swapped .n64 little-endian
        b = bytes([hdr[(i & ~3) + (3 - (i & 3))] for i in range(12)])
    else:
        b = hdr[:12]
    pc = struct.unpack_from(">I", b, 8)[0]
    return f"0x{pc:08X}"


def read_png_dims(path: Path) -> tuple[int, int] | None:
    if not path.exists():
        return None
    hdr = path.read_bytes()[:24]
    if len(hdr) < 24 or hdr[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", hdr[16:24])


def subsystems_for_peterlemon(cat: str, rel: str) -> list[str]:
    low = rel.lower()
    if cat.startswith("cp1") or "/cp1/" in low:
        return ["CPU", "FPU", "VI", "RDRAM"]
    if cat == "cp0" or "/cp0/" in low:
        return ["CPU", "COP0", "VI", "RDRAM"]
    if cat == "exception" or "/exception/" in low:
        return ["CPU", "COP0", "MI", "VI", "RDRAM"]
    if cat == "dma_alignment_pi" or "dmaalignment-pi" in low:
        return ["CPU", "PI", "Cache", "VI", "RDRAM"]
    if cat == "tlb" or "/tlb/" in low:
        return ["CPU", "COP0", "TLB", "VI", "RDRAM"]
    if rel.startswith("RSPTest/"):
        subs = ["CPU", "RSP", "VI", "RDRAM"]
        if "dmaalignment-sp" in low:
            subs.append("DMA")
        if "xbus" in low:
            subs.append("RDP")
        return subs
    if rel.startswith("RDPTest/"):
        return ["CPU", "RSP", "RDP", "VI", "RDRAM"]
    if rel.startswith("RDRAMTest/"):
        return ["CPU", "RDRAM", "Cache", "VI"]
    if rel.startswith("Interrupt/"):
        return ["CPU", "COP0", "MI", "VI", "PI", "RDRAM"]
    if rel.startswith("RCP/"):
        return ["CPU", "MI", "VI", "RDP", "RDRAM"]
    return ["CPU", "VI", "RDRAM"]


def peterlemon_budgets(test_id: str, category: str) -> dict[str, int]:
    """Step limits for core ROMs. Count advances every other pipeline PClock."""
    if category == "cp1_fractal":
        return {"default_cycles": 400_000_000}
    if test_id in (
        "COP0Cause", "ExceptionCompareDisabled", "ExceptionCompareRegisters",
        "ExceptionVIIntrDisabled", "CP1TIMINGNTSC", "CPUTIMINGNTSC",
    ):
        # Four waits of 2**24 Count ticks alone require 2**27 PClocks.
        return {"default_cycles": 90_000_000, "pipeline_cycles": 180_000_000}
    return {"default_cycles": 8_000_000}


def finalize_entries(tests):
    """Keep both precision variants distinct and pin any reference PNG."""
    counts = Counter(t["id"] for t in tests)
    seen = set()
    for t in tests:
        if counts[t["id"]] > 1:
            variant = Path(t["source_rel"]).parent.name
            t["id"] = f"{t['id']}/{variant}"
        if t["id"] in seen:
            raise ValueError(f"ambiguous ROM identifier {t['id']}")
        seen.add(t["id"])
        det = t["detection"]
        if det.get("ref_png"):
            det["ref_png_sha256"] = sha256_file(Path(det["ref_png"]))


def core_catalog(path: Path) -> list[dict]:
    """Honor a local catalog override, otherwise use the public metadata."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))["tests"]
    with Path(__file__).with_name("peterlemon_core.csv").open(newline="", encoding="utf-8") as f:
        return [dict(id=r["id"], rom=r["rom"], category=r["category"],
                     display=dict(width=int(r["width"]), height=int(r["height"])),
                     result_signal=dict(medium=r["medium"])) for r in csv.DictReader(f)]


def build_manifest(refs_root: Path, rattlen64_root: Path) -> dict:
    pl_root = refs_root / "repos" / "PeterLemon-N64"
    pl_catalog_path = rattlen64_root / "tests" / "peterlemon_catalog.json"
    extra_cat_path = rattlen64_root / "tests" / "external_suites" / "n64_systembench_and_tests_catalog.json"
    roms_root = rattlen64_root / "tests" / "external_suites" / "roms"

    pl_cat = core_catalog(pl_catalog_path)
    missing_core = []
    extra_cat = json.loads(extra_cat_path.read_text(encoding="utf-8")) if extra_cat_path.exists() else {}

    tests: list[dict] = []

    # ------------------------------------------------------------------
    # 1. PeterLemon-N64 core (125 ROMs from peterlemon_catalog.json)
    # ------------------------------------------------------------------
    pl_core_roms: set[str] = set()
    for t in pl_cat:
        rel = t["rom"]
        pl_core_roms.add(rel)
        rom_path = pl_root / rel
        if not rom_path.is_file():
            missing_core.append(rel)
            continue
        disp = t.get("display", {})
        w = disp.get("width") or 640
        h = disp.get("height") or (240 if "FPUCompare" in t["id"] else 480)
        ref_png = rom_path.with_suffix(".png")
        medium = t.get("result_signal", {}).get("medium", "framebuffer_text")
        tcat = t["category"]
        if t["id"].startswith("FPUCompare-"):
            mech = "framebuffer_fpu_matrix"
        elif tcat in ("exception", "dma_alignment_pi"):
            mech = "framebuffer_pass_fail_vs_png"
        elif medium == "framebuffer_visual":
            mech = "framebuffer_visual_nonbg"
        elif medium == "framebuffer_values":
            mech = "framebuffer_text_rows"
        else:
            mech = "framebuffer_pass_fail"

        tests.append({
            "id": f"peterlemon/{t['id']}",
            "short_id": t["id"],
            "suite": "peterlemon",
            "category": tcat,
            "rom_path": str(rom_path),
            "source_rel": rel,
            "sha256": sha256_file(rom_path),
            "size_bytes": rom_path.stat().st_size,
            "entry_point": read_rom_entry_point(rom_path),
            "subsystems": subsystems_for_peterlemon(tcat, rel),
            "recommended_runner": "rom_runner",
            **peterlemon_budgets(t["id"], tcat),
            "detection": {
                "mechanism": mech,
                "width": w,
                "height": h,
                "ref_png": str(ref_png) if ref_png.exists() else None,
                "font_dir": str(pl_root / "CPUTest" / "CP1" / "ABS"),
            },
        })

    # ------------------------------------------------------------------
    # 2. PeterLemon-N64 extra hardware test ROMs (65 additional ROMs)
    #    plus full 408-ROM directory inventory
    # ------------------------------------------------------------------
    all_pl_roms = sorted(
        str(p.relative_to(pl_root))
        for p in pl_root.rglob("*")
        if p.is_file() and p.suffix.lower() in (".n64", ".z64", ".v64")
    )
    pl_top_counts = Counter(r.split("/")[0] for r in all_pl_roms)

    extra_prefixes = (
        "CPUTest/CP1/COP1FullMode/",
        "RSPTest/",
        "RDPTest/",
        "RDRAMTest/",
        "Interrupt/",
        "RCP/",
    )
    for rel in all_pl_roms:
        if rel in pl_core_roms or not rel.startswith(extra_prefixes):
            continue
        rom_path = pl_root / rel
        asm_path = rom_path.with_suffix(".asm")
        ref_png = rom_path.with_suffix(".png")
        w, h = 640, 480
        has_pass_text = False
        if asm_path.exists():
            txt = asm_path.read_text(encoding="latin-1", errors="ignore")
            m = re.search(r"ScreenNTSC\s*\(\s*(\d+)\s*,\s*(\d+)", txt)
            if m:
                w, h = int(m.group(1)), int(m.group(2))
            else:
                mx = re.search(r"constant\s+SCREEN_X\s*\(\s*(\d+)\s*\)", txt)
                my = re.search(r"constant\s+SCREEN_Y\s*\(\s*(\d+)\s*\)", txt)
                if mx and my:
                    w, h = int(mx.group(1)), int(my.group(1))
            has_pass_text = ("PASS" in txt and "FontGreen" in txt)
        if rel.startswith("RSPTest/CP2/RESERVED/"):
            cat = "rsp_cp2_reserved"
        elif rel.startswith("RSPTest/CP2/"):
            cat = "rsp_cp2"
        elif rel.startswith("RSPTest/CPU/"):
            cat = "rsp_cpu"
        elif rel.startswith("RSPTest/DMAAlignment-SP/"):
            cat = "rsp_dma"
        elif rel.startswith("RSPTest/"):
            cat = "rsp_misc"
        elif rel.startswith("RDPTest/"):
            cat = "rdp_test"
        elif rel.startswith("RDRAMTest/"):
            cat = "rdram_test"
        elif rel.startswith("Interrupt/"):
            cat = "interrupt"
        elif rel.startswith("RCP/"):
            cat = "rcp"
        else:
            cat = "cp1_extra"

        mech = "framebuffer_pass_fail_vs_png" if has_pass_text else (
            "framebuffer_ref_png" if ref_png.exists() else "framebuffer_visual_nonbg"
        )
        short_id = rom_path.stem
        tests.append({
            "id": f"peterlemon_extra/{short_id}",
            "short_id": short_id,
            "suite": "peterlemon_extra",
            "category": cat,
            "rom_path": str(rom_path),
            "source_rel": rel,
            "sha256": sha256_file(rom_path),
            "size_bytes": rom_path.stat().st_size,
            "entry_point": read_rom_entry_point(rom_path),
            "subsystems": subsystems_for_peterlemon(cat, rel),
            "recommended_runner": "rom_runner",
            # The extended-memory loop redraws an address every 256 bytes.
            # At 20M steps the image is still rendering the first row.
            "default_cycles": 900_000_000 if cat == "rdram_test" else 20_000_000,
            "detection": {
                "mechanism": mech,
                "width": w,
                "height": h,
                "ref_png": str(ref_png) if ref_png.exists() else None,
                "font_dir": str(pl_root / "CPUTest" / "CP1" / "ABS"),
            },
        })

    # ------------------------------------------------------------------
    # 3. nemu64-test (n64-systemtest v3.0.0)
    # ------------------------------------------------------------------
    nemu_rom = refs_root / "nemu64-test.z64"
    if nemu_rom.exists():
        tests.append({
            "id": "nemu64/nemu64-test",
            "short_id": "nemu64-test",
            "suite": "nemu64",
            "category": "systemtest",
            "rom_path": str(nemu_rom),
            "source_rel": "nemu64-test.z64",
            "sha256": sha256_file(nemu_rom),
            "size_bytes": nemu_rom.stat().st_size,
            "entry_point": read_rom_entry_point(nemu_rom),
            "subsystems": ["CPU", "COP0", "TLB", "Cache", "FPU", "RSP", "RDP", "PI", "SI", "VI", "MI", "RDRAM"],
            "recommended_runner": "nemu64_runner",
            "default_cycles": 500_000_000,
            "detection": {
                "mechanism": "emux_xlog_and_isviewer",
                "exit_signal": "emux_exit",
                "summary": "n64-systemtest",
            },
        })

    # ------------------------------------------------------------------
    # 4. Dillonb/n64-tests (26 standard-boot + 26 simpleboot = 52 ROMs)
    # ------------------------------------------------------------------
    n64_tests_dir = roms_root / "n64-tests"
    extra_n64_map = {}
    if "repos" in extra_cat and "n64-tests" in extra_cat["repos"]:
        for entry in extra_cat["repos"]["n64-tests"].get("tests", []):
            extra_n64_map[entry["name"]] = entry

    if n64_tests_dir.exists():
        for rom_path in sorted(n64_tests_dir.glob("*.z64")):
            stem = rom_path.stem
            is_simpleboot = stem.endswith("_simpleboot")
            base_name = stem[:-len("_simpleboot")] if is_simpleboot else stem
            meta = extra_n64_map.get(base_name, {})
            suite_tag = "n64-tests-simpleboot" if is_simpleboot else "n64-tests"
            cases = meta.get("base_cases") or (5 if base_name == "basic" else None)
            execs = meta.get("instruction_executions") or (5 if base_name == "basic" else None)
            tests.append({
                "id": f"{suite_tag}/{base_name}",
                "short_id": stem,
                "suite": suite_tag,
                "category": "cpu_basic" if base_name == "basic" else "cpu_exhaustive_alu",
                "rom_path": str(rom_path),
                "source_rel": f"src/{base_name}.asm",
                "sha256": sha256_file(rom_path),
                "size_bytes": rom_path.stat().st_size,
                "entry_point": read_rom_entry_point(rom_path),
                "subsystems": meta.get("subsystems", ["CPU", "Cache", "PI", "VI", "RDRAM"]),
                "base_cases": cases,
                "instruction_executions": execs,
                "recommended_runner": "rom_runner",
                "default_cycles": 60_000_000,
                "detection": {
                    "mechanism": "n64_tests_framebuffer_and_r30",
                    "width": 320,
                    "height": 240,
                    "fb_origin": "0x00100000" if base_name == "basic" else "0x00300000",
                    "pass_text": "Passed all tests!",
                    "fail_prefix": "Failed test 0x",
                    "r30_pass_value": -1,
                    "font_file": str(refs_root / "repos" / "n64-tests" / "src" / "lib" / "FontBlack8x8.bin"),
                },
            })

    # ------------------------------------------------------------------
    # 5. rasky/n64-systembench (1 full upstream ROM + 5 slice ROMs)
    # ------------------------------------------------------------------
    sysbench_dir = roms_root / "n64-systembench"
    sysbench_meta = {
        "n64-systembench": {
            "category": "full_suite",
            "expected_benchmarks": 34,
            "subsystems": ["CPU", "COP0", "Cache", "PI", "SI", "VI", "MI", "PIF", "RDRAM"],
            "default_cycles": 25_000_000,
        },
        "sysbench_rdram": {
            "category": "rdram",
            "expected_benchmarks": 11,
            "subsystems": ["CPU", "COP0", "Cache", "RDRAM"],
            "default_cycles": 10_000_000,
        },
        "sysbench_rcp_io": {
            "category": "rcp_io",
            "expected_benchmarks": 1,
            "subsystems": ["CPU", "COP0", "VI"],
            "default_cycles": 10_000_000,
        },
        "sysbench_pi": {
            "category": "pi",
            "expected_benchmarks": 6,
            "subsystems": ["CPU", "COP0", "PI", "RDRAM"],
            "default_cycles": 15_000_000,
        },
        "sysbench_si_joybus": {
            "category": "si_joybus",
            "expected_benchmarks": 16,
            "subsystems": ["CPU", "COP0", "SI", "PIF", "RDRAM"],
            "default_cycles": 15_000_000,
        },
        "sysbench_rsp": {
            "category": "rsp",
            "expected_benchmarks": 1,
            "subsystems": ["CPU", "COP0", "RSP", "RDP"],
            "default_cycles": 25_000_000,
        },
    }
    if sysbench_dir.exists():
        for rom_path in sorted(sysbench_dir.glob("*.z64")):
            stem = rom_path.stem
            m = sysbench_meta.get(stem, {
                "category": "custom",
                "expected_benchmarks": 1,
                "subsystems": ["CPU", "COP0", "RDRAM"],
                "default_cycles": 15_000_000,
            })
            tests.append({
                "id": f"n64-systembench/{stem}",
                "short_id": stem,
                "suite": "n64-systembench",
                "category": m["category"],
                "rom_path": str(rom_path),
                "source_rel": "src/rsp_bench.S" if stem == "sysbench_rsp" else "src/main.c",
                "sha256": sha256_file(rom_path),
                "size_bytes": rom_path.stat().st_size,
                "entry_point": read_rom_entry_point(rom_path),
                "subsystems": m["subsystems"],
                "expected_benchmarks": m["expected_benchmarks"],
                "recommended_runner": "nemu64_runner",
                "default_cycles": m["default_cycles"],
                # CPU now polls PI_STATUS during the IPL3 copy and transfers.
                "pipeline_cycles": m["default_cycles"] + 40_000_000,
                "detection": {
                    "mechanism": "isviewer_systembench",
                    "isv_write_len": "0xB3FF0014",
                    "isv_buf": "0xB3FF0020",
                    "rdram_sentinel_addr": "0xA03FFF00",
                    "rdram_sentinel_magic": "0x53595342",
                    "done_marker": "Benchmarks done",
                    "exit_signal": "emux_exit",
                },
            })

    pi_dma_path = roms_root / "rasky-pi-dma" / "pi_dma_test.z64"
    if pi_dma_path.is_file():
        if sha256_file(pi_dma_path) != PI_DMA_SHA256:
            raise ValueError("Rasky PI DMA ROM does not match the pinned SHA-256")
        tests.append({
            "id": "rasky-pi-dma/pi_dma_test",
            "short_id": "pi_dma_test",
            "suite": "rasky-pi-dma",
            "category": "pi",
            "rom_path": str(pi_dma_path),
            "source_rel": "pi_dma_test.c",
            "source_revision": "fea460b063f6f3069c67ff8c6c200455f2224db0",
            "sha256": PI_DMA_SHA256,
            "size_bytes": pi_dma_path.stat().st_size,
            "entry_point": read_rom_entry_point(pi_dma_path),
            "subsystems": ["CPU", "COP0", "PI", "RDRAM"],
            "recommended_runner": "nemu64_runner",
            "default_cycles": 500_000_000,
            "pipeline_cycles": 1_000_000_000,
            "detection": {"mechanism": "isviewer_pi_dma"},
        })

    finalize_entries(tests)
    suite_counts = Counter(t["suite"] for t in tests)
    return {
        "schema_version": "1.1",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "refs_root": str(refs_root),
        "staged_roms_root": str(roms_root),
        "summary": {
            "total_staged_entries": len(tests),
            "by_suite": dict(sorted(suite_counts.items())),
            "peterlemon_disk_inventory": {
                "total_roms_on_disk": len(all_pl_roms),
                "core_catalog_roms": len(pl_core_roms),
                "missing_core_roms": missing_core,
                "extra_hardware_test_roms": suite_counts.get("peterlemon_extra", 0),
                "demos_and_other_roms": len(all_pl_roms) - suite_counts.get("peterlemon", 0) - suite_counts.get("peterlemon_extra", 0),
                "by_top_level_dir": dict(sorted(pl_top_counts.items())),
            },
            "n64_tests_total_base_case_vectors": 722_800,
            "n64_tests_total_instruction_executions": 3_196_000,
            "n64_systembench_upstream_benchmarks": 35,
            "n64_systembench_rsp_ucode_bench": 1,
        },
        "tests": tests,
    }


def check_staged(tests, inventory):
    """Require the complete pinned set in both modes before writing the manifest."""
    from run_external_suites import require_inventory, step_budget
    for pipeline in (False, True):
        tasks = [dict(test=t, cycles=step_budget(t, pipeline, 0)) for t in tests]
        require_inventory(tasks, inventory, pipeline)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    repo_root = Path(__file__).resolve().parents[2]
    ap.add_argument("--refs-root", type=Path, default=repo_root / "refs")
    ap.add_argument("--rattlen64-root", type=Path, default=repo_root)
    ap.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parent / "suite_manifest.json",
    )
    ap.add_argument("--require-inventory", type=Path,
                    help="verify all images, references, methods and both step limits against a CSV")
    args = ap.parse_args()

    try:
        manifest = build_manifest(args.refs_root, args.rattlen64_root)
    except ValueError as exc:
        ap.error(str(exc))
    missing = manifest["summary"]["peterlemon_disk_inventory"]["missing_core_roms"]
    if missing:
        print(f"Warning: {len(missing)} PeterLemon core images missing. See missing_core_roms in the manifest.",
              file=sys.stderr)
    if args.require_inventory:
        try:
            check_staged(manifest["tests"], args.require_inventory)
        except (OSError, KeyError, TypeError, ValueError) as exc:
            ap.error(f"inventory mismatch: {exc}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {args.out}: {manifest['summary']['total_staged_entries']} staged test entries")
    print(json.dumps(manifest["summary"]["by_suite"], indent=2))


if __name__ == "__main__":
    main()
