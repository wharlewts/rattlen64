"""Predeclare and replay a two-title, unscored save-device comparison."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256, file_digest
from io import BytesIO
import json
import os
from pathlib import Path
import resource
import subprocess
import sys

from tools.capacity_review import __main__ as review
from tools.commercial_inputs import IDENTITIES
from tools.commercial_sweep import encoded, identity, ROOT
from tools.flash_panel.panel import compare_transactions, project
from tools.rom_runner.c1 import require
from tools.rom_runner.checkpoint import CONTROL, FULL, compare_prefix
from tools.rom_runner.stalls import read
from tools.save_experiment import controls
from tools.save_experiment.extend import BINARY, PANEL, METRICS

HERE = Path(__file__).resolve().parent
WWF = "wwf_no_mercy_usa_rev_a"
CC = "command_conquer_usa"
CASES = {WWF: "NW4E", CC: "NCCE"}
MODES = ("c1", "mx29l1100")
LOGS = {
    WWF: {str(CONTROL): "3d2325e037b8d3632deb2439075be0edf047c4cb2742c3dd3538c346a9d14cb4",
          str(FULL): "03582bf06750a2160cce2b5d48677dc25363169f5208d268ecaa2f0457280d10"},
    CC: {str(CONTROL): "111cb57434b5f1ce87ad843d3ab0a883ae576599a58b61d140c7cbe034fc9b49",
         str(FULL): PANEL},
}
BUILD = "485b16142fa650a9bef4e86b8b643d500dae7bf9c5ef132338e494927fccbb15"
PRIOR = "4bc8410be8980d822ac5bab87d7ebcbd5847a9c44173601a1ca3cafcca9d7fda"
MAX_BYTES = 512 * 1024**2


def digest(path):
    with path.open("rb") as src:
        return file_digest(src, "sha256").hexdigest()


def source(root):
    h = sha256()
    for path in sorted(root.rglob("*")):
        if path.is_file() and "target" not in path.parts:
            h.update(str(path.relative_to(root)).encode() + b"\0" + bytes.fromhex(digest(path)))
    return h.hexdigest()


def now():
    return datetime.now(timezone.utc).isoformat()


def write(path, data):
    raw = encoded(data)
    with path.open("xb") as dst:
        dst.write(raw)
    return sha256(raw).hexdigest()


def ordinary(args, cases, declare):
    for label, pin in review.BASELINES.items():
        plan = json.loads(review.pinned(getattr(args, label) / "plan.json", pin))
        require(encoded(cases) == encoded(plan["cases"]), "ordinary inputs changed")
    seen, matches = {}, {}
    for budget in (CONTROL, FULL):
        for slug in CASES:
            key = f"{slug}.{budget}"
            ref = args.repeat / str(budget) / slug / "stdout"
            raw = review.pinned(ref, LOGS[slug][str(budget)])
            copy = args.out / (key + ".ordinary")
            if declare:
                with copy.open("xb") as dst:
                    dst.write(raw)
            review.pinned(copy, LOGS[slug][str(budget)])
            labels = review.match_ordinary(args, slug, cases[slug], budget, copy, seen)
            require("repeat" in labels, "repeat required")
            matches[key] = labels
    return matches


def tool_hashes():
    files = [*HERE.glob("*.py"), HERE / "protocol.md", HERE.parent / "capacity_review/__main__.py"]
    for module in ("commercial_inputs", "commercial_sweep", "rom_runner", "save_experiment", "save_trace"):
        files.extend((HERE.parent / module).glob("*.py"))
    files.extend(HERE.parent / "verify_cleanroom" / name for name in ("replay_core.py", "audit_proofs.py"))
    hashes = {str(p.relative_to(ROOT)): digest(p) for p in files}
    return hashes


def check_imports(hashes):
    for module in tuple(sys.modules.values()):
        filename = getattr(module, "__file__", None)
        if filename and Path(filename).resolve().is_relative_to(ROOT):
            require(str(Path(filename).resolve().relative_to(ROOT)) in hashes, "unfrozen local import")


def declaration(args, games):
    prior = json.loads(review.pinned(HERE.parent / "save_experiment/receipt.json", PRIOR))
    require(source(args.flash / "build2") == prior["source"], "experimental source drift")
    review.pinned(args.flash / "mx2.log", BUILD)
    require(digest(args.runner) == BINARY == prior["binary"], "runner drift")
    catalog = json.loads(review.pinned(args.private / "capacity-private/plan.json", review.PLAN))
    for name, pin in catalog["catalogs"].items():
        review.pinned(args.emulators / name, pin)
    cases = {slug: identity(game) for slug, game in games.items()}
    matches = ordinary(args, cases, args.action == "declare")
    commands = {}
    for slug, code in CASES.items():
        game = games[slug]
        with game["rom"].open("rb") as f:
            header = f.read(64)
        require(header[:4].hex() == "80371240" and header[59:63] == code.encode(), "catalog ID")
        for budget in (CONTROL, FULL):
            for mode in MODES:
                commands[f"{slug}.{budget}.{mode}"] = list(map(str, [
                    args.runner, "--" + mode, game["rom"], game["pad"], budget,
                    game["tv"], game["eeprom"]]))
    return dict(cases={s: cases[s] for s in CASES}, ids=CASES, commands=commands,
                controls=[str(args.runner), "--save-controls", str(args.out / "controls")],
                source=prior["source"], prior=PRIOR, binary=BINARY, build_log=BUILD, inputs=IDENTITIES,
                catalogs=catalog["catalogs"], ordinary=LOGS, plans=review.BASELINES, matched=matches,
                tools=tool_hashes(), cap=MAX_BYTES)


def execute(folder, argv, hashes):
    folder.mkdir(mode=0o700)
    write(folder / "argv.json", argv)
    start = now()
    paths = [Path(argv[0])]
    if len(hashes) > 1:
        paths.extend(map(Path, argv[2:4]))
    before = [digest(p) for p in paths]
    require(before == hashes, "pre-run input drift")
    with (folder / "stdout").open("xb") as stdout, (folder / "stderr").open("xb") as stderr:
        result = subprocess.run(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr,
                                env={}, timeout=7200)
    after = [digest(p) for p in paths]
    record = dict(argv=argv, before=before, after=after, start=start, end=now(),
                  exit=result.returncode, stdout=digest(folder / "stdout"), stderr=digest(folder / "stderr"))
    write(folder / "execution.json", record)
    require(not result.returncode and after == hashes and not (folder / "stderr").stat().st_size,
            "execution failed or inputs changed")


def inspect(folder, mode, budget, game, previous, launch):
    path = folder / "stdout"
    projection = folder / "projection"
    output = BytesIO()
    with path.open("rb") as log:
        counts = project(log, output, mode, budget)
    if launch:
        with projection.open("xb") as dst:
            dst.write(output.getvalue())
    row = read(projection, budget, game)
    require(row["cycles"] == budget, "unexpected early VI cap")
    require(output.getvalue() == projection.read_bytes(), "projection changed")
    if previous:
        compare_prefix(previous[0], row, game["pad_size"])
        require(counts["early"] == previous[1]["events"], "event prefix mismatch")
    metrics = {k: row[k] for k in METRICS}
    metrics.update(review.measures(row, identity(game)))
    return row, counts, dict(trace=counts, metrics=metrics, raw=digest(path), projection=digest(projection))


def interval_end(record, earliest):
    start, end = review.timestamp(record["start"]), review.timestamp(record["end"])
    require(earliest <= start < end <= datetime.now(timezone.utc), "invalid interval")
    return end


def check_run(folder, argv, expected, earliest):
    record = json.loads((folder / "execution.json").read_bytes())
    require(record["argv"] == argv and (folder / "argv.json").read_bytes() == encoded(argv)
            and record["before"] == record["after"] == expected and type(record["exit"]) is int
            and record["exit"] == 0 and digest(folder / "stdout") == record["stdout"]
            and (folder / "stdout").stat().st_size <= MAX_BYTES, "invalid run")
    require(review.pinned(folder / "stderr", record["stderr"]) == b"", "unexpected diagnostics")
    return digest(folder / "execution.json"), interval_end(record, earliest)


def run(args, games, plan, declared):
    launch = args.action == "launch"
    out = args.out
    if launch:
        (out / "controls").mkdir(mode=0o700)
        execute(out / "synthetic", plan["controls"], [BINARY])
        (out / "controls/stdout").write_bytes((out / "synthetic/stdout").read_bytes())
    synthetic, earliest = check_run(out / "synthetic", plan["controls"], [BINARY], declared)
    require((out / "controls/stdout").read_bytes() == (out / "synthetic/stdout").read_bytes(),
            "synthetic output changed")
    report = dict(plan=args.freeze, controls=controls.verify(out / "controls"), synthetic=synthetic)
    previous = {}
    prior = json.loads(review.pinned(HERE.parent / "save_experiment/receipt.json", PRIOR))
    for budget in (CONTROL, FULL):
        for slug in CASES:
            game = games[slug]
            expected = [BINARY, game["rom_sha256"], game["pad_sha256"]]
            key = f"{slug}.{budget}"
            keys = [key + "." + mode for mode in MODES]
            if launch:
                with ThreadPoolExecutor(max_workers=2) as workers:
                    jobs = [workers.submit(execute, out / k, plan["commands"][k], expected) for k in keys]
                    for job in jobs:
                        job.result()
            ends = []
            for mode, k in zip(MODES, keys):
                record, end = check_run(out / k, plan["commands"][k], expected, earliest)
                ends.append(end)
                row, counts, info = inspect(out / k, mode, budget, game, previous.get((slug, mode)), launch)
                previous[slug, mode] = row, counts
                if mode == "c1":
                    require(info["projection"] == LOGS[slug][str(budget)], "ordinary projection mismatch")
                if slug == CC and budget == FULL:
                    require(info["raw"] == prior["rows"][f"{mode}.{budget}"]["raw"], "C&C drift")
                report[k] = info | dict(record=record)
            earliest = max(ends)
            with (out / keys[0] / "stdout").open("rb") as a, (out / keys[1] / "stdout").open("rb") as b:
                diff = compare_transactions(a, b)
            if not diff:
                require(budget == CONTROL and report[keys[0]]["projection"] == report[keys[1]]["projection"],
                        "no comparable device response")
            report[key] = diff
            print(key, diff, flush=True)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("declare", "launch", "verify"))
    for key in ("emulators", "private", "out"):
        parser.add_argument(key, type=lambda s: Path(s).resolve())
    parser.add_argument("--freeze")
    parser.add_argument("--receipt")
    args = parser.parse_args()
    args.primary, args.repeat = args.private / "C1full", args.private / "C1repeat"
    args.identities, args.flash = args.private / "inputs317.json", args.private / "flash-private"
    args.runner = args.flash / "rom_runner.mx2"
    require(not any(args.out.is_relative_to(p) for p in
                    (ROOT, args.emulators, args.primary, args.repeat, args.flash)), "unsafe output")
    os.umask(0o077)
    if args.action == "declare":
        args.out.mkdir(mode=0o700)
    games = review.load_records(args)
    plan = declaration(args, games)
    check_imports(plan["tools"])
    path = args.out / "plan.json"
    if args.action == "declare":
        print(write(path, plan | dict(utc=now())))
        return
    frozen = json.loads(review.pinned(path, args.freeze))
    utc = frozen.pop("utc")
    for key, labels in frozen["matched"].items():
        require(set(labels) <= set(plan["matched"][key]), "lost ordinary comparison")
    plan["matched"] = frozen["matched"]
    require(review.timestamp(utc) <= datetime.now(timezone.utc) and encoded(frozen) == encoded(plan),
            "changed plan")
    if args.action == "launch":
        require(args.out.stat().st_mode & 0o077 == 0, "output is public")
        resource.setrlimit(resource.RLIMIT_FSIZE, (MAX_BYTES, MAX_BYTES))
    report = run(args, games, plan, review.timestamp(utc))
    path = args.out / "receipt.json"
    if args.action == "launch":
        print(write(path, report))
    else:
        require(review.pinned(path, args.receipt) == encoded(report), "receipt drift")
        print("verified-unscored", args.receipt)


if __name__ == "__main__":
    main()
