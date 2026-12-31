"""Decode private records from trace.rt. Values are unsigned big-endian words."""
from bisect import bisect_left
from hashlib import sha256
from typing import NamedTuple

import numpy as np

from boot_records import require


class Snapshot(NamedTuple):
    step: int
    pc: int
    intr: int
    mask: int
    status: int
    cause: int
    epc: int
    next_pc: int
    pi: int
    si: int
    vi: int
    polls: int


def events(path):
    data = np.memmap(path, dtype=">u4", mode="r").reshape((-1, 5))
    tag, step = data[:, 0], data[:, 1]
    require(np.all(step[1:] >= step[:-1]) and step[0] == 1 and step[-1] == 10**9,
            "unordered or incomplete timeline")
    require(np.all(((tag >= 11) & (tag <= 13)) | ((tag >= 20) & (tag <= 27))), "unknown event")
    return data


def snapshots(data):
    # Retain every early transition and both sides of each later DMA.
    kept = []
    for start in range(0, len(data), 1000000):
        part = data[start:start+1000000]
        idx = np.flatnonzero(part[:, 0] == 20) + start
        if not len(idx):
            continue
        rows = data[idx[:, None] + np.arange(5)]
        require(np.all(rows[:, :, 0] == np.arange(20, 25)) and
                np.all(rows[:, :, 1:3] == rows[:, :1, 1:3]), "split snapshot")
        counters = rows[:, 3:, 3:]
        require(np.all(counters[1:] >= counters[:-1]), "counter regression")
        changed = np.any(rows[1:, 3, 3:] != rows[:-1, 3, 3:], axis=1)
        keep = (rows[:, 0, 1] <= 24000000) | (rows[:, 0, 1] % 5000000 == 0)
        keep[0] = keep[-1] = True
        keep[1:] |= changed
        keep[:-1] |= changed
        kept.extend(Snapshot(*map(int, row[0, 1:3]), *map(int, row[:, 3:].flat)) for row in rows[keep])
    require(all(a.step < b.step and a.polls <= b.polls and a.si <= b.si and a.pi <= b.pi and
                a.vi <= b.vi for a, b in zip(kept, kept[1:])), "snapshot regression")
    return kept


def interval(data, start, end):
    i, j = (bisect_left(data[:, 1], step) for step in (start, end))
    return data[i:j]


def buttons(ram):
    # Channel 0, exactly one request byte and four successful response bytes.
    data = ram.lstrip(b"\xff")
    if len(data) >= 7 and data[:3] == b"\x01\x04\x01":
        return int.from_bytes(data[3:7], "big")
    return None


def controller(key, data, states, pad):
    pif = data[data[:, 0] == 25]
    require(len(pif) > 64 and list(pif[:64, 3]) == list(range(64)) and
            np.all(pif[:64, 1] == 1), "missing PIF reset")
    pulses = data[data[:, 0] == 26]
    expected = list(range(0, 10**9, 500000)) if key == "start" else []
    require([int(x) for x in pulses[:, 1]] == [s + 1 for s in expected] and
            list(pulses[:, 3]) == [pulse(s) for s in expected], "wrong pulse schedule")
    indices = data[data[:, 0] == 27]
    require(len(indices) == states[-1].polls, "missing or extra sample index")
    ram, bus = bytearray(64), bytearray(64)
    idx = reads = starts = sampled = during_start = supplied = 0
    first_read = first_start = None
    for prev, current in zip(states, states[1:]):
        if current.polls == prev.polls:
            continue
        require(current.polls == prev.polls + 1 and current.si == prev.si + 1, "lost poll")
        _, step, pc, vi, applied = map(int, indices[prev.polls])
        require((step, pc) == (current.step, current.pc) and
                max(prev.vi, current.vi - 1) <= vi <= current.vi, "misaligned sample index")
        sample = vi * 4
        want = pulse(step - 1) if key == "start" else int.from_bytes(pad[sample:sample+4], "big")
        require(applied == want, "unexpected applied pad")
        supplied += int(sample + 4 <= len(pad))
        while idx < len(pif) and pif[idx, 1] <= current.step:
            offset, value = map(int, pif[idx, 3:])
            ram[offset], bus[offset] = divmod(value, 256)
            idx += 1
        require(bus == ram, "PIF mismatch at SI read")
        during_start += int(key == 'start' and bool(pulse(current.step - 1)))
        reply = buttons(bus)
        if reply is None:
            continue
        require(reply == want, "unexpected P1 response")
        reads += 1
        sampled += int(sample + 4 <= len(pad))
        first_read = first_read or current.step
        if reply & 0x10000000:
            first_start = first_start or current.step
            starts += 1
    return dict(first_pif_change=int(pif[64, 1]), reads=reads, first_read=first_read,
                starts=starts, first_start=first_start, sampled=sampled, during_start=during_start,
                supplied_polls=supplied, sample_indices_sha256=sha256(indices[:, 3].tobytes()).hexdigest())


