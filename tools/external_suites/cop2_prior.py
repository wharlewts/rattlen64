"""Test the COP2 read-history hypothesis against sealed warm N64P windows."""
import argparse
from pathlib import Path
import struct
import zlib

MAGIC = 0x4e363450
FIRST = 0xdeadbeef
SECOND = 0xcafebabe
CASES = {
    'lwfirst': ('crc', FIRST), 'lwnear': ('crc', FIRST),
    'samesc': ('crc', FIRST), 'samesd': ('crc', FIRST),
    'plussc': (MAGIC, SECOND), 'plussd': (MAGIC, SECOND),
    'ldleft': (SECOND, FIRST), 'lwleft': (SECOND, FIRST),
    'ldright': (FIRST, SECOND), 'lwright': (FIRST, SECOND),
    'crosssc': (0xfedcba98, 0x76543210), 'crosssd': (0xfedcba98, 0x76543210),
}


def checkpoint_crc(data, count):
    """Reconstruct a preceding checkpoint using only the prefix of the final block."""
    if count < 1 or len(data) < 48 + 40 * count:
        raise ValueError('short prefix')
    prefix = bytearray(data[:48 + 40 * count] + b'END!')
    for offset, value in ((8,len(prefix)+4), (28,count), (36,count+1), (40,1)):
        struct.pack_into('>I', prefix, offset, value)
    return zlib.crc32(prefix)


def inspect(data, case):
    """Use after independent manifest and host nonce validation."""
    magic, version, size, nonce, warm, memory, n, drops, seq, flags, pad = struct.unpack_from('>III8s7I', data)
    if (magic,version,warm,memory,drops,seq,flags,pad) != (MAGIC,1,1,8388608,0,n+1,0,0):
        raise ValueError('wrong context')
    if not any(nonce) or size != 56+40*n or size > len(data) or data[size-8:size-4] != b'END!':
        raise ValueError('invalid envelope')
    if zlib.crc32(data[:size-4]) != int.from_bytes(data[size-4:size],'big'):
        raise ValueError('bad CRC')
    count, pos, tag = (38,40,(1005,6)) if case=='next_tc' else (4,8,(310,3))
    if n < pos or (pos == 8 and n != 8):
        raise ValueError('wrong count')
    for i in range(n):
        row = struct.unpack_from('>10I', data, 48+40*i)
        if row[0] != i+1:
            raise ValueError('bad sequence')
        if i+1 == pos:
            if row[1:3] != tag:
                raise ValueError('wrong record')
            actual = row[6:8]
    crc = checkpoint_crc(data,count)
    if case == 'next_tc':
        expected = (0xffffffff if crc >> 31 else 0, crc)
    else:
        hi, lo = CASES[case]
        expected = (crc if hi == 'crc' else hi, lo)
    if expected != actual:
        raise ValueError(f'{case} predicted {expected}, observed {actual}')
    return crc, *actual


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('case',choices=[*CASES,'next_tc'])
    ap.add_argument('image',type=Path)
    args = ap.parse_args()
    print(*(f'{v:08x}' for v in inspect(args.image.read_bytes(),args.case)))
