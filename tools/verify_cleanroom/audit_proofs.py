#!/usr/bin/env python3
"""Independent Clean-Room Proof Soundness & Mutation-Kill Gate for rattlen64.

Modeled on `glassbox/proven/tools/break.py` and `ratnes` verification discipline.

Key safety guarantees:
  1. NEVER edits any file inside the source repository's `crates/` directory.
  2. Always copies crates into an isolated `rattlen64_audit_*/` workspace
     (with a separate subdirectory for each mutation) with fresh `ANTT_CACHE_DIR`.
  3. Cleans up all temporary audit/mutant directories in `finally` blocks.

Checks performed:
  1. Static Rattle hygiene audit across the verified crates.
  2. Proof-kit integrity check (`cargo-rattle prove --check-kit`).
  3. Clean-room `ANTT_CACHE_DIR=<fresh> cargo-rattle prove --no-cache` across each crate.
  4. `antt-core --kernel both` independent slow-kernel verification of the Rattle logic kit.
  5. 25 surgical mutation-kill tests verifying proofs are non-vacuous.
"""

from __future__ import annotations

import argparse
import dataclasses
import datetime
import json
import os
from concurrent.futures import ThreadPoolExecutor
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

# Topological prove order across all verified rattlen64 crates.
CRATES: list[str] = [
    "bits",
    "bus",
    "cop0_tlb",
    "cache",
    "rdp",
    "pif",
    "vi_ai",
    "history",
    "vr4300",
    "rcp_dma",
    "rsp",
    "n64",
]

MAX_FN_LINES_LIMIT = 60
MAX_MATCH_ARMS_LIMIT = 40

# Host floating-point type or literal patterns (excluding `mod f64` / `use f64::` module paths).
HOST_FLOAT_LITERAL_RE = re.compile(r"\b\d+\.\d+(?:[eE][+-]?\d+)?(?:f32|f64)?\b|\b\d+(?:f32|f64)\b")
HOST_FLOAT_TYPE_RE = re.compile(r"(?<!mod\s)(?<!use\s)\b(f32|f64)\b(?!\s*::|\s*;)")


@dataclasses.dataclass(frozen=True)
class MutantSpec:
    mutant_id: str
    crate: str
    rel_path: str
    function: str
    invariant_class: str
    description: str
    original: str
    mutated: str


