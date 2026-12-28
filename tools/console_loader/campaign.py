"""A1 and A2 fixtures. One warm boot, no automatic recovery or retransmission."""
import json
import secrets
from time import monotonic_ns
from zlib import crc32

from . import a1, a2, job as w
from .evidence import digest, save
from .session import NoData, checked_write


def record(path, **fields):
    save(path, json.dumps(fields, sort_keys=True).encode())


def receive(cart, folder, seq, seconds, kind=w.DONE):
    start = monotonic_ns()
    events = []
    terminal = w.aux(kind if seq else w.HELLO, seq)
    try:
        if seq:
            cart.aux_write(w.aux(w.RUN, seq))
        while True:
            remaining = seconds - (monotonic_ns() - start) / 1e9
            word = cart.recv_aux(remaining) if remaining > 0 else None
            if word is None:
                return
            events.append(word)
            if word == terminal:
                return
            if not seq or events != [w.aux(w.ACCEPT, seq)]:
                raise NoData('unexpected AUX')
    finally:
        record(folder / 'aux.json', words=events, deadline_s=seconds,
               elapsed_ns=monotonic_ns() - start, terminal=terminal in events)


def boot(cart, journal, nonce, pulse):
    root = journal.root
    if journal.seq or (root / 'challenge.bin').exists():
        raise NoData('A1 needs a fresh campaign')
    challenge = a1.challenge(journal.session, nonce)
    save(root / 'challenge.bin', challenge)
    checked_write(cart, w.DESC, bytes(4))
    checked_write(cart, a1.CHALLENGE, challenge)
    save(root / 'resets', str(journal.metadata['reset_number']).encode())
    pulse()
    receive(cart, root, 0, 10)
    raw = cart.mem_read(w.STATUS, 40)
    save(root / 'hello.bin', raw)
    config = cart.config_get(1)
    record(root / 'post-reset.json', config1=config)
    if config not in (1, 4):
        raise NoData('writes disabled after reset')
    return a1.verify_hello(raw, journal.session, nonce, journal.metadata['resident_crc32'])


def intent(raw):
    body = b'RUN1' + raw[4:-4]
    return body + crc32(body).to_bytes(4, 'big')


def prediction(task):
    if task.expect_cause is not None:
        return w.Result(b'', w.FAULT, task.expect_cause)
    return w.Result(b'')


def stage(cart, task):
    desc = task.descriptor()
    checked_write(cart, w.DESC, bytes(4))
    checked_write(cart, w.PAYLOAD, task.payload)
    checked_write(cart, w.DESC + 4, desc[4:])
    checked_write(cart, w.DESC, desc[:4])
    if cart.mem_read(w.DESC, len(desc)) != desc:
        raise NoData('committed JOB1 differs')


def submit(cart, journal, nonce, cause=None):
    resets = journal.metadata['reset_number']
    args = journal.session, journal.seq + 1, nonce
    task = a1.empty_job(*args) if cause is None else a2.fault_job(*args, cause)
    result = prediction(task)
    predicted = result.encode(task)
    folder, item = journal.begin(task.payload, b'', predicted, resets=resets,
                                 nonce=nonce, result_max=0, clean_profile=0,
                                 job_class=task.job_class, expect_cause=cause)
    if item != task:
        raise NoData('unexpected job')
    desc = task.descriptor()
    start = monotonic_ns()
    stage(cart, task)
    anomaly = None
    try:
        receive(cart, folder, task.seq, 3, result.kind)
    except NoData as error:
        anomaly = error
    for name, offset, expected in (
            ('status', w.STATUS, w.completion(desc, predicted)),
            ('result', w.RESULTS, predicted),
            ('blackbox', w.BLACK_BOX, intent(predicted))):
        raw = cart.mem_read(offset, len(expected))
        save(folder / (name + '.bin'), raw)
    if cause is not None:
        save(folder / 'frame.bin', cart.mem_read(a2.FRAME, a2.SIZE))
    record(folder / 'duration.json', staging_through_receipts_ns=monotonic_ns() - start)
    if anomaly:
        raise anomaly
    check_records(folder, task)
    check_frame(folder, task)
    record(folder / 'seal.json', resets=resets, kind=result.kind,
           manifest_sha256=digest((folder / 'manifest.json').read_bytes()),
           status_sha256=digest(w.completion(desc, predicted)), result_sha256=digest(predicted))


