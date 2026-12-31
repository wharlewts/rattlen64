"""Validate default-mode C1 stdout. Retain every window for later comparisons."""
from pathlib import Path
import re

FIELDS = ("cycles vi pc origin sp_tasks_run rdp_cmds commands pi_dmas si_dmas ctrl_polls "
          "with_pad samples exc0 confirmed exc10 tlb_refills stall first_dp first_sync crc mi p1_reads").split()
PERSISTENT = ("stall", "first_dp", "first_sync")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unpack(line, tag, size):
    name, *fields = line.split(" ")
    require(name == tag and len(fields) == size and all(
        re.fullmatch(r"0|[1-9][0-9]{0,19}", x) for x in fields), "invalid " + tag)
    values = list(map(int, fields))
    require(max(values) < 1 << 64, "field overflow")
    return values


def edge(line):
    cycle, pc, status, cause, mi, dest, ip, accepted = unpack(line, "EDGE", 8)
    require(status < 2**32 and cause < 2**32 and mi < 64 and not status & 2,
            "invalid pre-step state")
    expected = status & ((cause & 0xFB00) | (1024 if mi else 0))
    vector = 0xFFFFFFFFBFC00380 if status & 0x400000 else 0xFFFFFFFF80000180
    eligible = bool(status & 7 == 1 and expected)
    require(ip == expected and accepted == eligible and (not eligible or dest == vector),
            "invalid IRQ witness")
    return dict(cycle=cycle, pc=pc, status=status, cause=cause, mi=mi,
                dest=dest, ip=ip, accepted=accepted)


def window(line, tag, prev, pad_size, edges):
    row = dict(zip(FIELDS, unpack(line, tag, len(FIELDS))))
    require(all(row[k] >= prev.get(k, 0) for k in FIELDS
                if k not in {"pc", "origin", "crc", "mi"}), "counter decreased")
    elapsed = row["cycles"] - prev.get("cycles", 0)
    require(elapsed > 0 or (prev == row and tag == "END"), "invalid window timing")
    for key in PERSISTENT:
        if row[key] and not prev.get(key):
            require(row[key] > prev.get("cycles", 0), "retroactive first event")
        require(row[key] <= row["cycles"] and prev.get(key, 0) in (0, row[key]),
                "first event changed")
    require(bool(row["first_dp"]) == bool(row["commands"]) and
            bool(row["first_sync"]) == bool(row["rdp_cmds"]), "missing DP event")
    require(row["mi"] < 64 and row["crc"] < 2**32 and row["origin"] < 2**32,
            "bad window value")
    require(row["samples"] <= row["with_pad"] <= row["p1_reads"] <= row["ctrl_polls"]
            and row["samples"] <= min(pad_size // 4, row["vi"] + 1)
            and bool(row["samples"]) == bool(row["with_pad"])
            and row["confirmed"] <= row["exc0"] <= row["cycles"], "impossible count")
    delta = {k: row[k] - prev.get(k, 0) for k in FIELDS}
    available = min(pad_size // 4, row["vi"] + int(tag == "END"))
    require(delta["samples"] <= max(0, available - prev.get("vi", 0)),
            "too many sampled VI indices in interval")
    require(delta["rdp_cmds"] <= delta["commands"] and
            (not row["first_sync"] or 0 < row["first_dp"] <= row["first_sync"]),
            "DP sync without command")
    require(delta["samples"] <= delta["with_pad"] <= delta["p1_reads"] <=
            delta["ctrl_polls"] <= delta["si_dmas"] <= elapsed and delta["vi"] <= elapsed and
            delta["confirmed"] <= delta["exc0"] <= elapsed, "invalid window increments")
    if prev.get("vi", 0) >= pad_size // 4:
        require(delta["with_pad"] == 0, "read past supplied stream")
    if row["vi"] < pad_size // 4:
        require(row["p1_reads"] == row["with_pad"], "omitted supplied reads")
    for accepted, count in ((0, row["exc0"] - row["confirmed"]), (1, row["confirmed"])):
        first = [e["cycle"] for e in edges if e["accepted"] == accepted]
        require(len(first) == int(bool(count)) and
                (not first or first[0] + count - 1 <= row["cycles"]), "wrong first edge")
    return row


def sources(lines, end, edges):
    mi, ip = [], []
    for index in range(6):
        bit, rises, falls, entries = unpack(lines[index], "MI", 4)
        require(bit == index and rises - falls == ((end["mi"] >> bit) & 1)
                and rises <= end["cycles"], "MI edge imbalance")
        mi.append(dict(rises=rises, falls=falls, entries=entries))
    for index in range(8):
        bit, entries = unpack(lines[6 + index], "IP", 2)
        require(bit == index and entries <= end["confirmed"], "invalid pending count")
        ip.append(entries)
    require(max(x["entries"] for x in mi) <= ip[2] <= sum(x["entries"] for x in mi)
            and sum(ip) >= end["confirmed"], "missing enabled source")
    for event in edges:
        if event["accepted"]:
            for bit, count in enumerate(ip):
                seen = int(bool(event["ip"] & (1 << (bit + 8))))
                require(seen <= count <= end["confirmed"] - 1 + seen, "wrong first IP source")
            if event["ip"] & 1024:
                for bit, record in enumerate(mi):
                    seen = int(bool(event["mi"] & (1 << bit)))
                    require(seen <= record["entries"] <= ip[2] - 1 + seen, "wrong first MI source")
    require(all(not item["entries"] or item["rises"] for item in mi), "MI without assertion")
    return mi, ip


def parse(log: Path, steps: int, tv: int, eeprom: int, pad_size: int) -> dict:
    raw = log.read_bytes()
    lines = raw.decode("ascii").splitlines()
    require(len(lines) >= 16 and raw.endswith(b"\n"), "incomplete C1 log")
    limit, video, save, size, seed = unpack(lines[0], "C1", 5)
    require((limit, video, save, size) == (steps, tv, eeprom, pad_size)
            and 0 < limit <= 10**9 and video in (0, 1) and save in (4, 16)
            and size % 4 == 0 and seed in (63, 120, 145, 133), "wrong configuration")
    windows, edges, prev, cycle = [], [], {}, 0
    for line in lines[1:-15]:
        if line.startswith("EDGE "):
            event = edge(line)
            require(event["cycle"] > cycle, "out-of-order edge")
            edges.append(event)
            cycle = event["cycle"]
        else:
            prev = window(line, "TICK", prev, size, edges)
            require(prev["vi"] == 60 * (len(windows) + 1) and prev["cycles"] >= cycle,
                    "bad tick sequence")
            windows.append(prev)
            cycle = prev["cycles"]
    end = window(lines[-1], "END", prev, size, edges)
    require(cycle <= end["cycles"] <= limit and end["vi"] <= 10_000 and
            (end["cycles"] == limit or end["vi"] == 10_000)
            and end["vi"] // 60 == len(windows), "wrong horizon or missing window")
    mi, ip = sources(lines[-15:-1], end, edges)
    windows.append(end)
    crcs = [w["crc"] for w in windows if w["crc"]]
    return dict(end, cic_seed=seed, edges=edges, windows=windows, mi_counts=mi, ip_counts=ip,
                unique_fb_crcs=len(set(crcs)), frame_changes=sum(a != b for a, b in zip(crcs, crcs[1:])),
                stall_detected=bool(end["stall"]), exc_counts={"0": end["exc0"], "10": end["exc10"]})
