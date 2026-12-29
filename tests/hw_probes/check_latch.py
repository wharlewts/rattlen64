"""Check equal signals, bounded timing, full FIFO and exact intervention writes."""
from pathlib import Path
import re
import struct

from check_tones import ACK, BASE, KERNEL as TONES, irq, queue, status, wait

# Pin the original signals around the separate quiet tail initialization.
TAIL_FILL = struct.pack(">8I", 0x354A3400, 0x3C0D0001, 0xAD400000, 0x25ADFFFF,
                        0x15A0FFFD, 0x254A0004, 15, 0x3C0AA02A)
PREFIX = TONES[:16] + TAIL_FILL + TONES[16:0x8BC - 0x690]
KERNEL = PREFIX + struct.pack(
    ">156I",
    *wait(1, 0x8E), *irq(2), 0x340B05EF, 0xAD0B0010, 0x340B000F, 0xAD0B0014,
    0x340B0001, 0xAD0B0008, 0x0000C025, 0x24440028,
    # Zero frames, addresses, Count at marker onset, two equal buffers.
    0x354B2000, *queue(11, 1280), *status(0), *wait(1, 0x70), ACK, *irq(2),
    0x3B0B0006, 0x11600065, 0, 0x330B0001, 0x000B5AC0, 0x25650800,
    0x00AA2825, 0x38A61800, 0x2F0B0002, 0x11600002, 0, 0x00003025, 0x40074800,
    *queue(10), *status(3), *irq(4), *queue(5), *status(5),
    # Check both FULL bits and BUSY. For the four address interventions,
    # the address write is the delay slot. Only 2105 and 2106 write LEN.
    0x156C0048, 0, 0x10C00004, 0x2F0E0004, 0x15C00002, 0xAD060000,
    0xAD000004, *status(6), ACK, *irq(7),
    *wait(8, 0x36, full=True), 0x8D0B0004, 0x000B582B, 0xAC8B0024, *irq(10),
    ACK, *irq(11), *wait(12, 0x20), *irq(13), 0xAC850038, 0xAC86003C, ACK,
    # Pace only early drains. Limit the additional Count loop.
    0x3C0E0016, 0x35CEDE57, 0x3C0D0008, 0x400B4800, 0, 0x01675823, 0x016E582B,
    0x11600005, 0x25ADFFFF, 0x15A0FFF9, 0, 0x1000000B, 0x341900FF,
    0x27180001, 0x2F0B0006, 0x1560FF87, 0x24840040, 0x1000FF85, 0x2444001C,
    0x10000003, 0x341900FE, 0x3C194C41, 0x37395431, 0xAD000008, ACK, 15,
    0x03E00008, 0xAC590000,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_latch(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_latch'), (f'{BASE+len(KERNEL):08x}', 'probe_latch_end')]:
        raise ValueError("missing, duplicate or relocated latch kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("latch kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_latch", "next_latch-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_latch pair: {len(KERNEL)//4} words checked at {BASE:#x}")
