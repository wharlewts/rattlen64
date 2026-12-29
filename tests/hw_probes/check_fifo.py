"""Pin the complete linked AI probe including the wait bound and delay slots."""
from pathlib import Path
import re

KERNEL = bytes.fromhex("""
3c08a450 3c09a430 3c0cc000 358c0001 3c0aa02a
340d0150 ad400000 25adffff 15a0fffd 254a0004 0000000f
ad000008 ad00000c 8d0b000c 016c5824 ac8b0000 8d2b0008
316b0004 ac8b0004 340b05ef ad0b0010 340b000f ad0b0014
340b0001 ad0b0008 3c0a002a ad0a0000 8d0b000c 016c5824
ac8b0008 340b0100 ad0b0004 8d0b000c 016c5824 ac8b000c
254a0100 ad0a0000 8d0b000c 016c5824 ac8b0010 340b0400
ad0b0004 8d0b000c 016c5824 ac8b0014 254a0400 ad0a0000
340b0040 ad0b0004 8d0b000c 016c5824 ac8b0018 ad00000c
8d2b0008 316b0004 ac8b001c 3c0d0002 8d0b000c 05610004
00000000 25adffff 15a0fffb 00000000 016c5824 ac8b0020
8d0b0004 2d6b0081 ac8b0024 8d2b0008 316b0004 ac8b0028
ad00000c 8d2b0008 316b0004 ac8b002c 3c0d0002 8d0b000c
016c5824 11600004 00000000 25adffff 15a0fffa 00000000
ac8b0030 8d2b0008 316b0004 ac8b0034 ad00000c 8d2b0008
316b0004 ac8b0038 ad000008 8d0b000c 016c5824 ac8b003c
03e00008 00000000
""")
def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_fifo(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_fifo', 'probe_fifo_end']:
        raise ValueError('missing or duplicate audio symbols')
    start, end = (int(addr, 16) for addr, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000F400 or end - start != len(KERNEL):
        raise ValueError('unexpected audio kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset + len(KERNEL)] != KERNEL:
        raise ValueError('audio kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_fifo', 'next_fifo-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('audio kernels linked at different addresses')
    print(f'next_fifo pair: {len(KERNEL)//4} words checked at {addresses.pop():#x}')