MUTANTS: list[MutantSpec] = [
    MutantSpec(
        mutant_id="M01_bits_shift_bounds",
        crate="bits",
        rel_path="src/lib.rt",
        function="shr_sticky_u64",
        invariant_class="total_shift_bounds",
        description="Widen shift guard from >= 64 to >= 65 and drop & 63 mask, permitting UB/panic shift >= 64",
        original=(
            "} else if shift >= 64 {\n"
            "        if val != 0 { 1 } else { 0 }\n"
            "    } else {\n"
            "        let s = shift & 63;"
        ),
        mutated=(
            "} else if shift >= 65 {\n"
            "        if val != 0 { 1 } else { 0 }\n"
            "    } else {\n"
            "        let s = shift;"
        ),
    ),
    MutantSpec(
        mutant_id="M02_bus_rdram_oob",
        crate="bus",
        rel_path="src/lib.rt",
        function="Bus::read_rdram_u8",
        invariant_class="total_slice_bounds",
        description="Off-by-one RDRAM bounds check (idx <= rdram.len()), permitting OOB read panic",
        original="        let idx = phys as usize;\n        if idx < self.rdram.len() {\n            self.rdram[idx]\n",
        mutated="        let idx = phys as usize;\n        if idx <= self.rdram.len() {\n            self.rdram[idx]\n",
    ),
    MutantSpec(
        mutant_id="M03_vr4300_r0_nonzero",
        crate="vr4300",
        rel_path="src/lib.rt",
        function="exec_pure",
        invariant_class="explicit_ensures",
        description="Write 1 to cpu.gpr[0] at end of exec_pure, breaking ensures { get_elem? cpu.new.gpr 0 == Some 0 }",
        original=(
            "        0x13 | 0x1C | 0x1D | 0x1E | 0x1F | 0x33 | 0x3B => {\n"
            "            cpu.raise_exception(10, cur_pc, was_delay_slot);\n"
            "        }\n"
            "        _ => {}\n"
            "    }\n"
            "    cpu.gpr[0] = 0;"
        ),
        mutated=(
            "        0x13 | 0x1C | 0x1D | 0x1E | 0x1F | 0x33 | 0x3B => {\n"
            "            cpu.raise_exception(10, cur_pc, was_delay_slot);\n"
            "        }\n"
            "        _ => {}\n"
            "    }\n"
            "    cpu.gpr[0] = 1;"
        ),
    ),
    MutantSpec(
        mutant_id="M04_cop0_random_below_wired",
        crate="cop0_tlb",
        rel_path="src/cop0.rt",
        function="next_random",
        invariant_class="explicit_ensures",
        description="Change r <= wired to r < wired so Random decrements below Wired, breaking ensures { wired <= result }",
        original=(
            "    let r = random & 0x1F;\n"
            "    if r <= wired {\n"
            "        31"
        ),
        mutated=(
            "    let r = random & 0x1F;\n"
            "    if r < wired {\n"
            "        31"
        ),
    ),
    MutantSpec(
        mutant_id="M05_cache_dcache_index_overflow",
        crate="cache",
        rel_path="src/lib.rt",
        function="dcache_index",
        invariant_class="explicit_ensures",
        description="Widen D-cache index mask from 0x1FF to 0x3FF, breaking ensures { result < 512 × result ≡ (paddr / 16) % 512 }",
        original=(
            "pub fn dcache_index(paddr: u32) -> usize\n"
            "    ensures { result < 512 × result ≡ (paddr / 16) % 512 }\n"
            "{\n"
            "    ((paddr >> 4) & 0x1FF) as usize\n"
            "}"
        ),
        mutated=(
            "pub fn dcache_index(paddr: u32) -> usize\n"
            "    ensures { result < 512 × result ≡ (paddr / 16) % 512 }\n"
            "{\n"
            "    ((paddr >> 4) & 0x3FF) as usize\n"
            "}"
        ),
    ),
    MutantSpec(
        mutant_id="M06_rcp_dma_sp_row_len_zero",
        crate="rcp_dma",
        rel_path="src/sp.rt",
        function="sp_dma_row_len",
        invariant_class="explicit_ensures",
        description="Drop + 1 in SP DMA row length decode (allowing 0 bytes), breaking ensures { 8 <= result }",
        original="    (((val >> 3) & 0x1FF) + 1) * 8",
        mutated="    ((val >> 3) & 0x1FF) * 8",
    ),
    MutantSpec(
        mutant_id="M07_rsp_r0_nonzero",
        crate="rsp",
        rel_path="src/lib.rt",
        function="Rsp::new",
        invariant_class="explicit_ensures",
        description="Initialize RSP gpr[0] = 1, breaking ensures { get_elem? result.gpr 0 == Some 0 }",
        original=(
            "    pub fn new() -> Rsp\n"
            "        ensures { get_elem? result.gpr 0 ≡ Some 0 }\n"
            "        ensures { result.in_delay_slot ≡ false × result.halted ≡ true × result.broke ≡ false }\n"
            "        ensures { result.pc ≡ 0 × result.next_pc ≡ 4 × result.vco ≡ 0 × result.vcc ≡ 0 × result.vce ≡ 0 }\n"
            "    {\n"
            "        let mut gpr = [0u32; 32];\n"
            "        gpr[0] = 0;"
        ),
        mutated=(
            "    pub fn new() -> Rsp\n"
            "        ensures { get_elem? result.gpr 0 ≡ Some 0 }\n"
            "        ensures { result.in_delay_slot ≡ false × result.halted ≡ true × result.broke ≡ false }\n"
            "        ensures { result.pc ≡ 0 × result.next_pc ≡ 4 × result.vco ≡ 0 × result.vcc ≡ 0 × result.vce ≡ 0 }\n"
            "    {\n"
            "        let mut gpr = [0u32; 32];\n"
            "        gpr[0] = 1;"
        ),
    ),
    MutantSpec(
        mutant_id="M08_rdp_sync_full_pipe_busy",
        crate="rdp",
        rel_path="src/cmd.rt",
        function="exec_sync_full",
        invariant_class="explicit_ensures",
        description="Leave rdp.pipe_busy = true on SyncFull, breaking ensures { rdp.new.pipe_busy == false }",
        original='    rdp.pipe_busy = false;\n    rdp.pipebusy = 0;\n    rdp.cmd_busy = false;',
        mutated='    rdp.pipe_busy = true;\n    rdp.pipebusy = 0;\n    rdp.cmd_busy = false;',
    ),
    MutantSpec(
        mutant_id="M09_history_pages_equal_unsound",
        crate="history",
        rel_path="src/snapshot.rt",
        function="pages_equal",
        invariant_class="explicit_ensures",
        description="Return true on mismatching page byte in pages_equal, breaking ensures { result == true -> a == b }",
        original=(
            "fn pages_equal(a: &[u8], b: &[u8]) -> bool\n"
            "    requires { length a.now ≡ length b.now }\n"
            "    ensures { result ≡ true → a.now ≡ b.now }\n"
            "{\n"
            "    let mut i: usize = 0;\n"
            "    while i < a.len() {\n"
            "        if a[i] != b[i] {\n"
            "            return false;\n"
            "        }"
        ),
        mutated=(
            "fn pages_equal(a: &[u8], b: &[u8]) -> bool\n"
            "    requires { length a.now ≡ length b.now }\n"
            "    ensures { result ≡ true → a.now ≡ b.now }\n"
            "{\n"
            "    let mut i: usize = 0;\n"
            "    while i < a.len() {\n"
            "        if a[i] != b[i] {\n"
            "            return true;\n"
            "        }"
        ),
    ),
    MutantSpec(
        mutant_id="M10_n64_step_r0_nonzero",
        crate="n64",
        rel_path="src/lib.rt",
        function="N64::step",
        invariant_class="explicit_ensures",
        description="Write 1 to self.cpu.gpr[0] at end of N64::step, breaking ensures { get_elem? self.new.cpu.gpr 0 == Some 0 }",
        original=(
            "        exec_word(self, word, cur_pc, was_ds);\n"
            "        step_rsp_n64(self);\n"
            "        tick_timers(self);\n"
            "        self.cpu.gpr[0] = 0;"
        ),
        mutated=(
            "        exec_word(self, word, cur_pc, was_ds);\n"
            "        step_rsp_n64(self);\n"
            "        tick_timers(self);\n"
            "        self.cpu.gpr[0] = 1;"
        ),
    ),
    MutantSpec(
        mutant_id="M11_pif_unaligned_word",
        crate="pif",
        rel_path="src/lib.rt",
        function="align_pif_word_offset",
        invariant_class="explicit_ensures",
        description="Return an unaligned PIF word offset",
        original="    ((offset / 4) % 16) * 4\n",
        mutated="    ((offset / 4) % 16) * 4 + 1\n",
    ),
    MutantSpec(
        mutant_id="M12_ai_unaligned_dma",
        crate="vi_ai",
        rel_path="src/ai.rt",
        function="ai_align_addr",
        invariant_class="explicit_ensures",
        description="Return an unaligned AI DMA address",
        original="    ((addr / 8) % 0x0020_0000) * 8\n",
        mutated="    ((addr / 8) % 0x0020_0000) * 8 + 1\n",
    ),
    MutantSpec(
        mutant_id="M13_cop0_compare_no_ack",
        crate="cop0_tlb",
        rel_path="src/cop0.rt",
        function="write_compare",
        invariant_class="explicit_ensures",
        description="Keep IP7 set on a Compare write",
        original="self.cause = upper.wrapping_add(self.cause % 32768);",
        mutated="self.cause = upper.wrapping_add(self.cause % 65536);",
    ),
    MutantSpec(
        mutant_id="M14_cop0_compare_clears_ip6",
        crate="cop0_tlb",
        rel_path="src/cop0.rt",
        function="write_compare",
        invariant_class="explicit_ensures",
        description="Clear IP6 as well as IP7 on a Compare write",
        original="self.cause = upper.wrapping_add(self.cause % 32768);",
        mutated="self.cause = upper.wrapping_add(self.cause % 16384);",
    ),
    MutantSpec(
        mutant_id="M15_cop0_short_ack",
        crate="cop0_tlb",
        rel_path="src/cop0.rt",
        function="write_compare",
        invariant_class="explicit_ensures",
        description="Shorten Compare inhibition",
        original="self.compare_write_clocks = TIMER_WRITE_CLOCKS;",
        mutated="self.compare_write_clocks = 1;",
    ),
    MutantSpec(
        mutant_id="M16_cop0_epc_wrap",
        crate="cop0_tlb",
        rel_path="src/exception.rt",
        function="next_epc_on_exception",
        invariant_class="explicit_ensures",
        description="Saturate delay-slot EPC at zero",
        original="pc.wrapping_sub(4)",
        mutated="if pc == 0 { 0 } else { pc.wrapping_sub(4) }",
    ),
    MutantSpec(
        mutant_id="M17_cop0_post_increment",
        crate="cop0_tlb",
        rel_path="src/cop0.rt",
        function="tick_pclock_rtl",
        invariant_class="explicit_ensures",
        description="Compare against the next Count",
        original="let hit = !inhibit && self.count == self.compare;",
        mutated="let hit = !inhibit && self.count.wrapping_add(1) == self.compare;",
    ),
    MutantSpec(
        mutant_id="M18_cop0_ignore_inhibit",
        crate="cop0_tlb",
        rel_path="src/cop0.rt",
        function="tick_pclock_rtl",
        invariant_class="explicit_ensures",
        description="Allow equality during a Compare write",
        original="let hit = !inhibit && self.count == self.compare;",
        mutated="let hit = self.count == self.compare;",
    ),
    MutantSpec(
        mutant_id="M19_cop0_missing_ip7",
        crate="cop0_tlb",
        rel_path="src/cop0.rt",
        function="tick_pclock_rtl",
        invariant_class="explicit_ensures",
        description="Drop timer assertion on equality",
        original="top.wrapping_add(CAUSE_IP7).wrapping_add(self.cause % 32768)",
        mutated="top.wrapping_add(self.cause % 32768)",
    ),
    MutantSpec(
        mutant_id="M20_rdp_forget_scissor",
        crate="rdp",
        rel_path="src/cmd.rt",
        function="exec_set_scissor",
        invariant_class="explicit_ensures",
        description="Treat an explicit scissor as unset",
        original="rdp.scissor_set = true;",
        mutated="rdp.scissor_set = false;",
    ),
    MutantSpec(
        mutant_id="M21_cache_dcache_wrong_line",
        crate="cache",
        rel_path="src/lib.rt",
        function="dcache_index",
        invariant_class="explicit_ensures",
        description="Halve the D-cache selector while preserving the 512-entry bound",
        original=(
            "pub fn dcache_index(paddr: u32) -> usize\n"
            "    ensures { result < 512 × result ≡ (paddr / 16) % 512 }\n"
            "{\n"
            "    ((paddr >> 4) & 0x1FF) as usize\n"
            "}"
        ),
        mutated=(
            "pub fn dcache_index(paddr: u32) -> usize\n"
            "    ensures { result < 512 × result ≡ (paddr / 16) % 512 }\n"
            "{\n"
            "    (((paddr >> 4) & 0x1FF) as usize) / 2\n"
            "}"
        ),
    ),
    MutantSpec(
        mutant_id="M22_bits_decoder_roundtrip",
        crate="bits",
        rel_path="src/lib.rt",
        function="decoder_roundtrip",
        invariant_class="explicit_ensures",
        description="Corrupt decoder_roundtrip by one",
        original='high.wrapping_add(mid).wrapping_add(low)',
        mutated='high.wrapping_add(mid).wrapping_add(low).wrapping_add(1)',
    ),
    MutantSpec(
        mutant_id="M23_bus_rdram_word_roundtrip",
        crate="bus",
        rel_path="src/lib.rt",
        function="rdram_word_roundtrip",
        invariant_class="explicit_ensures",
        description="Corrupt rdram_word_roundtrip by one",
        original='self.write_u32(phys, val);\n        self.read_u32(phys)',
        mutated='self.write_u32(phys, val);\n        self.read_u32(phys).wrapping_add(1)',
    ),
    MutantSpec(
        mutant_id="M24_rsp_exec_cop2_compute",
        crate="rsp",
        rel_path="src/valu.rt",
        function="exec_cop2_compute",
        invariant_class="explicit_ensures",
        description="Corrupt accumulator on a vector no-op",
        original='0x37 | 0x3F => {} // VNOP / VNULL',
        mutated='0x37 | 0x3F => { rsp.acc_lo[0] = 0; } // VNOP / VNULL',
    ),
    MutantSpec(
        mutant_id="M25_n64_set_controller_pad",
        crate="n64",
        rel_path="src/lib.rt",
        function="set_controller_pad",
        invariant_class="explicit_ensures",
        description="Corrupt set_controller_pad by one",
        original='self.pif.set_controller_pad(ch, pad_u32);',
        mutated='self.pif.set_controller_pad(ch, pad_u32.wrapping_add(1));',
    ),
]


