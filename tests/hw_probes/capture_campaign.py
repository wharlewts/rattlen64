#!/usr/bin/env python3
"""Qualify warm console trials with bounded video recovery and immutable attempts."""

import argparse
from dataclasses import dataclass
import fcntl
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shlex
import signal
import subprocess
import sys
import time


RTSP = "rtsp://127.0.0.1:8554/stream"
LOCK = "/tmp/rattlen64-lab.lock"
WINDOWS = ("window-a.bin", "window-b.bin")


class CampaignError(RuntimeError):
    pass


@dataclass(frozen=True)
class Trial:
    label: str
    rom: Path
    cases: Path

    def fingerprint(self):
        return [sha256(path.read_bytes()).hexdigest() for path in (self.rom, self.cases)]


def video_lost(result, evidence):
    if result.returncode != 2:
        return False
    try:
        message = json.loads(result.stderr)
    except ValueError:
        return False
    if not isinstance(message, dict) or message.get("verdict") != "invalid":
        return False
    reason = message.get("reason")
    return (isinstance(reason, str)
            and reason.startswith("command ffmpeg failed (rc=")
            and "method DESCRIBE failed: 404Not Found" in reason
            and (evidence / "stage.json").is_file()
            and all(path.is_file() and path.stat().st_size == 24 * 1024
                    for path in (evidence / name for name in WINDOWS)))


def collect(root, trials, host, attempts):
    """Each attempt owns its logs. A qualified attempt must also seal."""
    fingerprints = {trial.label: trial.fingerprint() for trial in trials}
    root.mkdir(parents=True, exist_ok=False)
    host.require_idle(root / "interlocks.json", check_capture_owner=True)
    for trial in trials:
        expected = 1 if trial.rom.stem == "bad" else 0
        for number in range(1, attempts + 1):
            attempt = root / f"{trial.label}.attempt-{number}"
            attempt.mkdir()
            evidence = attempt / "evidence"
            status = "error"
            try:
                if not host.preflight(attempt):
                    status = "video_not_ready"
                else:
                    host.require_idle(attempt / "interlocks.json")
                    if trial.fingerprint() != fingerprints[trial.label]:
                        raise CampaignError(f"{trial.label}: input changed")
                    result = host.qualify(trial, evidence, root, attempt)
                    if result.returncode == expected:
                        host.seal(trial, evidence, attempt)
                        status = "sealed"
                    elif video_lost(result, evidence):
                        status = ("video_lost" if expected == 0 and host.verify_windows(evidence, attempt)
                                  else "video_loss_with_unverified_guest")
                    else:
                        status = f"unexpected_exit_{result.returncode}"
            finally:
                (attempt / "status.json").write_text(json.dumps({
                    "trial": trial.label, "attempt": number, "status": status,
                    "rom_sha256": fingerprints[trial.label][0],
                    "cases_sha256": fingerprints[trial.label][1],
                }, indent=2) + "\n")
                print(f"{attempt.name} {status}", flush=True)
            if status == "sealed":
                break
            if status not in ("video_not_ready", "video_lost") or number == attempts:
                raise CampaignError(f"{attempt}: {status}")
            host.restart()


def signal_group(process, code):
    try:
        os.killpg(process.pid, code)
    except ProcessLookupError:
        pass


