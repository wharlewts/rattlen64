"""Check first bus service, phase waits and all bank-2 accumulators for MB116."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path

import position_loads as loads
import refresh_compare as experiment
from audit_pair import require

ARCHIVE = loads.TOOL / "refresh-trace.json"
RUNNERS = dict(old="6e4c4cd52078e7c25999975c942b3f4682a413ab649b2ca8f9ec581d4ae597b1",
               new="9c7d4ecac0cb10651c22020eb2d3c9954a8abba0adf976d0a12fd6d47a1f584e")
KEYS = list(product(loads.CORNERS, ("normal", "silent")))


def reduce_trace(raw):
    waits, first, samples = [], [], []
    for line in raw.splitlines():
        tag, *fields = line.split()
        if tag == b"VIP":
            samples.append(line)
        elif tag == b"WAIT":
            waits.append(list(map(int, fields)))
        else:
            require(tag == b"BOOT" and len(fields) == 11, "unknown event")
            first.append(list(map(int, fields)))
    require([x[0] for x in first] == [0]*20+[1]*20, "short service trace")
    return dict(first=first[0], waits=waits, loads=loads.reduce_run(b"\n".join(samples)))


def build(folder):
    records = {}
    for variant in RUNNERS:
        records[variant] = {}
        for kind, observer in KEYS:
            name = "next_vipos240" + ("-silent" if observer == "silent" else "")
            records[variant][kind+"-"+observer] = [
                reduce_trace((folder/f"{variant}-{kind}-{name}-{i}").read_bytes()) for i in range(3)]
    return dict(runners=RUNNERS, records=records)


def check(run, sample):
    waits = run["waits"]
    require([r[:1]+r[2:3] for r in waits] == [[0, 0xa4000040], [1, 0xa4000040]] +
            [[1, 0x80000000+p] for p in (0xbdc, 0xc08, 0xc40, 0xa84)], "unexpected markers")
    require([r[4] for r in waits[3:]] == [516, 80, 81] and
            all(len(r) == 12 and r[5] == 6*r[3]+6 for r in waits), "phase or clock mismatch")
    start = waits[-1]
    require(run["loads"][2][0] == [start[5]-start[6], start[8]], "wrong load start")
    totals = [sum(loads.costs(events))+8*loads.COUNT for _, events in run["loads"]]
    require(not sample["failures"] and totals == [v[3] for v in sample["visits"][2:6]],
            "guest accumulator mismatch")
    return totals


def score(doc):
    records = doc["records"]
    require(doc["runners"] == RUNNERS and set(records) == set(RUNNERS), "wrong builds")
    panels = dict(old=loads.sources(), new=loads.read(experiment.ARCHIVE)["groups"])
    summary = {}
    for version, data in records.items():
        require(set(data) == {k+"-"+o for k, o in KEYS}, "incomplete observers")
        totals = {}
        for kind, observer in KEYS:
            key = kind+"-"+observer
            source = panels[version][kind]
            totals[key] = []
            refs = source["series"]["MB116"]["240"]["pipeline"][observer]
            for (digest, _), run in zip(refs, data[key], strict=True):
                sample = loads.decode_words(loads.SPAN240, source["vectors"][digest], "pipeline")
                totals[key].append(check(run, sample))
        summary[version] = {}
        for observer in ("normal", "silent"):
            columns = [totals[k+"-"+observer] for k in loads.CORNERS]
            summary[version][observer] = [[s*(d-c-b+a) for a,b,c,d,s in
                zip(*trial, [1,-1,1,-1], strict=True)] for trial in zip(*columns, strict=True)]
    for key, old in records["old"].items():
        for a, b in zip(old, records["new"][key], strict=True):
            x, y = a["first"], b["first"]
            require(x[:6] == y[:6] and x[0] == x[4] == x[5] == x[9] == y[9] == 0
                    and x[3] == x[7] == y[7] and y[6]-x[6] == y[8]-x[8] == 432
                    and y[10]-x[10] == 72, "unexpected first service")
    return summary


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build", type=Path)
    args = parser.parse_args()
    doc = build(args.build) if args.build else loads.read(ARCHIVE)
    result = score(doc)
    print(json.dumps(doc if args.build else result, separators=(",", ":")))
