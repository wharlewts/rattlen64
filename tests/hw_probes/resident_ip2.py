"""Shared offline registration and scoring for fixed-PC SP visibility panels."""
import argparse
from contextlib import contextmanager
import csv
import json
from pathlib import Path

import align_ip2
from audit_pair import require
import campaign
import physical
import repeat_ip2 as original
import run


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


class Panel:
    def __init__(self, name, first, gaps, old, checker):
        self.name = name
        self.group = "next_" + name
        self.first = first
        self.gaps = gaps
        self.old = old
        self.checker = checker
        self.expected = {(cid - 2500 + first, col): word for (cid, col), word in original.EXPECTED.items()}

    @contextmanager
    def registered(self):
        saved, platform = physical.cases, run.PLATFORM
        require(self.group not in run.GROUPS and self.group not in physical.CHECKS
                and self.group not in run.CHECKPOINTS and not self.expected.keys() & run.EXPECTED.keys(),
                f"{self.group} profile collision")

        def cases(group, discovery=False):
            if group != self.group:
                return saved(group, discovery)
            require(discovery, f"{self.group} measurements require discovery")
            rows = saved(group, discovery)
            for row in rows:
                row["replay_cmd"] = f'python3 -B tests/hw_probes/{self.name}_ip2.py model "$RUNNER" "$BUNDLE" --warm'
            return rows

        try:
            run.GROUPS[self.group] = (self.first + 12, self.first, [1] + [10] * 12)
            run.EXPECTED.update(self.expected)
            run.CHECKPOINTS[self.group] = (41,)
            physical.CHECKS[self.group] = self.checker
            physical.cases = cases
            run.PLATFORM = (*platform, self.group)
            yield
        finally:
            physical.cases, run.PLATFORM = saved, platform
            del run.GROUPS[self.group], run.CHECKPOINTS[self.group], physical.CHECKS[self.group]
            for key in self.expected:
                del run.EXPECTED[key]

    def trial(self, cid, col):
        gap, action = original.trial(cid - self.first + 2500, col)
        if action >= 2 and gap in (18, 19):
            gap = self.gaps[gap - 18]
        return gap, action

    def prediction(self, cid, col):
        gap, _ = self.trial(cid, col)
        return self.expected[cid, col] ^ (original.IP2 if gap in self.old else 0)

    def cycle(self, words, run_index, index):
        first = self.first + 4 * index
        split = "held" if (run_index + index) % 2 else "primary"
        valid = dict.fromkeys("ABCD", 0)
        wrong, controls, context, errors = [], [], [], []
        for cid in range(first, first + 4):
            for col, tag in enumerate(original.BLOCKS[cid - first]):
                key = cid, col
                word = words[key]
                predicted = self.prediction(*key)
                if word != self.expected[key]:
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
                        gap, action = self.trial(cid, col)
                        wrong.append(dict(case=cid, index=col, tag=tag, gap=gap,
                                          action=original.ACTIONS_BY_NAME[action],
                                          predicted=predicted, hardware=word))
        return dict(cycle=index, split=split, valid=valid, counterexamples=wrong,
                    control_failures=controls, context_failures=context, model_failures=errors)

    def score(self, report):
        require((report["domain"], report["reset"], report["memory_bytes"], report["unique_nonces"])
                == ("I_boot", "warm", 8 << 20, 6), "wrong resident scope")
        block, = report["blocks"].values()
        return self.score_block(block, report["outputs"])

    def score_block(self, block, outputs):
        require(block["group"] == self.group and len(block["runs"]) == 6, "wrong resident group or count")
        rows = []
        for i, run_info in enumerate(block["runs"]):
            silent = run_info["silent"]
            require(type(silent) is bool and (i % 2 == 0 or rows[-1]["silent"] != silent),
                    "expected normal/silent pairs in acquisition order")
            digest = run_info["digest"]
            words = campaign.restore(self.group, digest, outputs[digest])
            require(words[self.first + 12, 0] == self.expected[self.first + 12, 0], "bad resident signature")
            cycles = [self.cycle(words, i, index) for index in range(3)]
            rows.append(dict(run=i + 1, silent=silent, digest=digest, cycles=cycles))
        all_cycles = [c for row in rows for c in row["cycles"]]
        return dict(rows=rows, total=summary(all_cycles),
                    primary=summary([c for c in all_cycles if c["split"] == "primary"]),
                    held=summary([c for c in all_cycles if c["split"] == "held"]))


def cli(panel, description, compare=None):
    parser = argparse.ArgumentParser(description=description)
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
    if compare:
        actions.add_parser("compare").add_argument("inventory", type=Path)
    args = parser.parse_args()
    score = compare or panel.score
    group = panel.group
    with panel.registered():
        if args.action == "build":
            physical.build_pair(group, args.reference.resolve(), args.license, args.bundle.resolve(), True)
            return
        if args.action == "model":
            print(json.dumps(align_ip2.model(args, group), indent=2))
            return
        if args.action == "score":
            print(json.dumps(score(json.loads(args.report.read_bytes())), indent=2))
            return
        if args.action == "compare":
            with args.inventory.open(newline="") as stream:
                records = list(csv.DictReader(stream))
            require(len(records) == 12 and len({r["block"] for r in records}) == 2
                    and all(r["block"] == records[(i // 6) * 6]["block"] for i, r in enumerate(records)),
                    "expected two consecutive blocks of six resets")
            report = campaign.collect(records)
        else:
            report = campaign.collect(dict(block=group, group=group, bundle=args.bundle, capture=path)
                                      for path in args.captures)
        report["scores"] = score(report)
        print(json.dumps(report, indent=2))
        raise SystemExit(int(any(report["outputs"].values())))