class Console:
    def __init__(self, loader, n64):
        self.loader = loader
        self.n64 = n64
        self.host = n64 / "n64-lab/host/n64lab"
        self.stream = None
        self.stream_generation = 0

    def command(self, argv, timeout=100, log=None):
        with subprocess.Popen(argv, cwd=self.loader, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              errors="replace", start_new_session=True) as process:
            try:
                stdout, stderr = process.communicate(timeout=timeout)
            except (subprocess.TimeoutExpired, KeyboardInterrupt) as error:
                signal_group(process, signal.SIGKILL)
                process.wait(timeout=5)
                if log and isinstance(error, subprocess.TimeoutExpired):
                    log.write_bytes((error.stdout or b"") + (error.stderr or b"")
                                    + b"\nHost command timed out\n")
                raise
        if log:
            log.write_text(stdout + stderr)
        return subprocess.CompletedProcess(argv, process.returncode, stdout, stderr)

    def require_idle(self, receipt, *, check_capture_owner=False):
        checks = [
            ("cart-device", ["fuser", "/dev/ttyUSB0"], 1, None),
            ("cart-process", ["pgrep", "-x", "sc64deployer"], 1, None),
        ]
        if check_capture_owner:
            checks.extend([
                ("video-device", ["fuser", "/dev/video0"], 1, None),
                ("stream-process", ["pgrep", "-x", "mediamtx"], 1, None),
            ])
        checks.extend([
            ("controller", [sys.executable, self.host / "pad.py", "status"], 0, "state=done"),
            ("reset-line", [sys.executable, self.host / "reset.py", "probe"], 0,
             "verdict=idle-safe-to-drive"),
        ])
        evidence = {"pad_port": os.environ.get("PAD_PORT"), "checks": [], "status": "blocked"}
        try:
            for name, command, exit_code, token in checks:
                record = {"check": name}
                evidence["checks"].append(record)
                try:
                    result = self.command(command, timeout=10)
                except (OSError, subprocess.TimeoutExpired) as error:
                    record["error"] = str(error)
                    raise
                record.update(exit_code=result.returncode, stdout=result.stdout, stderr=result.stderr)
                replies = []
                if token:
                    prefix = token.partition("=")[0] + "="
                    replies = [word for word in result.stdout.split() if word.startswith(prefix)]
                if result.returncode != exit_code or (token and replies != [token]):
                    raise CampaignError(f"{name} did not confirm readiness. See {receipt}")
            evidence["status"] = "ready"
        finally:
            with receipt.open("x") as stream:
                json.dump(evidence, stream, indent=2)
                stream.write("\n")

    def preflight(self, attempt):
        if self.stream is None:
            self.stream_generation += 1
            with (attempt.parent / f"stream-{self.stream_generation}.log").open("x") as log:
                self.stream = subprocess.Popen([
                    self.n64 / "tools/n64-stream/mediamtx",
                    self.loader / "tools/autorun/stream.yml",
                ], cwd=self.loader, stdout=log, stderr=log, start_new_session=True)
        for poll in range(1, 5):
            if self.stream is None or self.stream.poll() is not None:
                return False
            try:
                result = self.command(
                    ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                     "-rtsp_transport", "tcp", "-i", RTSP, "-map", "0:v:0",
                     "-frames:v", "1", "-progress", "pipe:1", "-f", "null", "-"],
                    timeout=6, log=attempt / f"preflight-{poll}.log",
                )
            except subprocess.TimeoutExpired:
                continue
            if result.returncode == 0 and re.search(r"^frame=1\s*$", result.stdout, re.M):
                return True
            time.sleep(0.5)
        return False

    def qualify(self, trial, evidence, root, attempt):
        return self.command([
            sys.executable, "-B", self.loader / "tools/hw_diff/hw_qualify.py",
            "--mode", "qualify", "--authorize-hardware", "--confirm-active-test-finished",
            "--sc64-port", "/dev/ttyUSB0", "--sc64deployer", self.n64 / "tools/sc64deployer",
            "--rom", trial.rom, "--cases", trial.cases, "--boot-mode", "warm", "--memory", "8",
            "--repeats", "1", "--wait-seconds", "3",
            "--reset-cmd", shlex.join([sys.executable, str(self.host / "reset.py"), "go", "--no-verify"]),
            "--out", evidence, "--ledger", root / "ledger.json", "--state-file", root / "state.json",
        ], timeout=600, log=attempt / "qualify.log")

    def verify_windows(self, evidence, attempt):
        result = self.command([sys.executable, "-B", self.loader / "tools/hw_diff/n64p.py",
                               "inspect-dual", evidence / "manifest.json",
                               *(evidence / name for name in WINDOWS)],
                              log=attempt / "window-audit.log")
        return result.returncode == 0

    def seal(self, trial, evidence, attempt):
        result = self.command([sys.executable, "-B", self.loader / "tools/hw_diff/lab.py",
                               "seal", trial.rom, evidence], log=attempt / "seal.log")
        if result.returncode:
            raise CampaignError(f"{attempt}: sealing failed")

    def stop(self):
        if self.stream is not None:
            signal_group(self.stream, signal.SIGTERM)
            try:
                self.stream.wait(timeout=10)
            except subprocess.TimeoutExpired:
                signal_group(self.stream, signal.SIGKILL)
                self.stream.wait(timeout=5)
            finally:
                signal_group(self.stream, signal.SIGKILL)
                self.stream = None

    def restart(self):
        self.stop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--loader", type=Path, required=True)
    parser.add_argument("--n64", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--trial", nargs=3, action="append", required=True,
                        metavar=("LABEL", "ROM", "CASES"))
    parser.add_argument("--authorize-hardware", action="store_true")
    parser.add_argument("--confirm-active-test-finished", action="store_true")
    parser.add_argument("--retry-safe-trials", action="store_true",
                        help="allow a fresh warm boot after video loss for repeat-safe ROMs")
    options = parser.parse_args()
    if not (options.authorize_hardware and options.confirm_active_test_finished):
        parser.error("both hardware authorization flags are required")
    trials = [Trial(label, Path(rom).resolve(), Path(cases).resolve())
              for label, rom, cases in options.trial]
    labels = {trial.label for trial in trials}
    if len(labels) != len(trials) or any(not re.fullmatch(r"[A-Za-z0-9_-]+", x) for x in labels):
        parser.error("use unique trial labels containing letters, digits, hyphens, or underscores")
    if not os.environ.get("PAD_PORT"):
        candidates = list(Path("/dev/serial/by-id").glob("usb-Espressif*"))
        if len(candidates) != 1:
            parser.error("set PAD_PORT to the lab controller board serial device")
        os.environ["PAD_PORT"] = str(candidates[0])
    host = Console(options.loader.resolve(), options.n64.resolve())
    try:
        with open(LOCK, "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            root = options.out.resolve()
            try:
                collect(root, trials, host, 3 if options.retry_safe_trials else 1)
            finally:
                host.stop()
    except (CampaignError, OSError, subprocess.TimeoutExpired) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
