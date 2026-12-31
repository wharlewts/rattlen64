import io
import json
from contextlib import redirect_stdout
from pathlib import Path
from subprocess import CompletedProcess, TimeoutExpired
import sys
import time
from tempfile import TemporaryDirectory
import unittest

from capture_campaign import CampaignError, Console, Trial, WINDOWS, collect


class SimulatedConsole:
    def __init__(self, results):
        self.results = iter(results)
        self.events = []
        self.ready = True
        self.valid = True

    def preflight(self, attempt):
        self.events.append(("preflight", attempt.name))
        return self.ready

    def require_idle(self, receipt, *, check_capture_owner=False):
        self.events.append(("initial_idle" if check_capture_owner else "idle",))

    def qualify(self, trial, evidence, root, attempt):
        self.events.append(("boot", trial.label))
        code, reason = next(self.results)
        evidence.mkdir()
        (evidence / "stage.json").write_text("{}")
        for name in WINDOWS:
            (evidence / name).write_bytes(bytes(24 * 1024))
        stderr = json.dumps({"verdict": "invalid", "reason": reason})
        (attempt / "qualify.log").write_text(stderr)
        return CompletedProcess([], code, "", stderr)

    def verify_windows(self, evidence, attempt):
        self.events.append(("windows", attempt.name))
        return self.valid

    def seal(self, trial, evidence, attempt):
        self.events.append(("seal", attempt.name))

    def restart(self):
        self.events.append(("restart",))


LOSS = (2, "command ffmpeg failed (rc=8): method DESCRIBE failed: 404Not Found")


class CaptureCampaignTests(unittest.TestCase):
    def setUp(self):
        temp = self.enterContext(TemporaryDirectory())
        self.enterContext(redirect_stdout(io.StringIO()))
        root = Path(temp)
        self.out = root / "run"
        rom, cases = root / "self.z64", root / "self.json"
        rom.write_bytes(b"input")
        cases.write_text("[]")
        self.trials = [Trial("canary", rom, cases), Trial("next", rom, cases)]

    def test_dropped_stream_recovers_then_resumes(self):
        host = SimulatedConsole([LOSS, (0, ""), (0, "")])
        collect(self.out, self.trials, host, 3)
        self.assertEqual(host.events, [
            ("initial_idle",),
            ("preflight", "canary.attempt-1"), ("idle",), ("boot", "canary"),
            ("windows", "canary.attempt-1"), ("restart",),
            ("preflight", "canary.attempt-2"), ("idle",), ("boot", "canary"),
            ("seal", "canary.attempt-2"), ("preflight", "next.attempt-1"),
            ("idle",), ("boot", "next"), ("seal", "next.attempt-1"),
        ])
        failed = self.out / "canary.attempt-1"
        self.assertTrue((failed / "evidence" / WINDOWS[0]).is_file())
        self.assertEqual(json.loads((failed / "status.json").read_text())["status"], "video_lost")
        with self.assertRaises(FileExistsError):
            collect(self.out, self.trials, host, 3)

    def test_guest_failure_during_video_loss_stops(self):
        host = SimulatedConsole([LOSS])
        host.valid = False
        with self.assertRaisesRegex(CampaignError, "unverified_guest"):
            collect(self.out, self.trials, host, 3)
        self.assertNotIn(("restart",), host.events)

    def test_unready_stream_never_boots(self):
        host = SimulatedConsole([])
        host.ready = False
        with self.assertRaisesRegex(CampaignError, "video_not_ready"):
            collect(self.out, self.trials, host, 3)
        self.assertEqual(host.events.count(("restart",)), 2)
        self.assertFalse(any(event[0] == "boot" for event in host.events))

    def test_other_invalid_result_stops(self):
        host = SimulatedConsole([(2, "invalid nonce")])
        with self.assertRaisesRegex(CampaignError, "unexpected_exit_2"):
            collect(self.out, self.trials, host, 3)
        self.assertNotIn(("restart",), host.events)

    def test_retry_requires_opt_in(self):
        host = SimulatedConsole([LOSS])
        with self.assertRaisesRegex(CampaignError, "video_lost"):
            collect(self.out, self.trials, host, 1)
        self.assertNotIn(("restart",), host.events)

    def test_host_timeout_does_not_wait_for_child_holding_pipes(self):
        host = Console(self.out.parent, self.out.parent)
        log = self.out.parent / "timeout.log"
        script = (
            "import subprocess, sys, time; "
            "subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(10)']); "
            "time.sleep(10)"
        )
        start = time.monotonic()
        with self.assertRaises(TimeoutExpired):
            host.command([sys.executable, "-c", script], timeout=0.3, log=log)
        self.assertLess(time.monotonic() - start, 5)
        self.assertIn("Host command timed out", log.read_text())

    def test_controller_block_records_status_and_stops_before_reset_probe(self):
        host = Console(self.out.parent, self.out.parent)
        results = iter([
            CompletedProcess([], 1, "", ""),
            CompletedProcess([], 1, "", ""),
            CompletedProcess([], 0, "ST state=running frame=2/600", ""),
        ])
        host.command = lambda argv, timeout: next(results)
        receipt = self.out.parent / "interlocks.json"
        with self.assertRaisesRegex(CampaignError, "controller"):
            host.require_idle(receipt)
        report = json.loads(receipt.read_text())
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["checks"][-1]["stdout"], "ST state=running frame=2/600")

    def test_ambiguous_controller_status_stops(self):
        host = Console(self.out.parent, self.out.parent)
        results = iter([
            CompletedProcess([], 1, "", ""),
            CompletedProcess([], 1, "", ""),
            CompletedProcess([], 0, "ST state=done\nST state=running", ""),
        ])
        host.command = lambda argv, timeout: next(results)
        with self.assertRaisesRegex(CampaignError, "controller"):
            host.require_idle(self.out.parent / "interlocks.json")
