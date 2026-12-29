"""Pin the blinded holdout order, audio controls and bounded AI waits."""
from pathlib import Path
import re
import struct

from check_tones import ACK, BASE, KERNEL as TONES, irq, queue, status, wait

# Reuse the independently encoded waveform generator and silence readback.
PREFIX = TONES[:0x8BC - 0x690]
KERNEL = PREFIX + struct.pack(
    ">154I",
    *wait(1, 0x8C), *irq(2), 0x340B05EF, 0xAD0B0010, 0x340B000F, 0xAD0B0014,
    0x340B0001, 0xAD0B0008, 0x0000C025, 0x340789CE, 0x24440028,
    # Silence and marker. Consume two bits of the fixed order per trial.
    0x354B2000, *queue(11, 1280), *status(0), *wait(1, 0x6D), ACK, *irq(2),
    0x3B0B0006, 0x1160005F, 0, 0x30EB0001, 0x000B5AC0, 0x25650800,
    0x00AA2825, 0x38A61800, 0x30EB0002, 0x15600002, 0x00073882, 0x00003025,
    *queue(10), *status(3), *irq(4), *queue(5), *status(5),
    0x10C00004, 0, *queue(6), *status(6), ACK, *irq(7),
    # Confirm promotion, acknowledge and check final drain separately.
    *wait(8, 0x36, full=True), 0x8D0B0004, 0x000B582B, 0xAC8B0024, *irq(10),
    ACK, *irq(11), *wait(12, 0x20), *irq(13),
    # Boolean argument checks must not disclose trial identity.
    0x354D0800, 0x354E1000, 0x01A56826, 0x01C57026, 0x2DAD0001, 0x2DCE0001,
    0x01AE5825, 0xAC8B0038, 0x00A65826, 0x396B1800, 0x2D6B0001, 0x2CCE0001,
    0x016E5825, 0xAC8B003C, ACK, 0x27180001, 0x2F0B0006, 0x1560FF8B, 0x24840040,
    0x1000FF89, 0x2444001C, 0x38EB0008, 0x15600003, 0x341900FF,
    0x3C19424C, 0x37394431, 0xAD000008, ACK, 15, 0x03E00008, 0xAC590000,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_blind(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_blind'), (f'{BASE+len(KERNEL):08x}', 'probe_blind_end')]:
        raise ValueError("missing, duplicate or relocated blind kernel")
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError("blind kernel machine words changed")
    return BASE


if __name__ == "__main__":
    for name in ("next_blind", "next_blind-silent"):
        path = Path(__file__).resolve().parent / "build" / name
        check_image(path.with_suffix(".dis").read_text(), path.with_suffix(".z64").read_bytes())
    print(f"next_blind pair: {len(KERNEL)//4} words checked at {BASE:#x}")
