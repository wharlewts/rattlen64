"""Read-only check of the frozen, unscored EEPROM sensitivity experiment."""
import argparse
import ast
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from tools import commercial_inputs as inputs, commercial_sweep as sweep
from tools.commercial_sweep import encoded, digest
from tools.rom_runner import c1
from tools.rom_runner.checkpoint import CONTROL, FULL, compare_prefix

PLAN = "fc85b138678942d1e1216d4b6df80f3bb34b6261db6cb1b42921a8842bc4a8db"
BASELINES = {
    "primary": "b679bb9047fd628930e6f7e83e5aaa8c4cd585d529e97d559b241d2bdd606d76",
    "repeat": "509bf1f9808a69049acd41366c055184f3fc26dd2b8c6eaae467f94b06de8f07",
}
require = c1.require


def pinned(path, expected):
    require(path.is_file() and not path.is_symlink(), "missing or linked " + path.name)
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == expected, "identity mismatch " + path.name)
    return raw


def rom_root(script):
    tree = ast.parse(script)
    values = [node.value for node in tree.body if isinstance(node, ast.Assign)
              and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
              and node.targets[0].id == "ROM_DIR"]
    require(len(values) == 1, "ambiguous ROM_DIR")
    call = values[0]
    require(isinstance(call, ast.Call) and isinstance(call.func, ast.Name)
            and call.func.id == "Path" and not call.keywords and len(call.args) == 1
            and isinstance(call.args[0], ast.Constant) and type(call.args[0].value) is str,
            "expected ROM_DIR Path literal")
    return Path(call.args[0].value)


def consensus(ares, cen, gopher):
    # Only direct unconditional assignments and the first unguarded Rust arm.
    ids = set(re.findall(r'^  if\(id == "([A-Z0-9]{3})"\) \{eeprom = 2_KiB;', ares, re.M))
    rust = re.sub(r'//[^\n]*', '', gopher)
    arm = re.search(r'match game_id\s*\{\s*((?:"[A-Z0-9]{3}"\s*\|\s*)*"[A-Z0-9]{3}")'
                    r'\s*=>\s*\{\s*vec!\[SaveTypes::Eeprom16k\]\s*\}', rust)
    require(arm is not None, "missing Gopher64 capacity arm")
    ids.intersection_update(re.findall('"([A-Z0-9]{3})"', arm[1]))
    regions = re.findall(r'^  \{"([A-Z0-9]{3})", "([A-Z]+)",\s+'
                         r'CART_DB_SAVE_TYPE_EEPROM_16KBIT,', cen, re.M)
    return {code + region for code, valid in regions if code in ids for region in valid}


def load_records(args):
    fleet = args.emulators / "avenues/full_317_swarm"
    roms = rom_root(pinned(fleet / "run_fleet.py", inputs.CLASSIFIER))
    return inputs.validate_inputs(fleet, roms, args.identities)


def derive(args, plan, records=None):
    if records is None:
        records = load_records(args)
    catalogs = [pinned(args.emulators / name, pin).decode()
                for name, pin in sorted(plan["catalogs"].items())]
    eligible = consensus(*catalogs)
    cases = {}
    for slug, record in records.items():
        with record["rom"].open("rb") as stream:
            header = stream.read(64)
        require(header[:4].hex() == "80371240", "unexpected ROM order")
        code = header[59:63].decode("latin1")
        if code in eligible:
            cases[slug] = dict(id=code, configured=record["eeprom"], tv=record["tv"],
                               cic=record["cic"], rom=record["rom_sha256"], pad=record["pad_sha256"])
    require(encoded(cases) == encoded(plan["cases"]) and len(cases) == 13
            and [k for k, v in cases.items() if v["configured"] == 16] == ["mario_party_3"],
            "catalog cohort mismatch")
    return {slug: sweep.identity(record) for slug, record in records.items()}


def timestamp(value):
    require(type(value) is str, "expected UTC time")
    stamp = datetime.fromisoformat(value)
    require(stamp.tzinfo == timezone.utc and stamp.isoformat() == value, "invalid UTC time")
    return stamp


def read_run(root, key, case, cap, cycles, earliest, timeout):
    def path(suffix):
        return root / (key + "." + suffix)

    require(path("json").is_file() and not path("json").is_symlink(), "missing record " + key)
    raw = path("json").read_bytes()
    meta = json.loads(raw)
    require(type(meta) is dict and meta.keys() == {"exit", "start", "end", "stdout", "stderr"}
            and raw == encoded(meta) and type(meta["exit"]) is int and meta["exit"] == 0,
            "invalid execution record " + key)
    start, end = timestamp(meta["start"]), timestamp(meta["end"])
    require(earliest <= start < end <= datetime.now(timezone.utc)
            and (end - start).total_seconds() <= timeout, "invalid timing " + key)
    require(pinned(path("stderr"), meta["stderr"]) == b"", "runner diagnostics " + key)
    stdout = pinned(path("stdout"), meta["stdout"])
    require(re.fullmatch(rb"[ A-Z0-9\n]+", stdout), "invalid C1 bytes")
    data = c1.parse(path("stdout"), cycles, case["tv"], cap, case["pad_size"])
    require(data["cic_seed"] == case["cic_seed"] and digest(path("stdout")) == meta["stdout"],
            "seed mismatch or log drift " + key)
    return data, meta | {"record_sha256": sha256(raw).hexdigest()}


