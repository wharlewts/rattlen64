"""Compare each normalized model service trace and guest sum to the frozen plan."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json

from audit_pair import require
from vi_phase import FORECAST, SHIFTS, change, predict, service, summarize

PANEL = service.loads.TOOL/"vi-phase-result.json"
PIN = "3ef280dda8ea514141cb1df22811211fd1db19035db1b398e533ead059c00ebb"
BINARIES = {
    "00": "8016ea9367dfe09575ab3a7dd293de1d3400904fc5667f19621a6eadbf842036",
    "01": "5a964cb2a82d9157ab72bed226a90ba7ce528efaebe8e3092a3e23cc3f124b3e",
    "10": "79ed8bdff1441873fbbfa44910bde3a933b95448aa561324f6190064996d53ee",
    "11": "a28f6b9254fa701852ded996486d2ba071bee3a133fef805f1016c4f38e599fa",
}


def names():
    for _,_,i,name in service.inventory():
        if i == 2:
            yield name


def build(folder):
    entries = {}
    for name in names():
        entries[name] = [service.reduce_trace(folder/(name+f"-{m}.raw"),
                                                folder/(name+f"-{m}.seed"),name[:2])
                         for m in range(len(SHIFTS))]
    return dict(plan=PIN, runners=BINARIES, entries=entries)


def compare(plan, control, report):
    require(sha256(FORECAST.read_bytes()).hexdigest() == report["plan"] == PIN and
            report["runners"] == BINARIES, "unexpected runner or plan")
    require(set(names()) == set(report["entries"]) == set(plan["targets"]), "incomplete jobs")
    mismatches = []
    for name in names():
        start = control["entries"][name][0]
        checks = report["entries"][name]
        require(len(checks) == len(SHIFTS), "incomplete shifts")
        for m, (seed, trace, total) in enumerate(checks):
            expected = plan["targets"][name][m]
            require(seed == change(start,m), "wrong intervention")
            if (trace, total) != (expected["trace"], expected["guest"]):
                mismatches.append([name,m])
    return mismatches


def score(report):
    control = service.loads.read(service.ARCHIVE)
    plan = service.loads.read(FORECAST)
    require(predict(control) == plan, "different forecast")
    mismatches = compare(plan, control, report)
    return dict(planned=summarize(plan), observations=len(report["entries"])*len(SHIFTS),
                mismatches=mismatches)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path)
    args = cli.parse_args()
    report = build(args.build) if args.build else service.loads.read(PANEL)
    result = score(report)
    print(json.dumps(report if args.build else result,separators=(",", ":")))
