"""Host scheduling policy for console-loader-design.md sections 5–7.

An adapter writes inputs in attempt.permutation order, dispatches the indicated
descriptor slice with fresh identity, and decodes *verified* results in execution
order. It owns the session reset cap, evidence and stopping on terminal errors.
Raw observations stay provisional until the next successful canary. No hardware
or session IO lives here.
"""
from dataclasses import dataclass, field
from hashlib import sha256
from random import Random
from typing import Callable, MutableMapping


@dataclass(frozen=True)
class Batch:
    payload: bytes
    inputs: bytes
    case_count: int
    kind: str = "F"
    case_first: int = 0
    expect_cause: int | None = None

    def __post_init__(self):
        if self.kind not in ("F", "T", "X"):
            raise ValueError("unknown job class")
        if not isinstance(self.payload, bytes) or not isinstance(self.inputs, bytes):
            raise ValueError("expected immutable payload and inputs")
        if (type(self.case_first) is not int or type(self.case_count) is not int
                or self.case_first < 0 or not 0 < self.case_count < 2**32
                or self.case_first + self.case_count > 2**32):
            raise ValueError("invalid case range")
        if self.expect_cause is not None:
            if self.case_count != 1:
                raise ValueError("an expected exception can answer only one case")
            if type(self.expect_cause) is not int or not 0 <= self.expect_cause <= 31:
                raise ValueError("invalid expected ExcCode")


@dataclass(frozen=True)
class Attempt:
    batch: Batch
    order: str
    permutation: tuple[int, ...]
    case_first: int
    case_count: int

    @property
    def indices(self):
        offset = self.case_first - self.batch.case_first
        return self.permutation[offset:offset + self.case_count]


@dataclass(frozen=True)
class Outcome:
    """A single committed observation per case, or a reason for no data.

    recovered means the session already performed a warm reset and HELLO.
    A failed clean receipt means the payload did not run.
    """
    values: tuple[bytes, ...] = ()
    cause: int | None = None
    crashed: bool = False
    clean: bool = True
    recovered: bool = False

    def __post_init__(self):
        if sum((bool(self.values), self.cause is not None, self.crashed, not self.clean)) != 1:
            raise ValueError("provide exactly one outcome")
        if type(self.values) is not tuple or any(type(value) is not bytes for value in self.values):
            raise ValueError("expected a tuple of raw case bytes")
        if self.cause is not None and (type(self.cause) is not int or not 0 <= self.cause <= 31):
            raise ValueError("invalid fault ExcCode")


@dataclass
class Report:
    # An int represents a verified expected fault cause, distinct from data bytes.
    forward: dict[int, bytes | int] = field(default_factory=dict)
    shuffled: dict[int, bytes | int] = field(default_factory=dict)
    isolated: dict[int, bytes | int] = field(default_factory=dict)
    quarantined: set[int] = field(default_factory=set)
    standalone_sample: tuple[int, ...] = ()

    @property
    def order_dependent(self):
        common = self.forward.keys() & self.shuffled.keys()
        return {i for i in common if self.forward[i] != self.shuffled[i]}

    @property
    def matching(self):
        return {i: v for i, v in self.forward.items() if self.shuffled.get(i) == v}


class CanaryFailed(RuntimeError):
    def __init__(self, report, discarded):
        super().__init__("queue stopped after failed canary")
        self.report = report
        self.discarded = discarded


# Include the logical selection in the input identity. Split jobs can share
# both input buffer and program with the parent that crashed.
CrashKey = tuple[str, str, tuple[int, ...]]


class Runner:
    def __init__(self, execute: Callable[[Attempt], Outcome], canary: Callable[[], bool],
                 reset: Callable[[], None], *, seed=0, interval=50,
                 crashes: MutableMapping[CrashKey, int] | None = None):
        if interval < 1:
            raise ValueError("canary interval must be positive")
        self.execute, self.canary, self.reset = execute, canary, reset
        self.seed, self.interval = seed, interval
        self.crashes = crashes if crashes is not None else {}
        self.stopped = False

    def run(self, batch: Batch) -> Report:
        """Return only after a closing canary. Exceptions halt this queue."""
        if self.stopped:
            raise RuntimeError("queue stopped")
        self.stopped = True
        self.identity = sha256(batch.payload).hexdigest(), sha256(batch.inputs).hexdigest()
        self.report = Report()
        self.pending = []
        self._check()
        ids = tuple(range(batch.case_first, batch.case_first + batch.case_count))
        rng = Random(self.seed)
        shuffled = tuple(rng.sample(ids, len(ids)))
        if len(ids) > 1 and shuffled == ids:
            shuffled = ids[1:] + ids[:1]
        sample_size = min(len(ids), max(20, (len(ids) + 99) // 100))
        self.report.standalone_sample = tuple(rng.sample(ids, sample_size))
        self._visit(Attempt(batch, "forward", ids, batch.case_first, len(ids)))
        self._visit(Attempt(batch, "shuffled", shuffled, batch.case_first, len(ids)))
        if self.pending:
            self._check()
        for i in sorted(self.report.order_dependent):
            self._visit(Attempt(batch, "isolated", ids, i, 1))
        if self.pending:
            self._check()
        self.stopped = False
        return self.report

    def _check(self):
        if self.canary() is not True:
            discarded = tuple(attempt for attempt, _ in self.pending)
            self.pending.clear()
            raise CanaryFailed(self.report, discarded)
        for attempt, observations in self.pending:
            table = getattr(self.report, attempt.order)
            table.update(zip(attempt.indices, observations, strict=True))
        self.pending.clear()

    def _restart(self, recovered=False):
        if not recovered:
            self.reset()
        self._check()

    def _visit(self, attempt, after_reset=False):
        key = (*self.identity, tuple(sorted(attempt.indices)))
        split = attempt.batch.kind == "F" and attempt.case_count > 1
        if self.crashes.get(key, 0) >= 2:
            if split:
                self._split(attempt)
            else:
                self.report.quarantined.update(attempt.indices)
            return
        # A previously quarantined case must not sneak back into a larger job.
        if split and any(self.crashes.get((*self.identity, (i,)), 0) >= 2 for i in attempt.indices):
            self._split(attempt)
            return
        if not after_reset and (attempt.batch.kind == "X" or attempt.order == "isolated"):
            self._restart()
        result = self.execute(attempt)
        if not result.clean:
            self._restart(result.recovered)
            # The payload never ran. Bound retries even with a simulated session.
            result = self.execute(attempt)
            if not result.clean:
                self._restart(result.recovered)
                raise RuntimeError("repeated failed clean receipt")
        if result.crashed or (result.cause is not None and result.cause != attempt.batch.expect_cause):
            self.crashes[key] = self.crashes.get(key, 0) + 1
            self._restart(result.recovered)
            if split:
                self._split(attempt)
            else:
                self._visit(attempt, after_reset=True)
            return
        observations = (result.cause,) if result.cause is not None else result.values
        if len(observations) != attempt.case_count:
            raise ValueError("wrong number of case observations")
        if attempt.batch.expect_cause is not None and result.cause is None:
            raise ValueError("job returned without expected fault")
        self.pending.append((attempt, observations))
        if attempt.batch.kind == "X" or result.cause is not None or result.recovered:
            self._restart(result.recovered)
        elif len(self.pending) >= self.interval:
            self._check()

    def _split(self, attempt):
        left = attempt.case_count // 2
        start = attempt.case_first
        for first, count in ((start, left), (start + left, attempt.case_count - left)):
            self._visit(Attempt(attempt.batch, attempt.order, attempt.permutation, first, count))
