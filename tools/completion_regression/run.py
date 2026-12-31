"""Run reviewed offline completion tests in separate interpreters per tool."""
from importlib.util import module_from_spec, spec_from_file_location
import os
from pathlib import Path
import subprocess
import sys
import unittest

# Names omit test_ and .py. Require review before discovering a new module
# in a directory that can also contain tests with external prerequisites.
OFFLINE = {
    "completion_regression": "run",
    "boot_trace": "boot_trace",
    "capacity_review": "capacity_review corroborate",
    "commercial_inputs": "inputs",
    "commercial_report": "report",
    "commercial_sweep": "sweep",
    "late_progress": "late",
    "reference_review": "packet",
    "renderer_diff": "draws hidden_oracle hidden_score sampling seeded transfers upstream_fill",
    "replay_library": "validate",
    "restore_compat": "check",
    "rom_runner": "stalls",
    "save_experiment": "controls receipt review",
    "save_trace": "trace",
    "sp_progress": "progress",
}
OPTIONAL = {
    "late_progress": "observer receipt",
    "rom_runner": "capture c1",
    "list_trace": "list_trace",
    "startup_order": "order",
    "wait_trace": "wait_trace",
}
if sys.version_info >= (3, 11):  # vi_oracle uses hashlib.file_digest
    OFFLINE["renderer_diff"] += " vi_oracle"
else:
    OPTIONAL["renderer_diff"] = "vi_oracle"

# These two modules also contain offline checks. Never execute the named
# class or method, even if a caller exports the required runner variables.
EXCLUDE = {
    "boot_trace": "test_boot_trace.BootTrace",
    "save_trace": "test_trace.SaveTrace.test_doubleword_mixed_domain_rejected",
}


def cases(suite):
    for test in suite:
        if isinstance(test, unittest.TestSuite):
            yield from cases(test)
        else:
            yield test


def run(tool):
    folder = Path("tools") / tool
    names = OFFLINE[tool].split()
    expected = {f"test_{name}.py" for name in names + OPTIONAL.get(tool, "").split()}
    drift = expected ^ {p.name for p in folder.glob("test*.py")}
    if drift or not names:
        sys.exit(f"{folder} test inventory differs: {sorted(drift)}")

    sys.path[:0] = [str(folder.resolve()), str(Path.cwd())]
    selected = unittest.TestSuite()
    excluded = EXCLUDE.get(tool)
    found = False
    for name in names:
        # A same-named package takes precedence over a bare file import.
        spec = spec_from_file_location(f"test_{name}", folder / f"test_{name}.py")
        module = module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
        suite = unittest.TestLoader().loadTestsFromModule(module)
        count = selected.countTestCases()
        for test in cases(suite):
            if excluded and (test.id() == excluded or test.id().startswith(excluded + ".")):
                found = True
            else:
                selected.addTest(test)
        if selected.countTestCases() == count:
            sys.exit(f"{folder}/test_{name}.py has no tests selected")
    if excluded and not found:
        sys.exit(f"stale exclusion: {excluded}")
    expected_count = selected.countTestCases()
    result = unittest.TextTestRunner().run(selected)
    return result.wasSuccessful() and not result.skipped and result.testsRun == expected_count


def main():
    print("Outside offline coverage (see docs/completion-regression.md):", flush=True)
    for tool, names in OPTIONAL.items():
        print(f"  {tool}: " + ", ".join("test_" + n for n in names.split()))
    for tool, name in EXCLUDE.items():
        print(f"  {tool}: {name}")
    env = {key: os.environ[key] for key in ("PATH", "TMPDIR", "LANG") if key in os.environ}
    for tool in OFFLINE:
        print(f"=== tools/{tool} ===", flush=True)
        proc = subprocess.run([sys.executable, "-IBS", __file__, tool], env=env)
        if proc.returncode:
            sys.exit(f"offline checks failed for {tool}")
    print(f"Offline checks passed for {len(OFFLINE)} tools. Release gates remain separate.")


if __name__ == "__main__":
    if len(sys.argv) == 1:
        main()
    else:
        try:
            passed = run(sys.argv[1])
        except SystemExit as error:
            if error.code is None or error.code == 0:
                sys.exit(f"{sys.argv[1]} exited before completing its tests")
            raise
        sys.exit(0 if passed else 1)