def strip_antt_comments_and_strings(code: str) -> str:
    """Keep a quoted -- from hiding later proof tokens in the static scan."""
    return re.sub(r'"(?:\\.|[^"\\\n])*"|--[^\n]*', " ", code)


def strip_rust_comments_and_strings(code: str) -> str:
    """Replace comments and string literals with spaces while preserving line numbers."""
    out: list[str] = []
    i = 0
    n = len(code)
    in_block = 0
    while i < n:
        if in_block:
            if code[i : i + 2] == "/*":
                in_block += 1
                out.append("  ")
                i += 2
            elif code[i : i + 2] == "*/":
                in_block -= 1
                out.append("  ")
                i += 2
            elif code[i] == "\n":
                out.append("\n")
                i += 1
            else:
                out.append(" ")
                i += 1
        elif code[i : i + 2] == "//":
            while i < n and code[i] != "\n":
                out.append(" ")
                i += 1
        elif code[i : i + 2] == "/*":
            in_block = 1
            out.append("  ")
            i += 2
        elif code[i] == '"':
            out.append('"')
            i += 1
            while i < n and code[i] != '"':
                if code[i] == "\\" and i + 1 < n:
                    out.append("  ")
                    i += 2
                elif code[i] == "\n":
                    out.append("\n")
                    i += 1
                else:
                    out.append(" ")
                    i += 1
            if i < n:
                out.append('"')
                i += 1
        else:
            out.append(code[i])
            i += 1
    return "".join(out)


