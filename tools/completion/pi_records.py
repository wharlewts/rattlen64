"""Read the pinned Rasky PI DMA data, native verdict and passive Count trace."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import struct
import sys

from inventories import unique
from tools.commercial_sweep import encoded

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "external_suites"))
try:
    from run_external_suites import PI_DMA_SHA256, pi_dma_verdict
finally:
    sys.path.pop(0)

# fea460b063f6f3069c67ff8c6c200455f2224db0, data/pidma_ram*_rom0.log in RAM order.
GOLDEN = "b665612dfb2301053e9d1ca5d7d9651a87004cd4934050ac45857e4d7f00d11c"
ORACLE = "rasky-pi-dma/fea460b063f6f3069c67ff8c6c200455f2224db0"
BUDGET = 1_000_000_000
COMMAND = ["nemu64_runner", "pi_dma_test.z64", str(BUDGET), "--pipeline"]
# Physical addresses of ram_buffer and the unique counter.dat in the pinned ROM.
RAM, CART = 0x300780, 0x1002B6D0
# Count reads around dma_wait in the pinned my_dma_read. The first follows
# the PI_WR_LEN store immediately. The observer records all sites, unfiltered.
T0, T1 = 0x800116FC, 0x80011708
OFFSETS = range(0x780, 0x800, 2)
SIZES = range(1, 384)
DONE = re.compile(rb"NEMU64_DONE reason=budget steps=1000000000 final_pc=0x[0-9A-F]{16} "
                  rb"status=0x[0-9A-F]{8} cause=0x[0-9A-F]{8} epc=0x[0-9A-F]{16} "
                  rb"vi_intr=[0-9]+ sp_task=[0-9]+ cic_seed=0x[0-9A-F]{2}\n")
EVENT = re.compile(rb"(PI|COUNT)((?: (?:0|[1-9][0-9]{0,9})){2,4})\n")


def inventory(data):
    if len(data) != len(OFFSETS) * len(SIZES) * 1040 or sha256(data).hexdigest() != GOLDEN:
        raise ValueError("different PI hardware archive")
    for i, offset in enumerate(OFFSETS):
        for j, size in enumerate(SIZES):
            start = (i * len(SIZES) + j) * 1040
            low, high, dst, src = struct.unpack_from(">HHII", data, start + 512)
            # For these u16 fixture extrema (105..3591), rounding the guest's
            # float32 limits inward to whole ticks gives these integer bounds.
            yield (f"ram-{offset:x}-rom-0-size-{size}", RAM + offset - 0x780, size,
                   RAM + dst, CART + src, low, high, (9 * low + 9) // 10, 11 * high // 10)


def native(log):
    verdict = pi_dma_verdict(log.decode("ascii"), BUDGET)
    if verdict["status"] != "PASS":
        raise ValueError(f"PI guest verdict: {verdict['detail']}")
    body, _, done = log.rpartition(b"\n\n")
    lines = [b"RATTLEN64_PIPELINE enabled", b"PI_DMA_TEST -- Running test", b""]
    lines.extend(f"Offsets: RAM=0x{x:x}, ROM=0x0...".encode() for x in range(0x780, 0x800, 2))
    lines.extend([b"Test finished", b"SUCCESS"])
    if not DONE.fullmatch(done) or body != b"\n".join(lines):
        raise ValueError("different PI pipeline output or endpoint")
    return verdict


def native_report(load, name, runner, log):
    verdict = native(log)
    report = json.loads(load(name), object_pairs_hook=unique)
    suite = "rasky-pi-dma"
    identity = dict(suite=suite, id=suite + "/pi_dma_test", category="pi")
    manifest = json.loads(load(report["manifest_sha256"]), object_pairs_hook=unique)
    entries = [r for r in manifest["tests"] if r["suite"] == suite]
    fixture = dict(identity, source_revision=ORACLE.split("/")[1], sha256=PI_DMA_SHA256,
                   default_cycles=500_000_000, pipeline_cycles=BUDGET,
                   recommended_runner="nemu64_runner", detection=dict(mechanism="isviewer_pi_dma"))
    if len(entries) != 1 or encoded({k: entries[0][k] for k in fixture}) != encoded(fixture):
        raise ValueError("different PI fixture manifest")
    summary = dict(suites_requested=[suite], pipeline=True, nemu_runner_sha256=runner,
                   total=1, total_pass=1, total_fail=0, status_counts={"PASS": 1},
                   summary_by_suite={suite: {"pass": 1, "fail": 0, "total": 1}})
    if encoded({k: report[k] for k in summary}) != encoded(summary):
        raise ValueError("different PI native summary")
    result = dict(identity, **verdict, stdout_sha256=sha256(log).hexdigest(),
                  rom_sha256=PI_DMA_SHA256, step_budget=BUDGET,
                  tail="\n".join(log.decode().splitlines()[-8:]))
    rows = report["results"]
    if type(rows) is not list or len(rows) != 1 or type(rows[0]) is not dict:
        raise ValueError("different PI native result inventory")
    measured = {k: v for k, v in rows[0].items() if k != "elapsed_s"}
    if encoded(measured) != encoded(result):
        raise ValueError("different PI native verdict")


def events(trace):
    previous = -1
    for line in BytesIO(trace):
        match = EVENT.fullmatch(line)
        if not match:
            raise ValueError("invalid PI trace line")
        step, *values = map(int, match[2].split())
        if (not previous < step < BUDGET or any(v > 0xffffffff for v in values)
                or len(values) != (3 if match[1] == b"PI" else 2)):
            raise ValueError("invalid PI trace step or fields")
        previous = step
        yield (step, *values)


def next_transfer(stream, between_cases):
    # Count reads at other PCs (e.g. interrupts after enable_interrupts) do
    # not contribute. No measured Count site may appear outside its pair.
    for event in stream:
        if len(event) == 3:
            if event[1] in (T0, T1):
                raise ValueError("unexpected PI Count read")
        elif (not between_cases or RAM <= event[1] < RAM + 512 or CART <= event[2] < CART + 512):
            return event
    return ()


def replay(data, trace):
    stream = events(trace)
    observations = {}
    outside_raw = 0
    for case, ram, size, dst, src, minimum, maximum, low, high in inventory(data):
        transfer = next_transfer(stream, True)
        total = 0
        for _ in range(4):
            if transfer[1:] != (ram, CART, size - 1):
                raise ValueError(f"missing or different PI transfer {case}")
            first, last = next(stream, ()), next(stream, ())
            if (len(first) != 3 or len(last) != 3 or first[0] != transfer[0] + 1
                    or (first[1], last[1]) != (T0, T1)):
                raise ValueError(f"missing PI Count pair {case}")
            # Interrupts are disabled. After T0 the pinned path executes the
            # call and delay slot, eight instructions in dma_wait (including
            # return and slot), then T1. Each extra status poll takes four steps.
            gap = last[0] - first[0]
            if gap < 11 or (gap - 11) % 4:
                raise ValueError(f"impossible PI Count spacing {case}")
            delta = (last[2] - first[2]) & 0xffffffff
            total += delta
            if not delta or total > 0xffff:
                raise ValueError(f"zero or overflowing PI Count interval {case}")
            transfer = next_transfer(stream, False)
        if transfer[1:] != (dst, src, 7):
            raise ValueError(f"different PI post-transfer registers {case}")
        mean = total // 4
        outside_raw += int(not minimum <= mean <= maximum)
        if not low <= mean <= high:
            raise ValueError(f"outside PI guest band {case}")
        observations[case] = mean
    if next_transfer(stream, True):
        raise ValueError("extra PI transfer")
    return observations, outside_raw


def verify(expected, actual, load, source):
    keys = [k for k in actual if k[:2] == ("T1", "pi")]
    identities = {(actual[k]["binary_sha256"], actual[k]["provenance_sha256"],
                   actual[k]["evidence_sha256"], expected[k]["observer_sha256"]) for k in keys}
    if len(identities) != 1:
        raise ValueError("inconsistent PI runner or evidence")
    runner, provenance, receipt, observer = identities.pop()
    if runner == observer:
        raise ValueError("PI observer reused as native runner")
    load(observer)
    report = json.loads(load(receipt), object_pairs_hook=unique)
    fields = dict(crates_sha256=source, binary_sha256=runner, observer_sha256=observer,
                  input_sha256=PI_DMA_SHA256, provenance_sha256=provenance, argv=COMMAND,
                  observer_argv=["pi_observer", *COMMAND[1:]], native_exit=0, observer_exit=0,
                  native_stderr_sha256=sha256(b"").hexdigest())
    streams = {"outside_raw", "native_report_sha256", "native_stdout_sha256", "observer_stdout_sha256", "trace_sha256"}
    if (type(report) is not dict or set(report) != fields.keys() | streams
            or any(type(report[k]) is not type(v) or report[k] != v for k, v in fields.items())):
        raise ValueError("different PI execution identity")
    if report["native_stdout_sha256"] != report["observer_stdout_sha256"]:
        raise ValueError("PI observer stdout drift")
    native_report(load, report["native_report_sha256"], runner, load(report["native_stdout_sha256"]))
    observed, outside = replay(load(GOLDEN), load(report["trace_sha256"]))
    if type(report["outside_raw"]) is not int or report["outside_raw"] != outside:
        raise ValueError("different PI raw range count")
    for key in keys:
        _, _, case, mode, oracle = key
        row = actual[key]
        if (mode != "pipeline" or oracle != ORACLE or row["argv"] != COMMAND
                or row["input_sha256"] != PI_DMA_SHA256 or row["observer_sha256"] != observer):
            raise ValueError(f"different PI case identity {key}")
        if case not in observed or observed.pop(case) != row["observed"]:
            raise ValueError(f"unknown PI case or different Count observation {case}")
    if observed:
        raise ValueError("missing PI cases")
