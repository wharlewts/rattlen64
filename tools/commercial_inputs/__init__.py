"""Offline C1 input verification. Never import or execute the fleet program."""

import ast
from collections import Counter
import csv
import hashlib
import inspect
import json
from pathlib import Path
import zlib

MANIFEST = "9559f8270830163f9c3d959243a912a0384d58cab621ef4b2f63e1d1f7669fe2"
CLASSIFIER = "421740032f5ac2a12a2e56125f536a4b9c1b4536c07c4aa6c04d163429f4cb6f"
IDENTITIES = "c144284865c824bc2853382ec22f88e16edf2d7ebb0fb52ae13333f96c71afcd"
WAVE4 = "7698564b4ecefcb8c8712294a630d90e83316afa2d126ed148134c316f0d2714"
WAVE5 = "dacda5e5f08ccb890e035dc2ce2d49131d6bcf3cd132388cd9536e2675d8e633"
DOCS = Path(__file__).resolve().parents[2] / "docs/validation"
STREAMS = {"tas": 62, "swarm_attract": 255}
CLEAN = "Running Cleanly"
# Mirrors crates/pif/src/cic.rt, including the unknown IPL3 seed fallback.
CICS = {
    0x6170A4A1: ("CIC-6101", 0x3F), 0x90BB6CB5: ("CIC-6102", 0x3F),
    0x0B050EE0: ("CIC-6103", 0x78), 0x98BC2C86: ("CIC-6105", 0x91),
    0xACC8580A: ("CIC-6106", 0x85),
}


def classify(r: dict) -> str:
    """Status-only projection of classify_game. Use after validate_inputs."""
    vi = r["vi"]
    sp = r["sp_tasks_run"]
    dp = r["rdp_cmds"]
    fb_u = r["unique_fb_crcs"]
    stall = r["stall_detected"]
    exc0 = int(r["exc_counts"].get("0", 0))
    exc10 = int(r["exc_counts"].get("10", 0))
    cic = r["cic"]
    pc = r["pc"]

    if cic == "CIC-6105" and vi == 0 and sp == 0:
        return "Boot/CIC Blocker"
    if vi <= 100 and sp == 0:
        if exc0 > 1_000_000:
            return "IRQ Storm"
        if exc10 > 0:
            return "Boot/CIC Blocker"
        if r["pi_dmas"] == 0:
            return "Boot/CIC Blocker"
        return "Boot/CIC Blocker"
    if exc0 > 1_000_000:
        return "IRQ Storm"
    if vi > 100 and sp > 0 and dp > 0 and not stall and fb_u >= 2:
        return "Running Cleanly"
    if vi > 100 and sp > 0 and not stall:
        if dp == 0:
            return "Active w/ Late Stall"
        return "Running Cleanly"
    if vi > 100 and sp > 0 and stall:
        return "Active w/ Late Stall"
    if vi > 100 and sp == 0:
        return "Boot/CIC Blocker"
    return "Boot/CIC Blocker"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _pinned(path, digest):
    data = path.read_bytes()
    _require(hashlib.sha256(data).hexdigest() == digest, "SHA-256 mismatch for " + path.name)
    return data


def _check_classifier(data):
    functions = [n for n in ast.parse(data).body
                 if isinstance(n, ast.FunctionDef) and n.name == "classify_game"]
    _require(len(functions) == 1, "missing or duplicate classifier")
    original = functions[0]
    for node in ast.walk(original):
        if isinstance(node, ast.Return):
            _require(isinstance(node.value, ast.Tuple) and len(node.value.elts) == 2,
                     "invalid classifier return")
            node.value = node.value.elts[0]  # Drop prose diagnostics only.
    local = ast.parse(inspect.getsource(classify)).body[0]
    _require([ast.dump(n) for n in original.body] == [ast.dump(n) for n in local.body[1:]],
             "classifier status logic differs")


def _unique(rows, key):
    index = {r[key]: r for r in rows}
    _require(len(index) == len(rows), "duplicate " + key)
    return index


def _inventory(games):
    _require(Counter(g["source"] for g in games) == STREAMS, "incomplete stream inventory")
    _unique(games, "filename")
    return _unique(games, "slug")


