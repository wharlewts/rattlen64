import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from proof_jobs import ROOT, batch, inventory, run_job, scan_functions


class JobTests(unittest.TestCase):
    def test_array_return(self):
        source = 'pub fn octets() -> [u8; 4]\n    ensures { true }\n{ [0; 4] }'
        self.assertEqual([f['name'] for f in scan_functions(source)], ['octets'])

    def test_locations(self):
        for _, path, line, name, *_ in inventory(ROOT):
            self.assertIn('fn ' + name, (ROOT/path).read_text().splitlines()[line-1])

    def test_reject_jobs(self):
        for names, limit in [(['../'], 1), (['bus', 'bus'], 1), (['bus'], 0)]:
            with self.assertRaises(ValueError):
                batch(ROOT, ROOT, names, limit, 1, 5)

    def test_no_certification_or_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'result'
            self.assertFalse(batch(ROOT, out, [], 1, 1, 1)['release_certified'])
            with self.assertRaises(FileExistsError):
                batch(ROOT, out, [], 1, 1, 1)

    def test_diagnostics(self):
        ok = '    Proved `rattlen64_bus` (5 steps, 1s)'
        cases = [(0, ok, 'candidate'), (0, '', 'failed'), (0, ok.replace('bus','bits'), 'failed'),
                 (1, ok, 'failed'), (0, 'error: failed\n'+ok, 'failed')]
        for code, message, expected in cases:
            def fake(cmd, stdout, env, **kwargs):
                stdout.write(message.encode())
                self.assertIn('--no-cache', cmd)
                self.assertFalse(Path(env['ANTT_CACHE_DIR']).exists())
                return subprocess.CompletedProcess(cmd, code)
            with tempfile.TemporaryDirectory() as tmp, patch('proof_jobs.subprocess.run', fake):
                self.assertEqual(run_job(ROOT, Path(tmp), 'bus', 10, 1)['status'], expected)

    def test_timeout(self):
        failure = subprocess.TimeoutExpired('cargo-rattle', 1)
        with tempfile.TemporaryDirectory() as tmp, patch('proof_jobs.subprocess.run', side_effect=failure):
            self.assertEqual(run_job(ROOT, Path(tmp), 'bus', 1, 1)['status'], 'timeout')
