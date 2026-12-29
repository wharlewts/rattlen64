"""Pin disabled queue preparation, delayed sampling and bounded recovery."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
PACK = [0x8D0D0004, 0x8D2E0008, 0x016C5824, 0x31CE0004, 0x016E5825,
        0x000D68C0, 0x016D5825]


def wait(mask_register, exit_delta):
    return [0x27390001, 0x3C0D0010, 0x8D0B000C, 0x01607024 | mask_register << 16,
            0x11C00005, 0x25ADFFFF, 0x15A0FFFB, 0, 0x10000000 | exit_delta, 0]


KERNEL = struct.pack(
    ">170I",
    # Disable only after proving idle. Timeout branches bypass CONTROL.
    0x00801025, 0x3C08A450, 0x3C09A430, 0x3C0CC000, 0x358C0001, 0x3C0F8000,
    0x35EF0001, 0x0000C825, *wait(12, 147), 0xAD000008, 0xAD00000C,
    0x016C5824, 0xAC4B0004, 0x8D2B0008, 0x316B0004, 0xAC4B0008,
    # Zero 0x10400 uncached words, then program rates.
    0x3C0AA02A, 0x3C0D0001, 0x35AD0400, 0xAD400000, 0x25ADFFFF, 0x15A0FFFD,
    0x254A0004, 0x0000000F, 0x3C0A002A, 0x340B05EF, 0xAD0B0010, 0x340B000F,
    0xAD0B0014,
    # Select zero, one or two priming transfers before observing and ACK.
    0x24440010, 0x00002825, 0x00003025, 0x10A00008, 0x340B0100, 0xAD0A0000,
    0xAD0B0004, 0x38AE0001, 0x11C00003, 0x354E0400, 0xAD0E0000, 0xAD0B0004,
    0x8D0B000C, *PACK, 0xAC8B0000, 0xAD00000C,
    # Map the ordinal to 0, 1, 7, 8, 16, 64. Submit and observe twice.
    0x00C03825, 0x2CCE0002, 0x15C0000A, 0x38CE0002, 0x11C00008, 0x34070007,
    0x38CE0003, 0x11C00005, 0x34070008, 0x38CE0004, 0x11C00002, 0x34070010,
    0x34070040, 0x354B0800, 0xAD0B0000, 0xAD070004, 0x8D0B000C, *PACK, 0xAC8B0004,
    0x340D2000, 0x25ADFFFF, 0x15A0FFFE, 0, 0x8D0B000C, *PACK, 0xAC8B0008,
    # ACK and enable. Observe immediately, at FULL clear and at idle.
    0xAD00000C, 0x340B0001, 0xAD0B0008, 0x8D0B000C, *PACK, 0xAC8B000C,
    0xAD00000C, *wait(15, 44), *PACK, 0xAC8B0010,
    0xAD00000C, *wait(12, 25), *PACK, 0xAD00000C, 0x8D2E0008, 0x31CE0004,
    0x000E7042, 0x016E5825, 0xAC8B0014,
    # Disable and step to the next trial. ACK on every exit path.
    0xAD000008, 0x24C60001, 0x2CCB0006, 0x1560FF8C, 0x24840018, 0x24A50001,
    0x2CAB0003, 0x1560FF87, 0, 0x3C195041, 0x37395531,
    0xAD00000C, 0x8D0B000C, 0x016C5824, 0xAC4B000C, 0x03E00008, 0xAC590000,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_paused(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_paused'), (f'{BASE+len(KERNEL):08x}', 'probe_paused_end')]:
        raise ValueError("missing, duplicate or relocated paused kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("paused kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_paused", "next_paused-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_paused pair: {len(KERNEL)//4} words checked at {BASE:#x}")
