"""Build, replay and audit the offline PI short-transfer discovery pair."""
import argparse
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

import audit_pair
import check_pi
import physical
import run

GROUP = "next_pi_short"
BASE = 0x80000690
KERNEL_SIZE = 480
KERNEL_SHA256 = "521bc554dfa35beeec76d89e6690a9f3c8c3d62a0df3dceeaa90f4418f0a5d7a"
OFFSETS = (0x7c0, 0x7c2, 0x7c4, 0x7ce, 0x7d0, 0x7d2, 0x7d4, 0x7d6, 0x7d8, 0x7fe)
TRIALS = [(addr, length, order) for addr in OFFSETS for length in (2, 3, 4)
          for order in ("PI first", "MI first")]
KEYS = [(5499, 0), *((5400 + trial, word) for trial in range(len(TRIALS)) for word in range(2))]
EDGE_TRIALS = [(addr, size, gap, source)
               for addr, size in ((0x7c0, 3), (0x7c2, 3), (0x7d0, 3), (0x7d6, 3),
                                  (0x7fe, 3), (0x7c2, 2), (0x7c2, 4))
               for gap in range(100, 149, 8) for source in ("PI", "MI")]
EDGE_KEYS = [(5799, 0), *((5700 + trial, 0) for trial in range(len(EDGE_TRIALS)))]
IDLE_TRIALS = [(repeat, source) for repeat in range(1, 7)
               for source in ("PI_STATUS", "MI_INTR", "PI_DOM1_LAT", "MI_MASK", "ADDU")]
IDLE_KEYS = [(5899, 0), *((5800 + trial, 0) for trial in range(len(IDLE_TRIALS)))]


@dataclass(frozen=True)
class Profile:
    group: str
    symbol: str
    kernel_size: int
    kernel_sha256: str
    first: int
    last_control: int
    records_per_trial: int
    inputs: tuple
    trials: list
    keys: list
    option: str = ""

    @property
    def names(self):
        return self.group, self.group + "-silent"


SHORT = Profile(GROUP, "probe_pi_short", KERNEL_SIZE, KERNEL_SHA256, 5400, 5499, 2,
                ("offset", "size", "order"), TRIALS, KEYS)
EDGE = Profile("next_pi_edge", "probe_pi_edge", 280,
               "5ef20bed8537d847dcb21bed5b539993d6ba561d8e35410f3df0fc7b3ce8aa8a",
               5700, 5799, 1, ("offset", "size", "deadline", "source"), EDGE_TRIALS, EDGE_KEYS,
               " --edge")
IDLE = Profile("next_pi_idle", "probe_pi_idle", 60,
               "13662cc1711f8822aa0842e6938f5a9c79621972dc031c54cb7e88c4de8d99b4",
               5800, 5899, 1, ("repeat", "source"), IDLE_TRIALS, IDLE_KEYS,
               " --idle")



class Checker:
    KERNEL = None

    def __init__(self, profile):
        self.profile = profile

    def check_image(self, disassembly, rom):
        symbol = re.findall(rf"^([0-9a-f]{{8}}) <{self.profile.symbol}>:$", disassembly, re.M)
        if symbol != [f"{BASE:08x}"]:
            raise ValueError("unexpected PI timing kernel address")
        offset = 0x1000 + BASE - 0x80000400
        words = rom[offset:offset + self.profile.kernel_size]
        if sha256(words).hexdigest() != self.profile.kernel_sha256:
            raise ValueError("changed PI timing kernel")
        if len(rom) == 0x101000:
            check_pi.check_sentinel(rom)
        self.KERNEL = words
        return BASE


