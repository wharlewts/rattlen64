"""Offline join of the two platform passes to the host's regression oracle."""
import json
from pathlib import Path
import re
import sys

from inventories import identity, unique
from tools.commercial_sweep import encoded

# run.py and its profiles use sibling imports. Keep those local to the import.
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tests/hw_probes"))
try:
    import run
finally:
    sys.path.pop(0)

MODES = ("default", "pipeline")
COMMAND = ["python3", "-B", "tests/hw_probes/run.py", "--platform", "--runner",
           "tools/nemu64_runner/target/release/nemu64_runner"]
# run.py passes no --no-controller flag. Pif::new connects a neutral pad.
EFFECTIVE_CONTROLLERS = "neutral channel 0, no Pak"
MARKER = b"RATTLEN64_PIPELINE enabled\n"
DONE = re.compile(rb"NEMU64_DONE reason=emux_exit steps=\d+ final_pc=0x[0-9A-F]{16} "
                  rb"status=0x[0-9A-F]{8} cause=0x[0-9A-F]{8} epc=0x[0-9A-F]{16} "
                  rb"vi_intr=\d+ sp_task=\d+ cic_seed=0x[0-9A-F]{2}\n")


def inventory():
    groups = {}
    for group in run.PLATFORM:
        control, first, counts = run.GROUPS[group]
        ids = (control, *range(first, first + len(counts) - 1))
        groups[group] = {(cid, i): run.EXPECTED[cid, i]
                         for cid, n in zip(ids, counts, strict=True) for i in range(n)}
    keys = [key for group in groups.values() for key in group]
    if len(groups) != len(run.PLATFORM) or len(groups) != 55 or len(keys) != 5088 or len(set(keys)) != 5088:
        raise ValueError("incomplete or duplicated platform inventory")
    return groups


def decode(group, nonce, log, pipeline, silent):
    if pipeline:
        if not log.startswith(MARKER):
            raise ValueError("missing platform pipeline marker")
        log = log[len(MARKER):]
    # The native decoder checks session order, checkpoints, CRCs, IDs and words.
    # Reject extraneous lines, including a misplaced or duplicate mode marker.
    body, separator, done = log.rpartition(b"\n\n")
    if not separator or not DONE.fullmatch(done) or not all(
            re.fullmatch(rb"N64[CP] (?:[0-9A-Fa-f]{2}){1,32}", line)
            for line in body.split(b"\n")):
        raise ValueError("invalid platform log framing")
    return run.decode(group, int(nonce, 16), log, silent=silent)


def session(load, entry, group, silent, pipeline, runner, used):
    name = group + ("-silent" if silent else "")
    if type(entry) is not list or len(entry) != 4 or not all(type(x) is str for x in entry):
        raise ValueError(f"invalid platform entry {name}")
    receipt, log, rom, nonce = entry
    if not re.fullmatch("[0-9a-f]{16}", nonce) or nonce in used:
        raise ValueError(f"invalid or repeated platform nonce {name}")
    used.add(nonce)
    steps, records = decode(group, nonce, load(log), pipeline, silent)
    # Preserve the historical profile label even when it says "none".
    receipt_label = "neutral channel 0, no Pak" if group in run.SI_PROFILES else "none"
    expected = dict(profile=name, pipeline=pipeline, nonce=nonce, domain="I_boot",
                    reset="cold", memory_bytes=8 << 20, discovery=False, max_steps=run.LIMIT,
                    controllers=receipt_label,
                    runner_sha256=runner, rom_sha256=rom, steps=steps, records=records)
    if encoded(json.loads(load(receipt), object_pairs_hook=unique)) != encoded(expected):
        raise ValueError(f"platform receipt differs {name}")
    return records


def replay(manifest, runner, load):
    """Load content-addressed objects and reconstruct both passes without executing them."""
    groups = inventory()
    names = {g + suffix for g in groups for suffix in ("", "-silent")}
    if type(manifest) is not dict or set(manifest) != set(MODES) or any(
            type(m) is not dict or set(m) != names for m in manifest.values()):
        raise ValueError("different platform profile inventory")
    used, images, observations = set(), set(), {}
    for group, words in groups.items():
        inputs = {}
        for mode in MODES:
            variants = []
            for silent in (False, True):
                name = group + ("-silent" if silent else "")
                entry = manifest[mode][name]
                variants.append(session(load, entry, group, silent, mode == "pipeline", runner, used))
                rom = entry[2]
                if mode == "default":
                    image = load(rom)
                    if rom in images or len(image) != 0x101000 or image[:4] != bytes.fromhex("80371240"):
                        raise ValueError(f"invalid or repeated platform ROM {name}")
                    images.add(rom)
                    inputs[name] = rom
                elif inputs[name] != rom:
                    raise ValueError(f"platform ROM differs across modes {name}")
            if variants[0] != variants[1]:
                raise ValueError(f"platform observer drift {group}")
            digest = identity(inputs)
            for (key, prediction), record in zip(words.items(), variants[0], strict=True):
                cid, index = key
                if record[1:3] != key or record[4] != prediction:
                    raise ValueError(f"different platform prediction {group} {key}")
                observations[mode, f"{group}-{cid}-{index}"] = digest, prediction, record[5]
    return observations


def verify(expected, actual, load):
    keys = [k for k in actual if k[:2] == ("G2", "platform")]
    runners = {actual[k]["binary_sha256"] for k in keys}
    reports = {actual[k]["evidence_sha256"] for k in keys}
    if len(reports) != 1 or len(runners) != 1:
        raise ValueError("inconsistent platform runner or evidence")
    manifest = json.loads(load(reports.pop()), object_pairs_hook=unique)
    observations = replay(manifest, runners.pop(), load)
    for key in keys:
        _, _, case, mode, oracle = key
        spec, row = expected[key], actual[key]
        argv = COMMAND + (["--pipeline"] if mode == "pipeline" else [])
        if (mode, case) not in observations:
            raise ValueError(f"unknown platform case {key}")
        digest, prediction, observed = observations.pop((mode, case))
        if oracle != "run.EXPECTED" or spec["argv"] != argv or spec["input_sha256"] != digest:
            raise ValueError(f"different platform identity {key}")
        if any(r.get("effective_controllers") != EFFECTIVE_CONTROLLERS for r in (spec, row)):
            raise ValueError(f"different effective controller configuration {key}")
        if (type(spec.get("expected")) is not int or type(row.get("observed")) is not int
                or spec["expected"] != prediction or row["observed"] != observed
                or any({"minimum", "maximum", "expected_sha256", "observed_sha256"} & r.keys()
                       for r in (spec, row))):
            raise ValueError(f"different or mixed platform measurement {key}")
    if observations:
        raise ValueError("incomplete platform observations")