def find_matching_brace(text: str, open_pos: int) -> int:
    depth = 0
    for k in range(open_pos, len(text)):
        if text[k] == "{":
            depth += 1
        elif text[k] == "}":
            depth -= 1
            if depth == 0:
                return k
    return len(text) - 1


def scan_functions(clean_code: str) -> list[dict[str, Any]]:
    """Parse Rattle `fn` declarations, skipping `requires`/`ensures`/`ghost` blocks to measure body/total lines."""
    fns: list[dict[str, Any]] = []
    pattern = re.compile(r"^[ \t]*(?:pub(?:\([^)]*\))?\s+)?fn\s+([A-Za-z_][A-Za-z0-9_]*)\b", re.M)
    for m in pattern.finditer(clean_code):
        name = m.group(1)
        start_line = clean_code[: m.start()].count("\n") + 1
        p = clean_code.find("(", m.end())
        if p == -1:
            continue
        pdepth = 0
        k = p
        while k < len(clean_code):
            if clean_code[k] == "(":
                pdepth += 1
            elif clean_code[k] == ")":
                pdepth -= 1
                if pdepth == 0:
                    k += 1
                    break
            k += 1
        body_open = None
        array_depth = 0
        while k < len(clean_code):
            # Array return types contain a semicolon before the body.
            if clean_code[k] == "[":
                array_depth += 1
            elif clean_code[k] == "]":
                array_depth -= 1
            if clean_code[k] == ";" and not array_depth:
                break
            km = re.match(r"\s*(requires|ensures|decreases|invariant|ghost|where)\b", clean_code[k:])
            if km:
                kw = km.group(1)
                k += km.end()
                if kw != "where":
                    lb = clean_code.find("{", k)
                    if lb != -1:
                        k = find_matching_brace(clean_code, lb) + 1
                        continue
            if clean_code[k] == "{":
                body_open = k
                break
            k += 1
        if body_open is None:
            continue
        body_close = find_matching_brace(clean_code, body_open)
        body_start_line = clean_code[:body_open].count("\n") + 1
        end_line = clean_code[:body_close].count("\n") + 1
        fns.append(
            {
                "name": name,
                "start_line": start_line,
                "end_line": end_line,
                "total_lines": end_line - start_line + 1,
                "body_lines": end_line - body_start_line + 1,
            }
        )
    return fns


def scan_max_match_arms(clean_code: str, filename: str) -> tuple[int, str]:
    max_arms = 0
    max_loc = ""
    for m in re.finditer(r"\bmatch\b", clean_code):
        pos = clean_code.find("{", m.end())
        if pos == -1:
            continue
        depth = 1
        k = pos + 1
        arms = 0
        while k < len(clean_code) and depth > 0:
            if clean_code[k] == "{":
                depth += 1
            elif clean_code[k] == "}":
                depth -= 1
            elif depth == 1 and clean_code[k : k + 2] == "=>":
                arms += 1
                k += 1
            k += 1
        if arms > max_arms:
            max_arms = arms
            lno = clean_code[: m.start()].count("\n") + 1
            max_loc = f"{filename}:L{lno}"
    return max_arms, max_loc


