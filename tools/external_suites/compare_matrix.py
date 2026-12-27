"""Compare failure occurrences in two archived runs and a pinned pipeline run.

Names and arguments can repeat. Keep their multiplicity and compare each
image separately. A matching label is evidence about log output only.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from run_external_suites import systemtest_counts
from systemtest_matrix import GROUPS, IMAGES, outcome


def occurrences(log):
    return Counter(re.findall(r"^(Test '.+?'(?: with unknown arguments)?) failed(?: with exception)?:", log, re.M))


def archive(folder, name):
    text = (folder / f"{name}.log").read_text()
    _, limit, totals, sha = IMAGES[name]
    counts = systemtest_counts(text)
    done = re.findall(r"^NEMU64_DONE reason=emux_exit steps=(\d+) ", text, re.M)
    failures = occurrences(text)
    if (re.findall(r"^HWDIFF_INPUT_SHA256=(\S+)$", text, re.M) != [sha]
            or re.findall(r"^HWDIFF_RUNNER_EXIT=(\S+)$", text, re.M) != ["0"]
            or len(done) != 1 or not 0 < int(done[0]) <= limit
            or {k: v["total"] for k, v in counts.items()} != totals
            or sum(failures.values()) != sum(v["failed"] for v in counts.values())):
        raise ValueError(f"inconsistent archived run for {name} in {folder}")
    return failures


def changes(old, experiment, current):
    introduced = experiment - old
    return dict(original=sum(old.values()), experiment=sum(experiment.values()),
                introduced=sum(introduced.values()), still_introduced=sum((introduced & (current - old)).values()),
                resolved=sum((old - current).values()), remaining=sum((current & old).values()),
                new=sum((current - old).values()), current=sum(current.values()))


def compare(baseline, experiment, current):
    summary = json.loads((current / "summary.json").read_text())
    results = {}
    for name in GROUPS["historical"]:
        item = summary["results"][name]
        log = (current / f"{name}.log").read_text()
        _, limit, _, sha = IMAGES[name]
        expected = dict(rom_sha256=sha, max_steps=limit, **outcome(name, log))
        if item != expected or not summary["pipeline"]:
            raise ValueError(f"mismatched pipeline report for {name}")
        results[name] = changes(archive(baseline, name), archive(experiment, name), occurrences(log))
    results["total"] = {key: sum(row[key] for row in results.values())
                        for key in next(iter(results.values()))}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "experiment", "current"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    rows = compare(args.baseline, args.experiment, args.current)
    print(json.dumps(rows, indent=2))
    raise SystemExit(int(rows["total"]["current"] != 0))
