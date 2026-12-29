"""Offline warm SP margin experiment, registered only inside this CLI."""
import argparse
from contextlib import contextmanager
import json
from pathlib import Path

import align_ip2
from audit_pair import require
import campaign
import check_margin
import physical
import repeat_ip2 as original
import run

GROUP = "next_margin"
EXPECTED = {(cid + 280, col): word for (cid, col), word in original.EXPECTED.items()}


@contextmanager
def registered():
    saved, platform = physical.cases, run.PLATFORM
    require(GROUP not in run.GROUPS and GROUP not in physical.CHECKS
            and GROUP not in run.CHECKPOINTS and not EXPECTED.keys() & run.EXPECTED.keys(),
            "margin profile collision")

    def cases(group, discovery=False):
        if group != GROUP:
            return saved(group, discovery)
        require(discovery, "margin measurements require discovery")
        rows = saved(group, discovery)
        for row in rows:
            row["replay_cmd"] = 'python3 -B tests/hw_probes/margin_ip2.py model "$RUNNER" "$BUNDLE" --warm'
        return rows

    try:
        run.GROUPS[GROUP] = (2792, 2780, [1] + [10] * 12)
        run.EXPECTED.update(EXPECTED)
        run.CHECKPOINTS[GROUP] = (41,)
        physical.CHECKS[GROUP] = check_margin
        physical.cases = cases
        run.PLATFORM = (*platform, GROUP)
        yield
    finally:
        physical.cases, run.PLATFORM = saved, platform
        del run.GROUPS[GROUP], run.CHECKPOINTS[GROUP], physical.CHECKS[GROUP]
        for key in EXPECTED:
            del run.EXPECTED[key]


def trial(cid, col):
    gap, action = original.trial(cid - 280, col)
    if action >= 2 and gap in (18, 19):
        gap = 17 if gap == 18 else 20
    return gap, action


def prediction(cid, col):
    gap, _ = trial(cid, col)
    return EXPECTED[cid, col] ^ (original.IP2 if gap in (16, 17) else 0)


def cycle(words, run_index, index):
    first = 2780 + 4 * index
    split = "held" if (run_index + index) % 2 else "primary"
    valid = dict.fromkeys("ABCD", 0)
    wrong, controls, context, errors = [], [], [], []
    for cid in range(first, first + 4):
        for col, tag in enumerate(original.BLOCKS[cid - first]):
            key = cid, col
            word = words[key]
            predicted = prediction(*key)
            if word != EXPECTED[key]:
                errors.append([cid, col])
            bad_context = bool((word ^ predicted) & ~original.IP2)
            if bad_context:
                context.append([cid, col])
            if tag == "-":
                if word != predicted:
                    controls.append([cid, col])
            elif not bad_context:
                valid[tag] += 1
                if word != predicted:
                    gap, action = trial(cid, col)
                    wrong.append(dict(case=cid, index=col, tag=tag, gap=gap,
                                      action=original.ACTIONS_BY_NAME[action],
                                      predicted=predicted, hardware=word))
    return dict(cycle=index, split=split, valid=valid, counterexamples=wrong,
                control_failures=controls, context_failures=context, model_failures=errors)


def summary(cycles):
    by_tag = {tag: sum(c["valid"][tag] for c in cycles) for tag in "ABCD"}
    counts = {label: sum(len(c[label]) for c in cycles)
              for label in ("counterexamples", "context_failures", "control_failures", "model_failures")}
    verdict = "no counterexample observed"
    if counts["control_failures"] or counts["context_failures"]:
        verdict = "incomplete"
    if counts["counterexamples"]:
        verdict = "rejected"
    return dict(verdict=verdict, valid=by_tag, cycles=len(cycles), **counts)


def score(report):
    require((report["domain"], report["reset"], report["memory_bytes"], report["unique_nonces"])
            == ("I_boot", "warm", 8 << 20, 6), "wrong margin scope")
    block, = report["blocks"].values()
    require(block["group"] == GROUP and len(block["runs"]) == 6, "wrong margin group or count")
    rows = []
    for i, run_info in enumerate(block["runs"]):
        silent = run_info["silent"]
        require(type(silent) is bool and (i % 2 == 0 or rows[-1]["silent"] != silent),
                "expected normal/silent pairs in acquisition order")
        digest = run_info["digest"]
        words = campaign.restore(GROUP, digest, report["outputs"][digest])
        require(words[2792, 0] == EXPECTED[2792, 0], "bad margin signature")
        cycles = [cycle(words, i, index) for index in range(3)]
        rows.append(dict(run=i + 1, silent=silent, digest=digest, cycles=cycles))
    all_cycles = [c for row in rows for c in row["cycles"]]
    return dict(rows=rows, total=summary(all_cycles),
                primary=summary([c for c in all_cycles if c["split"] == "primary"]),
                held=summary([c for c in all_cycles if c["split"] == "held"]))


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
