"""Predict off-bank service from horizontal windows in units of nine-tick MClocks."""
from audit_pair import require
from check_vi_transfer import CASES
from vi_delay import ARMS,entry,shift,service
from vi_phase import difference


def geometry(case):
    study,index = CASES[case]
    return study.reduced if index == 4 else study.full


def deadlines(h):
    """Round request midpoints and the final disabled-slot boundary to ticks."""
    left,right = h>>16,h&1023
    count = (right-left+63)//64
    require(64 <= left < right <= 768 and 1 <= count <= 10, "window")
    units = 128*count
    points = [2*count*left+(right-left)*(2*n+1) for n in range(count)]
    points.extend([2*count*right]*(10-count))
    return count,[2958]+[(p*2958+units//2)//units for p in points]+[0]


def mclock(t):
    return -(-t//9)


def run(seed,h):
    service.Service(seed)  # validate the preconditions shared with the first probe
    t,bus,free,row,line,slot,video,open_row,elapsed,early = seed
    active,offsets = deadlines(h)
    epoch = t-elapsed
    bus,free,video = bus//9,free//9,video//9
    costs = [[],[]]
    history = []
    ties = [[],[]]
    for i in range(4096):
        side = i%2
        history.append((t,9*bus,9*free,row,line,slot))
        arb = mclock(t)+6
        require(max(bus,free,video) <= arb, "carried service")
        exposed = [0,0,0]
        while line+offsets[slot] <= 9*arb:
            due = mclock(line+offsets[slot])
            start = max(due,bus)
            if slot == (11 if early else 0):
                if due == arb:
                    ties[side].append(i//2+1)
                bus = start+54
                video = max(video,bus)
                exposed[0] += max(bus-arb,0)-max(start-arb,0)
            if slot <= active:
                hl = 81+(t-epoch)//17875
                require(37 <= hl < 511, "inactive")
                bank_row = ((hl-37)//2*640)//2048
                v = max(start,bus,video)
                hit = v+11
                video = hit+5*(bank_row != open_row)
                exposed[1] += max(hit-arb,0)-max(v-arb,0)
                exposed[2] += max(video-arb,0)-max(hit-arb,0)
                bus,open_row = video,bank_row
            if slot == 10:
                line += 35750
                slot = 11 if early else 0
            else:
                slot = (slot+1)%12
        start = max(bus,arb)
        require(line+offsets[slot] > 9*start and sum(exposed)==start-arb,"overlap")
        target = 257 if side else 261
        require(target != row,"wrong row")
        row,bus,free = target,start+11,start+24
        done = 9*(bus+9)
        align = 9*mclock(t)-t+(-done)%6
        costs[side].append(tuple([9*x for x in exposed]+[align]))
        finish = done+(-done)%6+12
        require(finish-t == 246+sum(costs[side][-1]), "duration")
        history.append((finish,9*bus,9*free,row,line,slot))
        t = finish+(198 if side else 60)
    return service.trace_hash(history),costs,ties


def forecast(case,control):
    seed,trace,guest = control["observed"]
    result = []
    for arm in ARMS:
        moved = shift(seed,arm)
        snapshots,cost,ties = run(moved,geometry(case))
        total = service.guest(cost[1])
        if arm == 0:
            require((snapshots,total)==(trace,guest),"failed zero calibration")
            original = cost
        result.append(dict(observed=[moved,snapshots,total],entry=entry(control["entry"],arm),
                           setup=difference(original[0],cost[0]),measured=difference(original[1],cost[1]),
                           components=service.totals(cost[1]),ties=ties))
    return result
