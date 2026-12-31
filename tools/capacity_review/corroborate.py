"""Separate Linux corroboration panel. Native process launch is opt-in only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
from threading import Event

from tools.capacity_review import __main__ as first
from tools.commercial_sweep import digest, encoded
from tools.rom_runner import c1
from tools.rom_runner.checkpoint import CONTROL, FULL, compare_prefix

require = c1.require


def now():
    return datetime.now(timezone.utc).isoformat()


def write(path, value):
    raw = encoded(value)
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    path.chmod(0o400)
    return sha256(raw).hexdigest()


def read(path, pin=None):
    require(path.is_file() and not path.is_symlink() and path.stat().st_nlink == 1,
            "missing or reused file " + path.name)
    raw = path.read_bytes() if pin is None else first.pinned(path, pin)
    value = json.loads(raw)
    require(type(value) is dict and raw == encoded(value), "noncanonical " + path.name)
    return value


def contents(folder, expected):
    require(folder.is_dir() and not folder.is_symlink(), "missing or linked folder")
    files = list(folder.iterdir())
    require({f.name for f in files} == set(expected) and all(not f.is_symlink() for f in files),
            "unexpected or missing artifacts in " + folder.name)


def specification(args):
    records = first.load_records(args)
    original = first.review(args, records)
    plan = original["plan"]
    jobs = {}
    for budget in (CONTROL, FULL):
        for slug, case in sorted(plan["cases"].items()):
            record = records[slug]
            for cap in (4, 16):
                key = f"{slug}.{cap}.{budget}"
                argv = [str(args.runner.resolve(strict=True)), "--c1",
                        str(record["rom"].resolve(strict=True)), str(record["pad"].resolve(strict=True)),
                        str(budget), str(case["tv"]), str(cap)]
                jobs[key] = dict(slug=slug, budget=budget, capacity=cap, argv=argv,
                                 tv=case["tv"], cic_seed=record["cic_seed"], pad_size=record["pad_size"],
                                 runner=plan["runner"], rom=case["rom"], pad=case["pad"],
                                 reference=original["runs"][key]["stdout"])
    require(len(jobs) == original["verified"] == 52, "incomplete reference panel")
    return dict(first_plan=first.PLAN, first_records=original["records_sha256"],
                reference_end=max((v["end"] for v in original["runs"].values()), key=first.timestamp),
                sources=original["provenance"]["primary"], vi_limit=plan["vi_limit"],
                boot="PowerOn::ipl3_8mb_for_rom", mode="default", timeout=plan["timeout"],
                tools={p.name: digest(p) for p in (Path(__file__), Path(first.__file__))},
                workers=2, jobs=jobs)


def bindings(job):
    return {name: digest(Path(job["argv"][i])) for name, i in
            (("runner", 0), ("rom", 2), ("pad", 3))}


def execute(folder, declaration, key, job, timeout):
    folder.mkdir()
    before = bindings(job)
    require(all(job[name] == value for name, value in before.items()), "input drift")
    with (folder / "stdout").open("xb") as out, (folder / "stderr").open("xb") as err:
        start = now()
        try:
            completed = subprocess.run(job["argv"], stdin=subprocess.DEVNULL,
                                       stdout=out, stderr=err, timeout=timeout, env={})
            argv, code = completed.args, completed.returncode
        except subprocess.TimeoutExpired as error:
            argv, code = error.cmd, "timeout"
        end = now()
    record = dict(declaration=declaration, key=key, argv=argv, before=before,
                  exit=code, start=start, end=end, stdout=digest(folder / "stdout"),
                  stderr=digest(folder / "stderr"))
    after = bindings(job)
    write(folder / "execution.json", record | dict(after=after))
    require(before == after, "input drift during execution " + key)
    require(code == 0 and record["stdout"] == job["reference"]
            and (folder / "stderr").stat().st_size == 0, "native run failed or differed " + key)


def validate_run(args, key, job, earliest, timeout, controls):
    folder = args.out / str(job["budget"]) / key
    contents(folder, ("execution.json", "stdout", "stderr"))
    record = read(folder / "execution.json")
    start, end = first.timestamp(record["start"]), first.timestamp(record["end"])
    require(earliest <= start < end <= datetime.now(timezone.utc)
            and (end - start).total_seconds() <= timeout, "invalid execution interval")
    expected = {k: job[k] for k in ("runner", "rom", "pad")}
    receipt = dict(key=key, declaration=args.declaration, argv=job["argv"],
                   before=expected, after=expected, exit=0, start=record["start"], end=record["end"],
                   stdout=job["reference"], stderr=sha256(b"").hexdigest())
    require(encoded(record) == encoded(receipt), "execution mismatch " + key)
    for suffix in ("stdout", "stderr"):
        path = folder / suffix
        require(path.is_file() and path.stat().st_nlink == 1, "reused output " + key)
        raw = first.pinned(path, receipt[suffix])
        require(raw == first.pinned(args.runs / (key + "." + suffix), receipt[suffix]),
                "reference differs " + key)
    data = c1.parse(folder / "stdout", job["budget"], job["tv"], job["capacity"], job["pad_size"])
    require(data["cic_seed"] == job["cic_seed"], "incorrect CIC seed")
    case = (job["slug"], job["capacity"])
    if job["budget"] == CONTROL:
        controls[case] = data
    else:
        compare_prefix(controls[case], data, job["pad_size"])
    return start, end, sha256(encoded(receipt)).hexdigest()


def phase(args, spec, budget, earliest, controls):
    jobs = {k: j for k, j in spec["jobs"].items() if j["budget"] == budget}
    folder = args.out / str(budget)
    if args.action == "launch":
        folder.mkdir()
        stop = Event()

        def run(key):
            if not stop.is_set():
                try:
                    execute(folder / key, args.declaration, key, jobs[key], spec["timeout"])
                except Exception:
                    stop.set()
                    raise

        with ThreadPoolExecutor(max_workers=spec["workers"]) as workers:
            list(workers.map(run, jobs))
    contents(folder, jobs)
    events, hashes = [], {}
    for key, job in jobs.items():
        start, end, hashes[key] = validate_run(args, key, job, earliest, spec["timeout"], controls)
        events.extend(((start, 1), (end, -1)))
    running = 0
    for stamp, delta in sorted(events):
        running += delta
        require(running <= spec["workers"], "too many simultaneous runs")
    return max(events)[0], hashes


def checkpoint(args, name, earliest, data, pin=None):
    path = args.out / name
    if args.action == "launch":
        write(path, data | dict(utc=now()))
    actual = read(path, pin)
    stamp = first.timestamp(actual["utc"])
    require(earliest <= stamp <= datetime.now(timezone.utc)
            and encoded(actual) == encoded(data | dict(utc=actual["utc"])), "invalid " + name)
    return stamp, sha256(encoded(actual)).hexdigest()


def panel(args):
    require(not args.out.is_symlink(), "linked output directory")
    out = args.out = args.out.resolve()
    if args.action in ("declare", "launch"):
        require(not out.is_relative_to(first.sweep.ROOT), "use private scratch outside repo")
        for root in (args.runs, args.primary, args.repeat, args.emulators):
            require(not out.is_relative_to(root.resolve()), "output inside reference inputs")
    if args.action == "declare":
        require(not out.exists(), "new output directory required")
        spec = specification(args)
        out.mkdir(mode=0o700)
        require(first.timestamp(spec["reference_end"]) <= datetime.now(timezone.utc),
                "reference not finished")
        seal = write(out / "declaration.json", spec | dict(utc=now()))
        return dict(status="declared-unscored", declaration_sha256=seal)
    if args.action == "launch":
        contents(out, ("declaration.json",))
    declaration = read(out / "declaration.json", args.declaration)
    spec = specification(args)
    require(encoded(declaration) == encoded(spec | dict(utc=declaration["utc"])),
            "changed declaration")
    stamp = first.timestamp(declaration["utc"])
    require(first.timestamp(spec["reference_end"]) <= stamp <= datetime.now(timezone.utc),
            "invalid declaration time")
    controls = {}
    first.pinned(out / "declaration.json", args.declaration)
    last, short = phase(args, spec, CONTROL, stamp, controls)
    gate, short_hash = checkpoint(args, "controls.json", last,
                                  dict(declaration=args.declaration, executions=short))
    first.pinned(out / "declaration.json", args.declaration)
    last, long = phase(args, spec, FULL, gate, controls)
    _, receipt = checkpoint(args, "receipt.json", last,
                            dict(declaration=args.declaration, controls=short_hash, executions=long),
                            args.receipt)
    contents(out, ("declaration.json", str(CONTROL), str(FULL), "controls.json", "receipt.json"))
    return dict(status="matched-unscored", action=args.action, declaration_sha256=args.declaration,
                controls_sha256=short_hash, receipt_sha256=receipt, first_records=spec["first_records"],
                matched=len(short) + len(long))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    first.common_options(parser)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--expect-records", required=True)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("declare")
    for action in ("launch", "verify"):
        mode = sub.add_parser(action)
        mode.add_argument("--declaration", required=True)
        if action == "verify":
            mode.add_argument("--receipt", required=True)
    args = parser.parse_args(argv)
    args.progress = False
    args.receipt = getattr(args, "receipt", None)
    affinity = os.sched_getaffinity(0)
    try:
        os.sched_setaffinity(0, sorted(affinity)[:2])
        result = panel(args)
    except (ValueError, OSError, KeyError, TypeError, SyntaxError) as exc:
        parser.error(str(exc))
    finally:
        os.sched_setaffinity(0, affinity)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