@contextmanager
def registered(profile=SHORT):
    """Keep discovery profiles outside platform regression totals."""
    checker = Checker(profile)
    target = profile.group
    old_cases, platform = physical.cases, run.PLATFORM
    if (target in run.GROUPS or target in physical.CHECKS or target in run.CHECKPOINTS
            or any(key in run.EXPECTED for key in profile.keys)):
        raise ValueError("PI discovery registry collision")

    def cases(group, discovery=False):
        if group != target:
            return old_cases(group, discovery)
        if not discovery:
            raise ValueError("PI timing observations require discovery")
        rows = old_cases(group, discovery)
        for row in rows:
            if row["id"] != profile.last_control:
                trial = profile.trials[row["id"] - profile.first]
                row["inputs"] = dict(zip(profile.inputs, trial, strict=True))
            row["replay_cmd"] = f'python3 -B tests/hw_probes/pi_short.py{profile.option} model "$RUNNER" "$BUNDLE"'
        return rows

    try:
        run.GROUPS[target] = (profile.last_control, profile.first,
                              [1] + [profile.records_per_trial] * len(profile.trials))
        run.EXPECTED.update(dict.fromkeys(profile.keys, 0))
        run.CHECKPOINTS[target] = ()
        run.PLATFORM = (*platform, target)
        physical.CHECKS[target] = checker
        physical.cases = cases
        yield checker
    finally:
        physical.cases, run.PLATFORM = old_cases, platform
        del run.GROUPS[target], run.CHECKPOINTS[target], physical.CHECKS[target]
        for key in profile.keys:
            del run.EXPECTED[key]


def score(rows):
    """Expose independent timestamp brackets and report any failed acquisition."""
    if [tuple(row[1:3]) for row in rows] != KEYS:
        raise ValueError("incomplete or unordered PI timing rows")
    if rows[0][6] != 0x50495331:
        raise ValueError("bad PI timing preflight")
    results = []
    for (offset, size, order), a, b in zip(TRIALS, rows[1::2], rows[2::2], strict=True):
        a, b = a[6], b[6]
        if a >> 30 or b >> 30:
            raise ValueError(f"bad PI status or timed out at {offset:#x}, size {size}, {order}")
        after_store, last_busy, idle = a >> 20, (a >> 10) & 1023, a & 1023
        last_clear, irq, polls = b >> 20, (b >> 10) & 1023, b & 1023
        busy = None if last_busy == 1023 else last_busy
        clear = None if last_clear == 1023 else last_clear
        if not (after_store <= min(idle, irq) < 1023 and max(idle, irq) < 1023
                and 1 <= polls <= 64
                and (busy is None or after_store <= busy < idle)
                and (clear is None or after_store <= clear < irq)):
            raise ValueError(f"malformed timestamp bracket at {offset:#x}, size {size}, {order}")
        results.append(dict(offset=f"{offset:#05x}", size=size, order=order, after_store=after_store,
                            last_busy=busy, first_idle=idle, last_irq_clear=clear, first_irq=irq, polls=polls))
    return results


def score_edge(rows):
    if [tuple(row[1:3]) for row in rows] != EDGE_KEYS or rows[0][6] != 0x50494531:
        raise ValueError("bad PI one-shot identity or missing timestamp")
    scored = []
    for (offset, size, gap, source), row in zip(EDGE_TRIALS, rows[1:], strict=True):
        word = row[6]
        after_store = (word >> 20) & 1023
        before_read = (word >> 10) & 1023
        after_read = word & 1023
        if word >> 31 or not (after_store <= before_read <= after_read < 1023 and before_read >= gap):
            raise ValueError(f"bad PI one-shot timestamps for {offset:#x}, size {size}, {gap}, {source}")
        scored.append(dict(offset=f"{offset:#05x}", size=size, deadline=gap, source=source,
                           after_store=after_store, before_read=before_read, after_read=after_read,
                           asserted=bool(word & 0x40000000)))
    return scored


def score_idle(rows):
    if [tuple(row[1:3]) for row in rows] != IDLE_KEYS or rows[0][6] != 0x50494931:
        raise ValueError("bad idle PI identity or missing read")
    scored = []
    for (repeat, source), row in zip(IDLE_TRIALS, rows[1:], strict=True):
        ticks, value = divmod(row[6], 256)
        if ticks > 1023 or (source in ("PI_STATUS", "MI_INTR", "ADDU") and value != 0):
            raise ValueError(f"non-idle PI control or failed measurement, {source} repeat {repeat}")
        scored.append(dict(repeat=repeat, source=source, ticks=ticks, value=value))
    return scored


SCORERS = {SHORT.group: score, EDGE.group: score_edge, IDLE.group: score_idle}


