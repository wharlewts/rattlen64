"""Exercise the seeded runner's optional inputs without the external captures."""

import argparse
from pathlib import Path
import subprocess
import tempfile

from seeded import SYNC


def check(runner):
    with tempfile.TemporaryDirectory(prefix="seeded-cli-") as tmp:
        root = Path(tmp)
        stream, ram, tex = (root / name for name in ("stream", "ram", "tex"))
        ram.write_bytes(b"\xA5" * (4 << 20))
        tex.write_bytes(b"\x5A" * 4096)
        r, t = ["--init-rdram", ram], ["--init-tmem", tex]

        def invoke(name, commands, args, expected=None):
            stream.write_bytes(commands)
            out = root / name
            texture = root / (name + ".tmem")
            proc = subprocess.run([runner, stream, out, *args], check=True,
                                  capture_output=True, timeout=15)
            if expected is None:
                if proc.stdout.strip() != b"RDP_REFERENCE_REPLAY_ERROR" or out.exists() or texture.exists():
                    raise ValueError(f"{name}: invalid input produced a result")
                return
            lines = proc.stdout.splitlines()
            if args[:1] == ["--report"] and lines.pop(0) != b"DP 8 8 1":
                raise ValueError(f"{name}: bad sync report")
            if lines != [b"RDP_REFERENCE_REPLAY_OK"] or out.read_bytes() != expected[0]:
                raise ValueError(f"{name}: status or RDRAM mismatch")
            actual = texture.read_bytes() if texture.exists() else None
            if actual != expected[1]:
                raise ValueError(f"{name}: TMEM mismatch")

        invoke("unseeded", SYNC, [], (bytes(4 << 20), None))
        invoke("report", SYNC, ["--report"], (bytes(4 << 20), None))
        invoke("ram-only", SYNC, r, (ram.read_bytes(), bytes(4096)))
        invoke("tex-only", SYNC, t, (bytes(4 << 20), tex.read_bytes()))
        invoke("reverse", SYNC, ["--report", *t, *r], (ram.read_bytes(), tex.read_bytes()))
        invoke("duplicate-ram", SYNC, r + r)
        invoke("duplicate-tex", SYNC, t + t)
        invoke("missing-path", SYNC, r + ["--init-tmem"])
        invoke("bad-flag", SYNC, ["--unknown", ram])
        invoke("no-sync", bytes(8), r)
        invoke("double-sync", SYNC * 2, t)
        invoke("partial", SYNC + bytes.fromhex("0800000000000000"), r + t)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runner", type=Path)
    check(parser.parse_args().runner.resolve())
    print("Seeded CLI controls passed")
