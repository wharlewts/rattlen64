"""Freeze and replay SI issue phases against the same two ordinary C1 endpoints."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from tools.rom_runner.c1 import parse, unpack
from tools.rom_runner.checkpoint import compare_prefix
from tools.sp_progress.run import BUDGETS, CASES, HERE, digest, encoded, freeze, require

TARGETS = CASES[:3] + CASES[6:8]
MODES = ("full", "early", "late")
LIMIT = 250_000_000
SPLIT = 120
TAIL = 4


def earlier(args, slug, budget):
    group = args.primary if slug in CASES[:3] else args.pairs
    return group / f"{slug}.{budget}.defer.c1"


def protocol(args):
    games, frozen = freeze(args)
    paths = [earlier(args, s, b) for s in TARGETS for b in (BUDGETS[0], LIMIT)]
    frozen.update(cases=TARGETS, modes=MODES, split_vi=SPLIT, workers=2,
                  command="--c1 ROM PAD CYCLES TV EEPROM MODE", compare=digest(args.panel / "subset.json"),
                  baseline="ordinary panel", deferred={p.name: digest(p) for p in paths},
                  deferred_freezes=[digest(d / "freeze.json") for d in (args.primary, args.pairs)],
                  tail_intervals=TAIL, tail_statistic="positive deltas between successive complete 60 VI ticks")
    for name in ("phase.py", "extend.py"):
        frozen["protocol"][name] = digest(HERE / name)
    return games, encoded(frozen)


def counters(rows, issues, mode):
    previous = (0, 0, 0, 0, 0, 0)
    for row, issue in zip(rows, issues, strict=True):
        cycle, direct, queued, rejected, busy = issue
        vi, old_direct, old_queued, old_rejected, pending, start = previous
        require(cycle == row["cycles"] and busy in (0, 1), "invalid issue sample")
        require(direct + queued == row["si_dmas"] + busy, "SI completion mismatch")
        require(direct >= old_direct and queued >= old_queued and rejected >= old_rejected,
                "decreasing SI issue count")
        delayed = mode == "full" or (mode == "early" and vi < SPLIT) or (mode == "late" and vi >= SPLIT)
        require((direct == old_direct if delayed else queued == old_queued), "wrong SI issue path")
        # No pending request can survive a successful immediate transfer.
        # At most 1,340,000 RCP edges can elapse before a queued SI completes.
        if queued == old_queued:
            edges = cycle - (cycle + 2) // 3 - start + (start + 2) // 3
            require(not busy or (pending and direct == old_direct and edges < 1_340_000),
                    "impossible outstanding SI request")
            require(pending or rejected == old_rejected, "rejection without queued SI")
        if cycle == start:
            require((direct, queued, rejected, busy) == (old_direct, old_queued, old_rejected, pending),
                    "changed SI counters without a step")
        previous = row["vi"], direct, queued, rejected, busy, cycle


def common(first, second, steps):
    for name, key in (("windows", "cycles"), ("edges", "cycle")):
        def prefix(row):
            entries = row[name][:-1] if name == "windows" else row[name]
            return [x for x in entries if x[key] <= steps]
        require(prefix(first) == prefix(second), "shared SI observations differ")


def read(path, game, budget, mode):
    raw, issues = [], []
    for line in path.read_bytes().splitlines(keepends=True):
        if line.startswith(b"ISSUE "):
            issues.append(unpack(line.decode("ascii").removesuffix("\n"), "ISSUE", 5))
        else:
            raw.append(line)
    with TemporaryDirectory() as directory:
        projection = Path(directory) / "ordinary"
        projection.write_bytes(b"".join(raw))
        row = parse(projection, budget, game["tv"], game["eeprom"], game["pad_size"])
    require(row["cic_seed"] == game["cic_seed"], "CIC mismatch")
    counters(row["windows"], issues, mode)
    return row, issues, b"".join(raw)


def metrics(row):
    keys = ("cycles", "vi", "sp_tasks_run", "commands", "rdp_cmds", "first_dp", "first_sync",
            "ctrl_polls", "p1_reads", "with_pad", "samples", "unique_fb_crcs", "frame_changes",
            "exc0", "confirmed", "stall", "tlb_refills", "exc10")
    result = {k: row[k] for k in keys}
    ticks = row["windows"][:-1][-(TAIL+1):]
    result["tail"] = {key: [b[key] - a[key] for a, b in zip(ticks, ticks[1:])]
                      for key in ("commands", "rdp_cmds", "sp_tasks_run")}
    result["tail"]["crc_changes"] = sum(a["crc"] != b["crc"] and bool(a["crc"] and b["crc"])
                                        for a, b in zip(ticks, ticks[1:]))
    result["tail"]["vi"] = [w["vi"] for w in ticks]
    return result


def run_one(args, slug, game, budget, mode):
    path = args.out / f"{slug}.{budget}.{mode}"
    if args.run:
        with path.open("xb") as stream:
            subprocess.run([args.runner, "--c1", game["rom"], game["pad"], str(budget),
                            str(game["tv"]), str(game["eeprom"]), mode],
                           stdout=stream, check=True, timeout=3600)
    row, issues, raw = read(path, game, budget, mode)
    if budget == BUDGETS[0]:
        control = args.panel / f"{slug}.{budget}" if mode == "late" else earlier(args, slug, budget)
        require(raw == control.read_bytes(), "short control mismatch")
    print(path.name, digest(path), row["commands"], row["frame_changes"], flush=True)
    return row, dict(log=digest(path), issues=issues, **metrics(row))


def phase_rows(args, games):
    def short(slug):
        return {mode: run_one(args, slug, games[slug], BUDGETS[0], mode) for mode in MODES}

    def full(slug):
        game = games[slug]
        ordinary = parse(args.panel / f"{slug}.{BUDGETS[1]}", BUDGETS[1],
                         game["tv"], game["eeprom"], game["pad_size"])
        deferred = parse(earlier(args, slug, LIMIT), LIMIT, game["tv"], game["eeprom"], game["pad_size"])
        result = {"ordinary": metrics(ordinary)}
        for mode in MODES:
            row, result[mode] = run_one(args, slug, game, BUDGETS[1], mode)
            compare_prefix(controls[slug][mode][0], row, game["pad_size"])
            if mode == "full":
                common(row, deferred, LIMIT)
                all_delayed = row
            else:
                base = ordinary if mode == "late" else all_delayed
                boundary = next(w["cycles"] for w in base["windows"] if w["vi"] == SPLIT)
                common(row, base, boundary)
        result["short"] = {name: value for name, (_, value) in controls[slug].items()}
        return result

    with ThreadPoolExecutor(2) as pool:
        controls = dict(zip(TARGETS, pool.map(short, TARGETS), strict=True))
        return dict(zip(TARGETS, pool.map(full, TARGETS), strict=True))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fleet", "roms", "identities", "plan", "panel", "build", "runner", "primary", "pairs", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    games, frozen = protocol(args)
    plan, receipt = args.out / "freeze.json", args.out / "phase.json"
    if args.run:
        args.out.mkdir(mode=0o700)
        with plan.open("xb") as stream:
            stream.write(frozen)
    require(plan.read_bytes() == frozen, "protocol changed")
    print("freeze", digest(plan), flush=True)
    result = encoded(phase_rows(args, games))
    require(protocol(args)[1] == plan.read_bytes() == frozen, "changed during replay")
    if args.run:
        with receipt.open("xb") as stream:
            stream.write(result)
    require(receipt.read_bytes() == result, "phase results changed")
    print("verified", digest(receipt))


if __name__ == "__main__":
    main()
