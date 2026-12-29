"""PI boundary probes. Odd counts and misalignment are discovery cases.

Addresses are physical RDRAM base, destination byte offset, cartridge offset
into the fixed 16-byte sentinel and count. Segments give model predictions
as (window-relative destination, sentinel byte, length). These are explicit
test vectors, not a general PI transfer algorithm. For each case the order is
idle status, completed status, nine uncached words from base-4 through
base+31, acknowledged status. Status packs PI[2:0] and MI.PI at bit 4.
"""
import struct

TRIALS = (
    (0x272840, 0, 0, 1,  [(0, 0, 1)]),
    (0x272840, 0, 2, 7,  [(0, 2, 7)]),
    (0x272840, 0, 4, 9,  [(0, 4, 9)]),
    (0x272840, 2, 0, 8,  [(2, 0, 6)]),
    (0x272840, 4, 0, 8,  [(4, 0, 4)]),
    (0x272840, 6, 0, 8,  [(6, 0, 2)]),
    (0x2727F8, 0, 0, 16, [(0, 0, 16)]),
    (0x2727F8, 2, 0, 12, [(2, 0, 4), (8, 6, 6)]),
    (0x2727F8, 4, 0, 12, [(8, 4, 8)]),
    (0x2727F8, 6, 0, 12, [(8, 2, 10)]),
)
SOURCE = bytes.fromhex("cafebabe 1337c0de 0badf00d faceb00c")
GROUP = (1240, 1230, [1] + [12] * len(TRIALS))
EXPECTED = {(1240, 0): 0x42525331}
for cid, (_, _, _, _, segments) in enumerate(TRIALS, 1230):
    data = bytearray([0xA5] * 36)
    for pos, start, n in segments:
        data[4+pos:4+pos+n] = SOURCE[start:start+n]
    words = (0, 16, *struct.unpack(">9I", data), 0)
    EXPECTED.update({(cid, i): word for i, word in enumerate(words)})
