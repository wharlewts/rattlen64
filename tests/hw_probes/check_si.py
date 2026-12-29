#!/usr/bin/env python3
"""Pin both SI kernels, including the four bounded polls and timeout returns."""
from pathlib import Path
import re


STATUS = bytes.fromhex('8ca80018 8cc90008 3108100b 31290002 ac880000 ac890004 24840008')
ACK = bytes.fromhex('aca00018 0000000f')
SETUP = bytes.fromhex("""
3c085349 35083031 ac880000 24840004 3c05a480 3c06a430 3c071fc0 34e707c0 3c0fa025
""") + ACK + STATUS
# Every DMA polls at most 0x4000 times. Failure returns before recording success.
POLL = bytes.fromhex("""
340a4000 8ca80018 00000000 31080003 11000005 254affff 1540fffa 00000000 03e00008 00000000
""") + STATUS + ACK + STATUS
WRITE = bytes.fromhex('3c080025 35080000 aca80000 aca70010') + POLL
READ = bytes.fromhex('3c080025 35080080 aca80000 aca70004') + POLL
INIT = bytes.fromhex("""
01e04025 3c091357 3c0adead 354abeef 340b0010 ad090000 ad0a0080 25290001
256bffff 1560fffb 25080004 3c08ff01
""")
PACKET = bytes.fromhex("""
354a0002 3c0b1357 356b0001 ade80000 ade90004 adea0008 adeb003c 34081122
34093344 ade8007c ade900c0 0000000f
""")
# Copy sixteen received words, both guard words and three source words.
REPORT = bytes.fromhex("""
25e80080 34090010 8d0a0000 25080004 ac8a0000 2529ffff 1520fffb 24840004
8de8007c 8de900c0 8dea0000 8deb0004 8dec003c ac880000 ac890004 ac8a0008
ac8b000c ac8c0010 24840014
""")
INFO = INIT + bytes.fromhex('35080300 3c09a5a5 3529a5fe 3c0a1357')
PAD = INIT + bytes.fromhex('35080401 3c09a5a5 3529a5a5 3c0afe57')
TRANSFER = PACKET + WRITE + READ + REPORT
KERNEL = SETUP + INFO + TRANSFER + PAD + TRANSFER + bytes.fromhex('03e00008 00000000')


def check_image(disassembly, rom):
    symbols = re.findall(r'^([0-9a-f]{8}) <(probe_si(?:_end)?)>:$', disassembly, re.M)
    if [name for _, name in symbols] != ['probe_si', 'probe_si_end']:
        raise ValueError('missing or duplicate SI kernel symbol')
    start, end = (int(addr, 16) for addr, _ in symbols)
    if start % 16 or not 0x80000400 <= start < end <= 0x8000f400 or end-start != len(KERNEL):
        raise ValueError('unexpected SI kernel bounds')
    offset = 0x1000 + start - 0x80000400
    if rom[offset:offset+len(KERNEL)] != KERNEL:
        raise ValueError('SI kernel machine words changed')
    return start


if __name__ == '__main__':
    addresses = set()
    for name in ('next_si', 'next_si-silent'):
        path = Path(__file__).resolve().parent / 'build' / name
        addresses.add(check_image(path.with_suffix('.dis').read_text(), path.with_suffix('.z64').read_bytes()))
    if len(addresses) != 1:
        raise ValueError('SI kernels linked at different addresses')
    print(f'next_si pair verified all {len(KERNEL)//4} words at {addresses.pop():#x}')
