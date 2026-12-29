"""Reproduce AI descriptor carryover windows and paired offline controls."""
from argparse import ArgumentParser
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from aioff import HERE, TOOL, LANES, ai_window as ai, compact, decode_candidate, digest, read, require, run
import check_paused
import check_zero

PLAN = "87252bee58677bf731204d576c3880f1161409cbde104c5888f6c38be1978e1b"
RECEIPT = HERE/"aicarry-results.json"
PAUSED, ZERO = "next_paused", "next_zero"
BASE = {PAUSED: check_paused, ZERO: check_zero}
ARMS = ("enabled", "masked", "long", "long-small", "long-empty", "short", "short-small", "short-empty")
KEYS = tuple(product(ARMS, LANES, (False,True), (1,2,3)))
TARGETS = {PAUSED: (2404,2411,2413,2416), ZERO: (2259,2260)}


def group(arm):
    require(arm in ARMS, "bad arm")
    return ZERO if arm in ARMS[:2] else PAUSED


def edits(arm):
    """Linked PC, original and replacement instructions, independently encoded words."""
    changes = []
    if arm == "masked":
        changes.append((0x79c, "or    $a3, $a2, $zero", "andi  $a3, $a2, 7", 0x00c03825, 0x30c70007))
    if arm.endswith("small"):
        changes.append((0x7ac, "ori   $a3, $zero, 16", "ori   $a3, $zero, 8", 0x34070010, 0x34070008))
    if arm.endswith("empty"):
        changes.append((0x754, "sw    $t3, 4($t0)\n.Lready:", "sw    $zero, 4($t0)\n.Lready:",
                        0xad0b0004, 0xad000004))
    if arm.startswith("short"):
        changes.append((0x7e4, "ori   $t5, $zero, 8192", "ori   $t5, $zero, 1", 0x340d2000, 0x340d0001))
    return changes


def build(out):
    """Use the original cross toolchain and clean-room IPL3 stub in disposable source copies."""
    out.mkdir(mode=0o700)
    for arm in ARMS:
        profile = group(arm)
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for f in [*HERE.glob("Makefile*"), *HERE.glob("*.py"), HERE/"linker.ld"]:
                shutil.copy(f, base)
            for name in ("common", "probes"):
                shutil.copytree(HERE/name, base/name)
            src = base/"probes"/(profile+"_asm.S")
            code = src.read_text()
            for _, old, new, _, _ in edits(arm):
                require(code.count(old) == 1, "changed template")
                code = code.replace(old,new)
            src.write_text(code)
            names = ["build/"+profile+s+ext for s in ("","-silent") for ext in (".dis",".z64")]
            subprocess.run(["make", "-s", "OBSERVE=-DN64P_OBSERVE", *names],
                           cwd=base, check=True, stdout=subprocess.DEVNULL)
            (out/arm).mkdir()
            for name in names:
                shutil.copy(base/name, out/arm)
    images(out)


def images(out):
    pairs = {}
    for arm, silent in product(ARMS, (False,True)):
        g = group(arm)
        path = out/arm/(g+("-silent" if silent else ""))
        data = path.with_suffix(".z64").read_bytes()
        pairs[arm, silent] = data
        require(len(data) == 0x101000 and data[:4] == bytes.fromhex("80371240"), "bad image")
        restored = bytearray(data)
        for pc, _, _, original, variant in edits(arm):
            at = pc+0xc00
            require(struct.unpack_from(">I", data, at)[0] == variant, "wrong variant")
            struct.pack_into(">I", restored, at, original)
        BASE[g].check_image(path.with_suffix(".dis").read_text(), bytes(restored))
        parent = pairs["enabled" if g == ZERO else "long", silent]
        require(restored[0x40:] == parent[0x40:], "unrelated payload drift")
    return pairs


def token(i):
    return int.from_bytes(sha256(f"aicarry-offline/{i}".encode()).digest()[:8], "big")


def execute(task, binaries, arms, jobs):
    arm, lane, silent, ordinal = task
    rom = arms[arm,silent]
    path = jobs/"-".join(map(str,task))
    path.mkdir()
    manifest = dict(key=task, image=digest(rom), domain="I_boot", reset="warm", controllers="none",
                    memory=8 << 20, horizon=run.LIMIT, pipeline=True, challenge=token(ordinal),
                    runners=[digest(b.read_bytes()) for b in binaries[lane]])
    (path/"manifest").write_text(compact(manifest))
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        image = Path(tmp)/"boot.z64"
        with image.open("wb") as fp:
            fp.write(rom)
            fp.seek(0x03f00fc0)
            fp.write(token(ordinal).to_bytes(8,"big"))
        plain, observed = [subprocess.run([exe,image,str(run.LIMIT),"--pipeline"],
                           capture_output=True, check=True, timeout=120) for exe in binaries[lane]]
    require(not plain.stderr and plain.stdout == observed.stdout, "observer changes guest")
    decode_candidate(group(arm), token(ordinal), plain.stdout, silent)
    (path/"stdout").write_bytes(plain.stdout)
    (path/"trace").write_bytes(observed.stderr)


