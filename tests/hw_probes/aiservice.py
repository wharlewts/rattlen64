"""Shared refresh and video phase, with one delayed AI beat per short window."""
from argparse import ArgumentParser
from functools import lru_cache
from pathlib import Path

import aipoll as poll
from aipoll import HERE, PAUSED, ZERO, ai, carry, compact, digest, read, require

PLAN = '4d2097067fec25c6ddf92adcffb145324e05249e921de54b64a86b6be199b603'
ARCHIVE = HERE/'aiservice-results.json'
LINE, M, P = 35750, 9, 6
REF = 2958
SLOTS = (REF, *(4992+i*2958 for i in range(10)))
ALL = (1 << LINE) - 1
LAST, LIMIT = 180, 105


def reduce(matrix, old):
    """Recover absolute end of the trigger step plus next STATUS and LEN."""
    require(poll.reduce(matrix, old) == read(poll.ARCHIVE), 'prior trace reduction')
    traces = read(poll.TOOL/'ai-window.json')['lanes']
    result = {}
    for name,g in poll.profiles().items():
        lane,key = name.split('-',1)
        steps = traces[lane]['jobs'][key]['steps']
        records, checked = ai.parse((old/name/'trace').read_text(), g, steps)
        vec = []
        for (c,pc),anchor in sorted(checked.items()):
            if pc == 0x7bc:
                continue
            start = anchor[4]
            status, length, _ = ai.SAMPLES[g][-1]
            a = records[c,status][-1]
            b, = records[c,length]
            vec.append([c, start, a[4]-start, b[4]-start])
        result[name] = vec
    return result


def block(phase, width):
    """Set width consecutive origin bits on a circular line."""
    require(0 <= width < LINE, 'invalid phase span')
    seq = ((1 << width)-1) << (phase % LINE)
    return (seq & ALL) | (seq >> LINE)


def blocked(clock, edge, duration, delay):
    """Line origins where a beat due now waits at least delay CPU clocks."""
    require(0 <= edge < M and delay > 0 and 0 <= duration <= 70, 'invalid slot')
    event = (clock - edge)//M*M + edge
    earliest = (clock + P*(delay-1) - edge)//M*M + edge - duration*M
    # After edge rounding, the start must exceed earliest and be <= event.
    return earliest+1, max(0, event-earliest)


@lru_cache(maxsize=8192)
def mask(clock, edge, refresh, video, delay):
    """Occupancy conditioned on a fixed video cost and refresh switch."""
    lo, n = blocked(clock, edge, refresh*54+video, delay)
    answer = block(lo-REF, n)
    if video:
        lo, n = blocked(clock, edge, video, delay)
        for offset in SLOTS[1:]:
            answer |= block(lo-offset, n)
    return answer


def local(g, row, times, expected, following, shift):
    c,slots,head,tail,ready,timer,phase,s,length,m,pending = row
    key,clock,s2,l2 = times
    require(c == key and clock > 0 and m < s2 < l2, 'window')
    require(shift in (-1,0), 'clock convention')
    s,length,m,s2,l2 = (t+shift for t in (s,length,m,s2,l2))
    state = (slots,head,tail,ready,timer,pending)
    base = poll.timeline(state, poll.PERIOD-phase, LAST)
    require(poll.packed(g,base,s,length,m) == expected, 'before-delay readback')
    if s2 <= LAST:
        require(base[s2][0] == (following & 0xc0000001), 'next STATUS readback')
    if l2 <= LAST:
        next_len = base[l2][1]
        require(((following & 0x3ffffff8) >> 3) == (min(next_len,32) if g == ZERO else next_len),
                'next LEN readback')
    if slots == 0 or ready > 8:
        require(not slots or poll.PERIOD-phase > LAST, 'blocked state changed')
        return None
    require(s < timer <= length and timer == 37,
            'first beat or DAC')
    require(slots == 1 or head >= 256, 'possible promotion')
    # This local intervention postpones the first beat, then resumes normal
    # 38-clock service. The independent event jump is checked at the endpoint.
    states, words, next_read = [], [], []
    for delay in range(LIMIT+1):
        state = (slots, head, tail, ready, timer+delay, pending)
        series = poll.timeline(state, poll.PERIOD-phase, LAST)
        words.append(poll.packed(g,series,s,length,m))
        next_read.append((series[s2][0] if s2 <= LAST else None,
                          series[l2][1] if l2 <= LAST else None))
        # Keep the DAC operating during the delay. For the eligible rows,
        # pausing the initial countdown postpones exactly the first beat.
        before = ai.advance([0,1519,slots,head,tail,ready,timer,phase,0,0],delay)
        after = ai.advance([1,1519,*before[1:]],LAST-delay)
        require((series[LAST][0],series[LAST][1]) ==
                ((0,0x40000000,0xc0000001)[after[1]],after[2]), 'event schedule')
        states.append(after)
    converge = next((d for d,x in enumerate(states) if x != states[0]), LIMIT+1)
    require(all(x != states[0] for x in states[converge:]), 'nonmonotone convergence')
    first = length-timer+1
    require(words == [expected]*first + [expected+64]*(LIMIT+1-first), 'unexpected LEN change')
    late = next((d for d,a in enumerate(next_read) if a != next_read[0]), LIMIT+1)
    require(first < min(late,converge) and all(a != next_read[0] for a in next_read[late:]), 'late control')
    return c, P*(clock+timer), first, min(late,converge)