def pulse(step):
    return 0x10000000 if step >= 4000000 and step % 2000000 < 500000 else 0


def witness(data, start, end, expected):
    """Require each selected record once at the actual event boundary."""
    window = interval(data, start, end)
    for step, tag, pc, a, b in expected:
        rows = window[(window[:, 0] == tag) & (window[:, 1] == step)]
        require(len(rows) == 1 and tuple(rows[0, 2:]) == (pc, a, b), f"bad event at {step}")


def wait_path(data):
    # Arrival at PI completion, then the first backward edge and advancing reads.
    witness(data, 5192, 5271, [
        (5192, 13, 0x80000050, 0x0460000C, 0xFFFFF),
        (5222, 11, 0x800000C8, 0x04600010, 8),
        (5269, 12, 0x80000190, 0x80000130, 0x100000),
    ])
    first = interval(data, 5192, 5271)
    require(list(first[first[:, 0] == 12, 3]) == [0x8000017C, 0x80000130] and
            list(first[first[:, 2] == 0x80000130, 3]) == [0x400, 0x404], "unexpected IPL3 path")
    witness(data, 5758297, 5758298, [(5758297, 12, 0x800002B0, 0x80000400, 0xA4001550)])
    # Timer object, empty message queue, scheduler switch, optional idle callback.
    witness(data, 13531600, 13532030, [
        (13531668, 13, 0x8008B474, 0xA7014, 9905916),
        (13531676, 13, 0x8008B494, 0xA7018, 0x800A7020),
        (13531767, 12, 0x8008AAA4, 0x8008A8E0, 0x8008AAA8),
        (13531774, 13, 0x8008AAB4, 0x112310, 13531766),
        (13531776, 12, 0x8008AABC, 0x8008ABF0, 0x8008AAC0),
        (13531830, 11, 0x8008939C, 0xA7028, 0),
        (13531904, 13, 0x80089C60, 0xA7020, 0x800A2FA0),
        (13531917, 13, 0x80089C8C, 0xA2430, 0x800A29F0),
        (13532023, 11, 0x80004BFC, 0xA71E8, 0),
        (13532025, 11, 0x80004C04, 0xA71E8, 0),
        (13532025, 12, 0x80004C04, 0x80004C00, 0x80004BFC),
    ])
    witness(data, 13750311, 13750680, [
        (13750477, 13, 0x80089800, 0x04400010, 0),
        (13750507, 13, 0x80089AA8, 0x1122C8, 0x801122D0),
        (13750597, 13, 0x80089C8C, 0xA2430, 0x801110E8),
        (13750679, 11, 0x800893F8, 0x1122C8, 0x801122D0),
    ])


