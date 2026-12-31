"""Compare complete private logs with the observed SHA-256 receipts."""
from hashlib import file_digest, sha256
import json
from pathlib import Path
import sys

from tools.sp_progress.run import CASES, digest, encoded, require
from tools.sp_progress.sensitivity import WINDOWS
from tools.sp_progress import scheduler, witness

PAIRED = "191d71d968b2cde6dd17c13d771bdab08eca45954d12203ec4ada947cd075d17"
SUMMARY = "a1b4bb3bedd84c134408a8f6fb9ff4b920ba148860c8222563e0f34e14e0c2db"


REVIEW_SUMMARY = "b95c7e07b06810489f486c063ffe62588956d61bae47bb0617e48118e7ada1e1"
REVIEW_PAIRED = "ae0fd946767ce84603fcaede3eda15772fb3bddbb9953482074869b05d64ef42"


def pairs_digest(root):
    hashes = {}
    for folder, cases in (("primary", CASES[:6]), ("pairs", CASES[6:])):
        freeze = root / folder / "freeze.json"
        hashes[f"{folder}/freeze.json"] = digest(freeze)
        for slug in cases:
            for cycles in WINDOWS:
                for mode in ("now", "defer"):
                    name = f"{folder}/{slug}.{cycles}.{mode}"
                    for extension in ("log", "json", "c1"):
                        key = f"{name}.{extension}"
                        with (root / key).open("rb") as stream:
                            hashes[key] = file_digest(stream, "sha256").hexdigest()
                    result = json.loads((root / f"{name}.json").read_bytes())
                    require(result["raw"] == hashes[f"{name}.log"], "changed paired log")
    return sha256(encoded(hashes)).hexdigest()


def check(root):
    summary = root / "summary.json"
    expected = {SUMMARY: PAIRED, REVIEW_SUMMARY: REVIEW_PAIRED}.get(digest(summary))
    require(expected is not None, "changed ordinary summary")
    data = json.loads(summary.read_bytes())
    require(digest(root / "result/freeze.json") == data["freeze"], "changed protocol")
    for name, row in data["runs"].items():
        require(digest(root / "result" / name) == row["raw"], "changed task trace")
    require(pairs_digest(root) == expected, "paired receipts changed")
    print("paired", expected)
    witness.check(root / "result")
    scheduler.check(root / "primary")


if __name__ == "__main__":
    check(Path(sys.argv[1]))
