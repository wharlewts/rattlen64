"""Step 3 deliberate deadline and retained SDRAM. Never seal a hung job."""
import json
from struct import pack

from . import a1, campaign, job
from .evidence import digest, save
from .session import NoData

LOOP = bytes.fromhex('1000ffff 00000000')
OVERWRITE = bytes.fromhex("03e00008 af000000")
SIZE = 2048
DEADLINE = 3  # UNPINNED 46,875,000 Count ticks plus two seconds


def fixture(session, nonce, overwrite=False):
    a1.challenge(session, nonce)
    return job.Job(session, 1, OVERWRITE if overwrite else LOOP, nonce=nonce, job_class='X',
                   clean_profile=0, result_max=0)


def header(task):
    return job._seal(b'HNG1' + task.descriptor()[4:24] + pack('>4sII', b'RUNN', 0, 0x34000000))


def run(cart, journal, pulse, guard):
    meta = journal.metadata
    task = fixture(journal.session, meta['job_nonce'], meta.get('gate') == 'A5')
    if meta['boot_nonce'] == task.nonce or not 1 <= meta['reset_number'] < 20:
        raise NoData('invalid deadline campaign')
    guard()
    if campaign.boot(cart, journal, meta['boot_nonce'], pulse) != 0x34000000:
        raise NoData('unexpected boot status')
    folder, item = journal.begin(task.payload, b'', b'', resets=meta['reset_number'],
                                 nonce=task.nonce, job_class='X', clean_profile=0, result_max=0)
    if item != task:
        raise NoData('wrong deadline fixture')
    save(folder / 'prior-result.bin', cart.mem_read(job.RESULTS, 40))
    guard()
    campaign.stage(cart, task)
    try:
        campaign.receive(cart, folder, 1, DEADLINE)
    finally:
        save(folder / 'blackbox.bin', cart.mem_read(job.BLACK_BOX, SIZE))
        save(folder / 'status.bin', cart.mem_read(job.STATUS, 40))
        save(folder / 'result.bin', cart.mem_read(job.RESULTS, 40))


def audit(journal):
    root, meta = journal.root, journal.metadata
    folder = root / '1'
    task = fixture(journal.session, meta['job_nonce'], meta.get('gate') == 'A5')
    hello = (root / 'hello.bin').read_bytes()
    status = a1.verify_hello(hello, task.session, meta['boot_nonce'], meta['resident_crc32'])
    number = meta['reset_number']
    if (status != 0x34000000 or not 1 <= number < 20 or task.nonce == meta['boot_nonce']
            or (root / 'challenge.bin').read_bytes() != a1.challenge(task.session, meta['boot_nonce'])
            or int((root / 'resets').read_text()) != number
            or json.loads((root / 'post-reset.json').read_bytes())['config1'] not in (1, 4)
            or journal.seq != 1 or journal.faults or not journal.interrupted
            or json.loads((folder / 'manifest.json').read_bytes()) != journal.manifest(task, b'', number)):
        raise NoData('invalid deadline provenance')
    events = json.loads((folder / 'aux.json').read_bytes())
    if (events['deadline_s'] != DEADLINE or events['elapsed_ns'] < DEADLINE * 10**9
            or campaign.audit_aux(folder, 1) or events['words'] != [job.aux(job.ACCEPT, 1)]):
        raise NoData('missing ACCEPT or incomplete deadline')
    prior = (folder / 'prior-result.bin').read_bytes()
    box = (folder / 'blackbox.bin').read_bytes()
    expected = header(task)
    if task.payload == OVERWRITE:
        baseline, observed = meta['resident_crc32'], meta['damaged_crc32']
        if baseline == observed:
            raise NoData('missing CRC change')
        expected = job._seal(b'BAD1' + task.descriptor()[4:24] + pack('>III', baseline, observed, 0))
    if len(prior) != 40 or len(box) != SIZE or box[:40] != expected:
        raise NoData('invalid running record')
    for name, expected in [('payload', task.payload), ('inputs', b''), ('prediction', b''),
                           ('status', hello), ('result', prior)]:
        if (folder / (name + '.bin')).read_bytes() != expected:
            raise NoData('unexpected deadline record ' + name)
    return dict(hello_aux=campaign.audit_aux(root, 0), blackbox_sha256=digest(box),
                elapsed_ns=events['elapsed_ns'], outcome='no data')


def recover(cart, journal, pulse, guard, before):
    guard()
    meta = journal.metadata
    status = campaign.boot(cart, journal, meta['boot_nonce'], pulse)
    after = cart.mem_read(job.BLACK_BOX, SIZE)
    save(journal.root / 'retained.bin', after)
    if status != 0x34000000 or len(after) != SIZE or after != before:
        raise NoData('unexpected recovery status or black box changed')
    guard()
    campaign.submit(cart, journal, meta['job_nonce'])