def audit_static_hygiene(crates_root: pathlib.Path) -> dict[str, Any]:
    """Run static Rattle hygiene checks across all crates."""
    per_crate: dict[str, Any] = {}
    total_violations = 0
    total_fns = 0
    total_requires = 0
    total_ensures = 0
    total_ghost = 0
    advisories: list[str] = []

    for crate in CRATES:
        cdir = crates_root / crate
        lib_rt = cdir / "src" / "lib.rt"
        if not lib_rt.exists():
            raise FileNotFoundError(f"Missing {lib_rt}")
        lib_raw = lib_rt.read_text(encoding="utf-8")

        has_dialect = "#![dialect(Rust)]" in lib_raw
        has_target = '#![targets("x86_64-linux")]' in lib_raw
        has_total = "#![total]" in lib_raw

        src_files = sorted((cdir / "src").rglob("*.rt"))
        antt_files = sorted(f for f in cdir.rglob("*.antt") if "target" not in f.parts)

        counts = {
            "partial": 0,
            "axiom": 0,
            "sorry_or_admit": 0,
            "unsafe": 0,
            "foreign": 0,
            "host_float": 0,
        }
        fn_count = 0
        max_fn_lines = 0
        max_fn_loc = ""
        over_60_fns: list[str] = []
        max_match_arms = 0
        max_match_loc = ""
        req_count = 0
        ens_count = 0
        ghost_count = 0

        for f in src_files:
            raw = f.read_text(encoding="utf-8")
            clean = strip_rust_comments_and_strings(raw)

            counts["partial"] += len(re.findall(r"#\[partial\]", clean))
            counts["axiom"] += len(re.findall(r"\baxiom\b", clean))
            counts["sorry_or_admit"] += len(re.findall(r"\b(sorry|admit)\b", clean))
            counts["unsafe"] += len(re.findall(r"\bunsafe\b", clean))
            counts["foreign"] += len(re.findall(r"\bforeign\b", clean))
            counts["host_float"] += len(HOST_FLOAT_TYPE_RE.findall(clean))
            counts["host_float"] += len(HOST_FLOAT_LITERAL_RE.findall(clean))

            req_count += len(re.findall(r"\brequires\b", clean))
            ens_count += len(re.findall(r"\bensures\b", clean))
            ghost_count += len(re.findall(r"\bghost\b", clean))

            for fn in scan_functions(clean):
                fn_count += 1
                if fn["total_lines"] > max_fn_lines:
                    max_fn_lines = fn["total_lines"]
                    max_fn_loc = f"{f.name}:{fn['name']}@L{fn['start_line']}"
                if fn["total_lines"] > MAX_FN_LINES_LIMIT:
                    over_60_fns.append(
                        f"{f.name}:{fn['name']}@L{fn['start_line']} ({fn['total_lines']} lines)"
                    )

            arms, loc = scan_max_match_arms(clean, f.name)
            if arms > max_match_arms:
                max_match_arms = arms
                max_match_loc = loc

        # Also check all `.antt` files (proofs, specs, lemmas) for axioms/sorry/admit.
        for f in antt_files:
            raw = f.read_text(encoding="utf-8")
            clean_antt = strip_antt_comments_and_strings(raw)
            counts["axiom"] += len(re.findall(r"\baxiom\b", clean_antt))
            counts["sorry_or_admit"] += len(re.findall(r"\b(sorry|admit)\b", clean_antt))

        crate_violations = (
            (0 if has_dialect else 1)
            + (0 if has_target else 1)
            + (0 if has_total else 1)
            + sum(counts.values())
            + len(over_60_fns)
            + (1 if max_match_arms > MAX_MATCH_ARMS_LIMIT else 0)
        )
        total_violations += crate_violations
        total_fns += fn_count
        total_requires += req_count
        total_ensures += ens_count
        total_ghost += ghost_count

        if ens_count == 0:
            advisories.append(
                f"crates/{crate}: 0 explicit `ensures` contracts (proved for #![total] totality/UB/panic-freedom only; functional postconditions recommended)"
            )

        per_crate[crate] = {
            "headers": {
                "dialect_rust": has_dialect,
                "targets_x86_64_linux": has_target,
                "total": has_total,
            },
            "src_files": len(src_files),
            "antt_files": len(antt_files),
            "fn_count": fn_count,
            "max_fn_lines": max_fn_lines,
            "max_fn_loc": max_fn_loc,
            "fn_lines_ok": max_fn_lines <= MAX_FN_LINES_LIMIT,
            "over_60_fns": over_60_fns,
            "max_match_arms": max_match_arms,
            "max_match_loc": max_match_loc,
            "match_arms_ok": max_match_arms <= MAX_MATCH_ARMS_LIMIT,
            "contracts": {
                "requires": req_count,
                "ensures": ens_count,
                "ghost": ghost_count,
            },
            "forbidden_counts": counts,
            "violations": crate_violations,
        }

    return {
        "crates_audited": len(CRATES),
        "total_fns": total_fns,
        "total_requires": total_requires,
        "total_ensures": total_ensures,
        "total_ghost": total_ghost,
        "hygiene_violations": total_violations,
        "passed": total_violations == 0,
        "advisories": advisories,
        "crates": per_crate,
    }


def _cmd_version(cmd: list[str]) -> str:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        out = (r.stdout or r.stderr).strip().splitlines()
        return out[0] if out else f"exit={r.returncode}"
    except Exception as exc:
        return f"unavailable ({exc})"


def run_kit_check(crate_dir: pathlib.Path) -> dict[str, Any]:
    t0 = time.monotonic()
    r = subprocess.run(
        ["cargo-rattle", "prove", "--check-kit"],
        cwd=crate_dir,
        capture_output=True,
        text=True,
        timeout=180,
    )
    dt = round(time.monotonic() - t0, 3)
    return {
        "exit_code": r.returncode,
        "passed": r.returncode == 0,
        "duration_sec": dt,
        "output_tail": ((r.stdout or "") + "\n" + (r.stderr or "")).strip().splitlines()[-10:],
    }


def audit_workers():
    """Opt in to isolated parallel jobs only where the scheduler allows it."""
    workers = int(os.environ.get("RATTLE_AUDIT_WORKERS", "1"))
    if workers < 1:
        raise ValueError("RATTLE_AUDIT_WORKERS must be positive")
    return workers