def producer(data, states):
    wait_path(data)
    witness(data, 23437680, 23439845, [
        (23437845, 13, 0x80089AA8, 0x1122BC, 0x801122E8),
        (23438299, 11, 0x800893F8, 0x1122BC, 0x801122E8),
        (23438386, 11, 0x8008AA1C, 0xA7018, 0x800A7020),
        (23438439, 13, 0x80089F80, 0xA7038, 0x800A7038),
        (23438443, 13, 0x80089F90, 0xA7028, 1),
        (23438449, 11, 0x80089C6C, 0xA7020, 0x800A2FA0),
        (23439072, 13, 0x80089C8C, 0xA2430, 0x800A2FA0),
        (23439145, 11, 0x800893D4, 0xA7028, 1),
        (23439169, 13, 0x80089444, 0xA7028, 0),
        (23439416, 13, 0x8008BC04, 0x04800010, 0x1FC007C0),
        (23439844, 13, 0x8008BC04, 0x04800004, 0x1FC007C0),
    ])
    by_step = {s.step: s for s in states}
    for step, intr, mask, status, cause in [
        (5192, 16, 0, 0x34000000, 0x30000000),
        (13750312, 8, 63, 0x2000FF03, 0x400),
        (13750477, 0, 63, 0x2000FF00, 0),
        (23437683, 0, 63, 0xFF01, 0x8000),
        (23437684, 0, 63, 0xFF03, 0x8000),
        (23437814, 0, 63, 0xFF00, 0),
        (23439416, 2, 63, 0xFF01, 0x400),
    ]:
        require(step in by_step and by_step[step][2:6] == (intr, mask, status, cause),
                f"unexpected interrupt at {step}")
    for step, epc in [(13750312, 0x80004C00), (23437684, 0x8008B0E4)]:
        require(by_step[step][6:8] == (epc, 0x80000180), "missing exception vector")
    return dict(first_repeat="80000130", idle_pc="80004C00", wait="timer message",
                queue="800A7020", thread="800A2FA0", manager="801110E8",
                timer_irq=by_step[23437684]._asdict(), posted=23438443, consumed=23439169)


def analyze(key, path, result, pad):
    data = events(path)
    states = snapshots(data)
    short = next(s for s in states if s.step == 20000000)
    final = states[-1]
    require(f"{short.next_pc:08X}" == result["checkpoint"][2], "checkpoint PC mismatch")
    require((short.vi, short.polls) == tuple(int(result["checkpoint"][i]) for i in (3, 7))
            and (final.step, final.vi, final.polls, f"{final.next_pc:08X}") ==
            (result["steps"], result["vi"], result["polls"], result["pc"]), "counter mismatch")
    response = controller(key, data, states, pad.read_bytes())
    require(response["during_start"] == result["start_polls"] and
            response["supplied_polls"] == result["polls_with_sample"], "incorrect stimulus count")
    first_pi = next(s for s in states if s.pi)
    first_si = next(s for s in states if s.si)
    first_poll = next(s for s in states if s.polls)
    row = dict(checkpoint=short._asdict(), final=final._asdict(), controller=response,
               first_pi=first_pi._asdict(), first_si=first_si._asdict(), first_poll=first_poll.step,
               checkpoint_playback=short.polls > 0 and bool(response["first_read"] and
                                                           response["first_read"] <= short.step))
    if key != "control":
        require((first_pi.step, first_si.step, first_poll.step) == (5192, 23439416, 23439844)
                and (short.pi, short.si, short.polls) == (1, 0, 0)
                and response["first_pif_change"] == first_si.step, "different initial wait")
        row["producer"] = producer(data, states)
        row["second_pi"] = next(s.step for s in states if s.pi == 2)
        # Compare all observed short-window events except the stimulus itself.
        prefix = interval(data, 1, 20000001)
        h = sha256()
        for start in range(0, len(prefix), 1000000):
            chunk = prefix[start:start+1000000]
            h.update(chunk[chunk[:, 0] != 26].tobytes())
        row["prefix_sha256"] = h.hexdigest()
    return row
