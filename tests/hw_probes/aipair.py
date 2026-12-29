"""Build disposable dual-LEN controls and replay them on synthetic warm guests."""
from argparse import ArgumentParser
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

import aicarry as carry
from aicarry import (LANES, HERE, TOOL, PAUSED, ai, read, require, compact,
                      run, digest, token, decode_candidate, check_paused)

PLAN = '882b63eefea7f463703f62ab7bd88d9d35a6163486d112a7824c83c11043efe5'
ARCHIVE = HERE/'aipair-results.json'
ARMS = ('original','sham','paired')
TARGETS = (2404,2411,2413,2416)
MODES = (1,9,29,30,31,40)
GRID = list(product(LANES,(False,True),(31,32)))
BASE = [(*job,hold,arm,0,0) for job in GRID for hold in ('long','short') for arm in ARMS]
FAULTS = [(*job,'long','paired',trial,m) for job in GRID for trial in TARGETS for m in MODES]
PATCH = TOOL/'ai-pair.patch'


def edits(hold, arm):
    require(hold in ('short','long') and arm in ARMS, 'unknown image')
    changes = [(pc,old,new) for pc,_,_,old,new in carry.edits(hold)]
    if arm != 'original':
        changes.append((0x82c,0x8d2e0008,0x8d0e0004))
    if arm == 'paired':
        changes.append((0x834,0x31ce0004,0x000e7300))
    return changes


def source(text, hold, arm):
    for _,old,new,_,_ in carry.edits(hold):
        require(text.count(old)==1,'hold template')
        text = text.replace(old,new)
    if arm != 'original':
        before = '    lw    $t6, 8($t1)\n    and   $t3, $t3, $t4\n    andi  $t6, $t6, 4'
        op = 'sll   $t6, $t6, 12' if arm == 'paired' else 'andi  $t6, $t6, 4'
        after = '    lw    $t6, 4($t0)\n    and   $t3, $t3, $t4\n    '+op
        require(text.count(before)==1,'guest template')
        text = text.replace(before,'    .if \\offset == 12\n'+after+'\n    .else\n'+before+'\n    .endif')
    return text


def compile_guests(root, variants, render):
    root.mkdir(mode=0o700)
    for hold,arm in variants:
        dst = root/(hold+'-'+arm)
        dst.mkdir()
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for f in [*HERE.glob('Makefile*'), *HERE.glob('*.py'), HERE/'linker.ld']:
                shutil.copy(f,base)
            for name in ('common','probes'):
                shutil.copytree(HERE/name,base/name)
            src = base/'probes/next_paused_asm.S'
            src.write_text(render(src.read_text(),hold,arm))
            names = ['build/'+PAUSED+s+ext for s in ('','-silent') for ext in ('.dis','.z64')]
            subprocess.run(['make','-s','OBSERVE=-DN64P_OBSERVE',*names],
                           cwd=base,check=True,stdout=subprocess.DEVNULL)
            for name in names:
                shutil.copy(base/name,dst)


def build(root):
    compile_guests(root,product(('long','short'),ARMS),source)
    return images(root)


def images(root):
    result = {}
    for hold,arm,silent in product(('long','short'),ARMS,(False,True)):
        path = root/(hold+'-'+arm)/(PAUSED+('-silent' if silent else ''))
        data = path.with_suffix('.z64').read_bytes()
        require(len(data)==0x101000 and data[:4].hex()=='80371240','image type')
        restored = bytearray(data)
        for pc,old,new in edits(hold,arm):
            require(struct.unpack_from('>I',data,pc+0xc00)[0]==new,'linked edit')
            struct.pack_into('>I',restored,pc+0xc00,old)
        check_paused.check_image(path.with_suffix('.dis').read_text(),bytes(restored))
        result[hold,arm,silent] = data
        require(restored[0x40:]==result['long','original',silent][0x40:],'unrelated payload')
    return result


def identity(job, rom, runners):
    return dict(key=list(job), image=digest(rom), domain='I_boot', reset='warm',
                controllers='none',memory=8<<20,horizon=run.LIMIT,pipeline=True,
                challenge=token(job[2]),runners=runners)


