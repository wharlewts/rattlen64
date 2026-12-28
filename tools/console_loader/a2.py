"""Step 3 expected-fault fixtures and EXC1 decoding."""
from struct import Struct

from . import a1, job

FRAME = job.BLACK_BOX + 64
_LAYOUT = Struct('>4sIIIQIIII34Q5I')
SIZE = _LAYOUT.size + 4
WORDS = {4: 0x8c020001, 10: 0x0000003d, 2: 0x8c020000}


def fault_job(session, seq, nonce, cause):
    a1.challenge(session, nonce)
    return job.Job(session, seq, WORDS[cause].to_bytes(4, 'big') + bytes(4),
                   nonce=nonce, job_class='X', result_max=0, clean_profile=0,
                   expect_cause=cause)


def verify_frame(raw, task):
    job._check_crc(raw, SIZE)
    fields = _LAYOUT.unpack_from(raw)
    code = task.expect_cause
    if code not in WORDS or fields[:9] != (
            b'EXC1', 1, task.session, task.seq, task.nonce, job.FAULT, code, 0, 0):
        raise job.ProtocolError('wrong exception identity')
    regs = fields[9:43]
    cause, epc, status, bad, fcsr = fields[43:]
    if (cause & 0x8000007c, epc, status) != (code << 2, job.ENTRY, 0x34000002):
        raise job.ProtocolError('unexpected exception context')
    if code in (2, 4) and bad != int(code == 4):
        raise job.ProtocolError('wrong BadVAddr')
    if regs[0] or regs[26] or regs[29] != 0xffffffff807fffe0:
        raise job.ProtocolError('unexpected register snapshot')
    return dict(cause=cause, epc=epc, status=status, bad=bad, fcsr=fcsr)
