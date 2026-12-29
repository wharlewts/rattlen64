"""AI service diagnostic. Replay only the pinned pipeline jobs on local host binaries."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from log_review import HERE, AI, HASH, ledger, profile, require, session


def digest(data):
    return sha256(data).hexdigest()


def jobs():
    return {k: v for k, v in ledger().items() if profile(k) in AI and k.endswith("-pipeline")}


def history(matrix, lane, job):
    key = job["job"]
    p = matrix / f"matrix-final-{lane}-lane"
    runners = [x.split()[0] for x in (p/"hashes").read_text().splitlines()]
    token = json.loads((p/"inputs").read_bytes())[key]
    version = "framed" if lane == "overlap" else "drain"
    primer, steps, words, _ = session(p, job, version, -1, token, runners=runners)
    name = profile(key) + ("-silent" if "-silent-" in key else "")
    stdout = (p/"replayed"/key/(name+".log")).read_bytes()
    return name, token, stdout, words, primer, steps


def replay(matrix, cold, warm, binaries, scratch):
    scratch.mkdir(mode=0o700)
    for lane in ("overlap", "wait"):
        for key, job in jobs().items():
            name, token, stdout, _, primer, _ = history(matrix, lane, job)
            path = warm/key.split("-next")[0] if primer else cold
            rom = (path/(name+".z64")).read_bytes()
            require(digest(rom) == job["image"], "wrong image")
            reset = "warm" if primer else "cold"
            exe = (binaries/f"ai-{lane}-{reset}").resolve()
            out = scratch/(lane+"-"+key)
            out.mkdir()
            meta = dict(job=key, reset=reset, image=digest(rom), runner=digest(exe.read_bytes()),
                        domain="I_boot", controller="none", memory=8 << 20, pipeline=True,
                        steps=50000000, token=token, stdout=digest(stdout))
            (out/"manifest").write_text(json.dumps(meta))
            with tempfile.TemporaryDirectory(dir=out) as tmp:
                image = Path(tmp).resolve()/"input"
                with image.open("wb") as f:
                    f.write(rom)
                    f.seek(0x03F00FC0)
                    f.write(token.to_bytes(8, "big"))
                run = subprocess.run([exe, image, "50000000", "--pipeline"],
                                     capture_output=True, timeout=120, check=True)
            require(run.stdout == stdout, "observer changed stdout")
            (out/"stdout").write_bytes(run.stdout)
            (out/"trace").write_bytes(run.stderr)


HORIZONS = (36, 37, 38, 200000)
PERIOD = 1520 * 93750000 // 48681812
SAMPLES = {
    "next_zero": [(0x7B0, 0x7B4, 0x7B8), (0x7EC, 0x80C, 0x810)],
    "next_paused": [(0x7C0, 0x7C4, 0x7C8), (0x7F4, 0x7F8, 0x7FC),
                    (0x824, 0x828, 0x82C), (0x854, 0x874, 0x878)],
}
TARGET = {"next_zero": (2259, 1), "next_paused": (2404, 3)}


def advance(state, clocks):
    """Independent event jumps, bounded to the diagnostic states and no further writes."""
    enabled, rate, slots, head, tail, ready, timer, phase, used, done = state
    require(rate == 1519 and 0 <= phase < PERIOD and 0 < timer <= 38 and
            0 <= ready <= 16 and slots in (0, 1, 2), "bad AI state")
    raised = 0
    while clocks:
        moving = enabled and slots and ready <= 8
        dt = min(clocks, PERIOD - phase, timer if moving else clocks)
        phase += dt
        clocks -= dt
        if phase == PERIOD:
            phase = 0
            if ready >= 4:
                ready -= 4
                used += 4
        # A sample can unblock DMA on the same clock.
        if enabled and slots and ready <= 8:
            timer -= dt if moving else 1
            if not timer:
                require(head >= 8 and head % 8 == 0, "unaligned head")
                timer = 38
                head -= 8
                ready += 8
                if not head:
                    done += 1
                    raised |= int(slots == 2)
                    head, tail, slots = tail, 0, int(tail > 0)
    return [raised, slots, head, tail, ready, timer, phase, used, done]


def parse(trace, group, steps):
    records, batches = {}, {}
    last = -1
    for line in trace.splitlines():
        kind, *fields = line.split()
        row = list(map(int, fields))
        if kind == "AI":
            require(len(row) == 22 and last < row[1] < steps and row[3] < row[4],
                    "invalid event")
            last = row[1]
            records.setdefault((row[0], row[2]), []).append(row)
        else:
            require(kind == "AB" and len(row) == 12 and row[0] == last and row[2] == 1,
                    "split/batched disagreement or malformed result")
            batches.setdefault(last, []).append(row)
    starts = [0x7AC] if group == "next_zero" else [0x7BC, 0x820]
    trials = range(2251, 2281) if group == "next_zero" else range(2401, 2419)
    require({c for c, pc in records} == set(trials), "wrong trials")
    checked = {}
    for c in trials:
        for pc in starts:
            row, = records[c, pc]
            actual = batches.pop(row[1])
            expected = [[row[1], n, 1, *advance(row[5:15], n)] for n in HORIZONS]
            require(actual == expected, "unexpected isolated DMA state")
            checked[c, pc] = row
    require(not batches, "extra isolation runs")
    return records, checked


def readbacks(records, checked, group):
    results = {}
    for case in sorted({c for c, pc in checked}):
        for index, pcs in enumerate(SAMPLES[group], 1):
            status, length, mi = [records[case, pc][-1] for pc in pcs]
            require(status[1] < length[1] < mi[1], "read order")
            size = min(length[17], 32) if group == "next_zero" else length[17]
            results[case, index] = (status[16] & 0xc0000001) | (size << 3) | (mi[18] & 4)
    return results


def window(group, records, checked):
    case, index = TARGET[group]
    anchor = checked[case, 0x7AC if index == 1 else 0x820]
    require(anchor[5:12] == [1, 1519, 1, 8, 0, 0, 37], "wrong anchor")
    events = []
    for i, pc in enumerate(SAMPLES[group][index-1]):
        row, = records[case, pc]
        dt = row[4] - anchor[4]
        require(row[1] == anchor[1]+i+1 and dt > 0, "window discontinuity")
        require(row[7:15] == advance(anchor[5:15], dt)[1:], "live service")
        events.append([dt, row[16+i] & (0xc0000001, 0xffffffff, 4)[i], row[11]])
    require(0 < events[0][0] < 37 <= events[1][0] < events[2][0] and
            events[0][1] == 1 << 30 and events[1][1] == 0 and
            row[10] == 8 and row[13] == anchor[13] and row[14] == anchor[14]+1,
            "unexpected eight-byte timing")
    if index == 3:
        for pc in [0x7BC, *SAMPLES[group][0], *SAMPLES[group][1]]:
            x, = records[case, pc]
            require(x[5:12] == [0, 1519, 1, 8, 0, 0, 38], "disabled queue changed")
    return events


def visits(group, predicted):
    import campaign
    result = {}
    for visit in ("initial", "repeat"):
        path = HERE.parents[1]/"docs/validation"/f"architecture-{visit}.json"
        panel = json.loads(path.read_bytes())
        require((panel["domain"], panel["reset"], panel["memory_bytes"], panel["controller_inputs"])
                == ("I_boot", "warm", 8 << 20, "none"), "wrong scope")
        block, = [b for b in panel["blocks"].values() if b["group"] == group]
        same = [next(j["image"] for k, j in jobs().items() if k.startswith("obs-") and
                     profile(k) == group and ("-silent-" in k) == s) for s in (False, True)]
        require((same == block["rom_sha256"]) == (visit == "repeat"), "changed panel")
        require([r["silent"] for r in block["runs"]] == [False, True]*3, "wrong order")
        rows = []
        for r in block["runs"]:
            changes = panel["outputs"][r["digest"]]
            require(r["unresolved"] == len(changes), "bad archive count")
            obs = campaign.restore(group, r["digest"], changes, block.get("original_predictions", []))
            require(obs.keys() == predicted.keys(), "incomplete panel")
            rows.append([[c, i, obs[c, i]] for c, i in obs if obs[c, i] != predicted[c, i]])
        result[visit] = dict(archive=digest(path.read_bytes()), misses=rows)
    return result


def reduce_one(matrix, scratch, lane, key, job):
    group = profile(key)
    _, token, stdout, words, primer, steps = history(matrix, lane, job)
    directory = scratch/(lane+"-"+key)
    m = json.loads((directory/"manifest").read_bytes())
    reset = "warm" if primer else "cold"
    require(m == dict(job=key, reset=reset, image=job["image"], runner=m["runner"],
                      domain="I_boot", controller="none", memory=8 << 20, pipeline=True,
                      steps=50000000, token=token, stdout=digest(stdout)) and
            (directory/"stdout").read_bytes() == stdout, "replay identity")
    text = (directory/"trace").read_bytes()
    records, checked = parse(text.decode(), group, steps)
    sample = window(group, records, checked)
    measured = readbacks(records, checked, group)
    import campaign
    expected = campaign.model(group)
    require([(k, b) for k, b, c in words] == list(expected.items())[:len(words)],
            "wrong guest predictions or order")
    changes = [[*k, c] for k, b, c in words if b != c]
    require(all(measured[k] == c for k, _, c in words if k in measured)
            and all((c, i) in measured for c, i, v in changes), "packed mismatch")
    if primer:
        require(len(words) == len(expected), "short discovery")
    else:
        require(len(changes) == 1 and words[-1][0] == TARGET[group], "wrong stop")
    row = dict(trace=digest(text), primer=primer, steps=steps, rows=len(words),
               batches=len(checked)*len(HORIZONS), sampled=sum(k in measured for k, _, _ in words))
    return reset, m["runner"], row, sample, changes


def reduce_all(matrix, scratch):
    output = dict(ledger=HASH, patch=digest((HERE/"ai-window.patch").read_bytes()),
                  plan=digest((HERE/"ai-plan.md").read_bytes()), lanes={}, warm={})
    for lane in ("overlap", "wait"):
        data = dict(runners={}, jobs={}, windows={})
        for key, job in jobs().items():
            group = profile(key)
            reset, runner, row, sample, changes = reduce_one(matrix, scratch, lane, key, job)
            require(data["runners"].setdefault(reset, runner) == runner and
                    data["windows"].setdefault(group, sample) == sample, "unmatched runs")
            data["jobs"][key] = row
            if reset == "warm":
                require(output["warm"].setdefault(group, dict(changes=changes))["changes"]
                        == changes, "warm divergence")
            else:
                row["stop"], = changes
        output["lanes"][lane] = data
    import campaign
    for group, item in output["warm"].items():
        predicted = campaign.model(group)
        predicted.update({(c, i): v for c, i, v in item["changes"]})
        item["visits"] = visits(group, predicted)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("matrix", type=Path)
    parser.add_argument("scratch", type=Path)
    parser.add_argument("--replay", nargs=3, type=Path, metavar=("COLD", "WARM", "BINARIES"))
    args = parser.parse_args()
    if args.replay:
        replay(args.matrix, *args.replay, args.scratch)
    print(json.dumps(reduce_all(args.matrix, args.scratch), indent=2))
