"""Private, resumable C1 regression controls. No release promotion."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from tools import commercial_inputs as inputs
from tools.rom_runner import c1
from tools.rom_runner.checkpoint import CONTROL, FULL, compare_prefix

ROOT = Path(__file__).resolve().parents[2]
# replay_core is also a standalone CLI and imports audit_proofs by bare name.
sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
try:
    from tools.verify_cleanroom.replay_core import tree_digest
finally:
    sys.path.pop(0)

SCOPES = ("crates", "maraca.toml", "tools/rom_runner/src", "tools/rom_runner/proofs",
          "tools/rom_runner/Rattle.json", "tools/rom_runner/c1.py",
          "tools/rom_runner/checkpoint.py",
          "tools/commercial_inputs/__init__.py", "tools/commercial_sweep/__init__.py",
          "tools/commercial_sweep/__main__.py", "tools/verify_cleanroom/audit_proofs.py",
          "tools/verify_cleanroom/replay_core.py")
require = c1.require


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2) + "\n").encode()


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def provenance(args):
    def git(*flags):
        return subprocess.check_output(["git", *flags], cwd=ROOT, stderr=subprocess.PIPE)

    crates = ROOT / "crates"
    sources = {}
    for scope in SCOPES:
        base = ROOT / scope
        require(base.exists(), "missing source " + scope)
        for path in [base] if base.is_file() else base.rglob("*"):
            rel = path.relative_to(ROOT)
            if "target" not in rel.parts and (path.suffix in {".py", ".rt", ".antt"}
                                              or path.name in {"maraca.toml", "Rattle.json"}):
                sources[rel.as_posix()] = digest(path)
    patch = git("diff", "--no-ext-diff", "--no-textconv", "--binary", "HEAD", "--", *SCOPES)
    return dict(revision=git("rev-parse", "HEAD").decode().strip(),
                diff_sha256=sha256(patch).hexdigest(), crates_sha256=tree_digest(crates),
                source_sha256=sha256(encoded(sources)).hexdigest(),
                runner_sha256=digest(args.runner), python=platform.python_version(),
                build_log_sha256=digest(args.build_log) if args.build_log else None,
                manifest_sha256=inputs.MANIFEST, classifier_sha256=inputs.CLASSIFIER,
                identities_sha256=inputs.IDENTITIES, wave4_sha256=inputs.WAVE4,
                wave5_sha256=inputs.WAVE5)


def identity(record):
    fields = ("source", "historical_status", "rom_sha256", "pad_sha256", "pad_size",
              "cic", "cic_seed", "tv", "eeprom", "controller_mask")
    prior = record["wave5"] or record["wave4"] or record["original"]
    return {k: record[k] for k in fields} | dict(
        original_status=record["original"]["status"], historical_log_sha256=prior.get("log_sha256"),
        historical_vi=int(prior["vi"]), historical_sp=int(prior["sp_tasks_run"]),
        historical_rdp=int(prior["rdp_cmds"]))


def inventory(args):
    records = inputs.validate_inputs(args.fleet, args.roms, args.identities, pads=args.pads)
    cases = {slug: identity(record) for slug, record in records.items()}
    plan = dict(provenance=provenance(args), cases=cases, streams=inputs.STREAMS,
                mode="default", boot="PowerOn::ipl3_8mb_for_rom", ram_bytes=8388608,
                cycles=[CONTROL, FULL], vi_limit=10_000, timeout_seconds=args.timeout)
    return records, plan


def outcomes(data, case):
    active = data["vi"] > 100 and data["sp_tasks_run"] > 0
    drawing = active and data["rdp_cmds"] > 0
    clean = drawing and not data["stall_detected"] and data["exc0"] <= 1_000_000
    status = inputs.classify(data | {"cic": case["cic"]})
    require(clean == (status == inputs.CLEAN), "classifier conflict")
    require(0 <= data["samples"] <= data["with_pad"] <= data["p1_reads"] <= data["ctrl_polls"]
            and data["samples"] <= case["pad_size"] // 4
            and bool(data["samples"]) == bool(data["with_pad"]), "invalid P1 consumption")
    return dict(active=active, clean=clean, status=status,
                changing=data["unique_fb_crcs"] >= 2,
                strict_gameplay=drawing and data["unique_fb_crcs"] >= 2,
                polled=data["ctrl_polls"] > 0, p1_read=data["p1_reads"] > 0,
                consumed=data["samples"] > 0,
                newly_nonclean=case["historical_status"] == inputs.CLEAN and not clean,
                newly_inactive=case["historical_vi"] > 100 and case["historical_sp"] > 0 and not active)


def receipt(folder, slug, case, plan_hash, steps, short):
    log = folder / "stdout"
    require((folder / "stderr").read_bytes() == b"", "unexpected runner diagnostics")
    data = c1.parse(log, steps, case["tv"], case["eeprom"], case["pad_size"])
    require(data["cic_seed"] == case["cic_seed"], "CIC seed mismatch")
    result = dict(slug=slug, identity=case, plan_sha256=plan_hash, stdout_sha256=digest(log),
                  argv=["$RUNNER", "--c1", "$ROM", "$PAD", str(steps),
                        str(case["tv"]), str(case["eeprom"])], telemetry=data)
    if steps == FULL:
        compare_prefix(short["telemetry"], data, case["pad_size"])
        result.update(control_sha256=sha256(encoded(short)).hexdigest(), **outcomes(data, case))
    return result


def read_phase(out, plan, steps, controls, partial=False):
    root = out / str(steps)
    plan_hash = sha256(encoded(plan)).hexdigest()
    rows = {}
    for folder in sorted(root.iterdir()):
        slug = folder.name
        require(slug in plan["cases"] and folder.is_dir() and not folder.is_symlink(),
                "unexpected case")
        files = list(folder.iterdir())
        require({p.name for p in files} == {"stdout", "stderr", "receipt.json"}
                and all(p.is_file() and not p.is_symlink() for p in files), "invalid case files")
        row = receipt(folder, slug, plan["cases"][slug], plan_hash, steps, controls.get(slug))
        require((folder / "receipt.json").read_bytes() == encoded(row), "receipt mismatch " + slug)
        rows[slug] = row
    require(partial or rows.keys() == plan["cases"].keys(), "incomplete phase")
    return rows


def observe(args, plan, steps, slug, record, short):
    def check():
        require(digest(args.runner) == plan["provenance"]["runner_sha256"], "runner drift")
        for kind in ("rom", "pad"):
            require(digest(record[kind]) == record[kind + "_sha256"], kind + " drift")

    check()
    case = plan["cases"][slug]
    plan_hash = sha256(encoded(plan)).hexdigest()
    folder = Path(tempfile.mkdtemp(prefix=slug + "-", dir=args.out / "attempts"))
    command = [args.runner.resolve(), "--c1", record["rom"], record["pad"],
               str(steps), str(case["tv"]), str(case["eeprom"])]
    with (folder / "stdout").open("xb") as output, (folder / "stderr").open("xb") as error:
        try:
            result = subprocess.run(command, stdout=output, stderr=error,
                                    stdin=subprocess.DEVNULL, timeout=args.timeout)
        except subprocess.TimeoutExpired:
            raise ValueError("runner timed out " + slug) from None
    require(result.returncode == 0, "runner failed " + slug)
    check()
    row = receipt(folder, slug, case, plan_hash, steps, short)
    (folder / "receipt.json").write_bytes(encoded(row))
    folder.rename(args.out / str(steps) / slug)
    return row


def execute(args, plan, records, steps, controls):
    existing = read_phase(args.out, plan, steps, controls, partial=True)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        pending = [pool.submit(observe, args, plan, steps, slug, record, controls.get(slug))
                   for slug, record in records.items() if slug not in existing]
        try:
            for task in as_completed(pending):
                row = task.result()
                if row.get("newly_nonclean"):
                    print("newly non-clean", row["slug"], flush=True)
        finally:
            for task in pending:
                task.cancel()
    return read_phase(args.out, plan, steps, controls)


def summary(plan, rows):
    require(rows.keys() == plan["cases"].keys()
            and Counter(r["identity"]["source"] for r in rows.values()) == inputs.STREAMS
            and len({r["identity"]["rom_sha256"] for r in rows.values()}) == len(rows),
            "incomplete inventory")
    flags = ("active", "clean", "changing", "strict_gameplay", "polled", "p1_read", "consumed",
             "newly_nonclean", "newly_inactive")
    groups = {}
    for group in ["all", *inputs.STREAMS]:
        subset = [r for r in rows.values() if group == "all" or r["identity"]["source"] == group]
        groups[group] = dict(expected=len(subset), **{k: sum(r[k] for r in subset) for k in flags})
    return dict(status="complete diagnostic only", groups=groups,
                plan_sha256=sha256(encoded(plan)).hexdigest(),
                receipts={s: sha256(encoded(r)).hexdigest() for s, r in rows.items()},
                newly_nonclean=sorted(s for s, r in rows.items() if r["newly_nonclean"]),
                newly_inactive=sorted(s for s, r in rows.items() if r["newly_inactive"]))
