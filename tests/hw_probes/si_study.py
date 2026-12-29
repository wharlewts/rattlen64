"""Separate accessory detection from retained SI state on warm discovery images."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
import secrets
import tempfile

from run import run


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    parser.add_argument("images", type=Path)
    args = parser.parse_args()
    root = Path(tempfile.mkdtemp(prefix="si-study-", dir="."))
    print(root)

    def trial(config):
        fixture, pipeline, suffix = config
        out = root / f"{fixture}-{int(pipeline)}{suffix}"
        out.mkdir()
        rows = run(args.runner.resolve(), "next_si", suffix, out, secrets.randbits(64) or 1,
                   pipeline, args.images, True, True, fixture)
        return sha256(b"".join(row[6].to_bytes(4, "big") for row in rows)).hexdigest()

    with ThreadPoolExecutor(max_workers=4) as pool:
        for fixture in (None, "pak", "sticky", "both"):
            hashes = set(pool.map(trial, [(fixture, p, s) for p in (False, True) for s in ("", "-silent")]))
            if len(hashes) != 1:
                raise ValueError("SI variant drift")
            print(fixture, hashes.pop())


if __name__ == "__main__":
    main()
