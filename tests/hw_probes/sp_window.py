"""Validate the four opposing IP2 job families using bounded, model-only queue traces."""
import argparse
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from audit_pair import digest, require
import offsets
import phase
import repeat_ip2
import run
import sp_queue
import swap_ip2

ROOT = Path(__file__).resolve().parents[2] / "tools/timing_candidate"
sys.path.insert(0, str(ROOT))
import log_review as log

PANELS = dict(repeat=repeat_ip2, swap=swap_ip2, phase=phase, offsets=offsets)
MODELS = {"overlap": "framed", "wait": "drain"}
RECEIPT = ROOT / "sp-window.json"


def inventory(matrix, model, jobs):
    folder = matrix / ("matrix-final-" + model + "-lane")
    hashes = (folder / "hashes").read_bytes()
    counts, inputs = log.inventory(folder, jobs, digest(hashes))
    runners = [r.split()[0] for r in hashes.decode().splitlines()]
    ref = json.loads((ROOT / "rdp-replay.json").read_bytes())
    require(runners == ref["runners"]["final-"+model+"-lane"], "wrong original runners")
    return folder, counts, inputs, runners


def selections():
    for group, warm, silent in product(PANELS, (False, True), (False, True)):
        profile = "next_" + group + ("-silent" if silent else "")
        name = ("obs-" + group if warm else "build") + "-" + profile + "-pipeline"
        yield name, profile, group, warm


def execute(binary, image, token, raw):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder)/"probe.z64"
        with path.open("wb") as f:
            f.write(image)
            f.seek(0x03F00FC0)
            f.write(token.to_bytes(8, "big"))
        proc = subprocess.run([binary.resolve(), path, str(run.LIMIT), "--pipeline"],
                              timeout=120, capture_output=True, check=True)
        require(proc.stdout == raw, "changed stdout")
        return proc.stderr


def replay(args):
    jobs = log.ledger()
    catalogs = {m: inventory(args.matrix, m, jobs) for m in MODELS}

    require(catalogs["overlap"][2] == catalogs["wait"][2], "unmatched inputs")

    def one(task):
        model, (job, profile, group, warm) = task
        folder, counts, inputs, runners = catalogs[model]
        ledger = jobs[job]
        _, steps, words, _ = log.session(folder, ledger, MODELS[model], counts[job],
                                          inputs[job], runners=runners)
        directory = args.snapshot / ("obs-" + group) if warm else args.build
        image = (directory / (profile + ".z64")).read_bytes()
        require(digest(image) == ledger["image"], "wrong image")
        binary = args.runners / ("sp2-" + model + ("-warm" if warm else "-cold"))
        raw = (folder / "replayed" / job / (profile + ".log")).read_bytes()
        trace = execute(binary, image, inputs[job], raw)
        return model, job, reduce_rows(group, steps, words, trace)

    with ThreadPoolExecutor(max_workers=4) as pool:
        data = compact(pool.map(one, product(MODELS, selections())))
    data["runners"] = [digest((args.runners/f"sp2-{m}-{kind}").read_bytes())
                       for m, kind in product(MODELS, ("cold","warm"))]
    data["patches"] = patches()
    return data


def patches():
    return [digest((ROOT/file).read_bytes()) for file in ("sp-queue.patch","sp-window.patch")]


def schedule(group):
    panel = PANELS[group]
    stop, start, widths = panel.GROUP
    for cid in range(start, stop):
        for col in range(widths[cid-start+1]):
            if group in ("repeat", "swap"):
                base = 0x80001740
                gap, action = panel.trial(cid, col)
                sw, read = sp_queue.STORE, sp_queue.READ
            else:
                base = phase.TRIALS[cid-start][0] if group == "phase" else 0x80001100+320*(cid-start)
                sw, read = panel.pcs(cid, col)
                gap, action = (read-sw)//4-1, 0
            yield (cid, col), base, gap, action, sw, read


def frames(trace, steps):
    prev = None
    lines = iter(trace.splitlines())
    for first, last in zip(lines, lines, strict=True):
        pair = []
        for line in (first, last):
            fields = line.split()
            require(len(fields) == 22 and fields[0] == b"SPQ" and all(f.isdigit() for f in fields[1:]),
                    "unexpected trace")
            s = sp_queue.Snapshot(*map(int, fields[1:]))
            require(s.tick == s.cycles*6 and s.step < steps and s.length <= 4, "wrong clock or queue")
            pair.append(s)
        a, b = pair
        require(a.step == b.step and a.pc == b.pc and (a.after,b.after) == (0,1)
                and a.tick < b.tick, "unpaired step")
        if prev:
            require(prev.step < a.step and prev.tick <= a.tick, "order")
        prev = b
        yield a, b


