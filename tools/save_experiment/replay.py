"""One diagnostic only, after exact synthetic and frozen baseline checks."""
import json
from pathlib import Path
import subprocess
import sys

from tools.commercial_inputs import validate_inputs
from tools.rom_runner.c1 import require, unpack
from tools.rom_runner.stalls import digest, read
from tools.save_experiment.controls import run_resolved as controls
from tools.save_trace.check import compare, transaction, verify
from tools.save_trace.run import LIMIT

LABEL = b"EXPERIMENT MX29L1100 untimed\n"
TAGS = (b"SAVE ", b"DMA ", b"USE ")
EARLY = 20_000_000


def capture(runner, out, game, budget, mode):
    path = out / f"{mode}.{budget}"
    with path.open("xb") as stream:
        subprocess.run([runner, "--" + mode, game["rom"], game["pad"], str(budget),
                        str(game["tv"]), str(game["eeprom"])],
                       stdout=stream, check=True, timeout=300)
    raw = path.read_bytes()
    lines = raw.splitlines(keepends=True)
    require(lines.count(LABEL) == int(mode == "mx29l1100"), "unexpected selector")
    c1 = out / f"{mode}.{budget}.c1"
    c1.write_bytes(b"".join(line for line in lines if line != LABEL and not line.startswith(TAGS)))
    row = read(c1, budget, game)
    if mode == "c1":
        (out / f"baseline.{budget}").write_bytes(c1.read_bytes())
        (out / f"trace.{budget}").write_bytes(raw)
    if budget == EARLY:
        require(raw.replace(LABEL, b"") == (out / f"baseline.{budget}").read_bytes(),
                "early mismatch")
    return row, path


def window_length(first, horizon):
    return 0 if first is None else min(100001, horizon - first + 1)


def candidate(baseline, trace, horizon):
    save, dma, uses, original = [], [], [], []
    first = None
    last = 0
    for raw in trace.splitlines(keepends=True):
        if not raw.startswith(TAGS):
            original.append(raw)
            continue
        line = raw.decode("ascii").removesuffix("\n")
        if raw.startswith(b"USE "):
            row = unpack(line, "USE", 10)
            cycle = row[0]
            require(first is not None and cycle == first + len(uses), "broken CPU window")
            uses.append(row)
        else:
            cycle = transaction(line)
            if raw.startswith(b"DMA "):
                if first is None:
                    first = cycle
                dma.append(line)
            else:
                save.append(line)
        require(0 < cycle <= horizon and cycle >= last, "event outside ordered window")
        last = cycle
    require(b"".join(original) == baseline, "C1 output changed")
    require(len(uses) == window_length(first, horizon), "incomplete CPU window")
    return save, dma, uses


def summary(path, row, mode):
    projected = path.with_name(path.name + ".c1")
    baseline = projected.read_bytes()
    trace = path.read_bytes().replace(LABEL, b"")
    if mode == "c1":
        save, dma, uses = compare(baseline, trace)
    else:
        save, dma, uses = candidate(baseline, trace, row["cycles"])
    cpu = [unpack(s, "SAVE", 8) for s in save]
    transfers = [unpack(s, "DMA", 12) for s in dma]
    commands = [r[5] for r in cpu if r[2] == 1]
    id_branch = [r for r in uses if r[1] & 0xFFFFFFFF in (0x80057384, 0x80057394)]
    erase = next((r[0] for r in cpu if r[2] == 1 and r[5] >> 24 == 0x78), None)
    later = [r[5] for r in cpu if erase and r[0] > erase and r[2] == 0]
    return dict(log=digest(path), projection=digest(projected), cpu=len(cpu), dma=len(dma),
                first_accesses=[[r[0], r[2], r[5]] for r in cpu[:5]],
                first_dma=transfers[0] if transfers else None, cart=[r[3] for r in transfers[1:5]],
                command_counts={hex(k): commands.count(k) for k in sorted(set(commands))},
                comparisons=[[r[0], r[1] & 0xFFFFFFFF, r[4], r[5], r[9] & 0xFFFFFFFF]
                             for r in id_branch[:2]],
                erase=erase, reads_after_erase=len(later), first_read_after_erase=later[:1],
                telemetry={k: row[k] for k in ("cycles", "vi", "sp_tasks_run", "commands",
                                               "rdp_cmds", "p1_reads", "samples", "crc")})


def run(binary, fleet, roms, identities, out):
    binary = binary.resolve(strict=True)
    out.mkdir(mode=0o700)
    binary_hash = digest(binary)
    controls(binary, out / "controls")
    game = validate_inputs(fleet, roms, identities)["command_conquer_usa"]
    result = dict(binary=binary_hash, rom=game["rom_sha256"], pad=game["pad_sha256"])
    for budget in (EARLY, LIMIT):
        for mode in ("c1", "mx29l1100"):
            require(digest(binary) == binary_hash, "binary changed")
            row, path = capture(binary, out, game, budget, mode)
            if budget == LIMIT and mode == "c1":
                verify(out)
            result[path.name] = summary(path, row, mode) if budget == LIMIT else digest(path)
    require(digest(game["rom"]) == result["rom"] and digest(game["pad"]) == result["pad"]
            and digest(binary) == binary_hash, "input or runner changed")
    (out / "summary.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(digest(out / "summary.json"))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
