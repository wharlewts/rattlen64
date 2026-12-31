#!/usr/bin/env python3
"""Index staged GitHub JSONL and Google Code issue-summary pages into CSV."""

import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path


N64 = re.compile(r"\bn(?:intendo\s*)?64(?:dd)?\b|\b(?:mupen64plus|parallel-n64|ultra64)\b", re.I)
SEARCHED = {"Hexagon/hemulator", "TASEmulators/BizHawk", "mamedev/mame"}


def github_reports(path, source):
    unique = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        issue = json.loads(line)
        if "pull_request" in issue or ("number" not in issue and "message" in issue):
            continue
        labels = [label["name"] for label in issue.get("labels", [])]
        if source == "ares-emulator/ares":
            context = issue["title"] + " " + (issue.get("body") or "")
            if "core-n64" not in labels and not N64.search(context):
                continue
        unique[issue["number"]] = (
            issue["number"], issue["state"], issue.get("updated_at", ""),
            issue["title"], issue["html_url"], "|".join(labels),
        )
    return unique


def archive_reports(paths, project):
    pages = [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    expected = set(range(1, pages[0]["totalPages"] + 1))
    if {page["pageNumber"] for page in pages} != expected:
        raise ValueError(f"Incomplete Google Code archive for {project}")
    return {
        issue["id"]: (
            issue["id"], issue["status"], "", issue["summary"],
            f"https://code.google.com/archive/p/{project}/issues/{issue['id']}",
            "|".join(issue.get("labels") or []),
        )
        for page in pages for issue in page["issues"]
    }


def spreadsheet_literal(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_rows(path, heading, rows):
    with path.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(heading)
        writer.writerows(tuple(map(spreadsheet_literal, row)) for row in rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("staging", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    indexed = []
    sources = []
    for path in sorted(args.staging.glob("*.jsonl"), key=lambda path: path.name.casefold()):
        source = path.stem.replace("_", "/", 1)
        reports = github_reports(path, source)
        error_path = path.with_suffix(".err")
        error = error_path.read_text(encoding="utf-8").splitlines()[:1] if error_path.exists() else []
        mode = "all_states"
        if source in SEARCHED:
            mode = "keyword_search"
        if source == "ares-emulator/ares":
            mode = "all_states_n64_filter"
        sources.append((source, mode, len(reports), error[0] if error else "",
                        f"https://github.com/{source}/issues"))
        indexed.extend((source, *reports[number]) for number in sorted(reports))

    archives = defaultdict(list)
    for path in sorted(args.staging.glob("google-*.page")):
        project = path.stem.removeprefix("google-").rsplit("-", 1)[0]
        archives[project].append(path)
    for project, paths in sorted(archives.items()):
        source = f"google-code/{project}"
        reports = archive_reports(paths, project)
        sources.append((source, "archive_all_pages", len(reports), "",
                        f"https://code.google.com/archive/p/{project}/issues"))
        indexed.extend((source, *reports[number]) for number in sorted(reports))

    args.output.mkdir(parents=True, exist_ok=True)
    write_rows(args.output / "emulator-issue-index.csv",
               ("source", "number", "state", "updated_at", "title", "url", "labels"), indexed)
    write_rows(args.output / "emulator-issue-sources.csv",
               ("source", "collection", "indexed", "api_error", "url"), sources)


if __name__ == "__main__":
    main()
