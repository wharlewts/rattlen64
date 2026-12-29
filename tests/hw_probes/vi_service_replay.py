"""Repeat the phase experiment from private MB116 inputs without touching a device."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import tempfile

from audit_pair import digest, read, require
from refresh_trials import baseline, image_set, legs
from vipos import SPAN240
from vipos_qualification import check_order
from viwidth_transport import decode_log
import vi_phase_check as shifts
import vi_service as service

TOKENS = "61afb35763927be690f9983b5ac1603a03525f3c98fe6afd0e20d731092234f0"


def inputs(folder):
    """Only reuse challenges from the original private warm model panel."""
    tokens = {}
    for name, meta in legs(SPAN240,baseline()["runner_sha256"]["MB116"]):
        if meta["mode"] == "pipeline":
            original = read(folder/name/"manifest.json")
            tokens[name] = bytes.fromhex(original.pop("nonce"))
            require(meta == original, "unmatched manifest")
    require(len(set(tokens.values())) == 6 and digest(b"".join(tokens.values())) == TOKENS,
            "wrong warm model challenges")
    return tokens


def execute(driver, image, token, silent, mode):
    with tempfile.TemporaryDirectory() as tmp:
        cart = Path(tmp)/"boot.z64"
        with cart.open("wb") as f:
            f.write(image)
            f.seek(0x03f00fc0)
            f.write(token)
        args = [driver.resolve(), cart, "50000000", "--pipeline"]
        if mode is not None:
            args.append(str(mode))
        result = subprocess.run(args, capture_output=True, check=True, timeout=120)
    check_order(result.stdout, True, silent)
    sample = decode_log(SPAN240, result.stdout, int.from_bytes(token,"big"), True, silent, "pipeline")
    require(not sample["failures"], "guest control failure")
    marker, = [s for s in result.stderr.splitlines(keepends=True) if s.startswith(b"VISEED ")]
    return marker, result.stderr.replace(marker,b""), [v[3] for v in sample["visits"][2:6]]


def trial(spec, drivers, folders, tokens, traces, out):
    order,key,i,name,mode = spec
    corner,observer = key.rsplit("-",1)
    silent = observer == "silent"
    profile = "next_vipos240"+("-silent" if silent else "")
    image = (folders[corner]/(profile+".z64")).read_bytes()
    require(digest(image) == image_set(corner,"240")[silent], "wrong image")
    driver = drivers/order
    hashes = service.BINARIES if mode is None else shifts.BINARIES
    require(digest(driver.read_bytes()) == hashes[order], "wrong runner")
    token = tokens[f"pipeline-{profile}-{i}"]
    marker, raw, totals = execute(driver,image,token,silent,mode)
    original = (traces/name).read_bytes()
    before = read(service.split.ARCHIVE)["records"][order][key][i][0]
    if mode is None or mode == 0:
        require(raw == original and totals == before, "unperturbed trace changed")
    if mode is None:
        (out/name).write_bytes(marker)
    else:
        require(raw.partition(b"VIP 152 ")[0] == original.partition(b"VIP 152 ")[0] and
                totals[:2] == before[:2], "earlier loop changed")
        prefix = out/(name+f"-{mode}")
        a = raw.index(b"VIP 152 ")
        b = raw.index(b"VIP 180 ", a)
        data, seed = prefix.with_suffix(".raw"), prefix.with_suffix(".seed")
        data.write_bytes(raw[a:b])
        seed.write_bytes(marker)
        require(service.reduce_trace(data,seed,order)[2] == totals[2], "guest count mismatch")


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for field in ("manifests", "traces", "runners", "images", "out"):
        cli.add_argument(field, type=Path)
    cli.add_argument("--shift", action="store_true")
    cli.add_argument("--workers", type=int, default=1)
    args = cli.parse_args()
    tokens = inputs(args.manifests)
    folders = {c:args.images/c for c in service.loads.CORNERS}
    jobs = [(*row, mode) for row in service.inventory() if not args.shift or row[2] == 2
            for mode in (range(5) if args.shift else [None])]
    args.out.mkdir()
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(lambda job: trial(job,args.runners,folders,tokens,args.traces,args.out),jobs))
