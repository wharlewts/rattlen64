"""Cross-check synthetic Count samples. Raw trace clocks are core-specific."""
import argparse
import hashlib
from pathlib import Path
import subprocess
from program import prefix, words

CASES = {
    'base': (4, 0), 'right': (4, 1), 'rightfill': (4, 1, 0xb40),
    'left': (4, -1), 'leftfill': (4, -1, 0xb40),
    'hold3': (3, 1), 'hold3fill': (3, 1, 0xb40), 'hold2': (2, 2),
}


def decode(kind, trace, code):
    lines = trace.splitlines()
    if not lines:
        raise ValueError('empty trace')
    if kind == 'rtl':
        if any('warning' in s and '@0ms:' not in s for s in lines):
            raise ValueError("RTL warning after initialization")
        rows = [s.split('RET ')[1].split() for s in lines if 'RET ' in s]
        if not lines[-1].startswith('simulation finished') or len(rows) != 21:
            raise ValueError("incomplete retirement")
        if any(int(v,16) for v in rows[0][1:]) or int(rows[1][1],16) != 0:
            raise ValueError('unexpected startup export')
        for i, row in enumerate(rows[1:]):
            if int(row[2],16) != code[i] or (i and int(row[1],16) != 0xffffffff80000b00+4*i):
                raise ValueError(f"unexpected instruction {row}")
        fields = rows[-1][-2:]
    elif kind == 'pipeline':
        if lines[-1] != 'DONE' or len(lines) != 21:
            raise ValueError("missing pipeline marker")
        pcs = [int(line.split()[2],16) for line in lines[:-1]]
        if pcs != list(range(0xffffffff80000b00,0xffffffff80000b50,4)):
            raise ValueError("unexpected pipeline PC")
        fields = lines[-2].split()[-2:]
    elif kind == 'cen':
        if not lines[-1].startswith('EDGE '):
            raise ValueError("no CEN64 edge")
        pcs = {int(s.split()[2],16) for s in lines if s.startswith('EDGE ')}
        if not set(range(0x80000b00,0x80000b50,4)) <= pcs:
            raise ValueError("missing CEN64 fetch")
        fields = lines[-1].split()[4:6]
    else:
        raise ValueError('unknown trace source')
    cause, count = (int(s,16) for s in fields)
    return (cause >> 15) & 1, count


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ('pipeline','cen','work','out'):
        ap.add_argument('--'+name, type=Path, required=True)
    ap.add_argument('--ghdl',default='ghdl')
    args = ap.parse_args()
    args.out.mkdir()
    print('case,sha256,core,ip7,count,warnings')
    for name, params in CASES.items():
        code = prefix(*params)
        raw = bytes.fromhex(words(code))
        binary = args.out/(name+'.bin')
        binary.write_bytes(raw)
        (args.work/'program.hex').write_text(words(code))
        commands = [('pipeline',[args.pipeline.resolve(),binary.resolve()]),
                    ('cen',[args.cen.resolve()])]
        for d in (4,8,16):
            commands.append(('rtl'+str(d),[args.ghdl,'-r','--std=08','-frelaxed','bench',f'-gdelay={d}']))
        for kind, cmd in commands:
            if kind == "cen" and len(params) == 3:
                print(name,hashlib.sha256(raw).hexdigest(),kind,"","unsupported","",sep=",")
                continue
            p = subprocess.run(cmd,cwd=args.work,input=words(code),text=True,
                               stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=10)
            (args.out/f'{name}-{kind}.log').write_text(p.stdout)
            p.check_returncode()
            ip7, count = decode('rtl' if kind.startswith('rtl') else kind,p.stdout,code)
            print(name,hashlib.sha256(raw).hexdigest(),kind,ip7,count,p.stdout.count('warning'),sep=',')


if __name__ == '__main__':
    main()
