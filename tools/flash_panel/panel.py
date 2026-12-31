"""A first-response witness from complete, ordered Domain 2 traces."""
from hashlib import sha256
from itertools import zip_longest

from tools.rom_runner.c1 import require, unpack
from tools.rom_runner.checkpoint import CONTROL
from tools.save_experiment.replay import LABEL, TAGS, window_length
from tools.save_trace.check import transaction


def project(log, output, mode, horizon):
    events, early = sha256(), sha256()
    first = None
    cpu = dma = uses = last = labels = 0
    for raw in log:
        require(raw.endswith(b"\n") and not raw.startswith(b"AMBIGUOUS_PI "), "invalid trace")
        if raw == LABEL:
            labels += 1
            continue
        if not raw.startswith(TAGS):
            output.write(raw)
            continue
        line = raw[:-1].decode("ascii")
        if raw.startswith(b"USE "):
            cycle = unpack(line, "USE", 10)[0]
            require(first is not None and cycle == first + uses, "broken CPU window")
            uses += 1
        else:
            cycle = transaction(line)
            if raw.startswith(b"DMA "):
                first = first or cycle
                dma += 1
            else:
                cpu += 1
        require(0 < cycle <= horizon and last <= cycle, "transaction order or horizon")
        last = cycle
        events.update(raw)
        if cycle <= CONTROL:
            early.update(raw)
    require(labels == int(mode == "mx29l1100"), "selector mismatch")
    require(uses == window_length(first, horizon), "incomplete CPU window")
    return dict(cpu=cpu, dma=dma, first_dma=first, last=last, uses=uses,
                events=events.hexdigest(), early=early.hexdigest())


def compare_transactions(left, right):
    def rows(log):
        return (line for line in log if line.startswith((b"SAVE ", b"DMA ")))

    prefix = sha256()
    for matched, pair in enumerate(zip_longest(rows(left), rows(right))):
        a, b = pair
        if a == b:
            prefix.update(a)
            continue
        require(a and b and a.split()[0] == b.split()[0], "different transaction streams")
        cpu = a.startswith(b"SAVE ")
        tag, size = ("SAVE", 8) if cpu else ("DMA", 12)
        x, y = (unpack(raw[:-1].decode("ascii"), tag, size) for raw in pair)
        if cpu:
            require(x[2] == 0 and x[:5] == y[:5] and x[6:] == y[6:], "different CPU request")
            values = [x[5], y[5]]
        else:
            require(x[2] == 1 and x[:10] == y[:10] and x[5] == 7
                    and x[4] % 8 == 0 and x[4] + 8 == x[9] <= 8 * 1024**2
                    and x[3] + 8 == x[8] <= 0x10000000, "different or partial DMA")
            values = [x[10:], y[10:]]
        return dict(matched=matched, prefix=prefix.hexdigest(), cycle=x[0], kind=tag,
                    address=x[3], values=values)
    return None