def run_cleanroom_proves(
    staged_crates_dir: pathlib.Path,
    hygiene: dict[str, Any],
) -> dict[str, Any]:
    """Run in separate workspaces, retaining topological report order."""
    def prove(crate):
        with tempfile.TemporaryDirectory(prefix="rattlen64_clean_") as d:
            root = pathlib.Path(d)/"crates"
            shutil.copytree(staged_crates_dir, root, ignore=shutil.ignore_patterns("target"))
            return prove_in(root, crate)

    def prove_in(staged_crates_dir, crate):
        cdir = staged_crates_dir / crate
        fresh_cache = tempfile.mkdtemp(prefix=f"rattlen64_antt_clean_{crate}_")
        env = os.environ.copy()
        env["ANTT_CACHE_DIR"] = fresh_cache
        env.pop("CARGO_TARGET_DIR", None)
        rattle_dir = os.environ.get("MARACA_RATTLE_DIR", "/opt/rattle")
        env["PATH"] = f"{rattle_dir}:/usr/local/bin:/usr/bin:/bin:" + env.get("PATH", "")

        t0 = time.monotonic()
        try:
            r = subprocess.run(
                ["cargo-rattle", "prove", "--no-cache"],
                cwd=cdir,
                env=env,
                capture_output=True,
                text=True,
                timeout=600,
            )
        finally:
            shutil.rmtree(fresh_cache, ignore_errors=True)
        dt = round(time.monotonic() - t0, 3)
        combined = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
        proved_match = re.search(r"Proved\s+([^\n]+?)\s+\((\d+)\s+steps,\s*([\d.]+)s\)", combined)
        passed = (
            r.returncode == 0
            and proved_match is not None
            and f"`rattlen64_{crate}`" in proved_match.group(1)
        )

        steps = int(proved_match.group(2)) if proved_match else None
        rattle_reported_sec = float(proved_match.group(3)) if proved_match else None

        # Check generated .oantt artifacts under target/prove/crates/rattlen64_<crate>/
        crate_target = cdir / "target" / "prove" / "crates" / f"rattlen64_{crate}"
        oantt_count = len(list(crate_target.rglob("*.oantt"))) if crate_target.exists() else 0

        fn_count = hygiene["crates"][crate]["fn_count"]
        result = {
            "exit_code": r.returncode,
            "passed": passed,
            "wall_sec": dt,
            "rattle_steps": steps,
            "rattle_reported_sec": rattle_reported_sec,
            "oantt_artifacts": oantt_count,
            "proved_fns": fn_count if passed else 0,
            "output_tail": combined.splitlines()[-12:],
        }
        print(
            f"[PROVE] {crate:10s} rc={r.returncode} passed={passed} wall={dt:6.2f}s "
            f"steps={steps} oantt={oantt_count} fns={fn_count}",
            file=sys.stderr,
            flush=True,
        )

        return result

    with ThreadPoolExecutor(audit_workers()) as pool:
        results = dict(zip(CRATES, pool.map(prove, CRATES), strict=True))
    all_passed = all(v["passed"] for v in results.values())
    total_proved_fns = sum(v["proved_fns"] for v in results.values())
    total_sec = sum(v["wall_sec"] for v in results.values())
    return {
        "all_passed": all_passed,
        "crates_passed": sum(1 for v in results.values() if v["passed"]),
        "crates_total": len(CRATES),
        "total_proved_fns": total_proved_fns,
        "total_cleanroom_prove_sec": round(total_sec, 3),
        "crates": results,
    }


def run_antt_core_check(rattle_dir: pathlib.Path) -> dict[str, Any]:
    """Run independent elaborator-free `antt-core --kernel both` slow-kernel verification."""
    checked_logic = rattle_dir / "prove" / "prebuilt" / "checked_logic"
    checked_linux = rattle_dir / "prove" / "prebuilt" / "checked_linux_logic"
    stdlib_dir = rattle_dir / "prove" / "prebuilt" / "library"

    # Check whether unpacked stdlib `.oantt` caches exist for per-crate antt-core replay.
    has_unpacked_stdlib_oantt = (stdlib_dir / "core" / "core.contracts.cache").is_dir()

    cmd = [
        "antt-core",
        "--kernel",
        "both",
        "--allow-native-ext",
        "char,nat,string",
        "--allow-axioms",
        "Prim.Axiom.ac,Prim.Axiom.lem",
        str(checked_logic),
        str(checked_linux),
    ]
    t0 = time.monotonic()
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    dt = round(time.monotonic() - t0, 3)
    combined = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()

    # Parse checked modules and items from antt-core output.
    mod_counts = [int(m) for m in re.findall(r": (\d+) modules checked;", combined)]
    # `--kernel both` prints each folder twice (once for `new`, once for `proved`).
    unique_modules = sum(mod_counts[:2]) if len(mod_counts) >= 2 else sum(mod_counts)
    items_match = re.search(r"checked:\s*(\d+)\s*items", combined)
    items_checked = int(items_match.group(1)) if items_match else 0
    native_match = re.search(r"items that took an answer from native code:\s*(\d+)", combined)
    native_items = int(native_match.group(1)) if native_match else 0

    print(
        f"[ANTT-CORE] rc={r.returncode} passed={r.returncode == 0} wall={dt:.2f}s "
        f"modules={unique_modules} items={items_checked}",
        file=sys.stderr,
        flush=True,
    )
    return {
        "command": " ".join(cmd),
        "kernels": ["new", "proved"],
        "exit_code": r.returncode,
        "passed": r.returncode == 0,
        "wall_sec": dt,
        "logic_modules_checked_per_kernel": unique_modules,
        "items_checked": items_checked,
        "native_ext_items": native_items,
        "allowed_native_ext": ["char", "nat", "string"],
        "allowed_logic_axioms": ["Prim.Axiom.ac", "Prim.Axiom.lem"],
        "crate_oantt_replay_supported_by_preview_kit": has_unpacked_stdlib_oantt,
        "note": (
            "Verified full Rattle proof-kit logic (checked_logic + checked_linux_logic) with both "
            "`new` and formally-proved `proved` second kernels. Per-crate `.oantt` replay in "
            "`antt-core` requires unpacked stdlib `.cache` directories (`core.contracts.cache`.."
            "`std.theorem.cache`) from a full Bazel/`--recheck` stdlib rebuild; the preview kit "
            "ships packed `*.contracts`/`*.theorem` bundles for stdlib."
            if not has_unpacked_stdlib_oantt
            else "Unpacked stdlib .oantt caches available."
        ),
        "output_tail": combined.splitlines()[-15:],
    }