def replay(root, raw, obs, out):
    pairs = images(root)
    binaries = {k:(raw/f"raw-{k}-warm",obs/f"ai-{k}-warm") for k in LANES}
    out.mkdir(mode=0o700)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda task: execute(task,binaries,pairs,out), KEYS))


def elapsed(state, dt):
    require(0 < dt < run.LIMIT, "event gap")
    return state[:2]+ai.advance(state,dt)[1:]


def sample(records, checked, g, c):
    """Keep queue state, DAC service, elapsed read clocks and composite guest value."""
    paused = g == PAUSED
    sub = checked[c, 0x7bc if paused else 0x7ac]
    anchor = checked[c, 0x820] if paused else sub
    start = anchor[5:15]
    if paused:
        require(sub[5] == 0 and start[0] == 1, "enable state")
        for pc in sum(ai.SAMPLES[g][:2], ()):
            event, = records[c,pc]
            require(elapsed(sub[5:15], event[4]-sub[4]) == event[5:15], "disabled service")
        pre = elapsed(sub[5:15], anchor[4]-sub[4]-1)
        require(elapsed([1]+pre[1:],1) == start, "enable edge")
    index = 3 if paused else 1
    events = []
    for i, pc in enumerate(ai.SAMPLES[g][index-1]):
        event, = records[c,pc]
        dt = event[4]-anchor[4]
        require(event[1] == anchor[1]+1+i and elapsed(start,dt) == event[5:15], "live service")
        events.append(dt)
    if c in (2411,2413,2416):
        fourth = records[c,0x854][-1]
        require(fourth[7:10] == [int(start[4] > 0),start[4],0] and fourth[14] == start[9]+1,
                "promotion")
    prime = records.get((c,0x754))
    return [c, prime[0][9] if prime else None, sub[10], anchor[4]-sub[4],
            *start[2:8], *events]


def extract(g, raw, nonce, silent, trace):
    steps, rows = decode_candidate(g, nonce, raw, silent)
    guest = {x[1:3]:x[6] for x in rows}
    require([x[6] for x in rows[:4]] == [0x50415531 if g == PAUSED else 0x5a455231,0,0,0]
            and all(v == 0 for (c,i),v in guest.items() if i == (5 if g == PAUSED else 3)),
            "entry or recovery")
    records, checked = ai.parse(trace.decode(),g,steps)
    measured = ai.readbacks(records,checked,g)
    require(all(guest[k] == v for k,v in measured.items()), "readback")
    cases = range(2401,2419) if g == PAUSED else TARGETS[g]
    vector = [sample(records,checked,g,c)+[guest[c,3 if g == PAUSED else 1]] for c in cases]
    return steps, vector, guest


def runners():
    base = read(HERE/"aioff-results.json")["runners"]
    obs = read(TOOL/"ai-window.json")["lanes"]
    return {lane:[base[lane][0], obs[lane]["runners"]["warm"]] for lane in LANES}


def reduce(matrix, old, root, jobs):
    require(ai.reduce_all(matrix,old) == read(TOOL/"ai-window.json"), "archive changed")
    pairs = images(root)
    data = dict(images={k:[digest(pairs[k,s]) for s in (False,True)] for k in ARMS},
                cases={}, runs=[], vectors={}, runners=runners(), plan=PLAN, original={})
    for key, job in ai.jobs().items():
        if not key.startswith("obs-"):
            continue
        g = ai.profile(key)
        for lane in LANES:
            _, nonce, raw, _, _, _ = ai.history(matrix,lane,job)
            trace = (old/(lane+"-"+key)/"trace").read_bytes()
            _, vec, guest = extract(g,raw,nonce,"-silent-" in key,trace)
            require(data["cases"].setdefault(g,guest) == guest, "original drift")
            data["original"][lane+"-"+key] = vec
    for task in KEYS:
        arm,lane,silent,i = task
        p = jobs/"-".join(map(str,task))
        m = read(p/"manifest")
        require(m == dict(key=list(task), image=data["images"][arm][silent], domain="I_boot",
                          reset="warm", controllers="none", memory=8 << 20, horizon=run.LIMIT,
                          pipeline=True, challenge=token(i), runners=data["runners"][lane]), "identity")
        raw,trace = [(p/f).read_bytes() for f in ("stdout","trace")]
        steps, vec, _ = extract(group(arm),raw,token(i),silent,trace)
        h = digest(compact(vec).encode())
        data["vectors"][h] = vec
        data["runs"].append([*task, steps, digest(raw), digest(trace), h])
    data["cases"] = {g:[[c,i,v] for (c,i),v in x.items()] for g,x in data["cases"].items()}
    return data


