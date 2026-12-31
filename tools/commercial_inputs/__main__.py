"""Emit path-free C1 input inventory on stdout. No execution or scoring."""

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

from . import CLASSIFIER, IDENTITIES, MANIFEST, WAVE4, WAVE5, validate_inputs


def _receipt(records):
    fields = ("rom_sha256", "pad_sha256", "pad_size", "source", "cic", "cic_seed",
              "tv", "eeprom", "controller_mask", "historical_status")
    cases = {}
    for slug, record in records.items():
        previous = record["wave5"] or record["wave4"]
        cases[slug] = {k: record[k] for k in fields}
        cases[slug]["historical_log_sha256"] = previous["log_sha256"] if previous else None
    return dict(status="inputs verified", manifest_sha256=MANIFEST, classifier_sha256=CLASSIFIER,
                identities_sha256=IDENTITIES, wave4_sha256=WAVE4, wave5_sha256=WAVE5,
                streams=Counter(r["source"] for r in records.values()), cases=cases)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fleet", type=Path, required=True)
    parser.add_argument("--roms", type=Path, required=True)
    parser.add_argument("--identities", type=Path)
    parser.add_argument("--pads", type=Path)
    args = parser.parse_args(argv)
    try:
        records = validate_inputs(**vars(args))
    except (OSError, ValueError) as error:
        reason = type(error).__name__ if isinstance(error, OSError) else str(error)
        print(json.dumps(dict(status="subset or invalid inputs", reason=reason)), file=sys.stderr)
        return 1
    print(json.dumps(_receipt(records), indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
