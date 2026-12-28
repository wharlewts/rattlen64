"""Step 2 private wire extensions. No hardware I/O."""
from struct import Struct

from .job import DESC, Job, ProtocolError, _check_crc, _uint

CHALLENGE = DESC + 256
RETURN = bytes.fromhex('03e00008 00000000')
_BOOT = Struct('>IQ')
_HELLO = Struct('>4sIIIQIII')


def challenge(session, nonce):
    _uint(session, 'session')
    _uint(nonce, 'nonce', (1 << 64) - 1)
    if not session or not nonce:
        raise ProtocolError('missing boot identity')
    return _BOOT.pack(session, nonce)


def verify_hello(raw, session, nonce, code_crc):
    challenge(session, nonce)
    _check_crc(raw, _HELLO.size + 4)
    magic, version, sid, seq, echo, code, status, reset = _HELLO.unpack_from(raw)
    if (magic, version, sid, seq, echo, code, reset) != (
            b'HEL1', 1, session, 0, nonce, code_crc, 1):
        raise ProtocolError('incompatible boot or unexpected reset type')
    return status


def empty_job(session, seq, nonce):
    challenge(session, nonce)
    if not 1 <= seq <= 1000:
        raise ProtocolError('outside A1 campaign')
    return Job(session, seq, RETURN, nonce=nonce, result_max=0, clean_profile=0)
