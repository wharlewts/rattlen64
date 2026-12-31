"""Read-only projections of pinned platform, renderer and commercial evidence."""
from argparse import Namespace
from hashlib import sha256
import json
import fcntl
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools/renderer_diff"))
import hidden_oracle
import seeded
from tools import commercial_sweep as sweep
from tools.commercial_sweep.__main__ import save


def unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate JSON field")
    return obj


def identity(value):
    return sha256(sweep.encoded(value)).hexdigest()


def renderer():
    """Raw capture byte order throughout, except the original logical load oracle."""
    captures = hidden_oracle.load_manifest()
    panel, fills, loads = hidden_oracle.prior_panels()
    hashes = captures["inputs"]
    if captures["blocked"] or len(panel) != 72 or any(
            not expected.items() <= hashes[name].items() for name, expected in panel.items()):
        raise ValueError("missing or changed expanded panel")
    rows = {}
    for name, record in hashes.items():
        inputs = {k: record[k] for k in ("dpc", "init_rdram", "init_tmem", "init_hidden")}
        outputs = {k: record[k] for k in ("rdram", "tmem", "hidden")}
        rows["expanded", name] = inputs, outputs
    for name, case in fills.items():
        cmd = sha256(bytes.fromhex(case["commands"])).hexdigest()
        rows["fill", name] = dict(dpc=cmd), dict(rdram=case["rdram_sha256"])
    for name, case in loads.items():
        record = hashes[name]
        cmd = sha256(bytes.fromhex(case["commands"])).hexdigest()
        if record["dpc"] != cmd or record["init_rdram"] != record["rdram"]:
            raise ValueError("changed transfer command or RDRAM")
        inputs = {k: record[k] for k in ("dpc", "init_rdram", "init_tmem")}
        outputs = dict(rdram=record["rdram"], tmem=case["tmem_sha256"])
        rows["transfer", case["case"]] = inputs, outputs
    raw = (hidden_oracle.HERE / "upstream-texture.json").read_bytes()
    if sha256(raw).hexdigest() != "cf9bc99a583da586bc3f941e22f57fe846a01d0d36171eb9bc4b3ae7d842d019":
        raise ValueError("changed texture manifest")
    cases = json.loads(raw)["cases"]
    seeded.check_cases(cases)
    for case in cases:
        suite = "copy" if case["family"] == "copy" else "one-cycle"
        inputs = dict(dpc=case["commands_sha256"], init_rdram=case["init_rdram_sha256"],
                      init_tmem=case["init_tmem_sha256"])
        outputs = dict(rdram=case["expected_rdram_sha256"], tmem=inputs["init_tmem"])
        rows[suite, case["case"]] = inputs, outputs
    return rows


def commercial(folder, source, pin):
    """Rebuild sweep identity, parse both raw phases and check every receipt offline."""
    root = folder / "commercial"
    batch = root / "batch"
    for path in (batch, batch / "attempts", batch / str(sweep.CONTROL), batch / str(sweep.FULL)):
        if path.is_symlink() or not path.is_dir():
            raise ValueError("invalid commercial output layout")
    for name in (".lock", "plan.json", "report.json"):
        if (batch / name).is_symlink() or not (batch / name).is_file():
            raise ValueError("invalid commercial file")
    with (batch / ".lock").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_SH | fcntl.LOCK_NB)
        return locked_batch(root, batch, source, pin)


def locked_batch(root, batch, source, pin):
    plan = (batch / "plan.json").read_bytes()
    if sha256(plan).hexdigest() != pin:
        raise ValueError("different commercial plan")
    timeout = json.loads(plan)["timeout_seconds"]
    if type(timeout) is not int or timeout <= 0:
        raise ValueError("invalid commercial timeout")
    args = Namespace(fleet=root / "fleet", pads=root / "pads", roms=root / "roms",
                     runner=root / "runner", build_log=root / "build.log",
                     identities=None, timeout=timeout)
    _, expected = sweep.inventory(args)
    provenance = expected["provenance"]
    if sweep.encoded(expected) != plan or provenance["crates_sha256"] != source:
        raise ValueError("commercial inputs or provenance changed")
    controls = sweep.read_phase(batch, expected, sweep.CONTROL, {})
    rows = sweep.read_phase(batch, expected, sweep.FULL, controls)
    if sweep.encoded(sweep.inventory(args)[1]) != plan:
        raise ValueError("commercial source or inventory drift")
    save(batch, "plan.json", expected, True)
    save(batch, "report.json", sweep.summary(expected, rows), True)
    return provenance["runner_sha256"], rows


def commercial_fields(receipt):
    data = receipt["telemetry"]
    case = receipt["identity"]
    fields = dict(vi=data["vi"], sp=data["sp_tasks_run"], rdp=data["rdp_cmds"],
                  stall=data["stall_detected"], exception0=data["exc0"],
                  polls=data["ctrl_polls"], p1_reads=data["p1_reads"], with_pad=data["with_pad"],
                  samples=data["samples"], distinct_frames=data["unique_fb_crcs"],
                  cycles=data["cycles"], strict_gameplay=receipt["strict_gameplay"])
    if not receipt["active"] or not receipt["clean"]:
        raise ValueError("commercial active or clean gate failed")
    if case["source"] == "tas" and not receipt["consumed"]:
        raise ValueError("unconsumed commercial stream")
    return fields
