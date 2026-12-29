"""Account for early DP progress and the terminal interrupt at N64 step boundaries."""
from argparse import ArgumentParser
from itertools import product
import json
from pathlib import Path

from log_review import HERE, HASH, ledger, profile, require, session

ARCHIVE = HERE / "dp-window.json"
BASE = 0x2e0000
GROUPS = dict(flush=1751, progress=2561, terminal=2621, earlyack=2761)
MODELS = dict(overlap="framed", wait="drain")


def jobs():
    for group, silent, warm in product(GROUPS, ("", "-silent"), (False, True)):
        prefix = "obs-"+group if warm else "build"
        yield f"{prefix}-next_{group}{silent}-pipeline"


def lengths(group):
    if group == "flush":
        return [2048]*3
    return [2048]*4 if group == "progress" else [70, 70, 78, 78]


def extract(path, group):
    pc = 0x800007e4 if group in ("flush", "progress") else 0x80000824
    start = str(pc).encode()
    rows, window = [], []
    active = False
    with path.open("rb") as f:
        for line in f:
            if not active:
                if line.split(None, 3)[2] != start:
                    continue
                active = True
                window = []
            tag, *fields = line.split()
            require(tag == b"DP" and len(fields) == 17, "bad DP snapshot")
            row = list(map(int, fields))
            if len(window) < 7:
                require(row[1] == pc+4*len(window), "missing instruction")
                window.append(row)
                continue
            if row[5] == row[6] or row[8]:
                rows.append(pack(window, row))
                active = False
                if len(rows) == len(lengths(group)):
                    break
            else:
                require(row[4] <= row[5] < row[6] and row[7] == 0, "nonmonotone progress")
    require(len(rows) == len(lengths(group)), "incomplete DP submissions")
    return rows


def pack(window, terminal):
    for i, row in enumerate(window):
        require(row[0] == window[0][0]+i and row[7:9] == [0, 0], "early IRQ")
        if i:
            require(row[2] == window[i-1][3] and row[4] == window[i-1][5], "discontinuity")
    end = window[1][6]
    require(all(r[6] == end for r in window[1:]) and window[1][5] == BASE, "bad submission")
    require(terminal[6] == terminal[5] == end and terminal[4] < end and
            terminal[7:9] == [0, 32], "terminal CURRENT and IRQ separated")
    require(window[2][13] == window[2][9] and window[4][14] == window[4][9]
            and window[5][15] == window[5][5] and window[6][16] & 32 == 0, "readback")
    return dict(clocks=[r[3]-r[2] for r in window], control=window[3][10],
                status=[window[2][13] & 0x777, window[4][14] & 0x777],
                current=[r[5]-BASE for r in window[1:]], end=end-BASE,
                terminal=[terminal[2]-window[1][3], terminal[3]-window[1][3],
                          terminal[4]-BASE, terminal[5]-BASE, terminal[7], terminal[8]])


def build(traces, root):
    entries = ledger()
    records = {}
    for mode, version in MODELS.items():
        folder = root/("matrix-final-"+mode+"-lane")
        inputs = json.loads((folder/"inputs").read_bytes())
        runners = [line.split()[0] for line in (folder/"hashes").read_text().splitlines()]
        records[mode] = {}
        for key in jobs():
            group = profile(key)[5:]
            words = session(folder, entries[key], version, -1, inputs[key], runners=runners)[2]
            got = {k: obs for k, _, obs in words}
            rows = extract(traces/(mode+"-"+key), group)
            for cid, r in enumerate(rows, GROUPS[group]):
                values = [*r["status"], 0 if group == "flush" else BASE+r["current"][4], 0]
                for i, v in enumerate(values, 1):
                    if key.startswith("obs-") or (cid == GROUPS[group] and i == 1):
                        require(got[cid, i] == v, "mismatched guest word")
            records[mode][key] = rows
    return dict(ledger=HASH, records=records)


def score(doc):
    records = doc["records"]
    require(doc["ledger"] == HASH and set(records) == set(MODELS), "wrong builds")
    changes = {}
    for mode, data in records.items():
        require(set(data) == set(jobs()), "incomplete DP reports")
        for key, rows in data.items():
            group = profile(key)[5:]
            for i, (r, length) in enumerate(zip(rows, lengths(group), strict=True)):
                latch = group != "earlyack" and i in (1, 2) and (group != "flush" or i == 1)
                require(r["control"] == (32 if latch else 16) and r["end"] == length*8, "control")
                require(r["status"] == [0x120, 0x164 if latch else 0x160], "status")
                offsets = r["current"]
                require(len(offsets) == 6 and offsets[:3] == [0]*3 and
                        all(x % 8 == 0 for x in offsets) and
                        0 < offsets[3] < offsets[4] < offsets[5] < length*8, "CURRENT")
                lo, hi, before, end, prev, irq = r["terminal"]
                require(0 < lo < hi and offsets[5] <= before < end == length*8 and
                        (prev, irq) == (0, 32), "terminal step")
                require(len(r["clocks"]) == 7 and min(r["clocks"]) > 0, "clocks")
                if mode == "wait" and key.startswith("obs-") and group != "flush":
                    a = records["overlap"][key][i]
                    if a["current"][4] != offsets[4]:
                        require(key not in changes, "duplicate changed word")
                        changes[key] = [GROUPS[group]+i, a["current"][4], offsets[4],
                                        a["clocks"][2:6], r["clocks"][2:6]]
    return changes


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build", nargs=2, type=Path, metavar=("TRACES", "MATRICES"))
    args = parser.parse_args()
    doc = build(*args.build) if args.build else json.loads(ARCHIVE.read_bytes())
    result = score(doc)
    print(json.dumps(doc if args.build else result, separators=(",", ":")))
