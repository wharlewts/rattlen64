"""Link-check each transfer panel against the original position probes."""
from argparse import ArgumentParser
from pathlib import Path
from struct import pack

from audit_pair import digest, require
from check_vi_delay import GATE,EXIT,BASE,BRANCH,branch,gate,offset
from check_vipos import kernel,check_image
from vipos import SPAN160,SPAN240

CASES = {2926:(SPAN240,5),2905:(SPAN160,4),2906:(SPAN160,5)}


def profile(case,silent):
    return f"delay{case}" + ("-silent" if silent else "")


def expected_gate(case):
    ra = 0x0904 if CASES[case][1] == 5 else 0x08e8
    return gate()[:4]+pack(">I",0x3b5a0000|ra)+gate()[8:]


def verify(dis,rom,case):
    study,index = CASES[case]
    require(len(rom)==0x101000 and rom[:4]==bytes.fromhex("80371240"),"wrong format")
    pos = offset(BRANCH)
    require(rom[pos:pos+4] == pack(">I",0x10000000 | branch(BRANCH,GATE)), "wrong dispatch")
    original = kernel(study.name)[BRANCH-BASE:BRANCH-BASE+4]
    check_image(study.name,dis,rom[:pos]+original+rom[pos+4:])
    require(rom[offset(GATE):offset(EXIT)+8] == expected_gate(case), "wrong delay gate")
    call = offset(0x800008e0+28*(index-4))
    require(rom[call:call+4]==pack(">I",0x0c0002f7), "wrong caller")


def load(folder,case,silent):
    path = folder/profile(case,silent)
    rom = path.with_suffix(".z64").read_bytes()
    verify(path.with_suffix(".dis").read_text(),rom,case)
    return rom


if __name__ == "__main__":
    cli = ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    args = cli.parse_args()
    for case in CASES:
        for silent in (False,True):
            print(profile(case,silent),digest(load(args.folder,case,silent)))
