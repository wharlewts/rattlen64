"""Pin the complete linked next_rg kernel in both emulator images."""
from pathlib import Path
import re

# Preflight, four branch/slot/fallthrough sequences, big-endian lanes,
# then alias visibility around HitInvalidate, HitWB and HitWBInvalidate.
KERNEL = bytes.fromhex("""
3c085247 35083031 ac880000 34090001
00004025 11290002 35080001 35080002 ac880004
00004025 15290002 35080001 35080002 ac880008
00004025 51290002 35080001 35080002 ac88000c
00004025 55290002 35080001 35080002 ac880010
3c08a024 35085000 3c0989ab 3529cdef ad090000
810a0000 910b0000 850c0000 950d0000 8d0e0000
34091357 a1090001 8d0f0000 a5090002 8d180000 a1090000 8d190000
ac8a0014 ac8b0018 ac8c001c ac8d0020 ac8e0024 ac8f0028 ac98002c ac990030
3c098024 35295000 bd310000 34031111 ad030000 8d2a0000
34032222 ad030000 8d2b0000 34033333 ad230000 8d2c0000 8d0d0000
bd390000 8d0e0000 34034444 ad030000 8d2f0000 bd310000 8d380000
34035555 ad230004 bd350000 8d190004 34036666 ad030004 8d220004
ac8a0034 ac8b0038 ac8c003c ac8d0040 ac8e0044 ac8f0048 ac98004c ac990050
ac820054 03e00008 00000000
""")


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_rg(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_rg', 'probe_rg_end']:
        raise ValueError('missing or duplicate regression symbols')
    start, end = (int(addr, 16) for addr, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000F400 or end - start != len(KERNEL):
        raise ValueError('unexpected regression kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset + len(KERNEL)] != KERNEL:
        raise ValueError('regression kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_rg', 'next_rg-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('regression kernels linked at different addresses')
    print(f'next_rg pair: {len(KERNEL)//4} words checked at {addresses.pop():#x}')
