"""Account for the four MB116 bank-2 terms using measured-leg model snapshots."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import tempfile

from audit_pair import require
import position_paired as paired
import position_transfer as transfer
from slot_replay import TOOL, read
from viwidth import decode_words
from vipos import SPAN240

ARCHIVE = TOOL/"position-loads.json"
RUNNER = "f38e9a476b9557ee20656c6ba90a5b350257169ddb8c5b28fb90ae12d658435c"
CASES = (2923, 2924, 2925, 2926)
CORNERS = (*paired.KINDS, "elf-observer")
PCS = (0xa84, 0xa88, 0xab0, 0xab4, 0xacc, 0xb10)
COUNT = 2048


def trace(runner, rom, path):
    pre = read(path/"manifest.json")
    raw = rom.read_bytes()
    require(sha256(raw).hexdigest() == pre["rom_sha256"] and pre["mode"] == "pipeline"
            and pre["reset"] == "warm" and pre["max_steps"] == 50_000_000, "wrong input")
    with tempfile.TemporaryDirectory() as tmp:
        boot = Path(tmp)/"boot.z64"
        with boot.open("wb") as stream:
            stream.write(raw)
            stream.seek(0x03f00fc0)
            stream.write(int(pre["nonce"], 16).to_bytes(8, "big"))
        proc = subprocess.run([runner, boot, "50000000", "--pipeline"], capture_output=True,
                              check=True, timeout=120)
    require(proc.stdout == (path/"model.log").read_bytes(), "changed runner output")
    return proc.stderr


def points(raw):
    for line in raw.splitlines():
        tag, *fields = line.split()
        require(tag == b"VIP" and len(fields) == 22, "wrong snapshot")
        yield tuple(map(int, fields))


def step(rows, case, index, total):
    offset = case-2923
    addr = 0x006c024c if offset in (0, 3) else 0x010c02ec
    origin = 0x200000 if offset < 2 else 0x300000
    a, b, c, d, e, f = rows
    for r, pc in zip(rows, PCS, strict=True):
        require(r[:3] == (96 + 28*offset, 0x80000000 + pc, COUNT-index)
                and r[4:8] == (addr, 0x80280000, 0x80282c40, origin)
                and r[17] == 0x800008b0 + 28*offset, "wrong kernel or iteration")
        require(r[3] == a[3] + (pc-PCS[0])//4 and r[10]-a[10] == 6*(r[16]-a[16]),
                "step or tick discontinuity")
    require(f[8] >= total and all(r[8] == total for r in rows[:5]), "wrong accumulation")
    observed = (e[20]+e[21]-e[18]-e[19]) & 0xffffffff
    cost = d[16]-c[16]
    require(f[8]-total == observed == cost + 8 and cost > 0, "unexplained measured cycles")
    return cost


def summarize(stream, case):
    extra = []
    total = 0
    for i in range(COUNT):
        rows = [next(stream) for _ in PCS]
        cost = step(rows, case, i, total)
        a, b, c, d, e, f = rows
        if not i:
            start = [a[10]-a[14], a[15]]
        total = f[8]
        if cost != 41:
            extra.append([i+1, cost, c[15], d[15]])
    return [start, extra]


def reduce_run(raw):
    stream = points(raw)
    try:
        records = [summarize(stream, case) for case in CASES]
    except StopIteration as exc:
        raise ValueError("short trace") from exc
    require(next(stream, None) is None, "extra snapshots")
    return records


def sources():
    control = transfer.load_archive(transfer.ARCHIVE)
    data = read(paired.ARCHIVE)
    paired.cells(data)
    return {**data["trials"], "elf-observer": control["positions"]}


def build(root, runner, paths):
    runner = runner.resolve()
    require(sha256(runner.read_bytes()).hexdigest() == RUNNER, "different instrumented binary")
    original, = (root/"tmp/qualified-MB116-240").glob("*")
    records = {}
    for kind, folder in zip(CORNERS, paths, strict=True):
        for label, suffix in (("silent", "-silent"), ("normal", "")):
            profile = "next_vipos240"+suffix
            runs = []
            for i in range(3):
                leg = f"pipeline-{profile}-{i}"
                path = original if kind == "elf-observer" else root/"matched"/kind/"MB116-240"
                meta = read(path/leg/"manifest.json")
                expected = read(original/leg/"manifest.json")
                image = expected["rom_sha256"] if path == original else paired.image_hash(kind, profile)
                require(meta == dict(expected, rom_sha256=image), "unmatched challenge or manifest")
                runs.append(reduce_run(trace(runner, folder/(profile+".z64"), path/leg)))
            records[kind+"-"+label] = runs
    return dict(runner=RUNNER, records=records)


def costs(entries):
    values = [41]*COUNT
    last = 0
    for i, cycles, before, after in entries:
        require(all(type(x) is int for x in (i, cycles, before, after)) and last < i <= COUNT
                and cycles > 0 and cycles != 41 and 0 <= before <= 255 and 0 <= after <= 255,
                "wrong load exception")
        last = i
        values[i-1] = cycles
    return values


def score(report):
    records = report["records"]
    require(report["runner"] == RUNNER and set(records) ==
            {k+"-"+o for k in CORNERS for o in ("normal", "silent")}, "wrong load scope")
    totals = {}
    for kind, data in sources().items():
        for observer in ("normal", "silent"):
            key = kind+"-"+observer
            refs = data["series"]["MB116"]["240"]["pipeline"][observer]
            totals[key] = []
            for (digest, _), run in zip(refs, records[key], strict=True):
                measured = [sum(costs(row))+8*COUNT for start, row in run]
                sample = decode_words(SPAN240, data["vectors"][digest], "pipeline")
                require(not sample["failures"] and measured == [v[3] for v in sample["visits"][2:6]],
                        "guest accumulator mismatch")
                totals[key].append(measured)
    contributions = {}
    for observer in ("normal", "silent"):
        terms = [totals[k+"-"+observer] for k in CORNERS]
        contributions[observer] = [[s*(z-y-x+w) for w,x,y,z,s in zip(*run,[1,-1,1,-1],strict=True)]
                                   for run in zip(*terms, strict=True)]
    return dict(totals=totals, contributions=contributions)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("--build", type=Path, nargs=6, metavar=("ROOT","RUNNER","STUB","CROSS1","CROSS2","ELF"))
    args = cli.parse_args()
    report = build(*args.build[:2], args.build[2:]) if args.build else read(ARCHIVE)
    result = score(report)
    print(json.dumps(report if args.build else result, separators=(",", ":")))
