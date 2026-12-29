"""Pin linked exception vectors, handler code, recovery PCs and all gap words."""
from pathlib import Path
import re
import struct

BASE = 0x80000690
PUBLISH = [0xBD590000, 15, 0xBD500000, 0, 0, 0, 0xBD590180, 15, 0xBD500180, 0, 0, 0]
CLEAR = [0x340A0555, 0xAD0A000C, 0x340A0008, 0xAD2A0010, 0x8D0A0008] + [0]*16
FINISH = [0x400A6000, 0, 0x314A0407, 0xAC8A001C, 0x3C0A3400, 0x354A0000,
          0x408A6000, 0, 0, 0, 0, 0x8D0A0008, 0x314A0001, 0xAC8A0020,
          0x8D0A000C, 0xAC8A0024, 0x400A6800, 0, 0x314A0400, 0xAC8A0028, 0xAC8B002C]
TLBWI = [0, 0, 0, 0, 0x42000002, 0, 0, 0, 0]


def arm(index, start, last, recovery):
    return [0x2444000C + 48*index, 0x3C058000, 0x24A50000 | recovery,
            0x3C068000, 0x24C60000 | start, 0x3C078000, 0x24E70000 | last, 0x340B5ABE]


def irq(index, start, mask, status):
    return [*CLEAR, *arm(index, start, start+512, start+516),
            0x340A0000 | mask, 0xAD0A000C, 0x340A0010, 0xAD2A0010, 0x8D0A0008,
            *([0]*16), 0x3C0A3400, 0x354A0000 | status, 0x408A6000,
            *([0]*129), *FINISH]


def fault(index, pc, instruction, delay=False):
    branch = [0x10000001] if delay else []
    return [*arm(index, pc, pc, pc+(8 if delay else 4)),
            0x3C0A0040 if index >= 8 else 0x3C0AA020, *branch, instruction, *FINISH]


KERNEL = struct.pack(
    '>1208I',
    0x00801025, 0x40036000, 0x3C08A430, 0x3C09A404, 0x3C0A4558, 0x354A3031,
    0xAC4A0000, 0x3C0B8000, 0x256B181C, 0x8D780000, 0x3C0A8000, 0x8D4C0000,
    0x8D4D0004, 0x8D4E0180, 0x8D4F0184, 0xAD580000, 0x8D790004, 0xAD590004,
    0xAD580180, 0x8D790008, 0xAD590184, *PUBLISH,
    *irq(0, 0x07E8, 2, 0x401), *irq(1, 0x0B14, 1, 0x401),
    *irq(2, 0x0E40, 2, 0x001), *irq(3, 0x116C, 2, 0x400), *CLEAR,
    *fault(4, 0x143C, 0x8D4B0002), *fault(5, 0x14B8, 0x8D4B0002, True),
    *fault(6, 0x1538, 12), *fault(7, 0x15B4, 12, True),
    0x3C0AA020, 0x340BCAFE, 0xAD4B0000, 15, 0x40800000, 0x340A8016, 0x408A1000,
    *fault(8, 0x1650, 0x8D4B0000), 0x3C0A0040, 0x408A5000, 0x340A8014, 0x408A1000,
    *TLBWI, *fault(9, 0x1700, 0x8D4B0000), 0x3C0A8000, 0x408A5000, 0x40801000,
    *TLBWI, 0x340B001F, 0x408B0000, 0xAD4C0000, 0xAD4D0004, 0xAD4E0180,
    0xAD4F0184, *PUBLISH, 0x3C0AA000, 0x8D4B0000, 0x018B6026, 0x8D4B0004,
    0x01AB6826, 0x8D4B0180, 0x01CB7026, 0x8D4B0184, 0x01EB7826, 0x018D6025,
    0x01CF7025, 0x018E6025, 0xAC4C0004, 0x400A6000, 0, 0x01435026, 0xAC4A0008,
    0x03E00008, 0,
    # Vector trampoline, register snapshots, recovery and duplicate guard.
    0x0800060A, 0x341A0002, 0x341A0001, 0x8C9B0000, 0x277B0001, 0xAC9B0000,
    0x277BFFFF, 0x1760003F, 0, 0xAC9A0004, 0x401B6800, 0x3C1A8000, 0x375A047C,
    0x037AD824, 0xAC9B0008, 0x401A6000, 0, 0x335A0407, 0xAC9A000C, 0x401A7000,
    0, 0x0346D82B, 0x00FAD02B, 0x037AD825, 0x3B7B0001, 0xAC9B0010, 0x8D1A0008,
    0x335A0001, 0xAC9A0018, 0x8C9A0008, 0x335A007C, 0x13400012, 0, 0x341B0020,
    0x135B002B, 0, 0x401A4000, 0, 0xAC9A0014, 0x8C9A0004, 0x341B0002,
    0x175B0024, 0, 0x42000002, 0, 0, 0, 0, 0x42000018, 0, 0x341A0008,
    0xAD3A0010, 0x8D1A0008, *([0]*16), 0x42000018, 0, 0x3C1A3400, 0x375A0002,
    0x409A6000, 0, 0, 0, 0, 0x40857000, 0, 0, 0, 0, 0x42000018, 0,
)


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_exc(?:_end)?)>:$', disassembly, re.M)
    if symbols != [(f'{BASE:08x}', 'probe_exc'), (f'{BASE+len(KERNEL):08x}', 'probe_exc_end')]:
        raise ValueError('missing, duplicate or relocated exception kernel')
    offset = 0x1000 + BASE - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError('exception kernel machine words changed')
    return BASE


if __name__ == '__main__':
    for name in ('next_exc', 'next_exc-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes())
    print(f'next_exc pair: {len(KERNEL)//4} words checked at {BASE:#x}')
