"""Loader v1 big-endian wire records. See docs/console-loader-design.md §3–4.

CRC-32/ISO-HDLC covers every preceding byte, including the final magic
value even though the writer publishes that word last. No transport padding
is included. AUX only hints at the identity of a job. Never use it alone
to accept an observation.
"""
from dataclasses import dataclass, field
import secrets
from struct import Struct
from zlib import crc32

DESC, STATUS, BLACK_BOX = 0x02000000, 0x02000400, 0x02000800
PAYLOAD, INPUTS, RESULTS = 0x02010000, 0x02100000, 0x02500000
RUN, HELLO, ACCEPT, REJECT, DONE, FAULT = 0x10, 0x20, 0x21, 0x22, 0x23, 0x24
OWNS_VECTORS, EXPECT_FAULT, CHECKSUM = 1, 2, 4
ENTRY = 0x80000400
STAGING = 0x300000
MAX_PAYLOAD = 0x10000
U32 = 0xFFFFFFFF
_WORD = Struct(">I")
_DESC = Struct(">4s18I")
_RESULT = Struct(">4s8I")
DESC_SIZE = _DESC.size + _WORD.size
RESULT_HEADER = _RESULT.size


class ProtocolError(ValueError):
    """Invalid or stale wire record."""


def _uint(value, name, limit=U32):
    if type(value) is not int or not 0 <= value <= limit:
        raise ProtocolError(f"out of range {name}")


def aux(kind, seq):
    _uint(kind, "AUX type")
    if kind not in (RUN, HELLO, ACCEPT, REJECT, DONE, FAULT):
        raise ProtocolError("unknown AUX type")
    _uint(seq, "sequence")
    return (kind << 24) | (seq & 0xFFFFFF)


def _identity(job):
    return job.session, job.seq, job.nonce >> 32, job.nonce & U32


def _seal(record):
    return record + _WORD.pack(crc32(record))


def _check_crc(raw, size):
    if len(raw) != size:
        raise ProtocolError("wrong record length")
    if _WORD.unpack_from(raw, size - 4)[0] != crc32(raw[:-4]):
        raise ProtocolError("record CRC mismatch")


def _validate(seq, cls, flags, plen, entry, ilen, result_max, first, count,
              ticks, cause, profile):
    if not seq or cls not in ("F", "T", "X"):
        raise ProtocolError("invalid sequence or class")
    if flags & ~(OWNS_VECTORS | EXPECT_FAULT | CHECKSUM):
        raise ProtocolError("unknown job flag")
    if cause > 31 or (cause and not flags & EXPECT_FAULT):
        raise ProtocolError("invalid expected ExcCode")
    if not 4 <= plen <= MAX_PAYLOAD or entry & 3 or not ENTRY <= entry <= ENTRY + plen - 4:
        raise ProtocolError("invalid payload length or entry point")
    if ((ilen + 3) & ~3) + result_max > STAGING:
        raise ProtocolError("input and output exceed staging RAM")
    if not count or first + count > 1 << 32:
        raise ProtocolError("invalid case range")
    if not ticks or profile not in (0, 1):
        raise ProtocolError("invalid budget or cleaning profile")


def _parse(raw):
    _check_crc(raw, DESC_SIZE)
    words = _DESC.unpack_from(raw)
    if words[:2] != (b"JOB1", 1) or words[6] > 127:
        raise ProtocolError("invalid descriptor magic, version or class")
    _validate(words[3], chr(words[6]), words[7], words[8], words[10], words[11],
              *words[13:])
    return words


