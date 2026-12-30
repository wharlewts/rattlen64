#!/usr/bin/env python3
"""Wave 4 discovery profiles and hashes of the archived hardware kernels."""

import argparse
import csv
import hashlib
from pathlib import Path


GROUPS = {
    "next_tiebreak3": (4699, 4600, [1, 16, 8, 12, 8]),
    "next_tiebreak4": (4799, 4700, [1, 10, 8, 8, 8, 6, 10, 8, 8, 8, 8, 8, 8]),
    "next_tiebreak5": (4899, 4800, [1, 10, 10, 10, 10, 8, 8, 12, 8, 16]),
    "next_tiebreak6": (5099, 5000, [1, 10, 10, 8, 8, 12, 8, 10, 8, 10, 10, 6]),
    "next_tiebreak7": (5199, 5100, [1, 10, 8, 10, 8, 8, 12, 10, 8]),
    "next_tiebreak8": (5299, 5200, [1, 12, 10, 12, 14, 8]),
    "next_timing_cal": (4999, 4900, [1, 12, 10, 10, 10, 10, 8, 8, 8, 8]),
}

CHECKPOINTS = {
    "next_tiebreak3": (25,),
    "next_tiebreak4": (41,),
    "next_tiebreak5": (41,),
    "next_tiebreak6": (49,),
    "next_tiebreak7": (37,),
    "next_tiebreak8": (23,),
    "next_timing_cal": (43,),
}

# ROM offsets refer to the emulator images produced by mkz64.py.
KERNELS = {
    "next_tiebreak3": (0x1290, 3264,
                      "6014ee9a10190a92d506ab66205dda19d86c5039a134b7cf7f07d389ae5af926"),
    "next_tiebreak4": (0x1290, 7820,
                      "75458225949700593bfd8b7e4c29fb9ad29e88b70bd35761bd78ea086967ffa8"),
    "next_tiebreak5": (0x1290, 7816,
                      "dd8769c2e07bffe2190690bcbd95b68415bd0f704f735108299c239e01627faf"),
    "next_tiebreak6": (0x1290, 12296,
                      "fb5649bc403006b405514f92c76b1a52c25263f927c21c34dd6dee565b7827e2"),
    "next_tiebreak7": (0x1290, 4784,
                      "559c32d9d42809eff37096a1d38ebac97c2088599244bd2e62cbac1d6b347042"),
    "next_tiebreak8": (0x1290, 4544,
                      "735277cf14597a8feacdcbd1f7e24f84ff6cc82c5bf5c9ee69b4499eb5a9fe9b"),
    "next_timing_cal": (0x12a0, 11696,
                       "90bda9b473670d6c15bd59ca93fd961863e9d93812d5c93361cc34ccdb36926e"),
}


def predictions(group):
    archive = Path(__file__).resolve().parents[2] / "docs/validation/wave4-silicon-observations.csv"
    with archive.open(newline="") as capture:
        return {
            (int(row["case_id"]), int(row["index"])): int(row["guest_prediction_hex"], 16)
            for row in csv.DictReader(capture)
            if row["profile"] == group
        }


def verify_images(images):
    for group, (offset, length, expected) in KERNELS.items():
        for suffix in ("", "-silent"):
            image = images / (group + suffix + ".z64")
            data = image.read_bytes()[offset:offset + length]
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"{image.name} differs from the archived hardware kernel")
        print(f"{group} verified {length // 4} linked machine words in both images")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("images", type=Path)
    verify_images(parser.parse_args().images)
