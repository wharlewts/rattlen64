"""Offline warm Cause observer experiment, registered only inside this CLI."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path

import align_ip2
from audit_pair import require
import campaign
import check_observer
import physical
import repeat_ip2 as original
import run

GROUP = "next_observer"
EXPECTED = {(cid + 60, index): word for (cid, index), word in align_ip2.expected(0).items()}
REFERENCE = Path(__file__).resolve().parents[2] / "docs/validation/hourly-align.json"
REFERENCE_SHA = "840821ba7cfb2a3d5eb0e2aa38fae9c88ed028f2902d7051fdfb879954472c36"
REFERENCE_ROMS = ["ba68495e61d307fc1ca96d8c998389c50c6577d6f736d3101bfd45a52296dd26",
                  "5b4adf058c20f07667be054ac9f39a575acb5d7091a8a49d028a61267468b1bb"]


@contextmanager
def registered():
    with align_ip2.registered():
        saved, platform = physical.cases, run.PLATFORM
        require(GROUP not in run.GROUPS and GROUP not in physical.CHECKS
                and GROUP not in run.CHECKPOINTS and not EXPECTED.keys() & run.EXPECTED.keys(),
                "observer profile collision")

        def cases(group, discovery=False):
            if group != GROUP:
                return saved(group, discovery)
            require(discovery, "observer measurements require discovery")
            rows = saved(group, discovery)
            for row in rows:
                row["replay_cmd"] = 'python3 -B tests/hw_probes/observer_ip2.py model "$RUNNER" "$BUNDLE" --warm'
            return rows

        try:
            run.GROUPS[GROUP] = (2712, 2700, [1] + [10] * 12)
            run.EXPECTED.update(EXPECTED)
            run.CHECKPOINTS[GROUP] = (41,)
            physical.CHECKS[GROUP] = check_observer
            physical.cases = cases
            run.PLATFORM = (*platform, GROUP)
            yield
        finally:
            physical.cases, run.PLATFORM = saved, platform
            del run.GROUPS[GROUP], run.CHECKPOINTS[GROUP], physical.CHECKS[GROUP]
            for key in EXPECTED:
                del run.EXPECTED[key]


def reference(path=REFERENCE):
    raw = path.read_bytes()
    require(sha256(raw).hexdigest() == REFERENCE_SHA, "prior alignment report changed")
    report = json.loads(raw)
    require(report["blocks"]["jump:align0"]["rom_sha256"] == REFERENCE_ROMS, "prior images changed")
    return dict(align_ip2.normalized(report, 0))


def observations(words, shift):
    """Count the raw old bit, even when the run is ineligible due to context."""
    old = {"18": {"ack": 0, "assert": 0}, "19": {"ack": 0, "assert": 0}}
    context, controls, failures = [], [], []
    for key, word in words.items():
        gap, action = original.trial(*key)
        location = [key[0] + shift, key[1]]
        model = original.EXPECTED[key]
        if word != model:
            failures.append(location)
        if not original.context_ok(words, key):
            context.append(location)
        if action >= 2 and gap in (18, 19):
            old[str(gap)][original.ACTIONS_BY_NAME[action]] += int(bool((word ^ model) & original.IP2))
        elif word != model ^ (original.IP2 if gap == 16 else 0):
            controls.append(location)
    return dict(old_by_direction=old, old={gap: sum(counts.values()) for gap, counts in old.items()},
                model_failures=failures, context_failures=context, control_failures=controls,
                valid=not (context or controls))


def evaluate(current, prior, silent, ordinal):
    obs = observations(current, 200)
    baseline = observations(prior, 140)
    require(baseline["valid"], "invalid reference controls or context")
    differences = {gap: n - baseline["old"][gap] for gap, n in obs["old"].items()}
    return dict(silent=silent, ordinal=ordinal, prior_old=baseline["old"], delta=differences, **obs)


def crossings(rows):
    """Only the first matched pair decides which gaps and signs advance."""
    require(len(rows) == 2 and {row["silent"] for row in rows} == {True, False}
            and all(row["ordinal"] == 1 for row in rows), "need one discovery pair")
    return {gap: sign for gap in ("18", "19") for sign in (1, -1)
            if all(row["valid"] and row["delta"][gap] * sign >= 12 for row in rows)}


def score(report):
    require((report["domain"], report["reset"], report["memory_bytes"], report["unique_nonces"])
            == ("I_boot", "warm", 8 << 20, 6), "wrong observer scope")
    block, = report["blocks"].values()
    require(block["group"] == GROUP and len(block["runs"]) == 6, "wrong observer group or count")
    baseline = reference()
    rows = []
    for index, row in enumerate(block["runs"]):
        silent = row["silent"]
        require(type(silent) is bool and (index % 2 == 0 or rows[-1]["silent"] != silent),
                "expected alternating pairs in acquisition order")
        ordinal = index // 2 + 1
        digest = row["digest"]
        words = campaign.restore(GROUP, digest, report["outputs"][digest])
        require(words[2712, 0] == EXPECTED[2712, 0], "bad observer signature")
        current = {(cid - 200, col): word for (cid, col), word in words.items() if cid < 2712}
        rows.append(evaluate(current, baseline[silent, ordinal], silent, ordinal))
        if index == 1:
            advance = crossings(rows)
    for row in rows[2:]:
        row["held_match"] = {gap: row["valid"] and row["delta"][gap] * sign >= 12
                             for gap, sign in advance.items()}
    replicated = {gap: all(row["held_match"][gap] for row in rows[2:]) for gap in advance}
    return dict(reference_sha256=REFERENCE_SHA, prior_rom_sha256=REFERENCE_ROMS, advance=advance,
                replicated=replicated, diagnostic_only=not advance, rows=rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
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
    actions.add_parser("score").add_argument("report", type=Path)
    args = parser.parse_args()
    with registered():
        if args.action == "build":
            physical.build_pair(GROUP, args.reference.resolve(), args.license, args.bundle.resolve(), True)
            return
        if args.action == "model":
            print(json.dumps(align_ip2.model(args, GROUP), indent=2))
            return
        if args.action == "score":
            print(json.dumps(score(json.loads(args.report.read_bytes())), indent=2))
            return
        report = campaign.collect(dict(block=GROUP, group=GROUP, bundle=args.bundle, capture=path)
                                  for path in args.captures)
        report["scores"] = score(report)
        print(json.dumps(report, indent=2))
        raise SystemExit(int(any(report["outputs"].values())))


if __name__ == "__main__":
    main()