def check_records(folder, task):
    predicted = prediction(task).encode(task)
    for name, expected in [('prediction', predicted), ('result', predicted),
                           ('status', w.completion(task.descriptor(), predicted)),
                           ('blackbox', intent(w.Result(b'').encode(task)))]:
        if (folder / (name + '.bin')).read_bytes() != expected:
            raise NoData(f'inconsistent {name} at {task.seq}')


def run_a2(cart, journal, pulse, guard):
    meta = journal.metadata
    guard()
    boot(cart, journal, meta['boot_nonce'], pulse)
    guard()
    if meta['job_nonce'] == meta['boot_nonce']:
        raise NoData('nonce reused')
    submit(cart, journal, meta['job_nonce'], meta['cause'])


def audit_a2(journal):
    root, sid, meta = journal.root, journal.session, journal.metadata
    nonce, cause = meta['boot_nonce'], meta['cause']
    resets = meta['reset_number']
    if (journal.seq != 1 or journal.faults != int(cause is not None)
            or nonce == meta['job_nonce'] or not 1 <= resets <= 20
            or int((root / 'resets').read_text()) != resets
            or (root / 'challenge.bin').read_bytes() != a1.challenge(sid, nonce)
            or json.loads((root / 'post-reset.json').read_bytes())['config1'] not in (1, 4)):
        raise NoData('incomplete A2 boot')
    status = a1.verify_hello((root / 'hello.bin').read_bytes(), sid, nonce, meta['resident_crc32'])
    task, result = journal.replay(1)
    args = sid, 1, meta['job_nonce']
    expected = a1.empty_job(*args) if cause is None else a2.fault_job(*args, cause)
    if task != expected or result != prediction(task):
        raise NoData('wrong A2 fixture')
    folder = root / '1'
    for name in ('manifest', 'seal'):
        if json.loads((folder / (name + '.json')).read_bytes())['resets'] != resets:
            raise NoData('wrong reset number')
    check_records(folder, task)
    return dict(boot_status=status, hello_aux=audit_aux(root, 0),
                terminal_aux=audit_aux(folder, 1, result.kind),
                frame=check_frame(folder, task))


def check_frame(folder, task):
    if task.expect_cause is not None:
        raw = (folder / 'frame.bin').read_bytes()
        return dict(**a2.verify_frame(raw, task), sha256=digest(raw))


def run(cart, journal, pulse, guard):
    nonce = journal.metadata['boot_nonce']
    guard()
    boot(cart, journal, nonce, pulse)
    seen = {nonce}
    for _ in range(1000):
        guard()
        nonce = secrets.randbelow(2**64 - 1) + 1
        if nonce in seen:
            raise NoData('nonce reused')
        seen.add(nonce)
        submit(cart, journal, nonce)


def audit_aux(folder, seq, kind=w.DONE):
    event = json.loads((folder / 'aux.json').read_bytes())
    end = w.aux(kind if seq else w.HELLO, seq)
    words = list(event['words'])
    terminal = bool(words and words[-1] == end)
    if terminal:
        words.pop()
    if event['terminal'] is not terminal or (words and (
            not seq or words != [w.aux(w.ACCEPT, seq)])):
        raise NoData('invalid AUX history')
    return terminal


def audit(journal):
    root, sid, meta = journal.root, journal.session, journal.metadata
    nonce = meta['boot_nonce']
    resets = meta['reset_number']
    if (journal.seq != 1000 or journal.faults or not 1 <= resets <= 20 or
            int((root / 'resets').read_text()) != resets or
            (root / 'challenge.bin').read_bytes() != a1.challenge(sid, nonce) or
            json.loads((root / 'post-reset.json').read_bytes())['config1'] not in (1, 4)):
        raise NoData('incomplete campaign')
    a1.verify_hello((root / 'hello.bin').read_bytes(), sid, nonce, meta['resident_crc32'])
    hello = audit_aux(root, 0)
    seen = {nonce}
    done = 0
    for seq in range(1, 1001):
        folder = root / str(seq)
        task, _ = journal.replay(seq)
        if task.nonce in seen or task != a1.empty_job(sid, seq, task.nonce):
            raise NoData('inconsistent campaign identity')
        for name in ('manifest', 'seal'):
            if json.loads((folder / (name + '.json')).read_bytes())['resets'] != resets:
                raise NoData('reset within campaign')
        seen.add(task.nonce)
        check_records(folder, task)
        done += audit_aux(folder, seq)
    return dict(jobs=1000, hello_aux=hello, done_aux=done)