def check_rom(bundle, name, checker):
    rom = (bundle / (name + ".z64")).read_bytes()
    check_pi.check_sentinel(rom)
    manifest = bundle / "bundle_manifest.json"
    if manifest.exists():
        info = audit_pair.read(manifest)
        if info["discovery"] is not True:
            raise ValueError("expected discovery bundle")
        image = info["profiles"][name]
        pos = 0x1960 + image["address"] - 0x80000400
        kernel = rom[pos:pos + checker.profile.kernel_size]
        if image["address"] != BASE or sha256(kernel).hexdigest() != checker.profile.kernel_sha256:
            raise ValueError("wrong packaged timing kernel")
        checker.KERNEL = kernel
        audit_pair.validate_rom(rom, image, checker.profile.group)
    else:
        checker.check_image((bundle / (name + ".dis")).read_text(), rom)
    return rom


def model(args, checker):
    scorer = SCORERS[checker.profile.group]
    output = []
    with tempfile.TemporaryDirectory(prefix="pi-short-") as tmp:
        path = Path(tmp) / "boot.z64"
        for name in checker.profile.names:
            rom = check_rom(args.bundle, name, checker)
            for pipeline in (False, True):
                nonce = secrets.randbits(64) or 1
                with path.open("wb") as stream:
                    stream.write(rom)
                    stream.seek(0x03f00fc0)
                    stream.write(nonce.to_bytes(8, "big"))
                cmd = [str(args.runner.resolve()), str(path), str(run.LIMIT)]
                if pipeline:
                    cmd.append("--pipeline")
                log = subprocess.run(cmd, capture_output=True, check=True, timeout=120).stdout
                if log.startswith(b"RATTLEN64_PIPELINE enabled\n") != pipeline:
                    raise ValueError("runner timing mode mismatch")
                steps, rows = run._decode_session(checker.profile.group, nonce, log, args.warm,
                                                  name.endswith("-silent"), True)
                output.append(dict(profile=name, pipeline=pipeline, reset="warm" if args.warm else "cold",
                                   steps=steps, rows=scorer(rows)))
    return output


def capture(args, checker):
    scorer = SCORERS[checker.profile.group]
    if not (args.bundle / "bundle_manifest.json").is_file():
        raise ValueError("console audit requires a physical bundle")
    used = set()
    output = []
    source = None
    for path in args.captures:
        name = audit_pair.read(path / "manifest.json")["profile"]
        if name not in checker.profile.names:
            raise ValueError("wrong PI profile")
        rom = check_rom(args.bundle, name, checker)
        rows, frame, identity = audit_pair.check_one(path, name, rom, args.reset, used, True)
        if source is None:
            source = identity
        if identity != source:
            raise ValueError("mixed capture source snapshots")
        output.append(dict(profile=name, reset=args.reset, capture=path.name, frame=frame,
                           rows=scorer(rows)))
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument("--edge", action="store_true", help="Use the one-shot PI/MI sampling pair")
    profiles.add_argument("--idle", action="store_true", help="Use the idle PI/MI control pair")
    sub = parser.add_subparsers(dest="action", required=True)
    build = sub.add_parser("build")
    build.add_argument("reference", type=Path)
    build.add_argument("license", type=Path)
    build.add_argument("bundle", type=Path)
    replay = sub.add_parser("model")
    replay.add_argument("runner", type=Path)
    replay.add_argument("bundle", type=Path)
    replay.add_argument("--warm", action="store_true")
    audit = sub.add_parser("audit")
    audit.add_argument("bundle", type=Path)
    audit.add_argument("reset", choices=("warm", "cold"))
    audit.add_argument("captures", type=Path, nargs="+")
    args = parser.parse_args()
    profile = EDGE if args.edge else IDLE if args.idle else SHORT
    with registered(profile) as checker:
        if args.action == "build":
            physical.build_pair(profile.group, args.reference.resolve(), args.license.resolve(),
                                args.bundle.resolve(), True)
            for name in checker.profile.names:
                check_rom(args.bundle, name, checker)
        else:
            print(json.dumps(model(args, checker) if args.action == "model" else capture(args, checker),
                             indent=2))


if __name__ == "__main__":
    main()
