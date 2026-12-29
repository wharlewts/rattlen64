"""Headless external interpreter comparison for the project's own platform probes."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
from pathlib import Path
import secrets
import struct
import subprocess
import time

import run

HERE = Path(__file__).resolve().parent
WORKER = HERE / "m64_worker.py"
TIMEOUT = 15


def digest(data):
    return sha256(data).hexdigest()


def layout(rom, symbols):
    if len(rom) != 0x101000 or rom[:4] != bytes.fromhex("80371240"):
        raise ValueError("unexpected cartridge layout")
    entry = int.from_bytes(rom[8:12], "big")
    detect = symbols["probe_emux_detect"]
    data = symbols["g_n64p_words"]
    if entry != 0x80000400 or not entry <= detect < entry+0xf000-16 or detect % 4:
        raise ValueError("unexpected boot or detector address")
    if not entry <= data <= 0x80800000-5176 or data % 4:
        raise ValueError("invalid result buffer")
    words = struct.unpack_from(">4I", rom, 0x1000+detect-entry)
    if words != (0x24080000, 0x42800060, 0x03e00008, 0x01001025):
        raise ValueError("detector has changed")
    if rom[0x1274:0x127c] != bytes.fromhex("0800019d00000000"):
        raise ValueError("halt loop moved")
    return detect+4, data


def invoke(rom, address, data, nonce):
    cmd = ["bwrap", "--unshare-all", "--die-with-parent"]
    for name in ("/etc/ld.so.cache", "/etc/alternatives", "/usr"):
        cmd.extend(["--ro-bind", name, name])
    cmd.extend(["--symlink", "usr/lib", "/lib", "--symlink", "usr/lib64", "/lib64",
                "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--chdir", "/tmp",
                "--ro-bind", str(WORKER), "/worker.py", "/usr/bin/python3",
                "-I", "-B", "/worker.py", "--private-child"])
    payload = struct.pack(">IIQ", address, data, nonce)+rom
    env = dict(HOME="/tmp", OPENBLAS_NUM_THREADS="1", SDL_VIDEODRIVER="dummy",
               SDL_AUDIODRIVER="dummy")
    try:
        res = subprocess.run(cmd, input=payload, capture_output=True, env=env, timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        return dict(status="timeout")
    if res.returncode:
        return dict(status="worker-error", code=res.returncode)
    return json.loads(res.stdout)


def classify(group, nonce, result, observe=False):
    if result["status"] != "block":
        return result
    try:
        rows = run.decode_block(group, nonce, bytes.fromhex(result["data"]), 0, discovery=observe)
    except run.FailedObservation as e:
        return dict(status="different", sequence=e.sequence, case=list(e.key),
                    expected=e.expected, observed=e.observed)
    except ValueError:
        return dict(status="invalid-block")
    if observe:
        changes = [[row[0],row[1],row[2],row[7],row[6]] for row in rows if row[6]!=row[7]]
        return dict(status="complete", records=len(rows), changes=changes)
    return dict(status="matched", records=len(rows))


def compare(group, images, silent, out, observe, reference):
    name = group+("-silent" if silent else "")
    image = images/(name+".z64")
    elf = images/(name+".elf")
    symbols = subprocess.check_output(["mips-linux-gnu-nm", str(elf)], text=True)
    selected = {w[2]:int(w[0],16) for w in map(str.split, symbols.splitlines())
                if len(w)==3 and w[2] in ("probe_emux_detect","g_n64p_words")}
    rom = image.read_bytes()
    detect, data = layout(rom,selected)
    nonce = secrets.randbits(64) or 1
    row = dict(profile=name, rom_sha256=digest(rom), detector_pc=detect, buffer=data)
    private = out/name
    private.mkdir()
    (private/"manifest.json").write_text(json.dumps(dict(row,nonce=nonce),indent=2)+"\n")
    if reference:
        run.run(reference,group,"-silent" if silent else "",private,nonce,
                images=images,discovery=observe)
    result = invoke(rom,detect,data,nonce)
    (private/"raw.json").write_text(json.dumps(result)+"\n")
    return dict(row, **classify(group,nonce,result,observe))


def serialize(doc):
    if not doc.get("observe"):
        return json.dumps(doc,indent=2)
    return json.dumps(doc,indent=1,default=str) if not doc.get("rows") else (
        json.dumps({k:v for k,v in doc.items() if k!="rows"},indent=2)[:-2]
        + ',\n  "rows": [\n    ' + ',\n    '.join(map(json.dumps,doc["rows"])) + '\n  ]\n}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    parser.add_argument("groups", nargs="*")
    parser.add_argument("--images", type=Path, default=run.BUILD)
    parser.add_argument("--workers", type=int, choices=range(1,9), default=2)
    parser.add_argument("--observe", action="store_true")
    parser.add_argument("--reference", type=Path)
    args = parser.parse_args()
    groups = args.groups or [g for g in run.PLATFORM
                             if not args.observe or g not in ("next_cpu","next_sp")]
    if len(set(groups)) != len(groups) or not set(groups) <= set(run.PLATFORM):
        parser.error("supply distinct platform group names")
    args.out.mkdir(parents=True, exist_ok=False)
    version = subprocess.check_output(["dpkg-query","-W","-f=${Version}","libmupen64plus2"],text=True)
    core = Path("/usr/lib/x86_64-linux-gnu/libmupen64plus.so.2")
    meta = dict(version=version, core_sha256=digest(core.read_bytes()),
                worker_sha256=digest(WORKER.read_bytes()), timeout_seconds=TIMEOUT)
    if args.observe:
        meta["observe"] = True
    if args.reference:
        meta["reference_sha256"] = digest(args.reference.read_bytes())
    (args.out/"environment.json").write_text(json.dumps(meta)+"\n")
    start = time.monotonic()
    with ThreadPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(compare,group,args.images,silent,args.out,args.observe,args.reference)
                for group in groups for silent in (False,True)]
        rows = [job.result() for job in jobs]
    seconds = time.monotonic()-start
    (args.out/"runtime.json").write_text(json.dumps(dict(seconds=seconds,workers=args.workers))+"\n")
    print(serialize(dict(meta,rows=rows)))


if __name__ == "__main__":
    main()
