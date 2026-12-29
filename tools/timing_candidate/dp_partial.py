"""Compare direct DP edge budgets against independent full and partial schedules."""
from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import json

HERE = Path(__file__).resolve().parent
ARCHIVE = HERE/"dp_partial.json"
PLAN = "af8acf8f767fba22da6ac4eca880acef879bf15d040f648452dae16bdbcd9a16"
BASE = [0x3000,0x3000,0x000ffff8,0x003fffd0,0x1ff8]
SIZE = [8,16,24,32,16]
HORIZONS = range(63,129)
FIELDS = ("start end current status clock bufbusy pipebusy tmem mi dp_sync pipe full commands "
          "triangles depth age bits divider mirrors pending dma cmd ready freeze").split()


def schedule(k,h):
    for stage in range(10):
        if not k and stage in (3,4,5,6):
            continue
        if stage==6 and k in (2,4):
            continue
        ticks = range(1) if stage==4 else range(h+1) if h==128 else (0,h)
        for t in ticks:
            yield stage,t


def expected(k,h,stage,t):
    # Before the first release use time from initial submission. Afterward
    # time restarts at each rearm, independent of how long the list waited.
    u = {3:h+t,4:h,5:2*h,8:h+t,9:2*h+t}.get(stage,t)
    base = BASE[k]
    prefix = int(k>0)
    extended = stage==0 or stage>=7
    frozen = stage in (4,5)
    end = base+(40+8*prefix if extended or (frozen and k in (2,4)) else SIZE[k])
    initial = prefix and stage<6
    pipe = int(prefix and (not initial or u>=67))
    prefix_fetched = int(prefix and (not initial or u>=25))
    issue = 69 if initial else 25
    partial = not extended and u>=issue
    triangle = int(extended and u>=issue)
    admitted = int(extended and u>=issue+2)
    full = int(extended and u>=issue+44)
    current = base + prefix_fetched*8 + triangle*32 + admitted*8
    active = not full
    dma = int(not partial and current<end)
    cmd = int(active and u>=23)
    ready = int(partial or full)
    status = 2*frozen + 8*active + 32*active + 64*cmd + 128*ready + 256*dma
    age = u-25 if prefix_fetched>pipe else u-issue-2 if admitted>full else 0
    divider = u if u<23 else int(u in (24,issue-1) or (extended and u==issue+1))
    return (base,end,current,status,0,cmd,int(active),0,32*full if stage!=9 else 0,
            full,pipe,full,pipe+triangle+full,triangle,prefix_fetched-pipe+admitted-full,
            age,admitted-full,divider,1,0,dma,cmd,ready,int(frozen))


def prediction():
    for k in range(5):
        for h in HORIZONS:
            for s,t in schedule(k,h):
                yield " ".join(map(str,("partial",k,h,s,t,*expected(k,h,s,t))))


def inspect(lines):
    rows = iter(lines)
    errors, total, panels = [], 0, []
    for k in range(5):
        for h in HORIZONS:
            points = {}
            for s,t in schedule(k,h):
                parts = next(rows,"").split()
                if (parts[:5]!=["partial",*map(str,(k,h,s,t))] or len(parts)!=len(FIELDS)+5
                        or not all(v.isascii() and v.isdigit() for v in parts[5:])):
                    raise ValueError(f"malformed or missing sample {k} {h} {s} {t}")
                actual = tuple(map(int,parts[5:]))
                want = expected(k,h,s,t)
                if actual!=want:
                    errors.append((k,h,s,t,{key:(w,a) for key,w,a in zip(FIELDS,want,actual) if w!=a}))
                total += 1
                points[s] = dict(zip(FIELDS,actual))
            panels.append((k,h,project(k,points)))
    if next(rows,None) is not None:
        raise ValueError("extra samples")
    return dict(samples=total,bad=len(errors),first=errors[:5],windows=windows(panels))


def same(a,b):
    # Preserve devchecks2's comparison projection independently of full-state scoring.
    keys = FIELDS[:14]+["pending"]
    return a["mirrors"]==b["mirrors"]==1 and all(a[k]==b[k] for k in keys)


def waiting(x,base):
    return (x["current"]==base+8 and x["commands"]==x["pipe"]==1
            and x["triangles"]==x["dp_sync"]==x["pending"]==x["dma"]==0
            and not x["mi"]&32 and x["ready"]==x["cmd"]==x["mirrors"]==1)


