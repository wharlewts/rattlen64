"""Sparse cart with a synchronous echo payload and injectable transport faults."""
from collections import deque
from struct import pack, unpack
from . import job as w


class FakeCart:
    def __init__(self, *faults):
        self.memory = {}
        self.events = deque()
        self.faults = set(faults)
        self.executions = []
        self.last = {}
        self.hung = False
        self.resets = 0

    def mem_write(self, address, data):
        self.memory.update(enumerate(data, address))

    def mem_read(self, address, length):
        return bytes(self.memory.get(i, 0) for i in range(address, address + length))

    def recv_aux(self, timeout):
        return self.events.popleft() if self.events else None

    def close(self):
        self.events.clear()

    def reset(self):
        self.resets += 1
        self.hung = False
        self.events.clear()
        if 'dead' not in self.faults:
            self.events.append(w.aux(w.HELLO, 0))

    def aux_write(self, word):
        if self.hung or word >> 24 != w.RUN:
            return
        if 'lost_run' in self.faults:
            self.faults.remove('lost_run')
            return
        desc = self.mem_read(w.DESC, w.DESC_SIZE)
        fields = unpack('>20I', desc)
        sid, seq = fields[2:4]
        if word != w.aux(w.RUN, seq):
            return
        try:
            plen, ilen = w.Job.sizes(desc)
            payload = self.mem_read(w.PAYLOAD, plen)
            inputs = self.mem_read(w.INPUTS, ilen)
            item = w.Job.decode(desc, payload, inputs)
        except ValueError:
            self.events.append(w.aux(w.REJECT, seq))
            return
        if sid in self.last and seq <= self.last[sid][0]:
            previous, kind = self.last[sid]
            self.events.append(w.aux(kind if previous == seq else w.REJECT, seq))
            return
        self.last[sid] = seq, w.ACCEPT
        self.executions.append(item)
        if 'lost_accept' not in self.faults:
            self.events.append(w.aux(w.ACCEPT, seq))
        self.mem_write(w.BLACK_BOX, pack('>4I', sid, seq, item.case_first, 3))
        if 'hang' in self.faults:
            self.hung = True
            return
        result = w.Result(b'', w.FAULT, 4) if 'fault' in self.faults else w.Result(inputs)
        raw = result.encode(item)
        if 'corrupt' in self.faults:
            raw = raw[:-1] + bytes([raw[-1] ^ 1])
        self.mem_write(w.RESULTS, bytes(4) + raw[4:])
        if 'torn' not in self.faults:
            self.mem_write(w.RESULTS, raw[:4])
        if 'damaged_loader' in self.faults:
            self.hung = True
            return
        status = w.completion(desc, raw)
        if 'bad_status' in self.faults:
            status = bytes(4) + status[4:]
        self.mem_write(w.STATUS, status)
        self.last[sid] = seq, result.kind
        if 'lost_done' not in self.faults:
            self.events.append(w.aux(result.kind, seq))
        if 'repeat' in self.faults:
            self.events.append(w.aux(result.kind, seq))
