"""Guest STATUS versus DMA length when two AI descriptors have identical sizes."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import struct

import aipair as pair
from aipair import (HERE,TOOL,PAUSED,LANES,digest,compact,require,read,
                    run,ai,check_paused,decode_candidate,token,identity)

PLAN = 'deecc3f2e701949e2d9b6b2a14dfab553796121508d1afd9d2375371c07fdf73'
PATCH = TOOL/'ai-interleave.patch'
ARCHIVE = HERE/'aiinter-results.json'
SIZES, ORDERS = ('256','8'), ('sll','lsl')
GRID = list(product(LANES,(False,True),(33,34),SIZES,ORDERS))
TARGETS = (2404,2411,2416)
MODES = (1,7,8,9)
BASE = [(*job,0,0) for job in GRID]
FAULTS = [(*job,t,m) for job in GRID for t in TARGETS for m in MODES]
MASK = 0xc0000001
FLAGS = (0,0x40000000,MASK)


def source(text,size,order):
    require(size in SIZES and order in ORDERS,'unknown guest')
    code = pair.source(text,'long','paired')
    if size=='8':
        stmt = 'ori   $t3, $zero, 256'
        require(code.count(stmt)==1,'prime')
        code = code.replace(stmt,'ori   $t3, $zero, 8')
    if order=='lsl':
        old = '    lw    $t3, 12($t0)\n    snapshot 12'
        require(code.count(old)==1,'late STATUS')
        code = code.replace(old,'''    lw    $t5, 4($t0)
    lw    $t3, 12($t0)
    lw    $t6, 4($t0)
    and   $t3, $t3, $t4
    sll   $t6, $t6, 12
    or    $t3, $t3, $t6
    sll   $t5, $t5, 3
    or    $t3, $t3, $t5
    sw    $t3, 12($a0)''')
    return code


def images(root):
    files = {}
    for size,order,silent in product(SIZES,ORDERS,(False,True)):
        path = root/(size+'-'+order)/(PAUSED+('-silent' if silent else ''))
        rom = path.with_suffix('.z64').read_bytes()
        require(len(rom)==0x101000 and rom[:4].hex()=='80371240','image')
        restored = bytearray(rom)
        edits = pair.edits('long','paired')
        if size=='8':
            edits.append((0x738,0x340b0100,0x340b0008))
        if order=='lsl':
            edits.extend([(0x824,0x8d0b000c,0x8d0d0004),(0x828,0x8d0d0004,0x8d0b000c)])
        for pc,old,new in edits:
            off = pc+0xc00
            require(struct.unpack_from('>I',rom,off)[0]==new,'machine word')
            struct.pack_into('>I',restored,off,old)
        check_paused.check_image(path.with_suffix('.dis').read_text(),bytes(restored))
        # The header checksum changes between guests. Compare restored payloads
        # within the panel and pin the linked long paired parent by its full SHA.
        if size=='256' and order=='sll':
            require(digest(rom)==read(pair.ARCHIVE)['images']['long-paired'][silent],'parent image')
            files['parent',silent] = restored[0x40:]
        require(restored[0x40:]==files['parent',silent],'unrelated change')
        files[size,order,silent] = rom
    return files


def replay(root,raw,observer,out):
    pair.compile_guests(root,product(SIZES,ORDERS),source)
    files = images(root)
    bins = {l:((raw/f'raw-{l}-warm').resolve(),(observer/f'ai-{l}-warm').resolve()) for l in LANES}
    out.mkdir(mode=0o700)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job:pair.launch(job,files,bins,out),BASE+FAULTS))


def state(start,clocks,mode):
    delay = mode if mode>1 else 0
    off = min(delay,clocks)
    before = ai.advance([0,*start[1:]],off)
    after = ai.advance([1,start[1],*before[1:]],clocks-off)
    after[5] += delay-off
    return [1,start[1],*after[1:]], 4*after[0]


def sample(records,checked,case,order,mode,guest):
    anchor = checked[case,0x820]
    start = anchor[5:15]
    require(start[:2]==[1,1519] and start[5]==anchor[15]==0,'enable snapshot')
    times,values = [],{}
    for j,pc in enumerate(ai.SAMPLES[PAUSED][2]):
        row, = records[case,pc]
        t = row[4]-anchor[4]
        require(row[1]==anchor[1]+j+1,'load sequence')
        live,intr = state(start,t,mode)
        require(row[5:15]==live and row[15]==intr,'queue or IRQ after load')
        kind = (('s','a','b') if order=='sll' else ('a','s','b'))[j]
        at = t-1-(9 if mode==1 and kind=='a' else 0)
        require(at>0,'read time')
        virtual,_ = state(start,at,mode)
        if kind=='s':
            actual = row[16] & MASK
            require(actual==FLAGS[virtual[2]],'status')
        else:
            actual = row[17 if kind=='a' else 18]
            require(actual==virtual[3],'length')
        times.append(t)
        values[kind] = actual
    word = values['s'] | (values['a']<<3) | (values['b']<<12)
    require(word==guest[case,3],'guest pack')
    middle, = records[case,0x828]
    return [case,anchor[4],*start[2:5],start[7],*times,word,middle[15]]


def extract(job,raw,trace):
    lane,silent,i,size,order,target,mode = job
    steps,rows = decode_candidate(PAUSED,token(i),raw,silent)
    guest = {x[1:3]:x[6] for x in rows}
    require([x[6] for x in rows[:4]]==[0x50415531,0,0,0] and
            all(v==0 for (c,k),v in guest.items() if k==5),'entry or recovery')
    lines = trace.decode().splitlines()
    observed = [list(map(int,s.split()[1:])) for s in lines if s.startswith('AX ')]
    ordinary = '\n'.join(s for s in lines if not s.startswith('AX '))
    records,checked = ai.parse(ordinary,PAUSED,steps)
    want = [[target,mode,0x820,37+(mode if mode>1 else 0)]] if mode else []
    if mode==1:
        pc = 0x824 if order=='lsl' else 0x828
        want.append([target,mode,pc,checked[target,0x820][8]])
    require(observed==want,'diagnostic target')
    measured = ai.readbacks(records,checked,PAUSED)
    require(all(guest[k]==v for k,v in measured.items() if k[1]!=3),'other reads')
    vec = [sample(records,checked,c,order,mode if c==target else 0,guest)
           for c in range(2401,2419)]
    others = [v for k,v in guest.items() if k[1]!=3 or k[0]==2400]
    primer, = [int(line.split(b'=')[-1]) for line in raw.splitlines()
               if line.startswith(b'RATTLEN64_WARM_PRIMER steps=')]
    return [primer,steps],vec,digest(compact(others).encode())


def reduce(root,out):
    files = images(root)
    data = dict(plan=PLAN,patch=digest(PATCH.read_bytes()),runners={},
                images={s+'-'+o:[digest(files[s,o,b]) for b in (False,True)]
                        for s,o in product(SIZES,ORDERS)}, base=[], edits=[])
    parents = {}
    for job in BASE+FAULTS:
        lane,silent,i,size,order,target,mode = job
        path = out/'-'.join(map(str,job))
        m = read(path/'manifest')
        ids = data['runners'].setdefault(lane,m['runners'])
        require(m==identity(job,files[size,order,silent],ids),'job manifest')
        raw,trace = [(path/n).read_bytes() for n in ('stdout','trace')]
        steps,vec,others = extract(job,raw,trace)
        if not target:
            parents[job[:5]] = (trace,steps,vec,others)
            data['base'].append([steps,digest(raw),digest(trace),others,vec])
        else:
            parent,old,base,ref = parents[job[:5]]
            prefix = trace.split(b'AX ',1)[0]
            require(prefix and parent.startswith(prefix) and steps[0]==old[0],'primer or prefix')
            require(ref==others,'unrelated guest fields')
            for c,x,y in zip(range(2401,2419),vec,base):
                require((x[:-2]==y[:-2]) if c==target else x==y,'unrelated windows')
            data['edits'].append([steps,digest(raw),digest(trace),*vec[target-2401][-2:]])
    return data


def predict(start,times,order,mode):
    values = {}
    for j,t in enumerate(times):
        kind = (('s','a','b') if order=='sll' else ('a','s','b'))[j]
        at = t-1-(9 if mode==1 and kind=='a' else 0)
        require(at>0,'read time')
        virtual,_ = state(start,at,mode)
        values[kind] = FLAGS[virtual[2]] if kind=='s' else virtual[3]
    _,intr = state(start,times[1],mode)
    return values['s'] | (values['a']<<3) | (values['b']<<12), intr


def check_row(row,size,order):
    c,clock,slots,head,tail,phase,s,t,u,word,intr = row
    require(clock>0 and 0<=phase<ai.PERIOD,'enable snapshot')
    length = (0,0,0,8,16,64)[(c-2401)%6]
    want = (int(length>0),length,0) if c<2407 else (2,int(size),length)
    require((slots,head,tail)==want,'descriptor')
    require((s,t,u) in ((22,45,67),(23,45,68)),'read clocks')
    start = [1,1519,slots,head,tail,0,37 if head else 38,phase,0,0]
    require((word,intr)==predict(start,(s,t,u),order,0),'baseline prediction')


def check_edits(doc,parents):
    summary = {}
    for job,edit in zip(FAULTS,doc['edits'],strict=True):
        size,order,target,mode = job[3:]
        steps,stdout,trace,word,intr = edit
        pair.check_job(steps,(stdout,trace))
        ref = parents[job[:5]]
        require(steps[0]==ref[0][0],'primer')
        row = ref[4][target-2401]
        start = [1,1519,*row[2:5],0,37 if row[3] else 38,row[5],0,0]
        want_word,want_intr = predict(start,row[6:9],order,mode)
        require((word,intr)==(want_word,want_intr),'edit prediction')
        key = f'{size}-{order}-{target}'
        bucket = summary.setdefault(key,{})
        seen = bucket.setdefault(str(mode),[word,intr,0])
        require(seen[:2]==[word,intr],'consistent mode output')
        seen[2] += 1
    return summary


def score(doc):
    require(doc['plan']==digest((HERE/'aiinter-plan.md').read_bytes())==PLAN and
            doc['patch']==digest(PATCH.read_bytes()),'plan or diagnostic')
    require(set(doc['runners'])==set(LANES),'read orders')
    require(set(doc['images'])=={s+'-'+o for s,o in product(SIZES,ORDERS)},'arms')
    carry_runners = pair.carry.runners()
    for lane,runners in doc['runners'].items():
        require(len(runners)==2 and runners[0]==carry_runners[lane][0],'baseline runner')
        pair.check_digests(runners)
    require(doc['images']['256-sll']==read(pair.ARCHIVE)['images']['long-paired'],'parent image')
    for ids in doc['images'].values():
        require(len(set(ids))==len(ids)==2,'image observer')
        pair.check_digests(ids)
    parents = {}
    for job,row in zip(BASE,doc['base'],strict=True):
        size,order = job[3:5]
        pair.check_job(row[0],row[1:4])
        require([x[0] for x in row[4]]==list(range(2401,2419)),'trial coverage')
        for entry in row[4]:
            check_row(entry,size,order)
        parents[job[:5]] = row
    return dict(baselines=len(BASE), edits=len(FAULTS),
                outcomes=check_edits(doc,parents), historical_unresolved=10)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--replay',nargs=4,type=Path,metavar=('IMAGES','PLAIN','OBSERVER','JOBS'))
    parser.add_argument('--reduce',nargs=2,type=Path,metavar=('IMAGES','JOBS'))
    args = parser.parse_args()
    if args.replay:
        replay(*args.replay)
    data = read(ARCHIVE)
    if args.reduce:
        require(reduce(*args.reduce)==data,'archive drift')
    print(compact(score(data)))


if __name__ == '__main__':
    main()
