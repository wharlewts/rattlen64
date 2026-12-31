"""Bind one existing native plan. No seed selection, proof jobs or scoring."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import holdout_records as holdout


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crates", type=Path, required=True)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.crates.resolve() in args.out.resolve().parents:
            raise ValueError("output inside source tree")
        plan = json.loads(args.plan.read_bytes(), object_pairs_hook=holdout.unique)
        source = holdout.mutate.digest(args.crates)
        bound = holdout.encoded(holdout.bind(plan, args.crates, source))
        with args.out.open("xb") as output:
            output.write(bound)
    except (OSError, ValueError, TypeError, KeyError) as exc:
        parser.error(str(exc))
    print(sha256(bound).hexdigest())


if __name__ == "__main__":
    main()
