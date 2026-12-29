#!/usr/bin/env python3
"""Check the SI entry reads, all eight DMA commands and nine bounded waits."""
from pathlib import Path
import re
import struct


BASE = 0x80000690
SAMPLE = bytes.fromhex("8ca80018 8cc90008 3108100b 31290002 ac880000 ac890004 24840008")
IDLE = bytes.fromhex("""
340a4000 8ca80018 00000000 31080003 11000005 254affff 1540fffa 00000000 03e00008 00000000
""")
SEND = bytes.fromhex("3c080025 35080000 aca80000 aca70010")
RECEIVE = bytes.fromhex("3c080025 35080080 aca80000 aca70004")
SETUP = bytes.fromhex("3c05a480 3c06a430 3c071fc0 34e707c0 3c0fa025")
INIT = bytes.fromhex("""
01e04025 3c09dead 3529beef 340a0010 ad000000 ad090080 254affff 1540fffc 25080004 3c08ff01
""")
INFO = bytes.fromhex("35080300 3c09a5a5 3529a5fe 3c0a0000")
READ = bytes.fromhex("35080401 3c09a5a5 3529a5a5 3c0afe00")
PACKET = bytes.fromhex("""
340b0001 ade80000 ade90004 adea0008 adeb003c 34081122 34093344 ade8007c ade900c0 0000000f
""")
COPY = bytes.fromhex("""
8de80080 8de90084 8dea0088 8deb00bc 8dec007c 8ded00c0 ac880000 ac890004 ac8a0008
ac8b000c ac8c0010 ac8d0014 24840018
""")
ENTRY = bytes.fromhex("3c04a480 8c840018 3c07a430 8ce70008 3084100b 30e70002")


def ack(value):
    return struct.pack(">I", 0x34080000 | value) + bytes.fromhex("aca80018 0000000f") + SAMPLE


def exchange(command, value):
    completion = IDLE + SAMPLE + ack(value)
    return INIT + command + PACKET + SEND + completion + RECEIVE + completion + COPY


KERNEL = (SETUP + SAMPLE + IDLE + ack(0) + ack(8)
          + exchange(INFO, 0) + exchange(READ, 0) + exchange(INFO, 8) + exchange(READ, 8)
          + ack(8) + ack(0) + bytes.fromhex("03e00008 00000000") + ENTRY)


def check_image(disassembly, rom):
    names = re.findall(r"^([0-9a-f]{8}) <(probe_main|probe_retained(?:_end)?|retained_main)>:$",
                       disassembly, re.M)
    symbols = [(int(addr, 16), name) for addr, name in names]
    end = BASE + len(KERNEL)
    main = end - len(ENTRY)
    if (len(symbols) != 4 or symbols[:3] != [(BASE, "probe_retained"), (main, "probe_main"),
                                            (end, "probe_retained_end")] or symbols[3][1] != "retained_main"):
        raise ValueError("missing, duplicate or relocated SI kernel symbol")
    driver = symbols[3][0]
    if driver % 4 or not end + 8 <= driver < 0x8000f400:
        raise ValueError("invalid SI driver address")
    # The boot call site and SI entry are fixed. The driver moves between
    # builds because only the normal image contains the reporting code.
    off = 0x1000 + BASE - 0x80000400
    boot_call = struct.pack(">II", 0x0c000000 | ((main >> 2) & 0x03ffffff), 0)
    tail = struct.pack(">II", 0x08000000 | ((driver >> 2) & 0x03ffffff), 0)
    if rom[0x1254:0x125c] != boot_call or rom[off:off + len(KERNEL) + 8] != KERNEL + tail:
        raise ValueError("retained SI machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_retained", "next_retained-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_retained pair verified {len(KERNEL)//4} words at {BASE:#x}, boot and C jumps")
