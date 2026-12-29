"""Standalone fixed-PC IP2 crossover. This offline adapter has no console I/O."""
import argparse
from contextlib import contextmanager
import csv
import json
from pathlib import Path
import secrets
import sys
import tempfile

import audit_pair
from audit_pair import require
import campaign
from check_align import Checker
import physical
import repeat_ip2 as original
import run
from swap_ip2 import source

GROUPS = tuple(f"next_align{pad}" for pad in range(3))


def expected(pad):
    return {(cid + 140 + 20 * pad, index): (0x414c4e30 + pad if cid == 2512 else word)
            for (cid, index), word in original.EXPECTED.items()}


@contextmanager
def registered():
    """Keep the standalone images out of ordinary regression totals."""
    saved, platform = physical.cases, run.PLATFORM

    def cases(group, discovery=False):
        if group not in GROUPS:
            return saved(group, discovery)
        require(discovery, "alignment measurements require discovery mode")
        rows = saved(group, discovery)
        cmd = f'python3 -B tests/hw_probes/align_ip2.py {GROUPS.index(group)} model "$RUNNER" "$BUNDLE" --warm'
        for row in rows:
            row.update(replay_cmd=cmd)
        return rows

    for pad, group in enumerate(GROUPS):
        require(group not in run.GROUPS and group not in physical.CHECKS
                and group not in run.CHECKPOINTS and not expected(pad).keys() & run.EXPECTED.keys(),
                "alignment profile collision")
    try:
        for pad, group in enumerate(GROUPS):
            first = 2640 + 20 * pad
            run.GROUPS[group] = (first + 12, first, [1] + [10] * 12)
            run.EXPECTED.update(expected(pad))
            run.CHECKPOINTS[group] = (41,)
            physical.CHECKS[group] = Checker(pad)
        physical.cases = cases
        run.PLATFORM = (*platform, *GROUPS)
        yield
    finally:
        physical.cases, run.PLATFORM = saved, platform
        for pad, group in enumerate(GROUPS):
            del run.GROUPS[group], run.CHECKPOINTS[group], physical.CHECKS[group]
            for key in expected(pad):
                del run.EXPECTED[key]


def model(args, group):
    out = Path(tempfile.mkdtemp(prefix="align-"))
    print(f"Evidence directory {out}", file=sys.stderr, flush=True)
    path = args.bundle / "bundle_manifest.json"
    info = audit_pair.read(path) if path.exists() else None
    require(not args.warm or info is not None, "warm replay requires discovery bundle")
    if info is not None:
        require(info["discovery"] is True, "expected discovery bundle")
    used, report = {0}, []
    for pipeline in (False, True):
        folder = out / ("pipeline" if pipeline else "default")
        folder.mkdir()
        for suffix in ("", "-silent"):
            name = group + suffix
            rom = (args.bundle / (name + ".z64")).read_bytes()
            if info is not None:
                audit_pair.validate_rom(rom, info["profiles"][name], group)
            else:
                dis = (args.bundle / (name + ".dis")).read_text()
                physical.CHECKS[group].check_image(dis, rom)
            nonce = secrets.randbits(64)
            while nonce in used:
                nonce = secrets.randbits(64)
            used.add(nonce)
            run.run(args.runner.resolve(), group, suffix, folder, nonce, pipeline,
                    args.bundle, args.warm, info is not None)
            meta = audit_pair.read(folder / (name + ".json"))
            meta["records"] = len(meta["records"])
            report.append(meta)
    return report


def normalized(report, pad):
    """Validate the compact capture deltas and retain individual reset order."""
    group = GROUPS[pad]
    block, = [b for b in report["blocks"].values() if b["group"] == group]
    order = {False: 0, True: 0}
    for row in block["runs"]:
        silent = row["silent"]
        require(type(silent) is bool, "bad observer variant")
        order[silent] += 1
        digest = row["digest"]
        words = campaign.restore(group, digest, report["outputs"][digest])
        require(words[2652 + 20 * pad, 0] == 0x414c4e30 + pad, "bad alignment signature")
        yield (silent, order[silent]), {(cid - 140 - 20 * pad, col): value
                                        for (cid, col), value in words.items() if cid < 2652 + 20 * pad}
    require(order == {False: 3, True: 3}, "need three resets of each observer variant")


