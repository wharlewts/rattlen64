"""Cross-check every emitted CRC-5 and validity bit with polynomial division."""
import csv
import hashlib
import json
from pathlib import Path
import sys


def remainder(word):
    # x^5 + x^4 + x^2 + 1, including its leading coefficient.
    while word.bit_length() > 5:
        word ^= 0x35 << (word.bit_length() - 6)
    return word


def audit(path):
    valid = 0
    low = 0
    per_block = [0] * 2048
    with path.open(newline="") as stream:
        for address, row in zip(range(65536), csv.reader(stream, strict=True), strict=True):
            key, crc, ok = map(int, row)
            reference = remainder(address & 0xFFE0)
            if (key, crc, ok) != (address, reference, int(remainder(address) == 0)):
                raise ValueError(f"word {address:#06x}: got {row}, expected CRC {reference:#04x}")
            valid += ok
            low += ok if address < 32768 else 0
            per_block[address >> 5] += ok
    if per_block != [1] * 2048:
        raise ValueError("expected exactly one accepted check per block")
    return dict(wire_words=65536, accepted=valid, rejected=65536-valid,
                low_half_accepted=low, high_half_accepted=valid-low,
                one_code_per_block=True, sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1])), sort_keys=True))
