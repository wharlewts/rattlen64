"""Check primer publication and the subsequent three silent ELF warm steps series."""
from audit_pair import require
from count_drift_trace import record, Window

COLUMNS = ("step start end tick count half count_wait refresh prior_bus bus "
           "line_tick index next_line next_index")


def parse(data, runs):
    lines = data.decode("ascii").splitlines()
    markers = [record(line, "DC", 4) for line in lines[:2]]
    require([m[0] for m in markers] == [0x800043b0, 0x800043fc], "wrong publication markers")
    samples = [record(line, "DW", 14) for line in lines[2:]]
    previous, cycle = -1, runs["vi"][0][-1][2]
    for row in samples:
        step, start, end, tick = row[:4]
        require(previous < step <= 85000 and start == cycle+step-previous-1 and tick == 6*start+3
                and end > start + int(step > 0), "broken wake trace")
        previous, cycle = step, end
    require(samples[0][0] == 0, "missing warm entry")
    for w in map(Window._make, runs["windows"]):
        if w.step <= 85000:
            last = next(row for row in reversed(samples) if row[0] < w.step)
            require(last[2] + w.step-last[0]-1 == w.cycle, "wake trace disagrees with sampled timing")
    return [m[1:] for m in markers], samples


def reduce_wake(data, runs):
    markers, rows = zip(*(parse(blob, run) for blob, run in zip(data, runs, strict=True)), strict=True)
    deltas, reset = [], []
    for group in zip(*rows, strict=True):
        step = group[0][0]
        require(all(r[0] == step for r in group), "stall inventories differ")
        if step in (33, 34):
            reset.append(group)
        if len({r[2]-r[1] for r in group}) > 1:
            deltas.append(group)
    return dict(crc=markers, reset=reset, differences=deltas, columns=COLUMNS, records=len(rows[0]))


def service(row):
    """Test 6/11-MClock fill service and slot-zero eligibility at a changing stall."""
    step, start, end, tick, _, _, _, enabled, prior, bus, line, index, after, cursor = row
    require(tick == 6*start+3 and enabled == 0x20000 and after == line and prior <= tick,
            "wrong refresh control")
    arb = -(-tick//9)*9+54
    nominal = line+2958
    refresh = index == 0 and nominal <= arb
    if refresh:
        require(cursor > 0, "due refresh skipped")
        ready = max(prior, -(-nominal//9)*9)+486
    else:
        require(index or not cursor, "early refresh")
        ready = prior
    duration = bus-max(arb, ready)
    require(duration in (54, 99), "unexplained bus service")
    completion = -(-(bus+81)//6)*6+12
    require((completion-tick)//6 == end-start, "unexplained stall")
    return refresh and ready > arb


def crc(markers, run):
    (entry_step, entry_clock, init), (exit_step, exit_clock, xors) = markers
    # 48-byte header + 98 x 40-byte records + 4-byte END!, 32 bits per word.
    # The linked silent loop has 193 fixed instructions per word plus conditional XORs.
    words = (48+98*40+4)//4
    require(init == 0 and 0 <= xors <= 32*words and exit_step-entry_step == words*193+xors,
            "wrong CRC instruction count")
    require(entry_step > run["primer_end"][0] and entry_clock > run["primer_end"][1]
            and run["primer_steps"] > exit_step and run["vi"][0][-1][2] > exit_clock,
            "wrong CRC boundaries")
    return dict(xors=xors, steps=exit_step-entry_step, cycles=exit_clock-entry_clock,
                other_steps=run["primer_steps"]-(exit_step-entry_step))


def check_wake(wake, runs):
    require(wake["columns"] == COLUMNS and 0 < wake["records"] <= 85001, "wrong wake inventory")
    publication = [crc(m, r) for m, r in zip(wake["crc"], runs, strict=True)]
    require(len({r["other_steps"] for r in publication}) == 1, "other instruction drift")
    require(len({tuple(r["primer_end"]) for r in runs}) == 1, "early primer drift")
    require(len(wake["reset"]) == 2 and wake["differences"], "missing wake boundaries")
    zero = []
    for i, run in enumerate(runs):
        a, b = (g[i] for g in wake["reset"])
        require(a[0] == 33 and a[4:7] == [0, 0, 1] and b[0] == 34 and a[2] == b[1]
                and b[4:7] == [0, 1, 0] and b[2] == run["vi"][0][-1][2]+46, "wrong Count reset")
        zero.append(b[2])
    offset = [0]*3
    refreshes = [[], [], []]
    last = 34
    for group in wake["differences"]:
        step = group[0][0]
        require(last < step < min(r["windows"][33][0] for r in runs) and len(group) == 3
                and len({r[2]-r[1] for r in group}) > 1, "wrong drift location")
        for i, row in enumerate(group):
            require(row[0] == step and row[1]-zero[i]-offset[i] == group[0][1]-zero[0],
                    "unexplained prior timing change")
            require(2*row[4]+row[5] == row[2]-zero[i]+1, "wrong post-reset Count")
            if service(row):
                refreshes[i].append(step)
            offset[i] += row[2]-row[1]-(group[0][2]-group[0][1])
        last = step
    for idx in (33, 34):
        for i, run in enumerate(runs):
            w = Window(*run["windows"][idx])
            require(w.cycle-zero[i]-offset[i] == runs[0]["windows"][idx][1]-zero[0]
                    and (w.cycle-zero[i]+1)%2 == w.half, "wrong half-phase at trial")
    return dict(crc=publication, changing_steps=len(wake["differences"]),
                elapsed_delta=offset, blocking_refresh_steps=refreshes)
