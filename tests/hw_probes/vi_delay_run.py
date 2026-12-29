"""Collect paired model-only controls and held guest delays with fixed binaries."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import subprocess
import tempfile

from audit_pair import digest, require
from check_vi_delay import CONTROL, PROFILES, load
from vipos import SPAN240
from vipos_qualification import check_order, fresh
from viwidth_transport import decode_log
import vi_service as service

IMAGES = {"vi_delay": "5ad5130fb02d0aba29c36d6e0282655b3f959b548daaf2bb8a314912ef327e15",
          "vi_delay-silent": "f02d3dff1dc17990cfec8c08b22f8d2b5e09b829fa091985b93c837844aebcf9"}
REPEATS = 3


def decode(log, token, profile):
    silent = profile == PROFILES[1]
    check_order(log,True,silent)
    sample = decode_log(SPAN240, log, int.from_bytes(token,"big"), True, silent, "pipeline")
    require(not sample["failures"], "guest control failure")
    return sample["visits"]


def execute(driver, image, token, arm):
    with tempfile.TemporaryDirectory() as tmp:
        cart = Path(tmp)/"boot.z64"
        with cart.open("wb") as f:
            f.write(image)
            f.seek(CONTROL-8)
            f.write(token)
            f.write(arm.to_bytes(4,"big"))
        return subprocess.run([driver.resolve(),cart,"50000000","--pipeline"],
                              capture_output=True,check=True,timeout=120)


def trial(args, spec):
    order, profile, i, arm = spec
    token = (args.output/f"{profile}-{i}.token").read_bytes()
    image = load(args.images,profile)
    require(digest(image) == IMAGES[profile], "wrong image")
    driver = args.runners/("viphase"+order)
    require(digest(driver.read_bytes()) == service.BINARIES[order], "wrong runner")
    proc = execute(driver,image,token,arm)
    decode(proc.stdout, token, profile)
    folder = args.output/f"{order}-{profile}-{i}-{arm}"
    folder.mkdir()
    (folder/"out").write_bytes(proc.stdout)
    (folder/"trace").write_bytes(proc.stderr)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for field in ("images","runners","output"):
        cli.add_argument(field,type=Path)
    cli.add_argument("--workers",type=int, default=1)
    cli.add_argument("--held",action="store_true")
    args = cli.parse_args()
    if not args.held:
        args.output.mkdir(mode=0o700)
        seen = set()
        for profile,i in product(PROFILES,range(REPEATS)):
            (args.output/f"{profile}-{i}.token").write_bytes(fresh(seen).to_bytes(8,"big"))
    jobs = product(service.BINARIES,PROFILES,range(REPEATS),range(1,5) if args.held else [0])
    with ThreadPoolExecutor(args.workers) as pool:
        list(pool.map(lambda spec:trial(args,spec), jobs))
