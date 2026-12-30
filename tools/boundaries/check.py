"""Synthetic native helper checks. Isolated assertions and failure controls."""
from pathlib import Path
import subprocess, hashlib, sys
DEFAULT = Path(__file__).resolve().parent / 'target/release/boundaries'
def predictions():
    for fr in range(2):
        for r in [*range(64),0xffffffff]:
            lane=r%32
            half=not fr and lane%2==1
            idx=lane-int(half)
            regs=[0xcc337700aabb5500+i*0x100000001 for i in range(32)]
            hi,lo=divmod(regs[idx],2**32)
            yield ('F',fr,r,hi if half else lo,regs[idx])
            regs[idx]=(0x1234abcd<<32)+lo if half else (hi<<32)+0x1234abcd
            for i,x in enumerate(regs):yield ('S',i,x)
            regs[idx]=0x8123456789abcdef
            for i,x in enumerate(regs):yield ('D',i,x)
    for s in (0,2,4,8,16,255):
        for p in (0,0x7ffffffc,0xffffffff80000000,0xffffffffa0000000,0xfffffffffffffffc):
            for off in range(4):
                if off:expected=1
                elif p in (0xffffffff80000000,0xffffffffa0000000) and s in (0,2,4,255):expected=2
                else:expected=None
                yield ('T',s,p+off,expected)
    yield ('P',0,8,14,17,0x01020304,0x05060708)
    for length in (0,1,2,7,8,126,127,128,0xfffffe,0xffffff,0xffffffff):
        n=2*((length%2**24)//2+1)
        yield ('R',length,n,(n-4)%2**32,((n+3)&~7)%2**24,10,18,127,0x01020304)
    for i in range(-4,4):
        yield ('B',i%2**32,int.from_bytes(bytes(max(t+1,0) for t in range(i,i+4)),'big'))
    yield ('I',0x01020304,0x01020304,0x01020304,0x11223344,0x80020304,2,2)
def check(rows,expected):
    assert len(rows)==len(expected)
    for i,(r,e) in enumerate(zip(rows,expected)):
        assert len(r)==len(e) and all(b is None or a==b for a,b in zip(r,e)),(i,r,e)
if __name__=='__main__':
    if not __debug__: raise RuntimeError("enable assertions")
    expected=list(predictions())
    binary = Path(sys.argv[1]).resolve() if len(sys.argv)>1 else DEFAULT
    raw = subprocess.check_output([binary],timeout=20)
    rows = [(kind,*map(int,fields)) for kind,*fields in (r.split() for r in raw.decode().splitlines())]
    check(rows,expected)
    if hashlib.sha256(raw).hexdigest() != "a9a683cd2b891f276c247ff2387093d17f5da0f3c0d84b82182592b9f225a2f6":
        raise ValueError("output differs from the bounded regression baseline")
    for kind in 'FSDTPRBI':
        i=next(i for i,r in enumerate(expected) if r[0]==kind and r[-1] is not None)
        changed=list(rows)
        changed[i]=(*rows[i][:-1],rows[i][-1]^1)
        try:check(changed,expected)
        except AssertionError:continue
        raise RuntimeError('accepted bad '+kind)
    print('8,591 records matched and 8 corrupted records rejected')
    print('eight-byte synthetic cart SHA256',hashlib.sha256(bytes(range(1,9))).hexdigest())
