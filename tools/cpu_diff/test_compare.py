import unittest
from compare import CASES, decode, prefix


class TraceTests(unittest.TestCase):
    def test_layouts(self):
        for args in CASES.values():
            gap, shift = args[:2]
            code = prefix(*args)
            self.assertEqual(len(code), 32)
            self.assertEqual(code[8+shift], 0x40884800)
            self.assertEqual(code[10+shift+gap], 0x400a4800)
            self.assertEqual(code[19], 0x340f2718)

    def test_retirement(self):
        code = prefix()
        lines = ['RET 0 0 0 0 0 0']
        for i, word in enumerate(code[:20]):
            pc = 0xffffffff80000b00+4*i if i else 0
            lines.append(f'RET {i+1} {pc:x} {word:x} 0 8000 a')
        lines.append('simulation finished')
        trace = '\n'.join(lines)
        self.assertEqual(decode('rtl',trace,code),(1,10))
        for bad in ('',trace.replace('40884800','0'),trace.replace('b04','b08'),
                    trace.replace('simulation finished',''), 'warning @2ns\n'+trace):
            with self.assertRaises(ValueError):
                decode('rtl',bad,code)