def classify_mutant_refusal(returncode: int, combined_output: str, crate: str) -> tuple[bool, str, list[str]]:
    """Verify the mutant was genuinely rejected by proof/contract verification (not a tool/syntax error)."""
    if returncode == 0:
        return False, "SURVIVED (cargo-rattle prove exited 0)", combined_output.splitlines()[-10:]

    lines = combined_output.splitlines()
    # Progress lines, syntax errors and timeouts are not proof failures.
    diagnostics = [line for line in lines if line.startswith("error:")]
    goal_errors = [line for line in diagnostics if "has goals that its tactic doesn't prove" in line]
    # Explicit AnTT proofs emit an omega goal diagnostic instead of the
    # automatic tactic's missing-proof message. Reject unrelated failures.
    if crate == "cache" and returncode == 101 and len(diagnostics) == 2:
        goal_errors.extend(line for line in diagnostics if re.match(
            r"^error: `omega`: the part `\.[01]` of the goal does not follow from what it read\. "
            r"All of that holds, and the part fails, at .*known\.args\.paddr", line))
    # M24 uses an explicit grind proof. Require the failed instruction
    # witness and the exact proof expression in addition to the diagnostic.
    if (crate == "rsp" and returncode == 101 and len(diagnostics) == 2
            and re.search(r"grind \(default_tactic, bit_and-two-pow-sub-one 6 known\.args\.word[),]", combined_output)
            and re.search(r"the goal fails, .*?at `known.args.word` = `(?:55|63)`", combined_output)):
        goal_errors.extend(line for line in diagnostics if line.endswith("`grind` found no proof."))
    theorem_error = f"error: the theorem of `rattlen64_{crate}` failed, so nothing is proved"
    if not goal_errors or theorem_error not in diagnostics:
        return False, f"NON_PROOF_FAILURE (rc={returncode})", diagnostics[:12]
    return True, f"KILLED_BY_PROVER (rc={returncode})", goal_errors[:12]


def run_mutation_suite(
    clean_crates_snapshot: pathlib.Path,
    mutants_root: pathlib.Path,
) -> dict[str, Any]:
    """Run all 25 isolated mutation-kill tests under `mutants_root`."""
    def test_one(spec):
        m_dir = mutants_root / spec.mutant_id
        m_crates = m_dir / "crates"
        fresh_cache = tempfile.mkdtemp(prefix=f"rattlen64_antt_mut_{spec.crate}_")
        t0 = time.monotonic()
        try:
            shutil.copytree(
                clean_crates_snapshot,
                m_crates,
                ignore=shutil.ignore_patterns("target", "__pycache__"),
            )
            target_file = m_crates / spec.crate / spec.rel_path
            src_text = target_file.read_text(encoding="utf-8")
            match_count = src_text.count(spec.original)
            if match_count != 1:
                raise RuntimeError(
                    f"Mutant {spec.mutant_id}: expected 1 match in {target_file}, found {match_count}"
                )
            target_file.write_text(src_text.replace(spec.original, spec.mutated, 1), encoding="utf-8")

            env = os.environ.copy()
            env["ANTT_CACHE_DIR"] = fresh_cache
            env.pop("CARGO_TARGET_DIR", None)
            rattle_dir = os.environ.get("MARACA_RATTLE_DIR", "/opt/rattle")
            env["PATH"] = f"{rattle_dir}:/usr/local/bin:/usr/bin:/bin:" + env.get("PATH", "")

            r = subprocess.run(
                ["cargo-rattle", "prove", "--no-cache"],
                cwd=m_crates / spec.crate,
                env=env,
                capture_output=True,
                text=True,
                timeout=600,
            )
            dt = round(time.monotonic() - t0, 3)
            combined = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()
            is_killed, verdict, excerpt = classify_mutant_refusal(r.returncode, combined, spec.crate)

            entry = {
                "mutant_id": spec.mutant_id,
                "crate": spec.crate,
                "file": spec.rel_path,
                "function": spec.function,
                "invariant_class": spec.invariant_class,
                "description": spec.description,
                "exit_code": r.returncode,
                "killed": is_killed,
                "verdict": verdict,
                "wall_sec": dt,
                "refusal_excerpt": excerpt,
            }
            print(
                f"[MUTANT] {spec.mutant_id:32s} crate={spec.crate:10s} killed={str(is_killed):5s} "
                f"rc={r.returncode:3d} wall={dt:6.2f}s ({verdict})",
                file=sys.stderr,
                flush=True,
            )
        finally:
            shutil.rmtree(fresh_cache, ignore_errors=True)
            shutil.rmtree(m_dir, ignore_errors=True)

        return entry

    with ThreadPoolExecutor(audit_workers()) as pool:
        ledger = list(pool.map(test_one, MUTANTS))
    killed = sum(v["killed"] for v in ledger)
    total_sec = sum(v["wall_sec"] for v in ledger)
    return {
        "mutants_killed": killed,
        "mutants_total": len(MUTANTS),
        "all_killed": killed == len(MUTANTS),
        "total_mutation_sec": round(total_sec, 3),
        "ledger": ledger,
    }


def audit_verdict(base_passed: bool, mutations: dict) -> dict:
    """Preserve a partial run's CLI result without certifying a complete audit."""
    skipped = bool(mutations.get("skipped", False))
    complete = (not skipped and mutations["all_killed"]
                and mutations["mutants_total"] == mutations["mutants_killed"] == len(MUTANTS))
    return {"mutations_skipped": skipped,
            "requested_checks_passed": base_passed and (skipped or complete),
            "overall_passed": base_passed and complete}


def console_crates(src_crates: pathlib.Path) -> list[str]:
    """Check the twelve console crates, allowing the separate loader protocol."""
    discovered = {p.parent.name for p in src_crates.glob("*/Rattle.json")}
    if "loader_protocol" in discovered:
        manifest = json.loads((src_crates / "loader_protocol/Rattle.json").read_text())
        if manifest.get("name") != "rattlen64_loader_protocol":
            raise ValueError("Unexpected loader protocol manifest")
        discovered.remove("loader_protocol")
    if discovered != set(CRATES):
        raise ValueError(f"Audit crate inventory mismatch: {sorted(discovered ^ set(CRATES))}")
    return CRATES


