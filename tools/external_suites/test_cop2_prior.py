import csv
from pathlib import Path
import struct
import unittest
import zlib

from cop2_prior import CASES, FIRST, SECOND, MAGIC, inspect


def window(count, high, low):
    data = struct.pack('>14I', MAGIC,1,56+40*count,1,2,1,8388608,count,0,count+1,0,0,1,301)
    # First record, followed by sequence-numbered synthetic controls.
    data += bytes(32)
    for i in range(2,count+1):
        tag = (310,3) if i == 8 else (301,0)
        pair = (high,low) if i == 8 else (0,0)
        data += struct.pack('>10I',i,*tag,0,0,0,*pair,0,0)
    data += b'END!'
    return data + struct.pack('>I',zlib.crc32(data))


class TestPrior(unittest.TestCase):
    def test_preceding_load(self):
        raw = window(8,SECOND,FIRST)
        self.assertEqual(inspect(raw,'lwleft')[1:],(SECOND,FIRST))
        with self.assertRaises(ValueError):
            inspect(raw,'lwright')
        with self.assertRaises(ValueError):
            inspect(raw[:-1],'lwleft')

    def test_inventory(self):
        path = Path(__file__).resolve().parents[2]/'docs/validation/window29-observations.csv'
        with path.open() as f:
            rows = list(csv.DictReader(f))
        self.assertCountEqual([(r['case'],int(r['rep'])) for r in rows],
                              [(k,i) for k in [*CASES,'next_tc'] for i in (1,2,3)])
        for r in rows:
            crc, hi, lo = (int(r[k],16) for k in ('checkpoint_crc','high','low'))
            if r['case']=='next_tc':
                self.assertEqual((hi,lo),(0xffffffff if crc >> 31 else 0,crc))
            else:
                a,b = CASES[r['case']]
                self.assertEqual((hi,lo),(crc if a=='crc' else a,b))
