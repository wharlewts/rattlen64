"""Compare instrumented warm DP jobs with the uninstrumented runners."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tempfile

from audit_pair import require, digest, read, validate_rom
from candidate import decode_candidate
from check_dpprime import Checker, GROUPS
import dpedge
import physical
import run

PLAN = "f4c5ad9313379ad5655328caf593ae496c2839172058cb822e9bd5d7f4289750"
KEYS = [(service, lane, arm, silent, i) for service, lane, n, silent, i in dpedge.KEYS
        if n == 76 for arm in ("original", "control", "prefill")]
HERE = Path(__file__).resolve().parent


@contextmanager
def registered():
    with dpedge.registered():
        old, cases = run.PLATFORM, physical.cases
        require(not set(GROUPS) & (run.GROUPS.keys() | run.CHECKPOINTS.keys() | physical.CHECKS.keys()),
                "profile collision")

        def catalog(group, discovery=False):
            rows = cases(group, discovery)
            if group in GROUPS:
                for row in rows:
                    row["replay_cmd"] = 'python3 -B tests/hw_probes/dpprime.py --run "$INPUT" "$PAIR" "$OUT" "$RUNNERS"'
            return rows

        try:
            run.PLATFORM = (*old, *GROUPS)
            physical.cases = catalog
            for arm, group in enumerate(GROUPS):
                run.GROUPS[group] = dpedge.layout(76)[0]
                run.CHECKPOINTS[group] = (63,)
                physical.CHECKS[group] = Checker(arm)
            yield
        finally:
            run.PLATFORM, physical.cases = old, cases
            for group in GROUPS:
                del run.GROUPS[group], run.CHECKPOINTS[group], physical.CHECKS[group]


def group(arm):
    return ("next_dpedge76", *GROUPS)[("original", "control", "prefill").index(arm)]


def images(root):
    result = {}
    for arm in ("control", "prefill"):
        name = group(arm)
        path = root/name
        manifest = read(path/"bundle_manifest.json")
        require(manifest["discovery"] is True, "wrong transport")
        for silent in (False, True):
            label = name + ("-silent" if silent else "")
            rom = (path/(label+".z64")).read_bytes()
            validate_rom(rom, manifest["profiles"][label], name)
            require(read(path/(label+".json")) == physical.cases(name, True), "case inventory")
            result[arm, silent] = rom
    for silent in (False, True):
        a, b = [result[arm, silent][0x1960:] for arm in ("control", "prefill")]
        k, r = Checker(0).KERNEL, Checker(1).KERNEL
        require(a.count(k) == 1 and a.replace(k, r) == b, "unmatched prefill payload")
    return result


def job(key, roms, runners, output, original):
    service, lane, arm, silent, i = key
    token = int.from_bytes(sha256(f"dpedge-offline-v1/{i}".encode()).digest()[:8], "big")
    label = "-".join(map(str, key))
    data = dict(key=key)
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)/"model.z64"
        with path.open("wb") as f:
            f.write(roms[arm, silent])
            f.seek(0x03f00fc0)
            f.write(token.to_bytes(8, "big"))
        for mode in ("plain", "trace"):
            exe = runners[service, lane, mode]
            p = subprocess.run([exe, path, str(run.LIMIT), "--pipeline"], timeout=120,
                               capture_output=True, check=True)
            if mode == "plain":
                expected = p.stdout
            else:
                require(expected == p.stdout, "changed instrumented stdout")
                (output/label).write_bytes(p.stderr)
                data["trace"] = digest(p.stderr)
    steps, rows = decode_candidate(group(arm), token, p.stdout, silent)
    primer = int(re.search(rb"RATTLEN64_WARM_PRIMER steps=(\d+)", p.stdout)[1])
    data.update(steps=steps, primer=primer, stdout=digest(p.stdout), words=[r[6] for r in rows])
    if arm == "original":
        require(data["stdout"] == original[service, lane, 76, silent, i], "changed first study")
    dpedge.windows(76, data["words"])
    return data


def execute(original_root, pair, out, directory):
    original = read(dpedge.ARCHIVE)
    roms = images(pair)
    for (length, silent), rom in dpedge.images(original_root, False).items():
        if length == 76:
            roms["original", silent] = rom
    outputs = {tuple(row["key"]): row["stdout"] for row in original["runs"]}
    runners = {(k, l, m): directory/f"{k}-{l}-{m}" for m in ("plain", "trace")
               for k in (42, 47) for l in ("overlap", "wait")}
    hashes = [digest(path.read_bytes()) for path in runners.values()]
    require(hashes[:4] == original["runners"] and len(set(hashes)) == 8, "wrong runners")
    out.mkdir(parents=True)
    with ThreadPoolExecutor(max_workers=4) as pool:
        records = list(pool.map(lambda k: job(k, roms, runners, out, outputs), KEYS))
    return dict(images={f"{a}-{s}": digest(r) for (a,s),r in roms.items()}, runners=hashes,
                protocol=PLAN, runs=records)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--build", type=Path, nargs=3)
    modes.add_argument("--run", type=Path, nargs=4)
    args = parser.parse_args()
    with registered():
        if args.build:
            root, ref, license_file = args.build
            root.mkdir(parents=True)
            for name in GROUPS:
                physical.build_pair(name, ref.resolve(), license_file, root/name, discovery=True)
            images(root)
        else:
            print(json.dumps(execute(*args.run), separators=(",", ":")))
