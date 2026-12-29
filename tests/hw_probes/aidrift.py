"""Required shared schedule displacements in one paused-AI repeat."""
from argparse import ArgumentParser

import aiservice as svc
from aiservice import LINE, M, P, ALL, LIMIT, HERE, read, require, digest, compact

PLAN = '405a9d8aa23f1fb8691c75d6329b681078444fd5eb30cc79e9ee507820d3b3ba'
ARCHIVE = HERE/'aidrift-results.json'
STEP_LIMIT = LINE//P
RATE_LIMIT = 1000
PAIR = (2404,2411)
CUTS = tuple(range(*PAIR))


def allowed(row, refresh, video, hold):
    """Line origins for a single trial, indexed by memory-edge residue."""
    case,clock,first,late = row
    ans = []
    for edge in range(M):
        combined = 0
        for v in ((0,11,16) if video == 'either' else (video,)):
            hit = svc.mask(clock,edge,refresh,v,first)
            valid = hit if case in PAIR else (ALL ^ hit)
            if hold and late <= LIMIT:
                valid &= ~svc.mask(clock,edge,refresh,v,late)
            combined |= valid
        ans.append(combined)
    return ans


def displaced(bits, ticks):
    """Preimage of (line origin, memory edge) -> (origin-ticks, edge-ticks)."""
    d = ticks % LINE
    return ((bits << d) & ALL) | (bits >> (LINE-d))


def count(a, b, clocks):
    ticks = P*clocks
    return sum((left & displaced(b[(e-ticks)%M], ticks)).bit_count()
               for e,left in enumerate(a))


def intersect(rows):
    result = [ALL]*M
    for row in rows:
        for e in range(M):
            result[e] &= row[e]
    return result


def steps(grid, sign):
    front = {c:intersect(grid[i] for i in grid if i <= c) for c in CUTS}
    back = {c:intersect(grid[i] for i in grid if i > c) for c in CUTS}
    found = {}
    for n in range(1,STEP_LIMIT+1):
        t = sign*n
        if not count(grid[2404], grid[2411], t):
            continue
        for c in CUTS:
            if c not in found and (total := count(front[c],back[c],t)):
                found[c] = [t,total]
        if len(found) == len(CUTS):
            break
    return [found.get(c) for c in CUTS]


def shift(elapsed, rate):
    clocks = (elapsed*abs(rate) + 500000)//1000000
    return -clocks if rate < 0 else clocks


def gradual(grid, elapsed, sign):
    order = [2411,*(c for c in grid if c not in PAIR)]
    for n in range(1,RATE_LIMIT+1):
        rate = sign*n
        total = 0
        for e,bits in enumerate(grid[2404]):
            for c in order:
                ticks = P*shift(elapsed[c],rate)
                bits &= displaced(grid[c][(e-ticks)%M], ticks)
                if not bits:
                    break
            total += bits.bit_count()
        if total:
            return [rate,total]
    return None


def search(rows, refresh, video, hold):
    grid = {r[0]:allowed(r,refresh,video,hold) for r in rows}
    require(not any(intersect(grid.values())), 'nonempty unshifted result')
    if not refresh and video == 0:
        # With no traffic, shifting either target's empty origin set is vacuous.
        require(not any(grid[2404]), 'unexpected no-traffic wait')
        return dict(step=[[None]*len(CUTS) for _ in (-1,1)], ppm=[None,None])
    elapsed = {c:(clock-rows[0][1])//P for c,clock,_,_ in rows}
    return dict(step=[steps(grid,s) for s in (-1,1)],
                ppm=[gradual(grid,elapsed,s) for s in (-1,1)])


def inputs(lane, sample, records, scores):
    key = lane+'-obs-paused-next_paused-silent-pipeline'
    cases = records[key]
    require([x[0] for x in cases] == list(range(2401,2419)), 'trial coverage')
    events = scores[sample]['jobs'][key]
    require(events['captures'][6]['changed'] == list(PAIR), 'paired changes')
    clocks = {c:t+37 for c,t,_,_ in cases}
    result = [(c,clocks[c]*P,f,l) for c,f,l in events['limits']]
    require([x[0] for x in result] == list(range(2404,2419)), 'eligibility')
    return result


def score():
    require(digest((HERE/'aidrift-plan.md').read_bytes()) == PLAN, 'changed plan')
    records = read(svc.ARCHIVE)
    scores = {name:svc.score(records,d) for name,d in [('sample',-1),('end',0)]}
    result = {}
    for lane in ('overlap','wait'):
        for sample in scores:
            key = lane+'-'+sample
            rows = inputs(lane,sample,records,scores)
            result[key] = {f'{r}/{v}/{h}':search(rows,r,v,h)
                           for r in (0,1) for v in (0,11,16,'either') for h in (0,1)}
    return result


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    args = parser.parse_args()
    result = score()
    if args.check:
        require(result == read(ARCHIVE), 'archived scores differ')
    else:
        print(compact(result))


if __name__ == '__main__':
    main()
