"""Isolate inherited timing from refresh placement after the case 2925 phase wait."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path

from audit_pair import require
from refresh_trace import ARCHIVE as TRACE, KEYS, loads, reduce_trace

ARCHIVE = loads.TOOL / "refresh-split.json"
RUNNERS = {
    "00": "3c886b35daff7f75f48ce0b8184cf554428cf9a185a0add1a4bbb20156892266",
    "01": "eea6ca549624aaa9d7b5ba0b7ba453a820039eb79a84c149f39daae656357572",
    "10": "f57438edfb064e55e27d9f576cf6b4514e1dd6c7ee911fb1d5453d44bd8c5382",
    "11": "3b0ffdc1c8a5ecd6e9615ef415515c1a83a97bed7028215625837f855aecd1e4",
}


def build(folder):
    base = loads.read(TRACE)["records"]
    records = {}
    for name in RUNNERS:
        parent = base["old" if name[0] == "0" else "new"]
        records[name] = {}
        for corner, observer in KEYS:
            key = corner+"-"+observer
            suffix = "-silent" if observer == "silent" else ""
            records[name][key] = []
            for i, old in enumerate(parent[key]):
                path = folder/f"{name}-{corner}-next_vipos240{suffix}-{i}"
                raw = path.read_bytes()
                if name[0] == name[1]:
                    new = old
                else:
                    new = reduce_trace(raw)
                    prior = (folder/(name[0]*2+path.name[2:])).read_bytes()
                    require(prefix(prior) == prefix(raw) and new["waits"][:5] == old["waits"][:5]
                            and new["loads"][:2] == old["loads"][:2], "drift before switch")
                guest = loads.read(path.with_suffix(".json"))
                values = [sum(loads.costs(events))+8*loads.COUNT for _, events in new["loads"]]
                require(values == guest, "guest totals changed")
                records[name][key].append([guest, new["loads"][2][0]])
    return dict(parent=sha256(TRACE.read_bytes()).hexdigest(), runners=RUNNERS, records=records)


def prefix(raw):
    lines = raw.splitlines(keepends=True)
    ends = [i for i, line in enumerate(lines) if line.startswith(b"WAIT ")]
    require(len(ends) == 6 and int(lines[ends[4]].split()[3]) == 0x80000c40, "wrong phase wait")
    return b"".join(lines[:ends[4]+1])


def score(doc):
    require(doc["runners"] == RUNNERS and doc["parent"] == sha256(TRACE.read_bytes()).hexdigest()
            and set(doc["records"]) == set(RUNNERS), "bad scope")
    base = loads.read(TRACE)["records"]
    result = {}
    for name, records in doc["records"].items():
        parent = base["old" if name[0] == "0" else "new"]
        require(records.keys() == parent.keys(), "incomplete coverage")
        for key, rows in records.items():
            for (guest, start), old in zip(rows, parent[key], strict=True):
                before = [sum(loads.costs(events))+8*loads.COUNT for _, events in old["loads"]]
                require(len(guest) == 4 and guest[:2] == before[:2] and
                        all(type(n) is int and n > 0 for n in guest), "control mismatch")
                if name[0] == name[1]:
                    require(guest == before and start == old["loads"][2][0], "parent mismatch")
        result[name] = {}
        for observer in ("normal", "silent"):
            groups = [records[c+"-"+observer] for c in loads.CORNERS]
            result[name][observer] = [d[0][2]-c[0][2]-b[0][2]+a[0][2]
                                      for a,b,c,d in zip(*groups, strict=True)]
    return result


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path)
    args = cli.parse_args()
    report = build(args.build) if args.build else loads.read(ARCHIVE)
    result = score(report)
    print(json.dumps(report if args.build else result, separators=(",", ":")))