def _history(games):
    wave4 = _unique(list(csv.DictReader(_pinned(
        DOCS / "wave4-commercial.csv", WAVE4).decode().splitlines())), "slug")
    rows = list(csv.DictReader(_pinned(DOCS / "wave5-commercial.csv", WAVE5).decode().splitlines()))
    baseline = _unique([r for r in rows if r["configuration"] == "baseline"], "slug")
    overrides = _unique([r for r in rows if r["configuration"] != "baseline"], "slug")
    _require(wave4.keys() == {s for s, g in games.items() if g["original"]["status"] != CLEAN},
             "incomplete Wave 4 rerun")
    _require(baseline.keys() == {s for s, g in wave4.items() if g["status"] != CLEAN}
             and overrides.keys() <= baseline.keys(), "incomplete Wave 5 rerun")
    for row in [*wave4.values(), *rows]:
        slug = row["slug"]
        game = games[slug]
        _require((row["rom_sha256"], row["pad_sha256"]) ==
                 (game["rom_sha256"], game["pad_sha256"]), "historical input mismatch " + slug)
        if row.get("configuration") == "baseline":
            _require(row["log_sha256"] == wave4[slug]["log_sha256"], "log mismatch " + slug)
    return wave4, baseline | overrides


def _read_game(game, fleet, roms, pads):
    slug = game["slug"]
    rom = roms / game["filename"]
    pad = pads / (slug + ".pad") if game["source"] == "tas" else fleet / "empty.pad"
    data = rom.read_bytes()
    stream = pad.read_bytes()
    crc = zlib.crc32(data[64:4096])
    cic, seed = CICS.get(crc, (f"CIC-UNKNOWN(0x{crc:08X})", 0x3F))
    _require(cic == game["cic"] and int.from_bytes(data[16:20], "big") == int(game["crc1"], 16),
             "CIC or CRC1 mismatch " + slug)
    frames = game.get("movie_frames")
    _require((game["source"] == "tas") == bool(frames)
             and len(stream) == 4 * (frames or 0), "pad length mismatch " + slug)
    identity = dict(format=data[:4].hex(), header=data[16:20].hex(), size=len(data),
                    frames=len(stream) / 4, prior=frames, slug=slug, source=game["source"],
                    rom=hashlib.sha256(data).hexdigest(), pad=hashlib.sha256(stream).hexdigest())
    record = dict(rom=rom, pad=pad, source=game["source"], original=game, cic=cic,
                  cic_seed=seed, controller_mask=1, rom_sha256=identity["rom"],
                  pad_sha256=identity["pad"], pad_size=len(stream))
    return identity, record


def validate_inputs(fleet: Path, roms: Path, identities: Path | None = None, *,
                    pads: Path | None = None) -> dict:
    """Verify every byte and all historical joins before returning any records."""
    manifest = json.loads(_pinned(fleet / "results_317.json", MANIFEST))
    _check_classifier(_pinned(fleet / "run_fleet.py", CLASSIFIER))
    games = _inventory(manifest["games"])
    pads = pads or fleet.parent / "tas_full_library/inputs"
    if identities is not None:
        _pinned(identities, IDENTITIES)
    observed = []
    records = {}
    for slug, game in games.items():
        identity, records[slug] = _read_game(game, fleet, roms, pads)
        observed.append(identity)
    _unique(observed, "rom")
    encoded = json.dumps(observed, sort_keys=True, indent=2).encode()
    _require(hashlib.sha256(encoded).hexdigest() == IDENTITIES, "ROM or pad inventory differs")
    for slug, game in games.items():
        _require(classify(game) == game["status"], "historical classifier mismatch " + slug)
    wave4, wave5 = _history(records)
    for slug, record in records.items():
        trial = wave5.get(slug)
        config = trial["configuration"] if trial else "baseline"
        previous = trial or wave4.get(slug) or games[slug]
        record.update(wave4=wave4.get(slug), wave5=trial, historical_status=previous["status"],
                      tv=0 if config == "pal-handoff" else 1,
                      eeprom=16 if config == "eeprom16" else 4)
    return records
