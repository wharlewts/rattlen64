"""Bounded extension of the frozen paired software measurements."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from tools.commercial_inputs import validate_inputs
from tools.rom_runner.c1 import require, unpack
from tools.rom_runner.stalls import compare_prefix, digest, read
from tools.save_experiment.controls import verify
from tools.save_experiment.replay import LABEL, TAGS, window_length
from tools.save_trace.check import transaction

BINARY = "6bb2e5654bbba3b9aab06e6b20d4b97175e1807602e82e3fda18014c458b6139"
PANEL = "b7e11abfde12a379883175a1437439df18299eb8bf1fabf39c944cb2f4850eab"
METRICS = ("cycles vi sp_tasks_run commands rdp_cmds first_dp first_sync p1_reads "
           "samples exc0 confirmed stall crc unique_fb_crcs frame_changes pi_dmas").split()


def bounded(binary, mode, budget, game, path):
    args = [binary, "--" + mode, game["rom"], game["pad"], str(budget),
            str(game["tv"]), str(game["eeprom"])]
    with path.open("xb") as dst, subprocess.Popen(args, stdout=subprocess.PIPE) as process:
        try:
            while data := process.stdout.read(1024 * 1024):
                require(dst.tell() + len(data) <= 512 * 1024 * 1024, "trace cap")
                dst.write(data)
            require(process.wait() == 0, "runner failed")
        finally:
            if process.poll() is None:
                process.kill()


def inspect(path, mode, previous, budget, game):
    c1 = path.with_name(path.name + ".c1")
    counts = Counter()
    events = hashlib.sha256()
    prefix = hashlib.sha256()
    first = None
    last = 0
    with path.open("rb") as log, c1.open("xb") as projection:
        for raw in log:
            if raw == LABEL:
                counts["device"] += 1
            elif raw.startswith(TAGS):
                cycle = int(raw.split(maxsplit=2)[1])
                require(0 < cycle <= budget and last <= cycle, "out-of-order trace")
                last = cycle
                events.update(raw)
                if cycle <= previous["metrics"]["cycles"]:
                    prefix.update(raw)
                if raw.startswith(b"USE "):
                    unpack(raw.decode("ascii").rstrip("\n"), "USE", 10)
                    require(first is not None and cycle == first + counts["window"], "broken CPU window")
                    counts["window"] += 1
                    continue
                transaction(raw.decode("ascii").rstrip("\n"))
                if raw.startswith(b"DMA "):
                    if first is None:
                        first = cycle
                    counts["dma"] += 1
                    counts["last_dma"] = cycle
                else:
                    _, _, _, kind, addr, _, data, _, _ = raw.split()
                    counts["cpu"] += 1
                    if kind == b"1" and int(addr) == 0x08010000:
                        counts[f"cmd_{int(data) >> 24:02x}"] += 1
            else:
                projection.write(raw)
    row = read(c1, budget, game)
    compare_prefix(previous["row"], row)
    require(prefix.hexdigest() == previous["events"], "trace prefix mismatch")
    expected = 100001 if mode == "c1" else window_length(first, row["cycles"])
    if first is None:
        counts["dma"] = 0
        counts["window"] = 0
    require(last <= row["cycles"] and counts["device"] == int(mode == "mx29l1100")
            and counts["window"] == expected,
            "selector or observation window changed")
    if budget == 1_000_000_000 and mode == "c1":
        require(digest(c1) == PANEL, "historical panel mismatch")
    return dict(row=row, log=digest(path), projection=digest(c1), counts=dict(counts),
                metrics={k: row[k] for k in METRICS}, events=events.hexdigest())


def prior(folder, mode, game, summary):
    raw = folder / (mode + ".43748391")
    c1 = folder / (raw.name + ".c1")
    require(digest(raw) == summary[raw.name]["log"] and digest(c1) == summary[raw.name]["projection"],
            "prior control changed")
    events = hashlib.sha256()
    with raw.open("rb") as log:
        for line in log:
            if line.startswith(TAGS):
                events.update(line)
    row = read(c1, 43_748_391, game)
    return dict(events=events.hexdigest(), metrics=dict(cycles=row["cycles"]), row=row)


def run(binary, fleet, roms, identities, initial, out):
    binary = binary.resolve(strict=True)
    require(digest(binary) == BINARY and digest(initial / "summary.json") ==
            "0e94e6560e6e6a90b8a21d5a219a2c9bde598b2a2086d102cbadda3bd23de63e", "bad pins")
    verify(initial / "controls")
    summary = json.loads((initial / "summary.json").read_bytes())
    game = validate_inputs(fleet, roms, identities)["command_conquer_usa"]
    out.mkdir(mode=0o700)
    modes = ("c1", "mx29l1100")
    previous = {m: prior(initial, m, game, summary) for m in modes}
    for budget in (100_000_000, 1_000_000_000):
        paths = {m: out / f"{m}.{budget}" for m in modes}
        with ThreadPoolExecutor(max_workers=2) as workers:
            jobs = [workers.submit(bounded, binary, m, budget, game, paths[m]) for m in modes]
            for job in jobs:
                job.result()
        require(digest(binary) == BINARY and digest(game["rom"]) == summary["rom"]
                and digest(game["pad"]) == summary["pad"], "input changed")
        for m in modes:
            result = inspect(paths[m], m, previous[m], budget, game)
            previous[m] = result
            report = {k: v for k, v in result.items() if k != "row"}
            (out / (paths[m].name + ".json")).write_text(json.dumps(report, sort_keys=True) + "\n")
            print(paths[m].name, report, flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