def project(k,p):
    a,b,c = p[2],p[7],p[8]
    base = BASE[k]
    finish = base+(48 if k else 40)
    if not k:
        passed = dict(held=a["current"]==base and a["commands"]==a["dp_sync"]==0,
                      masked_status=a["status"]&0x1c0==0xc0,
                      resumed=b["current"]==finish and b["commands"]==2 and b["dp_sync"]==1
                      and b["status"]&0x1c0==0x80)
    else:
        passed = dict(ready=waiting(a,base) and same(p[1],a),
                      idle=same(p[1],p[3]) and a["divider"]==p[3]["divider"],
                      freeze=p[5]["freeze"]==1 and same(p[4],p[5])
                      and p[5]["divider"]==p[4]["divider"] and p[5]["current"]==base+8
                      and p[5]["dp_sync"]==0,
                      waiting=6 not in p or (not p[6]["freeze"] and waiting(p[6],base)),
                      resumed=same(p[0],b) and b["current"]==finish and b["commands"]==3
                      and b["triangles"]==b["pipe"]==b["dp_sync"]==1 and bool(b["mi"]&32),
                      once=same(p[0],c))
    done = (c["current"]==finish and c["commands"]==2+int(k>0)
            and c["triangles"]==c["full"]==c["dp_sync"]==c["mirrors"]==1
            and c["mi"]==32 and c["pipe"]==int(k>0) and c["status"]==0x80
            and all(c[key]==0 for key in ("age","depth","bits","divider","pending")))
    return dict(passed,original=all(passed.values()),resumed_complete=b==c and done,
                delayed=done,ack_idle=done and p[9]==dict(c,mi=0))


def windows(panels):
    output = []
    for k in range(5):
        rows = [(h,values) for case,h,values in panels if case==k]
        ranges = {name:[] for name in rows[0][1]}
        for h,values in rows:
            for name,passed in values.items():
                if not passed:
                    continue
                spans = ranges[name]
                if spans and spans[-1][1]+1==h:
                    spans[-1][1] = h
                else:
                    spans.append([h,h])
        output.append(ranges)
    return output


def build(raw):
    plan = sha256((HERE/"dp_partial-plan.md").read_bytes()).hexdigest()
    if plan!=PLAN:
        raise ValueError("changed plan")
    source = sha256((HERE/"dp_partial"/"src"/"main.rt").read_bytes()).hexdigest()
    traces = {key:dict(digest=sha256(blob).hexdigest(),**inspect(blob.decode("ascii").splitlines()))
              for key,blob in raw.items()}
    return dict(witness=source,plan=plan,traces=traces)


def score(doc):
    raw = ("\n".join(prediction())+"\n").encode("ascii")
    expected = build(dict(overlap=raw,wait=raw))
    if doc!=expected or any(r["bad"] for r in doc["traces"].values()):
        raise ValueError("unresolved partial state, inspect trace report")
    return doc["traces"]["overlap"]["windows"]


def compare_endpoints(directory, ranges):
    for h,extension in ((64,"out"),(128,"128")):
        for program,indices in (("devchecks",[0]),("devchecks2",range(1,5))):
            log = (directory/f"{program}.{extension}").read_text().splitlines()
            rows = [line for line in log if line.startswith("DP ")]
            for k,line in zip(indices,rows,strict=True):
                fields = ("ready idle freeze waiting resumed once" if k else "held resumed").split()
                flags = {f:str(any(lo<=h<=hi for lo,hi in ranges[k][f])).lower() for f in fields}
                if k:
                    intro = f"DP base={BASE[k]} bytes={SIZE[k]} extend_frozen={str(k in (2,4)).lower()}"
                    expected_line = intro+"".join(f" {f}={flags[f]}" for f in fields)
                else:
                    expected_line = (f"DP held={flags['held']} masked_status=192 expected=192"
                                     f" resumed={flags['resumed']}")
                if line!=expected_line:
                    raise ValueError(f"endpoint mismatch for {program} h={h} case={k}")


if __name__=="__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--build",nargs=2,type=Path,metavar=("OVERLAP","WAIT"))
    parser.add_argument("--checks",type=Path)
    args = parser.parse_args()
    if args.build:
        out = build(dict(overlap=args.build[0].read_bytes(),wait=args.build[1].read_bytes()))
    else:
        out = score(json.loads(ARCHIVE.read_bytes()))
    if args.checks:
        compare_endpoints(args.checks,score(out) if args.build else out)
    print(json.dumps(out,separators=(",",":")))