def baselines(args, plan, cases):
    sources = {}
    for label, pin in BASELINES.items():
        root = getattr(args, label)
        baseline = json.loads(pinned(root / "plan.json", pin))
        require(encoded(baseline["cases"]) == encoded(cases), "ordinary cases diverge")
        sources[label] = baseline["provenance"]
    provenance = sources["primary"]
    observed = sweep.provenance(args)
    require(plan["runner"] == observed["runner_sha256"] == provenance["runner_sha256"],
            "wrong capacity runner")
    for field in ("build_log_sha256", "source_sha256", "crates_sha256"):
        require(observed[field] == provenance[field], "source or build mismatch " + field)
    return sources


def match_ordinary(args, slug, case, cycles, log, controls):
    matched = []
    for label, pin in BASELINES.items():
        phase = getattr(args, label) / str(cycles)
        require(phase.is_dir() and not phase.is_symlink(), "missing ordinary phase")
        folder = phase / slug
        if not folder.exists() and not folder.is_symlink() and cycles == FULL:
            continue
        require(folder.is_dir() and not folder.is_symlink()
                and {p.name for p in folder.iterdir()} == {"stdout", "stderr", "receipt.json"}
                and all(p.is_file() and not p.is_symlink() for p in folder.iterdir()),
                "invalid ordinary row " + slug)
        row = sweep.receipt(folder, slug, case, pin, cycles, controls.get((slug, label)))
        require((folder / "receipt.json").read_bytes() == encoded(row)
                and not log.samefile(folder / "stdout")
                and log.read_bytes() == (folder / "stdout").read_bytes(),
                "ordinary comparison failed " + slug)
        if cycles == CONTROL:
            controls[slug, label] = row
        matched.append(label)
    return matched


def measures(data, case):
    keys = ("active", "clean", "status", "strict_gameplay", "changing", "consumed")
    counters = ("cycles", "vi", "sp_tasks_run", "rdp_cmds", "commands", "ctrl_polls",
                "p1_reads", "samples", "with_pad", "unique_fb_crcs", "frame_changes",
                "stall", "exc0", "confirmed")
    outcome = sweep.outcomes(data, case)
    series = [[w["cycles"], w["vi"], w["crc"]] for w in data["windows"]]
    return ({k: outcome[k] for k in keys} | {k: data[k] for k in counters}
            | dict(frame_series_sha256=sha256(encoded(series)).hexdigest()))


def difference(a, b):
    for left, right in zip(a["windows"], b["windows"]):
        if left != right:
            return dict(cycles=[left["cycles"], right["cycles"]], vi=[left["vi"], right["vi"]],
                        fields=sorted(k for k in left if left[k] != right[k]))
    return None


def pair_result(logs, slug, cycles, pair):
    a, b = pair[4], pair[16]
    left, right = (logs[f"{slug}.{cap}.{cycles}"]["metrics"] for cap in (4, 16))
    return dict(changed=sorted(k for k in a if a[k] != b[k]),
                first_window=difference(a, b),
                metric_changes={k: [left[k], right[k]] for k in left if left[k] != right[k]})


def review(args, records=None):
    root = args.runs
    plan = json.loads(pinned(root / "plan.json", PLAN))
    cases = derive(args, plan, records)
    sources = baselines(args, plan, cases)
    logs, paired, controls, ordinary = {}, {}, {}, {}
    earliest = timestamp(plan["utc"])
    expected = {"plan.json"}
    for cycles in (CONTROL, FULL):
        for slug in sorted(plan["cases"]):
            case = cases[slug]
            pair = {}
            for cap in (4, 16):
                key = f"{slug}.{cap}.{cycles}"
                expected.update(key + "." + ext for ext in ("stdout", "stderr", "json"))
                if args.progress and cycles == FULL and not (root / (key + ".json")).exists():
                    continue
                data, meta = read_run(root, key, case, cap, cycles, earliest, plan["timeout"])
                if cycles == CONTROL:
                    controls[slug, cap] = data
                else:
                    compare_prefix(controls[slug, cap], data, case["pad_size"])
                if cap == case["eeprom"]:
                    log = root / (key + ".stdout")
                    meta["ordinary_matches"] = match_ordinary(args, slug, case, cycles, log, ordinary)
                logs[key] = meta | {"metrics": measures(data, case)}
                pair[cap] = data
            if len(pair) == 2:
                paired[f"{slug}.{cycles}"] = pair_result(logs, slug, cycles, pair)
        if cycles == CONTROL:
            earliest = max(timestamp(meta["end"]) for meta in logs.values())
    files = list(root.iterdir())
    names = {p.name for p in files}
    require(all(p.is_file() and not p.is_symlink() and p.stat().st_nlink == 1 for p in files)
            and names <= expected and (args.progress or names == expected), "unexpected run files")
    index = {key: meta["record_sha256"] for key, meta in logs.items()}
    records_hash = sha256(encoded(index)).hexdigest()
    if args.expect_records is not None:
        require(len(logs) == 52 and records_hash == args.expect_records, "run inventory mismatch")
    status = "complete-unscored" if len(logs) == 52 else "incomplete-unscored"
    return dict(records_sha256=records_hash, status=status,
                verified=len(logs), plan_sha256=PLAN, plan=plan, baselines=BASELINES,
                provenance=sources, runs=logs, pairs=paired)


def common_options(parser):
    for name in ("runs", "emulators", "identities", "runner", "build-log", "primary", "repeat"):
        parser.add_argument("--" + name, required=True, type=Path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    common_options(parser)
    parser.add_argument("--expect-records", help="require a previously recorded complete digest")
    parser.add_argument("--progress", action="store_true", help="allow pending long runs")
    try:
        report = review(parser.parse_args(argv))
    except (ValueError, OSError, KeyError, TypeError, SyntaxError) as exc:
        parser.error(str(exc))
    sys.stdout.buffer.write(encoded(report))


if __name__ == "__main__":
    main()
