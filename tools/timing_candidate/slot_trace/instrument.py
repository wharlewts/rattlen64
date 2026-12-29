"""Instrument an unproved phase-zero schedule.py scratch tree only."""
import argparse
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
PIPE = Path("crates/n64/src/pipeline.rt")

RECORDER = """fn trace_slot(n64: &mut N64, r: &mut [u64; 16]) {
    let i = n64.rdram_timing.trace_len;
    r[15] = n64.rdram_timing.bus_free;
    if i < 22 { n64.rdram_timing.slot_rows[i] = *r; }
    n64.rdram_timing.trace_len = i.wrapping_add(1);
}

"""
SEED = """    let mut r = [0u64; 16];
    r[0] = n64.rdram_timing.line_tick;
    r[1] = ev_tick.wrapping_sub(n64.rdram_timing.line_tick);
    r[2] = ev_idx as u64;
    r[3] = slots as u64;
    r[7] = 1024;
"""
SERVICE = """
        r[8] = 1;
        r[10] = vi_bank as u64;
        r[11] = vi_row as u64;
        r[12] = if hit { 1 } else { 0 };
        r[13] = start;
        r[14] = end;"""


def identify(src):
    def flag(key):
        values = re.findall(rf"^const {key}: bool = (true|false);$", src, re.M)
        if len(values) != 1:
            raise ValueError("missing or duplicate schedule flag")
        return int(values[0] == "true")

    if src.count("tick_562: 0,") != 1 or "trace_len" in src:
        raise ValueError("need fresh phase-zero schedule.py output")
    timing = flag("DISTRIBUTE")
    if not timing and flag("MIDPOINT"):
        raise ValueError("invalid schedule")
    mode = "event" if "fn event_half_line(" in src else "legacy"
    sched = "FLM"[timing + flag("MIDPOINT")]
    return f'{mode}-{sched}{"BS"[flag("STEP_ADDRESS")]}{flag("EXTRA_FETCH")}{flag("SERVICE_REFRESH")}'


def once(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f"unexpected scheduler fragment {old!r}")
    return src.replace(old, new)


def instrument(src):
    start = src.index("fn vi_burst_target(")
    mid = src.index("fn fire_bg_event(", start)
    end = src.index("fn advance_rdram_bg(", mid)
    head = once(src[:start], "    pub inited: bool,", """    pub inited: bool,
    pub trace_len: usize,
    pub slot_rows: [[u64; 16]; 22],""")
    head = once(head, "            inited: false,", """            inited: false,
            trace_len: 0,
            slot_rows: [[0u64; 16]; 22],""")
    target = once(src[start:mid], ") -> (bool, usize, u16)", ", r: &mut [u64; 16]) -> (bool, usize, u16)")
    target = once(target, "    if hl <", "    r[7] = hl as u64;\n    if hl <")
    target = once(target, "    (true, bank, row)", "    r[9] = pa as u64;\n    (true, bank, row)")
    fire = once(src[mid:end], "    if SERVICE_REFRESH", SEED + "    if SERVICE_REFRESH")
    fire = once(fire, "        for b in 0usize..8", """        r[4] = start;
        r[5] = end;
        for b in 0usize..8""")
    fire = once(fire, "{ return; }", "{ trace_slot(n64, &mut r); return; }")
    fire = once(fire, ");\n    if active &&", ", &mut r);\n    r[6] = 1;\n    if active &&")
    anchor = "        n64.rdram_timing.bank_free[vi_bank] = end;"
    fire = once(fire, anchor, anchor + SERVICE)
    fire = once(fire, "\n}\n", "\n    trace_slot(n64, &mut r);\n}\n")
    return head + target + RECORDER + fire + src[end:]


def install(tree):
    root = tree.resolve(strict=True)
    pipe = root / PIPE
    dst = root / "tools/slot_trace"
    if ((root / ".git").exists() or pipe.resolve() != pipe or dst.resolve() != dst
            or dst.exists() or pipe.stat().st_nlink != 1):
        raise ValueError("need a separate uninstrumented archive without links or .git")
    src = pipe.read_text()
    name = identify(src)
    updated = instrument(src)
    dst.mkdir()
    shutil.copyfile(HERE / "Rattle.json", dst / "Rattle.json")
    for folder in ("src", "proofs"):
        shutil.copytree(HERE / folder, dst / folder)
    pipe.write_text(updated)
    return name


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("tree", type=Path)
    print(install(cli.parse_args().tree))
