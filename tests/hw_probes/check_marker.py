"""Pin both SI marker kernels, including their initial status and address reads."""
from pathlib import Path
import re
import struct

from check_retained import BASE, IDLE, SAMPLE


ACK = bytes.fromhex("aca00018 0000000f") + SAMPLE
ADDRESS = bytes.fromhex("8ca80000 00000000 00084200 00084202 ac880000 24840004")
PACKET = bytes.fromhex("""
3c071fc0 34e707c0 3c0fa027 01e04025 3c09dead 3529beef 340a0010 ad000000 ad090100
254affff 1540fffc 25080004 3c08ff01 35080300 3c09a5a5 3529a5fe 340a0001 ade80000
ade90004 adea003c 34081122 34093344 ade800fc ade90140 0000000f
""")
SEND = bytes.fromhex("3c080027 35080000 aca80000 aca70010")
RECEIVE = bytes.fromhex("3c080027 35080100 aca80000 aca70004")
COPY = bytes.fromhex("""
8de80100 8de90104 8dea0108 8deb013c 8dec00fc 8ded0140 ac880000 ac890004 ac8a0008
ac8b000c ac8c0010 ac8d0014 24840018
""")
ENTRY = bytes.fromhex("3c08a480 8d040018 8d070000 3084100b 00073a00 00073a02")


def write_address(offset):
    return struct.pack(">4I", 0x3c080027, 0x35080000 | offset, 0xaca80000, 15) + ADDRESS + SAMPLE


def kernel(dma):
    setup = bytes.fromhex("3c05a480 3c06a430") + SAMPLE + ADDRESS + IDLE + ACK
    complete = IDLE + SAMPLE + ACK
    service = PACKET + SEND + complete + RECEIVE + complete + COPY if dma else complete * 2
    control = write_address(0x1040) + write_address(0xb280) + ACK
    final = write_address(0xa9c0 if dma else 0x5480) + bytes(16 * 4) + ADDRESS + SAMPLE
    return setup + service + control + final + bytes.fromhex("03e00008 00000000") + ENTRY


def check_kernel(disassembly, rom, expected):
    names = re.findall(r"^([0-9a-f]{8}) <(probe_main|probe_mark(?:_end)?|marker_main)>:$",
                       disassembly, re.M)
    symbols = [(int(addr, 16), name) for addr, name in names]
    end = BASE + len(expected)
    main = end - len(ENTRY)
    if (len(symbols) != 4 or symbols[:3] != [(BASE, "probe_mark"), (main, "probe_main"),
                                            (end, "probe_mark_end")] or symbols[3][1] != "marker_main"):
        raise ValueError("missing, duplicate or relocated SI marker symbol")
    driver = symbols[3][0]
    if driver % 4 or not end + 8 <= driver < 0x8000f400:
        raise ValueError("invalid SI marker driver")
    off = 0x1000 + BASE - 0x80000400
    boot_call = struct.pack(">II", 0x0c000000 | ((main >> 2) & 0x03ffffff), 0)
    tail = struct.pack(">II", 0x08000000 | ((driver >> 2) & 0x03ffffff), 0)
    if rom[0x1254:0x125c] != boot_call or rom[off:off + len(expected) + 8] != expected + tail:
        raise ValueError("SI marker instructions changed")
    return BASE


def check_pair(group, expected):
    for name in (group, group + "-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_kernel(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes(), expected)
    print(f"{group} pair verified {len(expected)//4} words at {BASE:#x}, boot and C jumps")


KERNEL = kernel(False)


def check_image(disassembly, rom):
    return check_kernel(disassembly, rom, KERNEL)


if __name__ == "__main__":
    check_pair("next_marker", KERNEL)