def launch(job, files, executables, out):
    lane,silent,i,hold,arm,trial,mode = job
    rom = files[hold,arm,silent]
    plain,obs = executables[lane]
    path = out/'-'.join(map(str,job))
    path.mkdir()
    ids = [digest(p.read_bytes()) for p in (plain,obs)]
    (path/'manifest').write_text(compact(identity(job,rom,ids)))
    with tempfile.TemporaryDirectory(dir=path) as tmp:
        image = Path(tmp)/'boot.z64'
        with image.open('wb') as fp:
            fp.write(rom)
            fp.seek(0x03f00fc0)
            fp.write(token(i).to_bytes(8,'big'))
        def execute(binary,extra):
            return subprocess.run([binary,image,str(run.LIMIT),'--pipeline',*extra],
                                  capture_output=True,check=True,timeout=120)
        result = execute(obs,[str(trial),str(mode)] if mode else [])
        if not mode:
            baseline = execute(plain,[])
            require(not baseline.stderr and result.stdout==baseline.stdout,'passive observer drift')
    decode_candidate(PAUSED,token(i),result.stdout,silent)
    (path/'stdout').write_bytes(result.stdout)
    (path/'trace').write_bytes(result.stderr)


def replay(root,raw,observer,out):
    files = images(root)
    binaries = {l:((raw/f'raw-{l}-warm').resolve(),(observer/f'ai-{l}-warm').resolve()) for l in LANES}
    out.mkdir(mode=0o700)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda j:launch(j,files,binaries,out),BASE+FAULTS))


def live(start,clocks,delay):
    """Hold off the first countdown while the sample clock still advances."""
    off = min(clocks,delay)
    before = ai.advance([0,*start[1:]],off)
    after = ai.advance([1,start[1],*before[1:]],clocks-off)
    after[5] += delay-off
    require(after[0]==0,'unexpected IRQ promotion')
    return [1,start[1],*after[1:]]


def sample(records,checked,case,arm,mode,guest):
    anchor = checked[case,0x820]
    start = anchor[5:15]
    require(start[:2]==[1,1519] and anchor[15]==0,'enable')
    observed,times = [],[]
    delay = mode if mode > 1 else 0
    for j,pc in enumerate(ai.SAMPLES[PAUSED][2]):
        row, = records[case,pc]
        t = row[4]-anchor[4]
        require(row[1]==anchor[1]+j+1 and row[15]==0,'sampling instructions')
        require(row[5:15]==live(start,t,delay),'actual queue')
        at = t-1-(9 if j==1 and mode==1 else 0)
        require(at>0,'negative sample')
        state = live(start,at,delay)
        observed.append(row[16+j])
        times.append(t)
        if j==0:
            require(observed[0]&0xc0000001 == (0,0x40000000,0xc0000001)[state[2]],'status')
        elif j==1 or arm!='original':
            require(observed[j]==state[3],'length')
        else:
            require(observed[j]&4==0,'MI')
    status,first,last = observed
    word = (status&0xc0000001) | (first<<3) | ((last<<12) if arm=='paired' else (last&4))
    require(guest[case,3]==word,'guest pack')
    return [case,anchor[4],*start[2:8],*times,first,last if arm!='original' else None,word]


def extract(job,raw,trace):
    lane,silent,i,hold,arm,target,mode = job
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
        want.append([target,mode,0x828,checked[target,0x820][8]])
    require(observed==want,'diagnostic markers')
    measured = ai.readbacks(records,checked,PAUSED)
    require(all(guest[k]==v for k,v in measured.items() if k[1]!=3),'other reads')
    vec = [sample(records,checked,c,arm,mode if c==target else 0,guest)
           for c in range(2401,2419)]
    others = [v for k,v in guest.items() if k[1]!=3 or k[0]==2400]
    primer, = [int(line.split(b"=")[-1]) for line in raw.splitlines() if line.startswith(b"RATTLEN64_WARM_PRIMER steps=")]
    return [primer,steps],vec,digest(compact(others).encode())


def reduce(root,out):
    files = images(root)
    doc = dict(plan=PLAN,patch=digest(PATCH.read_bytes()),runners={},
               images={h+'-'+a:[digest(files[h,a,s]) for s in (False,True)]
                       for h,a in product(('long','short'),ARMS)}, base=[], edits=[])
    controls = {}
    for job in BASE+FAULTS:
        lane,silent,i,hold,arm,target,mode = job
        path = out/'-'.join(map(str,job))
        m = read(path/'manifest')
        ids = doc['runners'].setdefault(lane,m['runners'])
        require(m==identity(job,files[hold,arm,silent],ids),'job manifest')
        raw,trace = [(path/n).read_bytes() for n in ('stdout','trace')]
        steps,vec,others = extract(job,raw,trace)
        if not target:
            controls[job[:5]] = (trace,steps,vec,others)
            doc['base'].append([steps,digest(raw),digest(trace),others,vec])
        else:
            parent,old,base,ref = controls[job[:5]]
            prefix = trace.split(b'AX ',1)[0]
            require(prefix and parent.startswith(prefix) and steps[0]==old[0],'primer or prefix')
            require(ref==others,'unrelated guest fields')
            for c,x,y in zip(range(2401,2419),vec,base):
                require((x[:11]==y[:11]) if c==target else x==y,'other trials or timing')
            doc['edits'].append([steps,digest(raw),digest(trace),*vec[target-2401][11:]])
    return doc


