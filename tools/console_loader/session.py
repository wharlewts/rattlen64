"""One outstanding descriptor per cart. Only verified records reach the caller."""
import json
from time import monotonic
from . import job as w
from .evidence import save, digest


class StopQueue(RuntimeError):
    pass


class NoData(RuntimeError):
    pass


def checked_write(cart, offset, data):
    if data:
        cart.mem_write(offset, data)
        if cart.mem_read(offset, len(data)) != data:
            raise NoData('staging readback failed')


def dispatch(cart, job, timeout, folder):
    desc = job.descriptor()
    checked_write(cart, w.DESC, bytes(4))
    checked_write(cart, w.PAYLOAD, job.payload)
    checked_write(cart, w.INPUTS, job.inputs)
    checked_write(cart, w.DESC + 4, desc[4:])
    checked_write(cart, w.DESC, desc[:4])
    run = w.aux(w.RUN, job.seq)
    deadline = monotonic() + timeout
    cart.aux_write(run)
    accepted = False
    retried = job.job_class != 'F'
    while monotonic() < deadline:
        remaining = max(0, deadline - monotonic())
        word = cart.recv_aux(remaining if accepted or retried else remaining / 2)
        if word is None:
            if accepted or retried:
                break
            cart.aux_write(run)
            retried = True
        elif word == w.aux(w.REJECT, job.seq):
            raise NoData('descriptor rejected')
        elif word == w.aux(w.ACCEPT, job.seq):
            accepted = True
        elif word in (w.aux(w.DONE, job.seq), w.aux(w.FAULT, job.seq)):
            break
    status = cart.mem_read(w.STATUS, w.STATUS_SIZE)
    save(folder / 'status.bin', status)
    header = cart.mem_read(w.RESULTS, w.RESULT_HEADER)
    length = w.Result.size(job, header)
    raw = header + cart.mem_read(w.RESULTS + len(header), length - len(header))
    save(folder / 'result.bin', raw)
    result = w.Result.decode(job, raw)
    if status != w.completion(desc, raw):
        raise NoData('missing or inconsistent loader completion')
    return result, raw, status


class Session:
    def __init__(self, cart, journal, reload_cart, canary):
        self.cart = cart
        self.journal = journal
        self.reload_cart = reload_cart
        self.canary = canary
        self.stopped = False
        self.counter = journal.root / 'resets'
        self.resets = int(self.counter.read_text()) if self.counter.exists() else 0
        self.stop_file = journal.root / 'STOP'
        if self.stop_file.exists():
            raise StopQueue(self.stop_file.read_text())
        if journal.interrupted:
            self.recover(journal.root / str(journal.seq))

    def halt(self, reason):
        self.stopped = True
        save(self.stop_file, reason.encode())
        raise StopQueue(reason)

    def recover(self, folder):
        self.stopped = True
        try:
            save(folder / 'blackbox.bin', self.cart.mem_read(w.BLACK_BOX, 2048))
        except OSError:
            pass
        for attempt in range(3):
            if self.resets >= 20:
                self.halt('reset limit reached')
            self.resets += 1
            save(self.counter, str(self.resets).encode())
            if attempt == 2:
                self.cart.close()
                self.cart = self.reload_cart()
            self.cart.reset()
            if self.cart.recv_aux(10) == w.aux(w.HELLO, 0):
                if self.canary(self.cart) is not True:
                    self.halt('failed recovery canary')
                self.stopped = False
                return
        self.halt('power cycle required')

    def submit(self, payload, inputs, prediction, timeout=3, **options):
        if self.stopped:
            raise StopQueue('session stopped')
        folder, job = self.journal.begin(payload, inputs, prediction, resets=self.resets, **options)
        try:
            result, raw, status = dispatch(self.cart, job, timeout, folder)
        except (w.ProtocolError, OSError, NoData) as error:
            save(folder / 'error.txt', str(error).encode())
            self.recover(folder)
            raise NoData(str(error)) from error
        if result.kind == w.FAULT:
            self.recover(folder)
        save(folder / 'seal.json', json.dumps(dict(
            manifest_sha256=digest((folder / 'manifest.json').read_bytes()),
            status_sha256=digest(status), result_sha256=digest(raw),
            kind=result.kind, resets=self.resets)).encode())
        self.journal.faults += int(result.kind == w.FAULT)
        return result
