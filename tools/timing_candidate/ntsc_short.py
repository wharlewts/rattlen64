"""Replay archived COP1/VI identities with an isolated emulator, retaining raw logs locally."""
import argparse
import json
from pathlib import Path
import sys

from ntsc_capture import ROOT, digest

RUNNERS = {
    "baseline": "88fd4079ee99e6062c9123100d91c1bf726d80b97fee046b346466ed1f217f8d",
    "cadence": "35344eb6e39678ebbfe0c1a3ce6af59de0c68719c2ed0c7167ac7438d2412418",
    "contention": "26989b00cf8d956c4543bad7d611dc8360fcc3cda4b0ea635731039bde295eaf",
}


def replay(runner, folder, out, archive, extended):
    import cop1_vi as probe
    group = "next_cop1_vi" + ("_extended" if extended else "")
    ops = probe.OPERATIONS + (probe.EARLY_OUT if extended else ())
    count = 2 * len(ops)
    expected = {(5560, 0): probe.MAGIC, **{(5561, i): 0 for i in range(count)}}
    controls, logs = {}, {}
    with probe.registered(group, expected, count, probe.Checker(extended)):
        for identity in archive["capture_identities"]:
            name = identity["capture"]
            image = name.rsplit("-", 1)[0]
            if image not in (group, group + "-silent"):
                raise ValueError("wrong observer")
            if digest(folder / (image + ".z64")) != identity["rom_sha256"]:
                raise ValueError("short loop ROM mismatch")
            dest = out / name
            dest.mkdir()
            rows = probe.run.run(runner, group, image[len(group):], dest, int(identity["nonce"], 16),
                                 True, folder, warm=True, discovery=True)
            logs[name] = digest(dest / (image + ".log"))
            measures = probe.describe([row[6] for row in rows], ops)
            for op, values in measures.items():
                for arm in ("control_count", "vi_count"):
                    controls[f"{name}/{op}/{arm}"] = values[arm]
    return controls, logs


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("model", choices=RUNNERS)
    for arg in ("runner", "generic", "extended", "out"):
        cli.add_argument(arg, type=Path)
    args = cli.parse_args()
    runner = args.runner.resolve()
    if digest(runner) != RUNNERS[args.model]:
        cli.error("unexpected warm binary")
    sys.path.insert(0, str(ROOT / "tests/hw_probes"))
    archive = json.loads((ROOT / "docs/validation/cop1-vi-console.json").read_bytes())
    args.out.mkdir()
    controls, logs = {}, {}
    for profile, folder in (("generic", args.generic), ("fixture_shaped_extension", args.extended)):
        values, hashes = replay(runner, folder, args.out, archive[profile], profile != "generic")
        controls.update(values)
        logs.update(hashes)
    if len(controls) != 228 or len(logs) != 12 or digest(runner) != RUNNERS[args.model]:
        cli.error("incomplete or inconsistent short replay")
    print(json.dumps(dict(model=args.model, runner_sha256=digest(runner), logs=logs,
                          controls=controls), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
