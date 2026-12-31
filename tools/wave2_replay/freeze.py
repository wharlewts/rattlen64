"""Pin the archived Wave 2 default-mode model observations and final images."""
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "tools/verify_cleanroom"))
try:
    from tools.verify_cleanroom.replay_core import tree_digest
finally:
    sys.path.pop(0)

RUNNER = "e26d14359d58204895aadee6f15b5d6cb0b7f4a5c9316ca4d90fde4069f45f76"
ARCHIVED = "3cbb87577ed9d6f38be84b4d9ac401a1b0050e8605cbf43495aa94b2c93b969d"
CRATES = "c4c09c72170249123b5d0fd85b1631b377deefd319a6fe8d839fff9a733a7372"
TOTALS = {"cop0": (128, 3552), "cpu64": (133, 9336), "mmio": (134, 10575),
          "rsp": (140, 9481)}
LIMIT = 50_000_000
PINS = json.loads((HERE / "archives.json").read_bytes())


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(blob):
    return sha256(blob).hexdigest()


def encode(value):
    return (json.dumps(value, sort_keys=True, separators=(",", ":")) + "\n").encode()


def pinned(root, name):
    path = root / name
    require(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink(), name)
    data = path.read_bytes()
    require(digest(data) == PINS[name], "archive changed " + name)
    return data


def sweep(root, group, name):
    key = f"wave2_{group}/{name}.json"
    data = json.loads(pinned(root, key))
    require(data["schema"] == "rattlen64.multi_emulator_sweep.v1", key)
    require(data["binaries"]["rattlen64"]["sha256"] == ARCHIVED, key)
    opts = data["options"]
    require(opts["max_steps"] == LIMIT and opts["rattlen64_pipeline"] is False, key)
    require(opts["mode"] == ("auto" if group == "rsp" else "observe"), key)
    rows = {r["profile"]: r for r in data["matrix"]}
    require(len(rows) == len(data["matrix"]), "duplicate " + key)
    return {k: (v, opts["timeout_seconds"]) for k, v in rows.items()}


def selected(root, group):
    rows = sweep(root, group, "sweep_results")
    if group == "cop0":
        rerun = sweep(root, group, "sweep_rerun2")
        merged = sweep(root, group, "sweep_merged")
        require(set(rerun) == {"w2_e07_prio_cpu0_vs_ri_adel", "w2_m23_ifetch_adel"},
                "unexpected COP0 replacements")
        require(merged == rows | rerun, "inconsistent COP0 merge")
        return merged
    if group in ("cpu64", "mmio"):
        extra = sweep(root, group, "followup_results")
        require(not rows.keys() & extra.keys(), "overlapping followups")
        rows.update(extra)
    return rows


def image(root, case):
    group, profile = case["group"], case["profile"]
    require(group in TOTALS and re.fullmatch("[A-Za-z0-9_]+", profile), "invalid profile")
    path = root / f"wave2_{group}/build/{profile}.z64"
    require(path.resolve().is_relative_to(root.resolve()) and not path.is_symlink(), profile)
    rom = path.read_bytes()
    require(digest(rom) == case["rom_sha256"], "image changed " + profile)
    require(len(rom) == 0x101000 and rom[:4] == bytes.fromhex("80371240")
            and rom[8:12] == bytes.fromhex("80000400"), "bad layout " + profile)
    offset = 0x1000 + int(case["detector_pc"], 16) - 4 - 0x80000400
    require(0x1000 <= offset < 0x10000 - 16 and offset % 4 == 0 and
            rom[offset:offset + 16] == bytes.fromhex("240800004280006003e0000801001025")
            and rom[0x1274:0x127c] == bytes.fromhex("0800019d00000000"), profile)
    buffer = int(case["buffer"], 16)
    require(0x80000400 <= buffer <= 0x80800000 - 5176 and buffer % 4 == 0, profile)
    return rom


def cases(root):
    for key in PINS:
        if key == "sweep_all.py" or "manifest" in key or "catalog" in key:
            pinned(root, key)  # Description sources. Never import or invoke them.
    for group, (size, count) in TOTALS.items():
        rows = selected(root, group)
        names = {p.stem for p in (root / f"wave2_{group}/build").glob("*.z64")}
        require(names == set(rows) and len(rows) == size, "inventory " + group)
        require(sum(r["engines"]["rattlen64"]["records"] for r, _ in rows.values()) == count,
                "record total " + group)
        for name, (row, timeout) in sorted(rows.items()):
            model = row["engines"]["rattlen64"]
            require(model["status"] == "block" and 0 < model["steps"] <= LIMIT, name)
            case = {k: row[k] for k in ("profile", "rom_sha256", "detector_pc", "buffer")}
            case.update(group=group, timeout_seconds=timeout, archive_controller=row["controller_attached"])
            case["baseline"] = {k: model[k] for k in
                                ("steps", "records", "records_sha256", "mode_detected", "verdict")}
            image(root, case)
            yield case, row


def plan(root, runner, lane):
    require(digest(runner.read_bytes()) == RUNNER, "wrong candidate binary")
    require(tree_digest(ROOT / "crates") == CRATES, "wrong candidate crates")
    files = [HERE / n for n in ("freeze.py", "__main__.py", "score.py", "archives.json")]
    files += [ROOT / "tools/nemu64_runner" / n for n in ("src/main.rt", "Rattle.json")]
    files += [ROOT / "tools/verify_cleanroom" / n for n in ("audit_proofs.py", "replay_core.py")]
    sources = {f.relative_to(ROOT).as_posix(): digest(f.read_bytes()) for f in files}
    require(sources["tools/nemu64_runner/src/main.rt"] ==
            "eb88a36cbe6536fb1ce837745a0744bc2cfac2d367ed2d698d7e63e8174e2ca2" and
            sources["tools/nemu64_runner/Rattle.json"] ==
            "e0c9e3a56c1ce5b4be2579e29216c1d142d80c90bc46bca9d6ad3321a7a77652",
            "wrong runner source")
    pairs = list(cases(root))
    return dict(schema="wave2-v1", lane=lane, archives=PINS, sources=sources, crates_sha256=CRATES,
                runner_sha256=RUNNER, archived_runner_sha256=ARCHIVED,
                argv=["nemu64_runner", "boot.z64", str(LIMIT)], mode="default",
                boot="PowerOn::ipl3_8mb_for_rom", ram_bytes=8388608, tv="NTSC",
                controller_mask=1, pad_stream="zero", eeprom="4k", nonce_offset=0x03F00FC0,
                criterion="identical normalized records, mode, verdict and steps",
                cases=[case for case, _ in pairs]), pairs