def run_local_audit(args: argparse.Namespace) -> dict[str, Any]:
    """Execute the full audit locally using isolated `/tmp` staging directories."""
    src_crates = pathlib.Path(args.crates_root).resolve()
    if not src_crates.is_dir():
        raise FileNotFoundError(f"Crates directory not found: {src_crates}")

    console_crates(src_crates)

    if sorted(m.crate for m in MUTANTS) != sorted([*CRATES, "rdp", "cache", "bits", "bus", "rsp", "n64"] + ["cop0_tlb"] * 7):
        raise ValueError("Expected one mutation per crate plus seven COP0, one scissor and one cache check")
    if len({m.mutant_id for m in MUTANTS}) != len(MUTANTS):
        raise ValueError("Duplicate mutation ID")

    with tempfile.TemporaryDirectory(prefix="rattlen64_audit_") as work:
        audit_tmp = pathlib.Path(work)
        mutants_tmp = audit_tmp / "mutants"
        staged_crates = audit_tmp / "crates"
        clean_snapshot = audit_tmp / "clean_snapshot"
        mutants_tmp.mkdir()

        # Stage an immutable read-only snapshot of all crates (excluding any target/ build dirs).
        clean_snapshot.mkdir(parents=True, exist_ok=True)
        staged_crates.mkdir(parents=True, exist_ok=True)
        for crate in CRATES:
            shutil.copytree(
                src_crates / crate,
                clean_snapshot / crate,
                ignore=shutil.ignore_patterns("target", "__pycache__"),
            )
            shutil.copytree(
                clean_snapshot / crate,
                staged_crates / crate,
                ignore=shutil.ignore_patterns("target", "__pycache__"),
            )

        toolchain = {
            "rattle": _cmd_version(["rattle", "--version"]),
            "antt": _cmd_version(["antt", "--version"]),
            "cargo_rattle": _cmd_version(["cargo-rattle", "--version"]),
            "maraca": _cmd_version(["maraca", "--version"]),
            "antt_core_path": shutil.which("antt-core") or "/opt/rattle/antt-core",
        }

        print("=== [1/5] Static Rattle Hygiene Audit ===", file=sys.stderr, flush=True)
        hygiene = audit_static_hygiene(clean_snapshot)

        print("=== [2/5] Proof-Kit Integrity Check ===", file=sys.stderr, flush=True)
        kit_check = run_kit_check(staged_crates / "bits")

        print("=== [3/5] Clean-Room `cargo-rattle prove --no-cache` ===", file=sys.stderr, flush=True)
        cleanroom_prove = run_cleanroom_proves(staged_crates, hygiene)

        print("=== [4/5] Independent `antt-core --kernel both` Slow-Kernel Check ===", file=sys.stderr, flush=True)
        antt_core = run_antt_core_check(pathlib.Path(args.rattle_dir))

        print("=== [5/5] 25 Deliberate Mutation-Kill Tests ===", file=sys.stderr, flush=True)
        if args.skip_mutations:
            mutations = {
                "mutants_killed": 0,
                "mutants_total": len(MUTANTS),
                "all_killed": False,
                "total_mutation_sec": 0.0,
                "skipped": True,
                "ledger": [],
            }
        else:
            mutations = run_mutation_suite(clean_snapshot, mutants_tmp)

        base_pass = (
            hygiene["passed"]
            and kit_check["passed"]
            and cleanroom_prove["all_passed"]
            and antt_core["passed"]
        )

        report: dict[str, Any] = {
            "schema_version": "rattlen64.cleanroom_audit/v1",
            "timestamp_utc": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "execution_mode": "local_isolated_tmp",
            "source_crates_root": str(src_crates),
            "toolchain": toolchain,
            "summary": {
                **audit_verdict(base_pass, mutations),
                "crates_audited": len(CRATES),
                "crates_proved": cleanroom_prove["crates_passed"],
                "total_proved_fns": cleanroom_prove["total_proved_fns"],
                "hygiene_violations": hygiene["hygiene_violations"],
                "kit_check_passed": kit_check["passed"],
                "antt_core_passed": antt_core["passed"],
                "mutants_killed": mutations["mutants_killed"],
                "mutants_total": mutations["mutants_total"],
                "total_cleanroom_prove_sec": cleanroom_prove["total_cleanroom_prove_sec"],
                "total_mutation_sec": mutations["total_mutation_sec"],
            },
            "hygiene": hygiene,
            "kit_check": kit_check,
            "cleanroom_prove": cleanroom_prove,
            "antt_core": antt_core,
            "mutations": mutations,
        }

        return report


def parse_args(argv: list[str]) -> argparse.Namespace:
    default_crates = pathlib.Path(__file__).resolve().parents[2] / "crates"
    default_out = pathlib.Path(__file__).resolve().parent / "audit_report.json"

    p = argparse.ArgumentParser(description="Independent clean-room proof soundness & mutation-kill gate for rattlen64")
    p.add_argument("--crates-root", default=str(default_crates), help="Path to rattlen64/crates directory")
    p.add_argument("--output", default=str(default_out), help="Output JSON report path, or '-' for stdout")
    p.add_argument("--rattle-dir", default=os.environ.get("MARACA_RATTLE_DIR", "/opt/rattle"), help="Rattle toolchain root directory")
    p.add_argument("--skip-mutations", action="store_true", help="Skip the 25 mutation-kill tests")
    return p.parse_args(argv)


def main(argv: list[str]) -> int:
    args = parse_args(argv)
    report = run_local_audit(args)
    payload = json.dumps(report, indent=2) + "\n"

    if args.output == "-":
        sys.stdout.write(payload)
    else:
        out_path = pathlib.Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload, encoding="utf-8")
        s = report["summary"]
        print(
            f"\n=== AUDIT SUMMARY ===\n"
            f"requested_checks_passed  : {s['requested_checks_passed']}\n"
            f"mutations_skipped        : {s['mutations_skipped']}\n"
            f"overall_passed           : {s['overall_passed']}\n"
            f"crates_audited           : {s['crates_audited']}\n"
            f"crates_proved            : {s['crates_proved']}/{s['crates_audited']}\n"
            f"total_proved_fns         : {s['total_proved_fns']}\n"
            f"hygiene_violations       : {s['hygiene_violations']}\n"
            f"kit_check_passed         : {s['kit_check_passed']}\n"
            f"antt_core_passed         : {s['antt_core_passed']}\n"
            f"mutants_killed           : {s['mutants_killed']}/{s['mutants_total']}\n"
            f"total_cleanroom_prove_sec: {s['total_cleanroom_prove_sec']}s\n"
            f"report written to        : {out_path}",
            file=sys.stderr,
        )

    return 0 if report["summary"]["requested_checks_passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
