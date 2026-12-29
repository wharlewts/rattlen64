"""Flip one instruction per linked variant and one result per profile in memory."""
import importlib
from pathlib import Path
import struct
import zlib

import run
import vibank


def require_rejection(check, *args):
    try:
        check(*args)
    except ValueError:
        return
    raise AssertionError(f"{check} accepted an altered input")


def linked(group, suffix):
    name = group.removeprefix("next_")
    module = importlib.import_module("check_" + ("vibank" if name == "vimid" else name))
    check = module.MID.check_image if name == "vimid" else module.check_image
    path = Path(__file__).resolve().parent / "build" / (group + suffix)
    dis = path.with_suffix(".dis").read_text()
    rom = path.with_suffix(".z64").read_bytes()
    address = check(dis, rom)
    offset = 0x1000 + address - 0x80000400
    if not 0 <= offset <= len(rom) - 4 or offset % 4:
        raise ValueError(f"bad linked kernel address for {group}")
    altered = bytearray(rom)
    altered[offset + 3] ^= 1
    require_rejection(check, dis, bytes(altered))


def regression_output(group):
    control, first, counts = run.GROUPS[group]
    ids = [control, *range(first, first + len(counts) - 1)]
    keys = [(cid, i) for cid, n in zip(ids, counts, strict=True) for i in range(n)]
    n = len(keys)
    nonce = 42
    data = bytearray(struct.pack(">3IQ7I", 0x4E363450, 1, 56 + 40*n, nonce,
                                 0, 8 << 20, n, 0, n + 1, 0, 0))
    for seq, key in enumerate(keys, 1):
        word = run.EXPECTED[key]
        data.extend(struct.pack(">8IQ", seq, *key, 0, word, word, 0, 0, nonce))
    data.extend(b"END!")

    def sealed():
        return bytes(data) + struct.pack(">I", zlib.crc32(data))

    run.decode_block(group, nonce, sealed(), 0)
    # Change the last observed word, preserving the guest expectation and CRC validity.
    data[48 + 40*(n-1) + 23] ^= 1
    require_rejection(run.decode_block, group, nonce, sealed(), 0)


def vi_output(study):
    words = list(vibank.HEADER)
    for _, bank, _ in vibank.ORDER:
        words.extend([(bank << 20) + study.offset, study.phase, study.phase + 2,
                      32768, 2048, 3, 0])
    words.extend([0]*4)
    if vibank.decode_words(words, "default", study)["failures"]:
        raise AssertionError("bad VI positive control")
    words[14] ^= 1
    if not vibank.decode_words(words, "default", study)["failures"]:
        raise AssertionError("VI data error accepted")


if __name__ == "__main__":
    studies = {s.group: s for s in (vibank.EARLY, vibank.MID)}
    groups = sorted(set(run.PLATFORM) | set(studies))
    for group in groups:
        for suffix in ("", "-silent"):
            linked(group, suffix)
        if group in studies:
            vi_output(studies[group])
        else:
            regression_output(group)
    print(f"Rejected {2*len(groups)} altered instructions and {len(groups)} altered outputs")