def compatible(windows, changed, refresh, video, hold):
    """Intersect constraints across all active eligible trials in one capture."""
    result = 0
    for edge in range(M):
        allowed = ALL
        for c,clock,first,late in windows:
            if video == 'either':
                low, high = 0,16
            else:
                low = high = video
            want = c in changed
            hit = mask(clock, edge, refresh, high if want else low, first)
            allowed &= hit if want else ~hit
            if hold and late <= LIMIT:
                # Smaller video costs can avoid a late read. Test each option
                # jointly with the first LEN requirement on this same trial.
                valid = 0
                for v in ((0,11,16) if video == 'either' else (video,)):
                    x = mask(clock, edge, refresh, v, first)
                    valid |= (x if want else ~x) & ~mask(clock, edge, refresh, v, late)
                allowed &= valid
        result += allowed.bit_count()
    return result


def score(times, shift=-1):
    require(digest((HERE/'aiservice-plan.md').read_bytes()) == PLAN, 'changed plan')
    prior = read(poll.ARCHIVE)
    status = poll.score(prior)
    d = read(carry.RECEIPT)
    require(set(times) == set(prior), 'job grid')
    results = {}
    for name,g in poll.profiles().items():
        guest = {(c,i):v for c,i,v in d['cases'][g]}
        index = 1 if g == ZERO else 3
        repeat = ai.visits(g,guest)['repeat']['misses']
        rows = times[name]
        require(len(rows) == len(prior[name]) and all(x[1]<y[1] for x,y in zip(rows,rows[1:])),
                'window coverage')
        active = [w for r,t in zip(prior[name],rows)
                  if (w := local(g,r,t,guest[r[0],index],guest[r[0],index+1],shift))]
        captures = {}
        for n,miss in enumerate(repeat,1):
            if (n % 2 == 0) != ('-silent-' in name):
                continue
            changed = [c for c,i,v in miss]
            require(set(changed) <= {w[0] for w in active}, 'ineligible hit')
            verdicts = {}
            for refresh in (0,1):
                for v in (0,11,16,'either'):
                    verdicts[f'{refresh}/{v}'] = [
                        compatible(active,changed,refresh,v,h) for h in (False,True)]
            captures[n] = dict(changed=changed,counts=verdicts)
        results[name] = dict(limits=[[c,first,late] for c,_,first,late in active],
                             captures=captures)
    return dict(unresolved=status['unresolved'],jobs=results)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('--reduce',nargs=2,type=Path,metavar=('MATRIX','ORIGINAL'))
    args = parser.parse_args()
    times = read(ARCHIVE)
    if args.reduce:
        require(reduce(*args.reduce)==times, 'service archive drift')
    print(compact(dict(sample=score(times),end=score(times,0))))


if __name__ == '__main__':
    main()
