"""Post-hoc instruction count check for the guest's standard telemetry CRC-32 loop."""
from struct import pack
from zlib import crc32

from sp_polarity import context,ACTIONS,schedule,ref,old,require


def xor_steps(words):
    # common/n64p.c crc32_update_be32. One conditional XOR in the linked loop.
    data = pack(f">{len(words)}I",*words)
    value = 0xffffffff
    count = 0
    for byte in data:
        value ^= byte
        for _ in range(8):
            take = value&1
            value = (value>>1)^(0xedb88320 if take else 0)
            count += take
    require(value^0xffffffff==crc32(data),"standard CRC mismatch")
    return count


def report_steps(key,record,flip):
    _,_,_,gap,action,silent,_ = key
    token = old.token(22)
    hi,lo = token>>32,token&0xffffffff
    (header,first,_),expected = ref.layout(0)
    raw = [expected[header,0],*record["reference"]]
    for i,(g,a) in enumerate(schedule(gap,action)):
        if flip and not i:
            a = 5-a
        raw.append((context(*ACTIONS[a])&~1024) | (int(record["bits"][i])<<10))
    body = []
    total = 0
    for n,((case,column),detail) in enumerate(expected.items(),1):
        body.extend((n,case,column,0,0,0,raw[n-1],detail,hi,lo))
        if n==128 or (n==48 and not silent):
            head = [0x4e363450,1,56+40*n,hi,lo,1,8388608,n,0,n+1,int(n==48),0]
            total += xor_steps(head+body+[0x454e4421])
    return total
