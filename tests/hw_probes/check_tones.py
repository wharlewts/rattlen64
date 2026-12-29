"""Check linked tone synthesis, readback, submission order, polls and IRQs."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
ACK = 0xAD00000C


def tone(period, row):
    count = 0x340F0000 | (period // 2)
    store = [count, 0xAD4E0000, 0x25EFFFFF, 0x15E0FFFD, 0x254A0004]
    return [0x3C0B2000, 0x356B2000, 0x3C0CC000, 0x358CC000, 0x340D0000 | (512 // period),
            0x01607025, *store, 0x01CC7026, *store, 0x25ADFFFF, 0x15A0FFF3, 0x01CC7026,
            15, 0x00006825, 0x00007025, 0x254AF800, 0x8D4F0000, 0x31B80000 | (period // 2),
            0x0018C02B, 0x0018C023, 0x030CC024, 0x030BC026, 0x01F87826, 0x01CF7025,
            0x25AD0001, 0x2DB80200, 0x1700FFF5, 0x254A0004, 0xAC4E0000 + 4*row]


def irq(row):
    return [0x8D2B0008, 0x316B0004, 0xAC8B0000 + 4*row]


def status(row):
    return [0x8D0B000C, 0x016C5824, 0xAC8B0000 + 4*row]


def wait(row, stop, full=False):
    return [0x27390001, 0x3C0D0010, 0x8D0B000C, 0x016F7024 if full else 0x016C7024,
            0x11C00005, 0x25ADFFFF, 0x15A0FFFB, 0, 0x10000000 | stop, 0, *status(row)[1:]]


def queue(reg, frames=512):
    return [0xAD000000 | reg << 16, 0x340B0000 | (4*frames), 0xAD0B0004]


KERNEL = struct.pack(
    ">277I",
    # Marker, A and B followed by a separate region of silence.
    0x00801025, 0x3C08A450, 0x3C09A430, 0x3C0AA02A,
    *tone(64, 4), *tone(32, 5), *tone(16, 6),
    0x340D0500, 0x3C0AA02A, 0x354A2000, 0xAD400000, 0x25ADFFFF, 0x15A0FFFD,
    0x254A0004, 15, 0x340D0500, 0x00007025, 0x8D4BEC00, 0x01CB7025, 0x25ADFFFF,
    0x15A0FFFC, 0x254A0004, 0xAC4E000C,
    # Quiesce, configure DACRATE and BITRATE, enable DMA.
    0x3C0CC000, 0x358C0001, 0x3C0F8000, 0x35EF0001, 0x3C0A002A, 0x0000C825,
    0xAD000008, ACK, *wait(1, 0x7C), *irq(2), 0x340B05EF, 0xAD0B0010,
    0x340B000F, 0xAD0B0014, 0x340B0001, 0xAD0B0008, 0x0000C025, 0x24440028,
    # Silence, then compute candidate addresses and omit third on controls.
    0x354B2000, *queue(11, 1280), *status(0), *wait(1, 0x5E), ACK, *irq(2),
    0x3B0B0004, 0x11600053, 0, 0x330B0001, 0x000B5AC0, 0x25650800,
    0x00AA2825, 0x38A61800, 0x2F0B0002, 0x11600002, 0, 0x00003025,
    *queue(10), *status(3), *irq(4), *queue(5), *status(5),
    0x10C00004, 0, *queue(6), *status(6), ACK, *irq(7),
    # Promotion, drain, submission echo, repeat and cleanup.
    *wait(8, 0x27, full=True), 0x8D0B0004, 0x000B582B, 0xAC8B0024, *irq(10),
    ACK, *irq(11), *wait(12, 0x11), *irq(13), 0xAC850038, 0xAC86003C, ACK,
    0x27180001, 0x2F0B0004, 0x1560FF97, 0x24840040, 0x1000FF95, 0x2444001C,
    0x3C19544F, 0x37394E31, 0xAD000008, ACK, 15, 0x03E00008, 0xAC590000,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_tones(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_tones'), (f'{BASE+len(KERNEL):08x}', 'probe_tones_end')]:
        raise ValueError("missing, duplicate or relocated tones kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("tones kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_tones", "next_tones-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_tones pair: {len(KERNEL)//4} words checked at {BASE:#x}")
