"""Reproduce bounded operand traces and labelled, unscored sensitivity runs."""
import argparse
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from tools.commercial_inputs import validate_inputs
from tools.late_progress.report import (BUDGETS, CONTROLS, HERE, PANEL, SUBJECTS, check, compare, digest, split, vector)
from tools.late_progress.run import launch, pulse
from tools.rom_runner.c1 import parse, require
from tools.rom_runner.checkpoint import compare_prefix

CHAMELEON, FIFA, JET, MICKEY, RESIDENT, YOSHI = SUBJECTS
FOCUS = (
    (FIFA, 20_000_000, 13180990, 13181060, 0xf1634),
    (FIFA, 25_000_000, 24092000, 24094000, 0xf1634),
    (CHAMELEON, 36_000_000, 34990000, 35306000, 0),
    (CHAMELEON, 36_000_001, 34990000, 35306000, 0x1bed98),
    (MICKEY, 206_000_000, 205020000, 205024999, 0),
    (JET, 357_000_000, 356430000, 356449000, 0),
    (RESIDENT, 493_356_000, 493350000, 493356000, 0x1344f4),
    (RESIDENT, 494_000_000, 493352929, 493665408, 0),
)
CASES = ((CHAMELEON, "ee16"), (YOSHI, "ee16"), (FIFA, "start"),
         (CHAMELEON, "now"), (CHAMELEON, "defer"))


def run(args):
    require(not args.out.resolve().is_relative_to(HERE.parents[1]), "use a private directory")
    games = validate_inputs(args.fleet, args.roms, args.identities)
    args.out.mkdir(mode=0o700)
    pad = args.out / "pulse.pad"
    pad.write_bytes(pulse(335))
    for slug, budget, *extra in FOCUS:
        launch(args.focus, args.out / f"{slug}.{budget}.focus3", games[slug], budget, extra=extra)
    for ee in (4, 16):
        launch(args.focus, args.out / f"{YOSHI}.101000000.focus{ee}", games[YOSHI],
               101000000, ee=ee, extra=[100661100, 100664700, 0])
    for budget in BUDGETS:
        for slug, mode in CASES:
            dest = args.out / f"{slug}.{budget}.{mode}"
            if mode in ("now", "defer"):
                launch(args.si, dest, games[slug], budget, extra=[mode])
            elif mode == "ee16":
                launch(args.runner, dest, games[slug], budget, ee=16)
            else:
                launch(args.runner, dest, games[slug], budget, pad=pad)


def projection(raw):
    return b"".join(line for line in raw.splitlines(keepends=True)
                    if line.partition(b" ")[0] in {b"C1", b"EDGE", b"TICK", b"MI", b"IP", b"END"})


def check_focus(raw, original, budget):
    # Compare through all common completed VIs. Ignore the partial last interval.
    keep = (b"OP ", b"POST ", b"COP1 ", b"FCSR ", b"WATCH ")
    lines = b"".join(line for line in raw.splitlines(keepends=True) if not line.startswith(keep))
    _, rows, events = split(lines)
    _, baseline, originals = split(original)
    require(rows[-1]["cycles"] == budget and raw.endswith(b"\n"), "wrong focus budget")
    complete = [r for r in baseline if r["cycles"] <= budget]
    require(rows[:len(complete)] == complete and rows[-1]["vi"] == len(complete)
            and len(rows) == len(complete) + int(not complete or complete[-1]["cycles"] != budget),
            "focus VI mismatch")
    for key, values in originals.items():
        require(events[key] == [v for v in values if v[0] <= budget], "focus event mismatch")


def activity(row):
    return {k: row[k] for k in ("vi", "sp_tasks_run", "rdp_cmds", "commands", "p1_reads",
                                "samples", "unique_fb_crcs", "frame_changes", "stall", "tlb_refills")}


def event_cycles(raw):
    timeline = {}
    for line in raw.splitlines():
        if line.startswith((b"DMA ", b"PACKET ", b"TRAP ", b"EDGE ", b"TICK ")):
            tag, cycle, *fields = line.split()
            timeline.setdefault(int(cycle), []).append([tag.decode(), *map(int, fields)])
    return timeline


def compare_capacity(result, baseline, events, bound, ordinary, before, after):
    require([(t, v) for t, v in before.items() if t < bound] ==
            [(t, v) for t, v in after.items() if t < bound], "early event divergence")
    result["first_changed_event"] = None
    for cycle in sorted(before.keys() | after.keys()):
        if before.get(cycle) != after.get(cycle):
            result["first_changed_event"] = dict(cycle=cycle, ordinary=before.get(cycle, []),
                                                 ee16=after.get(cycle, []))
            break
    result["ordinary"] = activity(ordinary)
    for target, stream in ((result["ordinary"], baseline), (result, events)):
        target["vectors"] = [t[:3] + [t[5]] for t in stream["TRAP"] if vector(t)]