def windows(group, steps, trace):
    table = list(schedule(group))
    bases = {s[1] for s in table}
    rows = list(frames(trace, steps))
    starts = [i for i,(s,_) in enumerate(rows) if s.pc in bases]
    require(len(starts) == len(table), (group,len(starts),len(table)))
    for i,(key, base, gap, action, sw, read) in zip(starts, table):
        require(rows[i][0].pc == base, "wrong base")
        j = next(k for k in range(i,i+36) if rows[k][0].pc == sw)
        k = j+gap+1
        require(rows[k][0].pc == read and rows[k][0].step == rows[i][0].step+k-i, "wrong sample")
        yield key, gap, action, rows[i:j], rows[j:k+1]


def delay(issue):
    return 6+(-(issue+6))%9


def service(model, start, remaining):
    wait = (remaining+5)//6*6
    begin = start + (wait if model=="wait" else 0)
    end = begin + 84 + (6 if begin%18 == 6 else 0)
    return max(end,start+wait)+6


def classify(model, resident, gap, action, row):
    start, due, one, due2, two, distance, issue, before, at, shift, sampled = row
    require(start in (0,6,12) and distance >= 0 and distance%6 == 0
            and due == (delay(start-12)+114 if resident else delay(start-6)+57), "setup phase")
    first = service(model,start,due)
    second = first if resident else first+12
    tail = 0 if resident else delay(second-6)+108-6
    end = service(model,second,tail)
    require((one,due2,two) == (first-start,tail,end-second), "wrong read timing")
    require(sampled in (0,1), "wrong early bit")
    require((end+distance)%9 == issue, "issue phase mismatch")
    require(before in (0,276,552) and at in (0,276) and shift in (0,276)
            and shift <= before+at, "fetch or deferral")
    slack = 6*(gap+1)+before+at-shift-delay(issue)-(63 if action < 2 else 108)
    require(sampled == int(slack<0), "sample disagrees with visibility")
    return slack


def verify_retirement(sampling, action):
    """Compare all recorded boundaries from timed store through early MFC0."""
    store, post = sampling[0]
    prev = None
    for before, after in sampling:
        if prev:
            require(prev.step+1 == before.step and prev.tick == before.tick, "missing step")
        for s in (before, after):
            pending = s.tick < post.due + s.accept - post.accept or s is store
            if s is not store:
                require(s.length == int(pending), "wrong queue retirement")
            require((s.intr & 1, s.mask & 63) == ((int(action!=3),int(action!=1)) if pending else
                                                 (int(action!=2),int(action!=0))), "unexpected MI")
            require(bool(s.cause & 1024) == bool(s.intr & s.mask & 63), "Cause vs MI")
        prev = after


def project(group, gap, action, setup, sampling):
    resident = group in ("repeat","swap")
    (e,f),(g,h) = setup[4], setup[5 if resident else 7]
    (a,b),(c,d) = sampling[0], sampling[-1]
    require((e.length,f.length,g.length,h.length) == ((2,0,0,0) if resident else (1,0,1,0))
            and e.head <= e.due and g.tick-f.tick == (0 if resident else 12), "wrong setup")
    require((b.addr,b.value) == ((0x0430000C if action < 2 else 0x04040010),
                                 (1,2,8,16)[action]), "wrong timed write")
    require(a.length==0 and b.length==1 and b.head==b.due and a.tick==b.issue
            and b.accept==a.tick+delay(a.tick) and b.due==b.accept+(63 if action<2 else 108)
            and b.tick-a.tick==6, "posting mismatch")
    verify_retirement(sampling, action)
    if resident:
        sp_queue.verify(sp_queue.Trial(a,b,c,d),gap,action,d.t8)
    old = int(bool(d.t8 & 1024) != bool(action%2))
    return (e.tick%18, e.due-e.tick, f.tick-e.tick, g.due-g.tick if g.length else 0,
            h.tick-g.tick, a.tick-h.tick, b.issue%9, c.tick-a.tick-6*(gap+1),
            d.tick-c.tick-6, d.accept-b.accept, old)


def reduce_rows(group, steps, words, trace):
    signature = PANELS[group].GROUP[0],0
    expected = PANELS[group].EXPECTED
    require(words[0] == (signature,expected[signature],expected[signature]),"signature")
    rows = []
    for key,gap,action,setup,sampling in windows(group,steps,trace):
        row = project(group,gap,action,setup,sampling)
        rows.append(row)
        if len(rows)<len(words):
            word = expected[key]
            require(words[len(rows)] == (key,word,word^(1024*row[-1])), "guest mismatch")
    return rows


