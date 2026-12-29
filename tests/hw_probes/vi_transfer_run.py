"""Collect a second position plus two narrower windows under continuous schedules."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

from audit_pair import digest, require
from check_vi_transfer import CASES,load,profile
from vi_delay_run import service, execute, fresh, check_order, decode_log, REPEATS

SECOND = {"00":"2d300ae099e14bc7ab26ebb2a59919581b7b7f3baff7036fcd4669e859b75c77",
          "11":"a7f7511be7f560f0047f567b3499800a11dec858c73c311f1e3e1cc2468c1f2c"}
IMAGES = {
 "delay2926":"e2d21fe785b8adaf92e90e7c84d0c4ad7f68c0c22f678cbc1b0a7dcbc5b96fc9",
 "delay2926-silent":"bc4785547170f871e2179b64e60d802e1ce5f544cef95f1ea67f2d5678288b12",
 "delay2905":"77f2a2c3223549ed13a8e343fb0556194fb833ebfcd9fd55854f75daaacb2f4d",
 "delay2905-silent":"eff87264ed5e74fa661d58c7634ee3ef72489304b6e4137ba869afaffc63952c",
 "delay2906":"cc4cfabc919946a6bfca008c2a34bc47b8360e445c2a1779113cd083d3770a9d",
 "delay2906-silent":"703461044a11001a32d908faaadfd28309d80de1fa52d92004fbde3b25065108"}
RUNNERS = {4:{k:service.BINARIES[k] for k in SECOND},5:SECOND}


def decode(log,token,case,silent):
    check_order(log,True,silent)
    sample = decode_log(CASES[case][0],log,int.from_bytes(token,"big"),True,silent,"pipeline")
    require(not sample["failures"], "guest controls")
    return sample["visits"]


def trial(args,spec):
    case,silent,order,i,arm = spec
    name = profile(case,silent)
    token = (args.output/f"{name}-{i}.token").read_bytes()
    image = load(args.images,case,silent)
    require(digest(image) == IMAGES[name],"wrong image")
    index = CASES[case][1]
    runner = args.first/("viphase"+order) if index == 4 else args.second/order
    if args.reference:
        runner = args.reference/("splita"+order)
        require(digest(runner.read_bytes()) == service.split.RUNNERS[order], "wrong reference")
    else:
        require(digest(runner.read_bytes()) == RUNNERS[index][order], "wrong observer")
    proc = execute(runner,image,token,arm)
    decode(proc.stdout,token,case,silent)
    folder = args.output/f"{order}-{name}-{i}-{arm}"
    if args.reference:
        raw = (folder/"trace").read_bytes()
        marker, = [r for r in raw.splitlines(keepends=True) if r.startswith(b"VISEED ")]
        require(proc.stdout == (folder/"out").read_bytes() and proc.stderr == raw.replace(marker,b""),
                "observer changed execution")
        return digest(proc.stdout+proc.stderr)
    folder.mkdir()
    (folder/"out").write_bytes(proc.stdout)
    (folder/"trace").write_bytes(proc.stderr)


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    for field in ("images","first","second","output"):
        cli.add_argument(field,type=Path)
    cli.add_argument("--workers",type=int,default=1)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--held",action="store_true")
    mode.add_argument("--reference",type=Path)
    args = cli.parse_args()
    if not (args.held or args.reference):
        args.output.mkdir(mode=0o700)
        seen = set()
        for name,i in product(IMAGES,range(REPEATS)):
            (args.output/f"{name}-{i}.token").write_bytes(fresh(seen).to_bytes(8,"big"))
    repeats = [REPEATS-1] if args.reference else range(REPEATS)
    arms = range(5) if args.reference else range(1,5) if args.held else [0]
    jobs = product(CASES,(False,True),SECOND,repeats,arms)
    with ThreadPoolExecutor(args.workers) as pool:
        rows = list(pool.map(lambda spec:trial(args,spec),jobs))
    if args.reference:
        print(len(rows),digest("".join(rows).encode()))
