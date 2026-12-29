"""Standalone VI mode diagnostic, using the existing offline VI transport."""
from argparse import ArgumentParser
from contextlib import contextmanager
import json
from pathlib import Path

import check_vidark
import physical
import vibank_study as bank
from vidark import DARK, contrast, decode_words


@contextmanager
def registered():
    """Scope the alternate image checker, measurements and schema to this CLI."""
    with bank.registered(DARK):
        original, decode, score = physical.cases, bank.decode_words, bank.contrast

        def cases(group, discovery=False):
            rows = original(group, discovery)
            if group == DARK.group:
                for row in rows:
                    row["replay_cmd"] = 'python3 -B tests/hw_probes/vidark_study.py model "$RUNNER" "$BUNDLE" --warm'
            return rows

        try:
            physical.CHECKS[DARK.group] = check_vidark
            physical.cases = cases
            bank.decode_words, bank.contrast = decode_words, contrast
            yield
        finally:
            physical.cases, bank.decode_words, bank.contrast = original, decode, score


def main():
    parser = ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    build.add_argument("reference", type=Path)
    build.add_argument("license", type=Path)
    build.add_argument("bundle", type=Path)
    replay = sub.add_parser("model")
    replay.add_argument("runner", type=Path)
    replay.add_argument("bundle", type=Path)
    replay.add_argument("--warm", action="store_true")
    replay.add_argument("--repeat", type=int, default=1, choices=range(1, 11))
    capture = sub.add_parser("audit")
    capture.add_argument("bundle", type=Path)
    capture.add_argument("reset", choices=["warm", "cold"])
    capture.add_argument("captures", type=Path, nargs=6)
    args = parser.parse_args()
    with registered():
        if args.action == "build":
            physical.build_pair(DARK.group, args.reference.resolve(), args.license, args.bundle.resolve(), True)
            return
        report, failed = bank.model(args, DARK) if args.action == "model" else bank.hardware(args, DARK)
    print(json.dumps(report, indent=2))
    raise SystemExit(int(failed))


if __name__ == "__main__":
    main()