def counterfactual(row, resident, gap, action):
    start,due,_,_,_,distance,_,before,at,shift,_ = row
    first = service("wait",start,due)
    second = first if resident else first+12
    tail = 0 if resident else delay(second-6)+108-6
    end = service("wait",second,tail)
    issue = (end+distance)%9
    return int(6*(gap+1)+before+at-shift < delay(issue)+(63 if action<2 else 108))


def score(data):
    require(data["patches"] == patches(), "different trace patches")
    require(len(set(data["runners"])) == len(data["runners"]) == 4 and
            all(len(h)==64 and bytes.fromhex(h).hex()==h for h in data["runners"]), "runner inventory")
    table = data["states"]
    require(len(set(map(tuple,table)))==len(table) and
            all(len(r)==11 and all(type(n) is int for n in r) for r in table), "bad local state")
    ids = [i for pair in data["jobs"].values() for side in pair for i in side]
    require(all(type(i) is int for i in ids) and set(ids)==set(range(len(table))), "wrong state IDs")
    log.ledger()
    ledger = json.loads((ROOT/"log-review.json").read_bytes())["pipeline"]
    require(set(data["jobs"]) == {name for name,*_ in selections()}, "wrong jobs")
    result = {}
    for job,_,group,warm in selections():
        expected = ledger[job]
        entry = data["jobs"][job]
        resident = group in ("repeat","swap")
        x,y = [[data["states"][i] for i in ids] for ids in entry]
        require(len(x)==len(y)==len(list(schedule(group))), "trial count")
        scores = result.setdefault("warm" if warm else "cold",{}).setdefault(group,Counter())
        fixes = losses = 0
        for i,((_,_,gap,action,*_),a,b) in enumerate(zip(schedule(group),x,y),1):
            for m,row in zip(MODELS,[a,b]):
                classify(m,resident,gap,action,row)
            require(a[5]==b[5] and a[7:10]==b[7:10], "unmatched fetch costs")
            if group=="offsets" or resident:
                require(a[5]==(72 if resident else 48),"wrong setup distance")
            scores["snapshots"] += 1
            if i>=min(expected[2:4]):
                continue
            scores["common"] += 1
            label = repeat_ip2.ACTIONS_BY_NAME[action]
            scores[f"{label}_gap{gap}"] += 1
            scores["shifted"] += a[6]!=b[6]
            scores["same_start"] += a[:2]==b[:2]
            cf = counterfactual(a,resident,gap,action)
            scores["cf_errors"] += cf!=b[-1]
            if a[-1]!=b[-1]:
                kind = "fixes" if a[-1] else "losses"
                scores[kind] += 1
                scores[f"{label}_{kind}"] += 1
                scores["changed_same_start"] += a[:2]==b[:2]
                scores["cf_matches_change"] += cf==b[-1]
                scores[f"gap{gap}_{a[6]}to{b[6]}"] += 1
                fixes += a[-1]
                losses += b[-1]
        for side, n, first in zip([x,y],expected[2:4],expected[9:]):
            require(n == (len(side)+1 if warm else 1+next(i for i,r in enumerate(side,1) if r[-1])),
                    "mismatched prefix")
            miss = next(key for (key,*_),r in zip(schedule(group),side) if r[-1])
            require(first==f"{miss[0]}.{miss[1]}", "wrong first failure")
        require([sum(r[-1] for r in rows[:n-1]) for rows,n in zip([x,y],expected[2:4])]
                ==expected[4:6] and [fixes,losses]==expected[6:8], "wrong counts")
    return result


def compact(tasks):
    states = {}
    jobs = {}
    for m,j,rows in tasks:
        require(len(jobs.setdefault(j,[])) == list(MODELS).index(m), "wrong model order")
        jobs[j].append([states.setdefault(r,len(states)) for r in rows])
    return dict(states=list(states), jobs=jobs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("matrix","snapshot","build","runners"):
        parser.add_argument("--"+arg, type=Path)
    args = parser.parse_args()
    if any(vars(args).values()):
        require(all(vars(args).values()), "supply all four private paths")
        receipt = replay(args)
        score(receipt)
        print(sp_queue.compact(receipt))
    else:
        print(json.dumps(score(json.loads(RECEIPT.read_bytes())), indent=2, sort_keys=True))
