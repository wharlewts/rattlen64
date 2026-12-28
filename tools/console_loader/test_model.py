"""Differential host checks of the executable Rust subset of loader_protocol.

Only the three Rattle crate attributes are removed. These tests exercise the
model under rustc and do not establish Rattle totality or any AnTT theorem.
"""
import os
from pathlib import Path
from random import Random
import shutil
from struct import pack
import subprocess
import tempfile
import unittest
from zlib import crc32

from . import job as w

MODEL = Path(__file__).resolve().parents[2] / "crates/loader_protocol/src/lib.rt"
ATTRIBUTES = '#![dialect(Rust)]\n#![targets("x86_64-linux")]\n#![total]\n'

# The harness only frames test inputs and reports model outputs.
HARNESS = r"""
use std::io::{Read, Write};

fn frame(src: &mut &[u8]) -> Vec<u8> {
    let mut len = [0u8; 4];
    src.read_exact(&mut len).unwrap();
    let mut data = vec![0; u32::from_be_bytes(len) as usize];
    src.read_exact(&mut data).unwrap();
    data
}

fn main() {
    let mut bytes = Vec::new();
    std::io::stdin().read_to_end(&mut bytes).unwrap();
    let mut src = bytes.as_slice();
    let mut dst = std::io::stdout().lock();
    while !src.is_empty() {
        let d = frame(&mut src);
        let p = frame(&mut src);
        let i = frame(&mut src);
        let r = frame(&mut src);
        let s = frame(&mut src);
        dst.write_all(&[
            descriptor_valid(&d) as u8,
            job_valid(&d, &p, &i) as u8,
            result_valid(&d, &r) as u8,
            completion_valid(&d, &r, &s) as u8,
        ]).unwrap();
        dst.write_all(&crc32(&i).to_be_bytes()).unwrap();
    }
}
"""


def accepts(function, *args):
    try:
        function(*args)
        return True
    except w.ProtocolError:
        return False


def oracle(desc, payload, inputs, result, status):
    valid = accepts(w.Job.sizes, desc)
    good_job = accepts(w.Job.decode, desc, payload, inputs)
    good_result = False
    if valid:
        # Result validation needs only descriptor identity and capacity.
        # Independently corrupt payloads must still fail the separate job check.
        job = w.Job(int.from_bytes(desc[8:12], "big"), int.from_bytes(desc[12:16], "big"),
                    bytes(4), nonce=int.from_bytes(desc[16:24], "big"),
                    result_max=int.from_bytes(desc[52:56], "big"))
        good_result = accepts(w.Result.decode, job, result)
    return pack(">4BI", valid, good_job, good_result,
                good_result and status == w.completion(desc, result), crc32(inputs))


def mutations():
    job = w.Job(5, 0x01000001, bytes(8), b"123456789", nonce=7)
    records = (job.descriptor(), job.payload, job.inputs, w.Result(b"abc").encode(job))
    records += (w.completion(records[0], records[3]),)
    yield records
    for index, data in enumerate(records):
        for bit in range(len(data) * 8):
            changed = bytearray(data)
            changed[bit // 8] ^= 1 << (bit % 8)
            yield records[:index] + (bytes(changed),) + records[index+1:]
        for size in range(len(data)):
            yield records[:index] + (data[:size],) + records[index+1:]
        if index in (0, 3, 4):
            # CRC-correct mutations exercise field validation and widened sums.
            for off in range(0, len(data) - 7, 4):
                for value in (0, 1, 2, 4, 7, 8, 31, 32, w.FAULT, ord("T"), ord("X"),
                              w.ENTRY + 4, w.STAGING - 12, w.STAGING - 11, w.U32):
                    body = data[:off] + pack(">I", value) + data[off+4:-4]
                    altered = body + pack(">I", crc32(body))
                    yield records[:index] + (altered,) + records[index+1:]


def round_trips():
    rng = Random(0x4A4F4231)
    for n in range(128):
        length = rng.randrange(1, 65) * 4
        job = w.Job(rng.getrandbits(32), n + 1, rng.randbytes(length), rng.randbytes(n),
                    nonce=rng.getrandbits(64), job_class=rng.choice("FTX"),
                    flags=rng.choice([0, 1, 4, 5]), clean_profile=n % 2,
                    entry=w.ENTRY + rng.randrange(0, length, 4),
                    expect_cause=n % 32 if n % 3 else None)
        body = rng.randbytes(127 - n)
        result = w.Result(body, w.FAULT, n % 32) if n % 3 else w.Result(body)
        yield job.descriptor(), job.payload, job.inputs, result.encode(job)
    job = w.Job(w.U32, w.U32, bytes(w.MAX_PAYLOAD), bytes(w.STAGING), nonce=0,
                result_max=0, case_first=w.U32, entry=w.ENTRY + w.MAX_PAYLOAD - 4)
    yield job.descriptor(), job.payload, job.inputs, w.Result(b"").encode(job)


class ModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        compiler = os.environ.get("RUSTC") or shutil.which("rustc") or Path.home()/".cargo/bin/rustc"
        if not shutil.which(compiler):
            raise unittest.SkipTest("rustc required for loader model comparison")
        source = MODEL.read_text()
        if not source.startswith(ATTRIBUTES):
            raise AssertionError("unexpected Rattle attributes")
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.exe = Path(tmp.name) / "model"
        subprocess.run([compiler, "--edition=2021", "-C", "overflow-checks=yes",
                        "-o", cls.exe, "-"], text=True, check=True, timeout=60,
                       input=source[len(ATTRIBUTES):] + HARNESS)

    def compare(self, cases):
        data = bytearray()
        expected = []
        for case in cases:
            if len(case) == 4:
                case += (w.completion(case[0], case[3]),)
            expected.append(oracle(*case))
            for record in case:
                data.extend(pack(">I", len(record)))
                data.extend(record)
        actual = subprocess.check_output([self.exe], input=data, timeout=30)
        self.assertEqual(len(actual), len(expected) * 8)
        for n, reference in enumerate(expected):
            self.assertEqual(actual[n*8:n*8+8], reference, f"fixture {n}")

    def test_mutations(self):
        self.compare(mutations())

    def test_round_trips(self):
        self.compare(round_trips())
