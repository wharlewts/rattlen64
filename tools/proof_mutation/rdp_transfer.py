"""Blinded single-site RDP transfer panel, anchored to the release bodies."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

import mutate

# (module, function, old fragment, new fragment, output key, control, mutant)
STATUS = "write_dpc_status"
STEP = "step_one_cmd"
SYNC = "exec_sync_full"
CLOCK = "rdp.clock.wrapping_add(need_words) & DPC_CTR_MASK"
EDITS = [
    ("opcodes", "cmd_word_len_0x0", "0x09 => 6,", "0x09 => 4,", "tri-z", 6, 4),
    ("opcodes", "cmd_word_len_0x0", "0x0E => 20,", "0x0E => 12,", "tri-st", 20, 12),
    ("opcodes", "cmd_word_len_0x2", "0x05 => 2,", "0x05 => 1,", "rect-flip", 2, 1),
    ("opcodes", "cmd_word_len", "op & 0x3F", "op & 0x1F", "rect-alias", 2, 1),
    ("cmd", STEP, "if avail_words < need_words {", "if avail_words <= need_words {", "exact", 1, 2),
    ("cmd", STEP, "let need_bytes = need_words * 8;", "let need_bytes = need_words * 4;", "advance", 16, 8),
    ("mmio", STATUS, "(val & DPC_CLR_XBUS_DMEM_DMA) == 0", "(val & DPC_CLR_FREEZE) == 0", "xbus", 0, 1),
    ("mmio", STATUS, "(val & DPC_CLR_FREEZE) == 0", "(val & DPC_CLR_FLUSH) == 0", "freeze", 0, 1),
    ("mmio", STATUS, "(val & DPC_CLR_FLUSH) == 0", "(val & DPC_CLR_XBUS_DMEM_DMA) == 0", "flush", 0, 1),
    ("mmio", STATUS, "rdp.tmem = 0;", "rdp.tmem = 0; rdp.pipebusy = 0;", "keep-pipe", 3, 0),
    ("mmio", STATUS, "rdp.pipebusy = 0;", "rdp.pipebusy = 0; rdp.bufbusy = 0;", "keep-buf", 5, 0),
    ("mmio", STATUS, "rdp.bufbusy = 0;", "rdp.bufbusy = 0; rdp.clock = 0;", "keep-clock", 7, 0),
    ("mmio", STATUS, "rdp.clock = 0;", "rdp.clock = 0; rdp.tmem = 0;", "keep-tmem", 9, 0),
    ("cmd", STEP, CLOCK, "rdp.clock.wrapping_add(need_words)", "wrap24", 1, 16777217),
    ("cmd", STEP, CLOCK, "rdp.clock.wrapping_add(1) & DPC_CTR_MASK", "wrap24", 1, 0),
    ("cmd", STEP, "rdp.commands_executed.wrapping_add(1)",
     "if rdp.commands_executed == 0xFFFF_FFFF_FFFF_FFFF { rdp.commands_executed } else { rdp.commands_executed.wrapping_add(1) }",
     "wrap64", 0, 18446744073709551615),
    ("cmd", SYNC, "rdp.sync_full_count.wrapping_add(1)", "rdp.sync_full_count.wrapping_add(1) & 0xFFFF_FFFF",
     "sync-wide", 4294967296, 0),
    ("cmd", SYNC, "rdp.pipebusy = 0;", "rdp.pipebusy = 0; rdp.tmem = 0;", "sync-tmem", 11, 0),
    ("cmd", SYNC, "rdp.bufbusy = 0;", "rdp.bufbusy = 0; rdp.clock = 0;", "sync-clock", 13, 0),
    ("cmd", STEP, "return STEP_PARTIAL;", "rdp.clock = 0; return STEP_PARTIAL;", "partial-clock", 17, 0),
    ("cmd", STEP, "if rdp.freeze {", "if rdp.freeze { rdp.sync_full_irq = false;", "frozen-irq", 1, 0),
]
CONTROL = {**{e[4]: e[5] for e in EDITS}, "nop": 1, "no-write": 19, "sync-irq": 1}
FINGERPRINT = sha256(json.dumps(EDITS, separators=(",", ":")).encode()).hexdigest()


def locate(root, index, edit):
    module, function, old, new = edit[:4]
    path = Path("rdp/src") / (module + ".rt")
    raw = (root / path).read_text()
    clean = mutate.strip_rust_comments_and_strings(raw)
    fn, = [f for f in mutate.scan_functions(clean) if f["name"] == function]
    lines = raw.splitlines(True)
    start = fn["end_line"] - fn["body_lines"]
    sites = [i for i in range(start, fn["end_line"]) if old in lines[i]]
    if len(sites) != 1 or lines[sites[0]].count(old) != 1:
        raise ValueError(f"missing or ambiguous edit {index} in {function}")
    i = sites[0]
    return dict(id=f"rdp-T{index:02}", crate="rdp", file=str(path), function=function,
                line=i+1, before=lines[i], after=lines[i].replace(old, new),
                annotated="ensures" in "".join(lines[fn["start_line"]-1:start+1]))


def plan(root):
    return dict(panel_sha256=FINGERPRINT, crates_sha256=mutate.digest(root),
                mutants=[locate(root, i, edit) for i, edit in enumerate(EDITS, 1)])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("gen", "witness"))
    parser.add_argument("--crates", required=True, type=Path)
    parser.add_argument("--workers", default=4, type=int)
    args = parser.parse_args()
    panel = plan(args.crates)
    if args.command == "witness":
        panel = witness(args.crates, panel, args.workers)
    print(json.dumps(panel, indent=2))


def expected_changes(index):
    edit = EDITS[index-1]
    changes = {edit[4]: edit[6]}
    if index == 4:
        # Removing opcode bit 5 also changes the flip lookup and the live rectangle.
        changes.update({"rect-flip": 1, "advance": 8, "wrap24": 0})
    return changes


def parse(output):
    pairs = [line.split() for line in output.splitlines() if line.startswith("probe-")]
    values = {k.removeprefix("probe-"): int(v) for k, v in pairs}
    if len(pairs) != len(CONTROL) or values.keys() != CONTROL.keys():
        raise ValueError("missing, extra or duplicate observations")
    return values


def observe(root, row):
    with tempfile.TemporaryDirectory(prefix="rdp-transfer-") as name:
        tmp = Path(name)
        shutil.copytree(root / "rdp", tmp / "rdp", ignore=shutil.ignore_patterns("target"))
        if row:
            path = tmp / row["file"]
            lines = path.read_text().splitlines(True)
            at = row["line"]-1
            if lines[at] != row["before"]:
                raise ValueError("source moved during witness")
            lines[at] = row["after"]
            path.write_text("".join(lines))
        pkg = tmp / "transfer"
        (pkg / "src").mkdir(parents=True)
        src = Path(__file__).with_suffix(".rt")
        shutil.copyfile(src, pkg / "src/main.rt")
        manifest = dict(name="transfer", version="0.1.0",
                        crates={"transfer": dict(path=".", deps=["std", "rattlen64_rdp"])},
                        packages={"rattlen64_rdp": dict(version="0.1.0", path="../rdp")})
        (pkg / "Rattle.json").write_text(json.dumps(manifest))
        env = dict(os.environ, ANTT_CACHE_DIR=str(tmp / "cache"))
        env.pop("CARGO_TARGET_DIR", None)
        output = subprocess.check_output(["cargo-rattle", "run", "-q"], cwd=pkg, env=env,
                                         text=True, timeout=300)
        return parse(output)


def witness(root, panel, workers):
    base = observe(root, None)
    if base != CONTROL:
        raise ValueError(f"unexpected unmodified control {base}")
    changes = {}
    with ThreadPoolExecutor(workers) as pool:
        rows = panel["mutants"]
        outputs = pool.map(lambda row: observe(root, row), rows)
        for i, (row, values) in enumerate(zip(rows, outputs, strict=True), 1):
            delta = {k: v for k, v in values.items() if base[k] != v}
            if delta != expected_changes(i):
                raise ValueError(f"{row['id']} unexpected witness changes {delta}")
            changes[row["id"]] = delta
    if mutate.digest(root) != panel["crates_sha256"]:
        raise ValueError("source changed during replay")
    return dict(panel_sha256=FINGERPRINT, crates_sha256=panel["crates_sha256"],
                witness_sha256=sha256(Path(__file__).with_suffix(".rt").read_bytes()).hexdigest(),
                base=base, changes=changes)


if __name__ == "__main__":
    main()