def misses(data):
    counts = Counter()
    require(set(data["cases"]) == set(BASE), "missing profiles")
    for g,x in data["cases"].items():
        guest = {(c,i):v for c,i,v in x}
        for run_rows in ai.visits(g,guest)["repeat"]["misses"]:
            for c,i,v in run_rows:
                require(i == (3 if g == PAUSED else 1) and v == guest[c,i]+64, "field changed")
                counts[c] += 1
    require(counts == Counter({2259:5,2260:1,2404:1,2411:1,2413:1,2416:1}), "repeat counts")
    return counts


def check_vector(arm, vec):
    paused = group(arm) == PAUSED
    trials = list(range(2401,2419)) if paused else [2259,2260]
    require([x[0] for x in vec] == trials, "trial order")
    for row in vec:
        c,prime,initial,hold,slots,head,tail,ready,timer,phase,status,length,irq,value = row
        require(0 < status < length < irq < 200, "sample order")
        state = [1,1519,slots,head,tail,ready,timer,phase,0,0]
        at_status = elapsed(state,status)
        at_length = elapsed(state,length)
        require(at_status[2:5] == state[2:5] and at_length[9] == int(head == 8)
                and at_length[3] == head - (8 if head and ready <= 8 else 0), "beat")
        flags = (0,0x40000000,0xc0000001)[slots]
        expected = flags | (at_length[3]<<3) | (0 if paused else 4)
        require(expected == value, "packed readback")
        if paused:
            require((0 < hold < 500) if arm.startswith("short") else (24000 < hold < 26000),
                    "hold time")
            if c in (2411,2413,2416):
                predicted = {2411:8 if arm.endswith("small") else 16,2413:0,2416:8}
                prev = None if c == 2411 else (0 if arm.endswith("empty") else 256)
                require([prime,initial,slots,head,tail] == [prev,16,2,256,predicted[c]], "tail")
                require(ready == (16 if arm.startswith("short") else 0), "carry")
            elif c == 2404:
                require([slots,head,ready] == [1,8,0], "empty queue")
        elif c == 2260:
            require([slots,head,tail] == [1,16,0] and ready in
                    ((0,) if arm == "masked" else (4,8)), "zero carry")
        else:
            require(head == (0 if arm == "masked" else 8), "prior descriptor")


def score(d):
    require(d["plan"] == PLAN == digest((HERE/"aicarry-plan.md").read_bytes()), "prediction")
    require(d["runners"] == runners() and set(d["images"]) == set(ARMS), "identity")
    counts = misses(d)
    keys = {lane+"-"+k:ai.profile(k) for lane in LANES for k in ai.jobs() if k.startswith("obs-")}
    require(set(d["original"]) == set(keys), "original jobs")
    for key,g in keys.items():
        vec = d["original"][key]
        check_vector("long" if g == PAUSED else "enabled",vec)
        guest = {(c,i):v for c,i,v in d["cases"][g]}
        require(all(r[-1] == guest[r[0],3 if g == PAUSED else 1] for r in vec), "original result")
    require([tuple(r[:4]) for r in d["runs"]] == list(KEYS), "job grid")
    short = Counter()
    for arm,lane,silent,ordinal,steps,stdout,trace,h in d["runs"]:
        vec = d["vectors"][h]
        require(digest(compact(vec).encode()) == h and 0 < steps < run.LIMIT, "vector or steps")
        check_vector(arm,vec)
        if arm.startswith("short"):
            short.update(x[7] for x in vec if x[5])
    return dict(unresolved=sum(counts.values()), misses=counts, paired_runs=len(KEYS),
                short_nonempty_by_ready_bytes=short)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--reduce", nargs=4, type=Path, metavar=("MATRIX","ORIGINAL","IMAGES","JOBS"))
    parser.add_argument("--replay", nargs=4, type=Path, metavar=("IMAGES","PLAIN","OBSERVER","JOBS"))
    args = parser.parse_args()
    if args.replay:
        build(args.replay[0])
        replay(*args.replay)
    data = read(RECEIPT)
    if args.reduce:
        require(reduce(*args.reduce) == data, "reduction changed")
    print(compact(score(data)))


if __name__ == "__main__":
    main()
