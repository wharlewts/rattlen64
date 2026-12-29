"""Check the passive observer against the original model on one challenge per profile."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

from audit_pair import require,digest
from vi_delay import ARMS
from vi_delay_run import service,IMAGES,PROFILES,REPEATS,execute,load,decode


def compare(args,spec):
    order,profile,arm = spec
    i = REPEATS-1
    folder = args.output/f"{order}-{profile}-{i}-{arm}"
    token = (args.output/f"{profile}-{i}.token").read_bytes()
    image = load(args.images,profile)
    require(digest(image) == IMAGES[profile], "wrong image")
    driver = args.runners/("splita"+order)
    require(digest(driver.read_bytes()) == service.split.RUNNERS[order], "wrong reference")
    proc = execute(driver,image,token,arm)
    decode(proc.stdout,token,profile)
    require(proc.stdout == (folder/"out").read_bytes(), "observer changed guest")
    trace = (folder/"trace").read_bytes()
    marker, = [x for x in trace.splitlines(keepends=True) if x.startswith(b"VISEED ")]
    require(proc.stderr == trace.replace(marker,b""), "observer changed model trace")
    return digest(proc.stdout+proc.stderr)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for field in ("images","runners","output"):
        cli.add_argument(field,type=Path)
    cli.add_argument("--workers",type=int,default=1)
    args = cli.parse_args()
    jobs = product(service.BINARIES,PROFILES,ARMS)
    with ThreadPoolExecutor(args.workers) as pool:
        hashes = list(pool.map(lambda spec:compare(args,spec),jobs))
    print(len(hashes),digest("".join(hashes).encode()))