@dataclass(frozen=True)
class Job:
    session: int
    seq: int
    payload: bytes
    inputs: bytes = b""
    nonce: int = field(default_factory=lambda: secrets.randbits(64))
    job_class: str = "F"
    flags: int = 0
    entry: int = ENTRY
    result_max: int = 4096
    case_first: int = 0
    case_count: int = 1
    budget_ticks: int = 46_875_000  # UNPINNED default budget
    expect_cause: int | None = None
    clean_profile: int = 1

    def __post_init__(self):
        for name in ("session", "seq", "flags", "entry", "result_max",
                     "case_first", "case_count", "budget_ticks", "clean_profile"):
            _uint(getattr(self, name), name)
        _uint(self.nonce, "nonce", (1 << 64) - 1)
        if not isinstance(self.payload, bytes) or not isinstance(self.inputs, bytes):
            raise ProtocolError("immutable payload and input bytes required")
        if self.expect_cause is not None:
            _uint(self.expect_cause, "expect_cause", 31)
            object.__setattr__(self, "flags", self.flags | EXPECT_FAULT)
        elif self.flags & EXPECT_FAULT:
            raise ProtocolError("missing expected ExcCode")
        _validate(self.seq, self.job_class, self.flags, len(self.payload), self.entry,
                  len(self.inputs), self.result_max, self.case_first, self.case_count,
                  self.budget_ticks, self.expect_cause or 0, self.clean_profile)

    def descriptor(self):
        return _seal(_DESC.pack(
            b"JOB1", 1, *_identity(self), ord(self.job_class), self.flags,
            len(self.payload), crc32(self.payload), self.entry,
            len(self.inputs), crc32(self.inputs), self.result_max,
            self.case_first, self.case_count, self.budget_ticks,
            self.expect_cause or 0, self.clean_profile))

    @staticmethod
    def sizes(descriptor):
        """Validate the complete descriptor before issuing either SDRAM read."""
        words = _parse(descriptor)
        return words[8], words[11]

    @classmethod
    def decode(cls, descriptor, payload, inputs):
        (_, _, session, seq, high, low, kind, flags, plen, pcrc, entry, ilen, icrc,
         limit, first, count, ticks, cause, profile) = _parse(descriptor)
        if len(payload) != plen or crc32(payload) != pcrc:
            raise ProtocolError("payload length or CRC mismatch")
        if len(inputs) != ilen or crc32(inputs) != icrc:
            raise ProtocolError("input length or CRC mismatch")
        return cls(session, seq, payload, inputs, (high << 32) | low, chr(kind),
                   flags, entry, limit, first, count, ticks,
                   cause if flags & EXPECT_FAULT else None, profile)


def _result_fields(job, kind, cause, length):
    _uint(kind, "result kind")
    _uint(cause, "ExcCode", 31)
    if kind not in (DONE, FAULT) or (kind == DONE and cause):
        raise ProtocolError("invalid result kind or cause")
    if length > job.result_max:
        raise ProtocolError("result exceeds declared maximum")


@dataclass(frozen=True)
class Result:
    """RES1, version, session, seq, nonce hi/lo, kind, ExcCode, byte count,
    body, CRC. Fault classification belongs to the runner, even for ExcCode 0.
    """
    body: bytes
    kind: int = DONE
    cause: int = 0

    def encode(self, job):
        _result_fields(job, self.kind, self.cause, len(self.body))
        header = _RESULT.pack(b"RES1", 1, *_identity(job), self.kind,
                              self.cause, len(self.body))
        return _seal(header + self.body)

    @staticmethod
    def size(job, header):
        """Bound the second read. Use decode() to verify the complete record."""
        if len(header) != RESULT_HEADER:
            raise ProtocolError("wrong result header length")
        words = _RESULT.unpack(header)
        if words[:6] != (b"RES1", 1, *_identity(job)):
            raise ProtocolError("uncommitted, stale or incompatible result")
        _result_fields(job, *words[6:])
        return RESULT_HEADER + words[8] + _WORD.size

    @classmethod
    def decode(cls, job, raw):
        size = cls.size(job, raw[:RESULT_HEADER])
        _check_crc(raw, size)
        kind, cause = _RESULT.unpack_from(raw)[6:8]
        return cls(raw[RESULT_HEADER:-4], kind, cause)


STATUS_SIZE = 40


def completion(desc, raw):
    """STA1 published magic-last only after loader self-check. Caller must
    independently validate both JOB1 and RES1 before trusting this receipt.
    """
    return _seal(b'STA1' + raw[4:28] + desc[-4:] + raw[-4:])
