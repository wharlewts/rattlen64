"""Replay paired SI schedules. Both are private software diagnostics."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from pathlib import Path
import subprocess

from tools.rom_runner.c1 import parse
from tools.sp_progress.run import BUDGETS, CASES, EVENTS, HERE, digest, encoded, freeze, require
from tools.sp_progress.summary import Summary

WINDOWS = (BUDGETS[0], 250_000_000)


def timeline(path, limit):
    """Hash common events through limit, including PIF continuation words."""
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for line in stream:
            tag = line.partition(b" ")[0]
            if tag in (b"SP", b"POLL", b"USE", b"EDGE", b"TICK"):
                if int(line.split()[1]) > limit:
                    break
                if tag == b"SP" and int(line.split()[3]) >= 10:
                    continue
            elif tag != b"PIF":
                continue
            value.update(line)
    return value.hexdigest()


def verify(path, g, limit, mode, baseline):
    projection = path.with_suffix(".c1")
    data = Summary()
    first = []
    schedule = []
    with path.open("rb") as stream, projection.open("xb") as out:
        for line in stream:
            if line.startswith(b"SCHEDULE "):
                schedule.append(line)
            elif line.startswith(b"SP "):
                event = list(map(int, line.split()[1:]))
                if event[2] == 12 and not first:
                    first = event
                if event[2] <= 9:
                    data.event(*event)
            elif line.startswith(b"READS "):
                require(data.read_totals is None, "repeated totals")
                data.read_totals = list(map(int, line.split()[1:]))
            elif not line.startswith(EVENTS):
                out.write(line)
    require(schedule == [f"SCHEDULE {mode}\n".encode()], "wrong schedule")
    row = parse(projection, limit, g["tv"], g["eeprom"], g["pad_size"])
    require(row["cic_seed"] == g["cic_seed"], "wrong CIC seed")
    prefix = first[0] - 1 if first and mode == "defer" else limit
    require(timeline(path, prefix) == timeline(baseline, prefix), "changed common events")
    if mode == "now" and limit == WINDOWS[0]:
        from tools.sp_progress.run import compare
        # The immediate variant must preserve even the extra 20M endpoint.
        compare(baseline, projection)
    keys = ("cycles", "vi", "sp_tasks_run", "commands", "rdp_cmds", "first_dp", "first_sync",
            "ctrl_polls", "p1_reads", "with_pad", "samples", "unique_fb_crcs", "frame_changes")
    return dict(raw=digest(path), first_si=first, summary=data.finish(row["sp_tasks_run"], limit),
                **{k: row[k] for k in keys})


def execute(args, games):
    def one(slug):
        g = games[slug]
        ref = args.reference / f"{slug}.{BUDGETS[0 if budget == WINDOWS[0] else 1]}"
        results = []
        for mode in ("now", "defer"):
            path = args.out / f"{slug}.{budget}.{mode}.log"
            with path.open("xb") as log:
                subprocess.run([args.runner, "--c1", g["rom"], g["pad"], str(budget),
                                str(g["tv"]), str(g["eeprom"]), mode], stdout=log,
                               check=True, timeout=1200)
            result = verify(path, g, budget, mode, ref)
            results.append(result)
            with path.with_suffix(".json").open("xb") as dest:
                dest.write(encoded(result))
            print(path.name, result["raw"], result["commands"], flush=True)
        require(results[0]["first_si"] == results[1]["first_si"], "changed initial SI request")
        if not results[0]["first_si"]:
            require((args.out / f"{slug}.{budget}.now.c1").read_bytes() ==
                    (args.out / f"{slug}.{budget}.defer.c1").read_bytes(), "no-SI C1 divergence")
            require(results[0]["summary"] == results[1]["summary"], "no-SI divergence")

    with ThreadPoolExecutor(args.workers) as pool:
        for budget in WINDOWS:
            list(pool.map(one, args.cases))


def plan(args):
    games, frozen = freeze(args)
    frozen.update(budgets=WINDOWS, command="--c1 ROM PAD CYCLES TV EEPROM now|defer",
                  reference=digest(args.reference / "freeze.json"),
                  cases=args.cases, workers=args.workers,
                  inputs={f"{s}.{b}": digest(args.reference / f"{s}.{b}")
                          for s in args.cases for b in BUDGETS})
    for name in ("defer.py", "sensitivity.py", "summary.py"):
        frozen["protocol"][name] = digest(HERE / name)
    return games, frozen


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("fleet", "roms", "identities", "plan", "panel", "build", "runner", "reference", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--primary", action="store_true",
                        help="five target cases and SM64, otherwise three contrasts")
    args = parser.parse_args()
    args.cases = CASES[:6] if args.primary else CASES[6:]
    args.workers = 2 if args.primary else 1
    games, frozen = plan(args)
    args.out.mkdir(mode=0o700)
    with (args.out / "freeze.json").open("xb") as dest:
        dest.write(encoded(frozen))
    print("freeze", digest(args.out / "freeze.json"), flush=True)
    execute(args, games)
    require(plan(args)[1] == frozen, "sources or inputs changed")


if __name__ == "__main__":
    main()
