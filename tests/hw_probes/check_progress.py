"""Pin the sync-only DP list, guarded submission, FLUSH and recovery paths."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
TRIAL = 0x8000076c
READ_DP = 0x8d0f000c
READ_MI = 0x8d2f0008


def stop(stage):
    return [0x34020000 | stage, 0x03e00008, 0xac820000]


def poll(read, mask, target, stage):
    return [0x340e4000, read, 0, 0x31ef0000 | mask, 0x39f80000 | target, 0x13000006,
            0x25ceffff, 0x15c0fff9, 0, *stop(stage)]


def observe(offset):
    return [0x8d0e000c, 0x8d0f0008, 0x8d380008, 0x31ce0777, 0x33180020,
            0xacae0000 + offset, 0xacaf0004 + offset, 0xacb80008 + offset]


# Check each word in the linked image. In particular, no arbitrary RDRAM
# payload may replace the PipeSync loop, its terminator or recovery SyncFull.
SETUP = [
    0x3c08a410, 0x3c09a430, 0x3c0aa02e, 0x3c0b002e, 0x356c4000, 0x340d0800, 0x3c19a404,
    *poll(0x8f2f0010, 13, 1, 1), *poll(READ_DP, 0x772, 0, 2), 0x340e0011, 0xad0e000c,
    0x3c0ee700, 0x01407825, 0x341807ff, 0xadee0000, 0xade00004, 0x2718ffff, 0x1700fffc, 0x25ef0008,
    0x3c0ee900, 0xad4e3ff8, 0xad403ffc, 0xad4e4100, 0xad404104, 0x340e1357, 0x340f2468,
    0x3418369c, 0xad4efffc, 0xad4f4000, 0xad584108, 15, 0x24850004, 0x34060004,
]
LOOP = [0x25ceffff, 0x15c0fffe, 0]
WINDOW = [
    0x24c7fffe, 0x2ce70002, 0x24e70001, 0x00073900,
    *poll(READ_DP, 0x777, 0, 3), 0xad2d0000, *poll(READ_MI, 32, 0, 4), 0xacaf0000,
    0xad0b0000, 0xad0c0004, 0x8d19000c, 0xad07000c, *observe(8), 0x33390777, 0xacb90004,
    # Sample after 64, 1024, and 131072 cumulative iterations before clearing FLUSH.
    0x340e0040, *LOOP, *observe(20), 0x340e03c0, *LOOP, *observe(32),
    0x3c0e0002, 0x25cefc00, *LOOP, *observe(44), 0x340e0010, 0xad0e000c, *observe(56),
    *poll(READ_DP, 0x777, 0, 5), *observe(68), 0xad2d0000, *poll(READ_MI, 32, 0, 6), 0xacaf0050,
]
RECOVERY = [
    0x8d0e0008, 0, 0x11cc0004, 0, *stop(7), *poll(READ_DP, 0x777, 0, 8),
    0x356e4100, 0x356f4108, 0xad0e0000, 0xad0f0004, *poll(READ_MI, 32, 32, 9), 0xacaf0054,
    *poll(READ_DP, 0x777, 0, 10), 0xacaf0058, 0x8d0e0008, 0xad2d0000, 0xacae005c,
    *poll(READ_MI, 32, 0, 11), 0xacaf0060, 0x8cae005c, 0x356f4108, 0x11cf0004, 0, *stop(12),
    0x8d4efffc, 0x8d4f4000, 0x8d583ff8, 0x8d594100, 0x8d434108, 0xacae0064, 0xacaf0068,
    0xacb8006c, 0xacb90070, 0xaca30074, 0x39ce1357, 0x39ef2468, 0x3863369c, 0x01cf7025,
    0x01c37025, 0x3c0fe900, 0x030fc026, 0x032fc826, 0x01d87025, 0x01d97025, 0x11c00004, 0, *stop(13),
    0x24c6ffff, 0x14c0ff20, 0x24a50078, 15, 0x3c025052, 0x34424731, 0x03e00008, 0xac820000,
]
KERNEL = struct.pack(">285I", *SETUP, *WINDOW, *RECOVERY)


def check_image(disassembly, rom):
    names = re.findall(r"^([0-9a-f]{8}) <(probe_progress(?:_end)?|progress_trial)>:$", disassembly, re.M)
    if [(int(addr, 16), label) for addr, label in names] != [
            (BASE, "probe_progress"), (TRIAL, "progress_trial"), (BASE + len(KERNEL), "probe_progress_end")]:
        raise ValueError("missing, duplicated or misplaced DP progress kernel")
    words = re.findall(r"^([0-9a-f]{8}):[ \t]+([0-9a-f]{8})\b", disassembly, re.M)
    actual = [(int(pc, 16), int(word, 16)) for pc, word in words
              if BASE <= int(pc, 16) < BASE + len(KERNEL)]
    if actual != [(BASE + 4*i, word) for i, word in enumerate(SETUP + WINDOW + RECOVERY)]:
        raise ValueError("missing or altered DP progress disassembly words")
    off = 0x1000 + BASE - 0x80000400
    if rom[off:off + len(KERNEL)] != KERNEL:
        raise ValueError("DP progress kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_progress", "next_progress-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_progress pair verified {len(KERNEL)//4} words at {BASE:#x}")
