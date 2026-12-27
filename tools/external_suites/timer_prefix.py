"""Replay the five Count write prefixes on the two emulator paths."""

import argparse
import hashlib
import json
import re
import secrets
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

LIMIT = 50_000_000
IMAGES = {
    "k0/next_order-silent.z64": "bc5797d7bf058c4e39a430fec0df8fec18b97a6b92b403a58e3f12bb5b348139",
    "k0/next_order.z64": "a3eb31d3f0460eb8ce8d706d40f68caa8fe3f7ee40096a0f9ff079ca2123c860",
    "k1/next_order-silent.z64": "18a8acf09cd1b7b23311b1055b36dccd878e797e34d179b6e77a33d9d8e9519f",
    "k1/next_order.z64": "9116b84b3ad8981ee6b106bbc8d32ba1b42d8a9d92e3cf4f8b6f830795c54b52",
    "k2/next_order-silent.z64": "9e4e7100059f03531a57eb42192a25258570a85a00b1619cded2057e2b6a7d08",
    "k2/next_order.z64": "b7a0eff292ad8c0dcb46b7ac678b27ebe14cade952b29f10a81a4a7e54cfaa5d",
    "k3/next_order-silent.z64": "8ec74a1381d14d79f8adcfae70972314eef142b904f7db6ef665623980be68ed",
    "k3/next_order.z64": "ec0bec979c2ae3ecc10b9c167807073146b1df51a65f4baa27dcc520c2252094",
    "k4/next_order-silent.z64": "c75b76dd398ddf405284cc1f292490481306a48c2ece3b04162d6a9f07fa91fc",
    "k4/next_order.z64": "c31b739aa0760f1e129b1bd8dfaff91b77046c4d9c0b910abf76b74f2b99c135",
}

KEYS = (
    [(2000, 0)]
    + [(n, i) for n in range(2010, 2018) for i in range(8)]
    + [(n, i) for n in range(2020, 2029) for i in range(3)]
)


def decode(raw, nonce, checkpoint=False):
    if len(raw) < 56 or len(nonce) != 8 or not any(nonce):
        raise ValueError("short block or invalid nonce")
    count = (len(raw) - 56) // 40
    if not 1 <= count <= 92 or (not checkpoint and count != 92):
        raise ValueError("incomplete record set")
    header = struct.pack(
        ">III8s7I",
        0x4E363450,
        1,
        56 + 40 * count,
        nonce,
        0,
        8388608,
        count,
        0,
        count + 1,
        int(checkpoint),
        0,
    )
    if len(raw) != 56 + count * 40 or not raw.startswith(header):
        raise ValueError("unexpected boot, sequence or length")
    if raw[-8:] != struct.pack(">II", 0x454E4421, zlib.crc32(raw[:-4])):
        raise ValueError("completion or checksum failure")
    rows = []
    for seq, (case, index) in enumerate(KEYS[:count], 1):
        fields = struct.unpack_from(">8I8s", raw, 48 + 40 * (seq - 1))
        if fields[:6] != (seq, case, index, 0, 0, 0) or fields[-1] != nonce:
            raise ValueError("unexpected record")
        rows.append(fields[6:8])
    return rows


def parse(log, nonce, pipeline, silent):
    done = re.findall(rb"^NEMU64_DONE reason=(\w+) steps=(\d+) ", log, re.MULTILINE)
    if (
        len(done) != 1
        or done[0][0] != b"emux_exit"
        or not 0 < int(done[0][1]) <= LIMIT
        or log.count(b"RATTLEN64_PIPELINE enabled") != int(pipeline)
        or b"NEMU64_ERROR" in log
    ):
        raise ValueError("runner mode or termination")
    parts = {b"N64P": bytearray(), b"N64C": bytearray()}
    for line in log.splitlines():
        if line[:4] in parts:
            if not re.fullmatch(rb"N64[PC] (?:[0-9a-fA-F]{2}){1,32}", line):
                raise ValueError("malformed telemetry")
            parts[line[:4]].extend(bytes.fromhex(line[5:].decode()))
    rows = decode(parts[b"N64P"], nonce)
    data = parts[b"N64C"]
    if bool(data) == silent:
        raise ValueError("observer configuration")
    prior = 0
    while data:
        size = int.from_bytes(data[8:12], "big")
        if not 56 <= size <= len(data):
            raise ValueError("checkpoint size")
        prefix = decode(data[:size], nonce, True)
        if len(prefix) <= prior or prefix != rows[: len(prefix)]:
            raise ValueError("inconsistent checkpoint")
        prior = len(prefix)
        data = data[size:]
    return rows


def run(runner, root, k, pipeline, silent):
    name = f"k{k}/next_order{'-silent' if silent else ''}.z64"
    base = (root / name).read_bytes()
    if hashlib.sha256(base).hexdigest() != IMAGES[name]:
        raise ValueError("wrong ROM " + name)
    nonce = secrets.token_bytes(8)
    with tempfile.TemporaryDirectory() as tmp:
        boot = Path(tmp) / "boot.z64"
        with boot.open("xb") as f:
            f.write(base)
            f.seek(0x03F00FC0)
            f.write(nonce)
        cmd = [runner, boot, str(LIMIT)] + (["--pipeline"] if pipeline else [])
        log = subprocess.check_output(cmd, timeout=120)
        return parse(log, nonce, pipeline, silent)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("runner", type=Path)
    p.add_argument("images", type=Path)
    args = p.parse_args()
    for pipeline in (False, True):
        baseline = None
        for k in range(5):
            rows, quiet = [
                run(args.runner.resolve(), args.images, k, pipeline, s)
                for s in (False, True)
            ]
            if rows != quiet or (baseline is not None and rows[1:] != baseline):
                raise ValueError(
                    f"observer or prefix drift at k={k} pipeline={pipeline}"
                )
            baseline = rows[1:]
            print(
                json.dumps(
                    {
                        "pipeline": pipeline,
                        "k": k,
                        "cause": rows[0][0],
                        "count": rows[0][1],
                        "sw1": [
                            rows[KEYS.index((case, i))]
                            for case in range(2010, 2018)
                            for i in (2, 5)
                        ],
                        "polls": [
                            rows[KEYS.index((case, 0))][0] for case in range(2020, 2029)
                        ],
                    }
                )
            )


if __name__ == "__main__":
    main()