def intervention(path, ordinary, mode, budget, game):
    size = len(pulse(335)) if mode == "start" else game["pad_size"]
    ee = 16 if mode == "ee16" else game["eeprom"]
    raw = path.read_bytes()
    with TemporaryDirectory() as tmp:
        dest = Path(tmp) / "c1"
        dest.write_bytes(projection(raw))
        row = parse(dest, budget, game["tv"], ee, size)
    require(row["cic_seed"] == game["cic_seed"], "wrong seed")
    result = activity(row)
    obs = None
    if mode in ("now", "defer"):
        requests = [line.split() for line in raw.splitlines()
                    if line.startswith(b"SP ") and line.split()[3] == b"12"]
        polls = [line.split() for line in raw.splitlines() if line.startswith(b"POLL ")]
        require(len(requests) == row["si_dmas"] and len(polls) == row["ctrl_polls"],
                "SI issue or poll mismatch")
        result["si_edges"] = row["mi_counts"][1]
        result["requests"] = [int(r[1]) for r in requests[:2]]
        result["first_poll"] = int(polls[0][1]) if polls else None
    if mode == "now":
        require(projection(raw) == projection(ordinary), "immediate SI mismatch")
    if mode in ("start", "ee16"):
        _, rows, events = split(raw)
        check(rows, row)
        obs = rows, events
        _, base, base_events = split(ordinary)
        if mode == "ee16":
            bound = next((p[0] for p in base_events["PACKET"] if p[1] == 4), budget + 1)
            compare_capacity(result, base_events, events, bound, game[BUDGETS[budget]],
                             event_cycles(ordinary), event_cycles(raw))
        else:
            bound = base[334]["cycles"] + 1 if len(base) > 334 else budget + 1
            result["last_start"] = rows[-1]["start"]
            if budget == 1_000_000_000:
                require(result["last_start"] >= bound, "no Start reply after stamp")
            require([dict(r, start=0) for r in rows] == base and events == base_events,
                    "input changed observed activity")
        require([r for r in rows if r["cycles"] < bound] ==
                [r for r in base if r["cycles"] < bound], "early divergence")
        changed = next((r for r, s in zip(rows, base) if r != s), {})
        result["first_changed_vi"] = changed.get("vi")
        result["first_changed_vi_cycle"] = changed.get("cycles")
        if mode == "ee16":
            event = result["first_changed_event"] or {}
            stamps = [changed.get("cycles"), event.get("cycle")]
            result["first_changed_cycle"] = min((s for s in stamps if s is not None), default=None)
    return row, result, obs, size


def check_capacity(out, ordinary):
    posts = []
    for ee, baseline in ((4, ordinary / f"{YOSHI}.1000000000"),
                         (16, out / f"{YOSHI}.1000000000.ee16")):
        raw = (out / f"{YOSHI}.101000000.focus{ee}").read_bytes()
        check_focus(raw, baseline.read_bytes(), 101000000)
        post = [list(map(int, line.split()[1:4])) for line in raw.splitlines()
                if line.startswith(b"POST ")]
        require([r[0] for r in post] == list(range(100661100, 100664701)), "missing PC")
        posts.append(post)
    for a, b in zip(*posts):
        if a != b:
            require(a[0] > 100661274 and a[:2] == b[:2], "premature divergence")
            return dict(cycle=a[0], pc=hex(a[1]), after4=hex(a[2]), after16=hex(b[2]))
    raise ValueError("no observed difference after INFO")


def verify(out, ordinary, panel):
    raw = (panel / "subset.json").read_bytes()
    require(digest(raw) == PANEL, "wrong panel")
    records = json.loads(raw)["rows"]
    hashes = json.loads((HERE / "supplement.json").read_text())
    base = json.loads((HERE / "reference.json").read_text())
    cases = {f"{s}.{b}.{m}" for s, m in CASES for b in BUDGETS}
    cases.update(f"{s}.{b}.focus3" for s, b, *_ in FOCUS)
    cases.update(f"{YOSHI}.101000000.focus{ee}" for ee in (4, 16))
    require(hashes.keys() == cases, "wrong supplemental inventory")
    require(base.keys() == {f"{s}.{b}" for s in SUBJECTS + CONTROLS for b in BUDGETS},
            "wrong ordinary inventory")
    require((out / "pulse.pad").read_bytes() == pulse(335), "wrong input pulse")
    for directory, entries in ((out, hashes), (ordinary, base)):
        for name, expected in entries.items():
            with (directory / name).open("rb") as stream:
                require(hashlib.file_digest(stream, "sha256").hexdigest() == expected,
                        "different trace " + name)
    for slug, budget, *_ in FOCUS:
        raw = (out / f"{slug}.{budget}.focus3").read_bytes()
        check_focus(raw, (ordinary / f"{slug}.1000000000").read_bytes(), budget)
    results = {"capacity": check_capacity(out, ordinary)}
    for slug, mode in CASES:
        data = []
        for budget in BUDGETS:
            name = f"{slug}.{budget}"
            origin = (ordinary / name).read_bytes()
            game = records[slug]
            record = dict(game, cic_seed=game["full"]["cic_seed"])
            data.append(intervention(out / f"{name}.{mode}", origin, mode, budget, record))
        short, full = data
        compare_prefix(short[0], full[0], full[3])
        if short[2]:
            compare(short[2], full[2], short[0]["vi"])
        results[slug + "." + mode] = full[1]
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("out", "ordinary", "panel"):
        parser.add_argument(name, type=Path)
    names = ("runner", "focus", "si", "fleet", "roms", "identities")
    for name in names:
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if any(getattr(args, key) for key in names):
        require(all(getattr(args, key) for key in names), "missing runner or input directory")
        run(args)
    print(json.dumps(verify(args.out, args.ordinary, args.panel), sort_keys=True, indent=2))