def describe(words, pad):
    result = {}
    for tag in (*original.TARGETS, "-"):
        subset = [key for key in words if original.BLOCKS[(key[0]-2500) % 4][key[1]] == tag]
        changes = [[cid + 140 + pad * 20, col] for cid, col in subset
                   if words[cid, col] != original.EXPECTED[cid, col]]
        context = [[cid + 140 + pad * 20, col] for cid, col in subset
                   if not original.context_ok(words, (cid, col))]
        result[tag] = dict(count=len(subset), model_failures=changes, context_failures=context)
    return result


def comparison(previous, current, pad):
    """Predict g19 in this image from the previous image, holding direction fixed."""
    result = dict(by_gap=[], by_target=[], invalid_gap=[], invalid_target=[],
                  context_failures=[], gap_only=[], target_only=[], both=[], neither=[],
                  gap18_changes=[])
    for key, word in current.items():
        cid, col = key
        gap, action = original.trial(cid, col)
        if action < 2 or gap not in (18, 19):
            continue
        location = [cid + 140 + 20 * pad, col]
        if gap == 18:
            if previous[key] != word:
                result["gap18_changes"].append(location)
            continue
        partner = cid, source((cid - 2500) % 4, col)
        good = original.context_ok(current, key)
        if not good:
            result["context_failures"].append(location)
        for label, src in (("gap", key), ("target", partner)):
            if not original.context_ok(previous, src):
                result["invalid_" + label].append(location)
                good = False
            elif previous[src] != word:
                result["by_" + label].append(location)
        if good:
            matches = (previous[key] == word, previous[partner] == word)
            bucket = ("neither", "target_only", "gap_only", "both")[2 * matches[0] + matches[1]]
            result[bucket].append(location)
    return dict(counts={k: len(v) for k, v in result.items()}, locations=result)


def score(report, pads):
    require((report["domain"], report["reset"], report["memory_bytes"]) == ("I_boot", "warm", 8 << 20)
            and report["unique_nonces"] == 6 * len(pads) and len(report["blocks"]) == len(pads),
            "wrong capture scope")
    require(len({(b["capture_commit"], b["capture_diff"]) for b in report["blocks"].values()}) == 1,
            "mixed images from different source snapshots")
    measurements = {pad: dict(normalized(report, pad)) for pad in pads}
    rows = []
    for pad, runs in measurements.items():
        for key, words in runs.items():
            row = dict(pad=pad, silent=key[0], ordinal=key[1], measurements=describe(words, pad))
            if pad - 1 in measurements:
                row["comparison"] = comparison(measurements[pad-1][key], words, pad)
            rows.append(row)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="pad", required=True)
    for pad in range(3):
        actions = sub.add_parser(str(pad)).add_subparsers(dest="action", required=True)
        build = actions.add_parser("build")
        for key in ("reference", "license", "bundle"):
            build.add_argument(key, type=Path)
        replay = actions.add_parser("model")
        replay.add_argument("runner", type=Path)
        replay.add_argument("bundle", type=Path)
        replay.add_argument("--warm", action="store_true")
        audit = actions.add_parser("audit")
        audit.add_argument("bundle", type=Path)
        audit.add_argument("reset", choices=["warm"])
        audit.add_argument("captures", nargs=6, type=Path)
    sub.add_parser("compare").add_argument("inventory", type=Path)
    args = parser.parse_args()
    with registered():
        if args.pad == "compare":
            with args.inventory.open(newline="") as stream:
                report = campaign.collect(csv.DictReader(stream))
            pads = range(3)
        else:
            pad = int(args.pad)
            group = GROUPS[pad]
            if args.action == "build":
                physical.build_pair(group, args.reference.resolve(), args.license, args.bundle.resolve(), True)
                return
            if args.action == "model":
                print(json.dumps(model(args, group), indent=2))
                return
            report = campaign.collect(dict(block=group, group=group, bundle=args.bundle, capture=path)
                                      for path in args.captures)
            pads = [pad]
        report["scores"] = score(report, pads)
        print(json.dumps(report, indent=2))
        raise SystemExit(int(any(report["outputs"].values())))


if __name__ == "__main__":
    main()
