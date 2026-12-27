"""Cross the position of CountHazards with Compare acknowledgement placement."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

from run_external_suites import systemtest_counts
from timer_grid import timer_events

IMAGES = {
    "cop0hazard_only": "9298a22dd6ac0a24d3bfa01197a8ad1c0cf4d9af94d0d31b41a9671a83525ad0",
    "count-last": "687f7648c92e2df35a6e5db69b204c41441540a61a057fc2edbe420bf4af5eb1",
}
LIMIT = 200_000_000
# Six unrolled Count restores. Verify the MTC0 $at,$9 and adjacent NOPs.
FIRST = 0xC3F98
LAST = 0xC45E0
CASES = {"original": None, "first-only": FIRST + 4,
         "before": LAST - 4, "after": LAST + 4}
ACK = bytes.fromhex("40805800")  # MTC0 $zero,$11. Compare remains zero.


def digest(data):
    return hashlib.sha256(data).hexdigest()


def variant(data, case):
    for pos in (FIRST, LAST):
        if data[pos-4:pos+8] != bytes.fromhex("00000000 40814800 00000000"):
            raise ValueError("unexpected Count restore or adjacent word")
    offset = CASES[case]
    return data if offset is None else data[:offset] + ACK + data[offset+4:]


def check_events(events, case):
    """Check the unrolled guest, including every Count restore."""
    count_sites = ["FFFFFFFFA4000070"]
    for pc in (0x2674, 0x2828, 0x294C, 0x2A70, 0x2B98, 0x2CBC):
        count_sites.extend([f"FFFFFFFF800C{pc:04X}"] * 2)
        count_sites.append(f"FFFFFFFF800C{pc+36:04X}")
    if [m[2] for m in events if m[12] == "1"] != count_sites:
        raise ValueError("missing or reordered Count writes")
    for a, b in zip(events, events[1:]):
        if a[11] != b[7]:
            raise ValueError("missing IP7 transition")

    if not events or any(m[6] != "0" or m[10] != "0" for m in events):
        raise ValueError("missing events or Compare changed")
    writes = [m[2] for m in events if m[13] == "1"]
    if any(m[11] != "0" for m in events if m[13] == "1"):
        raise ValueError("Compare write did not clear IP7")
    expected = ["FFFFFFFFA4000074"]
    if CASES[case] is not None:
        expected.append(f"{0xFFFFFFFF80000000 + CASES[case] - 0x1900:016X}")
    if writes != expected:
        raise ValueError(f"unexpected Compare acknowledgement sites {writes}")
    rises = [m[2] for m in events if m[7] == "0" and m[11] == "1"]
    if rises[:2] != ["FFFFFFFFA4000040", "FFFFFFFF800C267C"]:
        raise ValueError("missing expected IP7 transitions")
    if rises[2:] != (["FFFFFFFF800C2BA0"] if case == "first-only" else []):
        raise ValueError("unexpected IP7 transition")
    return writes, rises


def evaluate(name, case, log, trace):
    counts = systemtest_counts(log)
    if set(counts) != {"CP0-hazards"} or counts["CP0-hazards"]["total"] != 5:
        raise ValueError("missing five-case summary")
    done = re.findall(r"^NEMU64_DONE reason=emux_exit steps=(\d+) ", log, re.M)
    if len(done) != 1 or not 0 < int(done[0]) <= LIMIT or not log.startswith("RATTLEN64_PIPELINE enabled\n"):
        raise ValueError("wrong runner termination or mode")
    runs = [line for line in log.splitlines() if line.startswith("Running ")]
    if len(runs) != 5 or "COUNT hazards" not in runs[4 if name == "count-last" else 1]:
        raise ValueError("wrong guest order")
    events = list(timer_events(trace, int(done[0])))
    writes, rises = check_events(events, case)
    failed = counts["CP0-hazards"]["failed"]
    pairs = re.findall(r"a=Cause \{\s*raw_value: (0x\w+),\s*\} b=Cause \{\s*raw_value: (0x\w+),", log)
    return dict(steps=int(done[0]), failed=failed, cause_pairs=pairs, compare_writes=writes,
                ip7_rises=rises,
                matches_prediction=(failed == (2 if name == "cop0hazard_only"
                                    and case in ("original", "first-only") else 0)
                                    and pairs == [("0x8100", "0x100")] * failed))


def run(roms, runner, out):
    out.mkdir(parents=True, exist_ok=False)
    report = dict(domain="I_boot", reset="cold IPL3", memory_bytes=8 << 20,
                  controllers="none", timing="UNPINNED", max_steps=LIMIT,
                  runner_sha256=digest(runner.read_bytes()), results=[])
    for name, sha in IMAGES.items():
        data = (roms / (name + ".z64")).read_bytes()
        if digest(data) != sha:
            raise ValueError(f"wrong image for {name}")
        for case in CASES:
            image = variant(data, case)
            with tempfile.TemporaryDirectory() as tmp:
                p = Path(tmp) / "control.z64"
                p.write_bytes(image)
                result = subprocess.run([runner, p, str(LIMIT), "--pipeline", "--timer-trace"],
                                        check=True, capture_output=True, text=True, timeout=240)
            (out / f"{name}-{case}.log").write_text(result.stdout)
            (out / f"{name}-{case}.trace").write_text(result.stderr)
            row = evaluate(name, case, result.stdout, result.stderr)
            report["results"].append(dict(name=name, case=case, sha256=digest(image), **row))
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    return all(r["matches_prediction"] for r in report["results"])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for key in ("runner", "roms", "out"):
        ap.add_argument("--" + key, type=Path, required=True)
    args = ap.parse_args()
    raise SystemExit(int(not run(args.roms, args.runner.resolve(), args.out)))