def check_job(steps, hashes):
    require(len(steps)==2 and all(type(n) is int and 0<n<run.LIMIT for n in steps),'step bound')
    check_digests(hashes)


def check_digests(hashes):
    for h in hashes:
        require(len(h)==64 and all(c in '0123456789abcdef' for c in h),'digest')


def check_row(row,hold,arm):
    c,clock,slots,head,tail,ready,timer,phase,s,t,u,first,last,word = row
    require(clock>0 and 0<=phase<ai.PERIOD and ready in range(0,17,4),'enable snapshot')
    length = (0,0,0,8,16,64)[(c-2401)%6]
    want = (int(length>0),length,0) if c<2407 else (2,256,length)
    require((slots,head,tail)==want,'descriptor')
    start = [1,1519,slots,head,tail,ready,timer,phase,0,0]
    require((s,t,u)==(22,45,60 if arm=='original' else 67) or
            (s,t,u)==(23,45,61 if arm=='original' else 68),'read clocks')
    expected_ready = (0,) if hold=='long' or c<2405 else (4,8) if c==2405 else (16,)
    require(ready in expected_ready,'hold')
    require(timer==(37 if head and ready<=8 else 38),'first timer')
    require(first==live(start,t-1,0)[3],'baseline LEN')
    require(last==(None if arm=='original' else live(start,u-1,0)[3]),'second baseline LEN')
    status = (0,0x40000000,0xc0000001)[slots]
    require(word == status | (first<<3) | ((last<<12) if arm=='paired' else 0),'packed baseline')


def check_edits(doc,parents):
    report = {m:[0,0] for m in MODES}
    for job,edit in zip(FAULTS,doc['edits'],strict=True):
        target,mode = job[-2:]
        steps,stdout,trace,first,last,word = edit
        check_job(steps,(stdout,trace))
        ref = parents[job[:5]]
        require(steps[0]==ref[0][0],'primer')
        before = ref[-1][target-2401]
        status = before[-1]&0xc0000001
        want_first = before[3]
        delay = 0 if mode==1 else mode
        want_last = before[-2]+(8 if 37+delay>before[10]-1 else 0)
        require(first==want_first==before[-3]+8,'first prediction')
        require(last==want_last,'second prediction')
        require(word==status | (first<<3) | (last<<12),'packed edit')
        report[mode][int(last==want_first)] += 1
    return report


def score(doc):
    require(doc['plan']==digest((HERE/'aipair-plan.md').read_bytes())==PLAN and
            doc['patch']==digest(PATCH.read_bytes()),'plan or diagnostic')
    require(set(doc['runners'])==set(LANES),'read orders')
    require(set(doc['images'])=={h+'-'+a for h,a in product(('long','short'),ARMS)},'arms')
    for lane,pair in doc['runners'].items():
        require(len(pair)==2 and pair[0]==carry.runners()[lane][0],'baseline runner')
        check_digests(pair)
    carry_images = read(carry.RECEIPT)['images']
    for h in ('long','short'):
        require(doc['images'][h+'-original']==carry_images[h],'original image')
    for ids in doc['images'].values():
        require(len(set(ids))==len(ids)==2,'image observer')
        check_digests(ids)
    base = {}
    changed = {'original':0,'sham':0}
    for job,r in zip(BASE,doc['base'],strict=True):
        hold,arm = job[3:5]
        check_job(r[0],r[1:4])
        require([x[0] for x in r[4]]==list(range(2401,2419)),'trial coverage')
        for row in r[4]:
            check_row(row,hold,arm)
        base[job[:5]] = r
        if arm=='paired':
            for control in changed:
                ref = base[(*job[:4],control)]
                require(ref[3]==r[3],'other guest records')
                for old,new in zip(ref[4],r[4]):
                    require(old[-1]==(new[-1]&0xc0000fff),'paired control')
                    changed[control] += int(old[1]!=new[1])
    return dict(baselines=len(BASE), changed_trigger_clocks=changed,
                second_len_by_mode=check_edits(doc,base), historical_unresolved=10)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--replay',nargs=4,type=Path,metavar=('IMAGES','PLAIN','OBSERVER','JOBS'))
    parser.add_argument('--reduce',nargs=2,type=Path,metavar=('IMAGES','JOBS'))
    args = parser.parse_args()
    if args.replay:
        build(args.replay[0])
        replay(*args.replay)
    data = read(ARCHIVE)
    if args.reduce:
        require(reduce(*args.reduce)==data,'archive drift')
    print(compact(score(data)))


if __name__ == '__main__':
    main()
