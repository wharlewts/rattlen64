"""Join a frozen C1 panel to the additional host observations. No scoring."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from tools.rom_runner.c1 import require, unpack

HERE = Path(__file__).resolve().parent
PANEL = "d1f29d6e7ec86c7f43a51a44b5d646c8769cfe2b973068f765291c803a8fc5ba"
SUBJECTS = ("chameleon_twist", "fifa_soccer_64_usa_en_fr_de", "jet_force_gemini",
            "mickey_s_speedway_usa_usa", "resident_evil_2", "yoshi_s_story")
CONTROLS = ("super_mario_64", "mario_party_3")
BUDGETS = {20_000_000: "short", 1_000_000_000: "full"}
GROUP = {
    "LAST": "cycles vi sp dp sync pi si p1 start",
    "CPU": "pc origin stack ra loops longest site status rises clears accepted",
    "DEV": "halt broke rsp current end freeze intr mask si_status tasks commands syncs replies",
}
EVENTS = {"PACKET": 5, "DMA": 3, "TRAP": 7}


def digest(raw):
    return sha256(raw).hexdigest()


def vector(trap):
    _, code, _, dest, _, _, status = trap
    base = 0xffffffffbfc00200 if status & 0x400000 else 0xffffffff80000000
    return dest == base + 384 or (code in (2, 3) and dest in (base, base + 128))


def split(raw):
    """Retain only complete observations and keep the ordinary bytes intact."""
    ordinary, rows, events = [], [], {tag: [] for tag in EVENTS}
    row = {}
    order = list(GROUP)
    part = 0
    for line in raw.splitlines(keepends=True):
        tag = line.partition(b" ")[0].decode("ascii")
        if tag in GROUP:
            require(order[part] == tag, "incomplete VI observation")
            keys = GROUP[tag].split()
            row.update(zip(keys, unpack(line.rstrip(b"\n").decode(), tag, len(keys))))
            part = (part + 1) % 3
            if not part:
                rows.append(row)
                row = {}
        elif tag in EVENTS:
            events[tag].append(unpack(line.rstrip(b"\n").decode(), tag, EVENTS[tag]))
        else:
            ordinary.append(line)
    require(rows and not part, "missing VI observations")
    return b"".join(ordinary), rows, events


def check_last(row, previous, seen):
    for key in GROUP["LAST"].split()[2:]:
        require(row[key] == previous.get(key, 0) or seen < row[key] <= row["cycles"],
                "bad last event")
    for key, counter in (("sp", "tasks"), ("dp", "commands"), ("sync", "syncs"), ("p1", "replies")):
        require(row[counter] >= previous.get(counter, 0)
                and (row[counter] > previous.get(counter, 0)) == (row[key] > seen),
                "activity timestamp disagrees with count")
    require(row["start"] <= row["p1"] <= row["si"] and row["sync"] <= row["dp"],
            "impossible activity order")
    require(row["intr"] < 64 and row["rises"] - row["clears"] == ((row["intr"] >> 3) & 1)
            and row["rises"] >= previous.get("rises", 0)
            and row["clears"] >= previous.get("clears", 0)
            and row["accepted"] >= previous.get("accepted", 0), "VI edge mismatch")


def check(rows, end):
    seen, stamp, run = 0, 0, 0
    previous = {}
    windows = {w["cycles"]: w for w in end["windows"]}
    for i, r in enumerate(rows):
        cycle = r["cycles"]
        require(r["vi"] == min(i + 1, end["vi"]) and
                (i < end["vi"] or i == len(rows) - 1), "missing VI")
        require(seen < cycle and r["longest"] <= r["loops"] <= cycle - seen, "bad timing")
        check_last(r, previous, seen)
        if i < end["vi"]:
            same = (r["pc"], r["origin"]) == (previous.get("pc", 0), previous.get("origin", 0))
            run = run + 1 if same else 0
            if run == 300 and not stamp:
                stamp = cycle
        if cycle in windows:
            w = windows.pop(cycle)
            require((r["pc"], r["origin"], r["tasks"], r["commands"], r["syncs"], r["replies"]) ==
                    (w["pc"], w["origin"], w["sp_tasks_run"], w["commands"], w["rdp_cmds"],
                     w["p1_reads"]), "C1 window mismatch")
        previous, seen = r, cycle
    require(not windows and seen == end["cycles"] and previous["vi"] == end["vi"]
            and stamp == end["stall"], "C1 endpoint mismatch")
    mi = end["mi_counts"][3]
    require((previous["rises"], previous["clears"], previous["accepted"]) ==
            (mi["rises"], mi["falls"], mi["entries"]), "wrong final VI edges")
    return next((r["vi"] for r in rows if r["cycles"] == stamp), None)


def compare(short, full, vi):
    require(short[0][:vi] == full[0][:vi], "prefix differs")
    for tag in EVENTS:
        require(short[1][tag] == [e for e in full[1][tag] if e[0] <= 20_000_000],
                "event prefix differs")


def summarize(rows, events, stamp):
    end = rows[-1]
    out = dict(self_branch_vis=sum(bool(r["loops"]) for r in rows[:end["vi"]]),
               last={k: end[k] for k in GROUP["LAST"].split()[2:]}, stamp_vi=stamp,
               vectors=[t[:3] + [t[5]] for t in events["TRAP"] if vector(t)],
               packet_headers=sorted(Counter(tuple(p[1:]) for p in events["PACKET"]).items()))
    if stamp:
        # C1 initializes previous PC/origin to (0, 0) before the first VI.
        base = 0 if stamp == 300 else rows[stamp - 301]["cycles"]
        start = rows[stamp - 1]
        tail = rows[stamp:end["vi"]]
        out.update(base=base, stamp=start["cycles"],
                   after={k: end[k] - start[k] for k in
                          "tasks commands syncs replies rises clears accepted".split()},
                   full_intervals=len(tail),
                   self_branch_intervals=sum(bool(r["loops"]) for r in tail),
                   sites=sorted(set(r["site"] for r in tail)),
                   irq_states=sorted(set((r["status"] & 7, r["intr"]) for r in tail)),
                   device_states=sorted(set((r["halt"], r["broke"], r["freeze"],
                                             r["current"] == r["end"]) for r in tail)))
    return out


def verify(panel, root, hashes):
    raw = (panel / "subset.json").read_bytes()
    require(digest(raw) == PANEL, "wrong C1 subset")
    targets = SUBJECTS + CONTROLS
    require(hashes.keys() == {f"{s}.{b}" for s in targets for b in BUDGETS}, "wrong panel")
    result = {}
    records = json.loads(raw)["rows"]
    for slug in targets:
        pair = []
        record = records[slug]
        for budget, label in BUDGETS.items():
            name = f"{slug}.{budget}"
            data = (root / name).read_bytes()
            require(digest(data) == hashes[name], "different diagnostic " + name)
            ordinary, rows, events = split(data)
            end = record[label]
            require(digest(ordinary) == end["log"] and ordinary == (panel / name).read_bytes(),
                    "different C1 projection " + name)
            stamp = check(rows, end)
            pair.append((rows, events))
        compare(*pair, record["short"]["vi"])
        require(bool(stamp) == (slug in SUBJECTS), "repeat control changed")
        result[slug] = summarize(rows, events, stamp)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("panel", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    expected = json.loads((HERE / "reference.json").read_text())
    print(json.dumps(verify(args.panel, args.directory, expected), sort_keys=True, indent=2))
