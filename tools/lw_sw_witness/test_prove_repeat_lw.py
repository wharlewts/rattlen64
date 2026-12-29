"""Audit the Repeat overlay separately from its proof replay."""
from hashlib import sha256
import json
from pathlib import Path
import re
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from prove_repeat_lw import BASE, FAULTS, HERE, OVERLAY, PATCHED, prove


def check_overlay(text):
    """Permit only extra postconditions and ghost imports in Rattle files."""
    sections = re.split(r'^--- a/crates/n64/', text, flags=re.M)
    if sections[0] or len(sections) != 5:
        raise ValueError('unexpected file set')
    paths = set()
    for section in sections[1:]:
        path, target, *lines = section.splitlines()
        if target != '+++ b/crates/n64/' + path:
            raise ValueError('unexpected output')
        paths.add(path)
        removed = [line[1:] for line in lines if line.startswith('-')]
        added = [line[1:] for line in lines if line.startswith('+')]
        if path == 'src/lib.rt':
            # The last step postcondition shares a line with the original.
            original = '        ensures { step_fetch_miss_data_replacements self.old self.new }'
            if removed != [original] or not added[-1].startswith(original + ' ensures '):
                raise ValueError('old step contract altered')
            added[-1] = added[-1][len(original):]
        elif removed:
            raise ValueError('deleted source')
        if path.endswith('.rt'):
            valid = r'ghost \{ from Rattle\.rattlen64_n64\.specs use [a-z_, ]+ \};| +ensures \{ [^{};]+ \}'
            if len(added) != 5 or not all(re.fullmatch(valid, line) for line in added):
                raise ValueError('unexpected executable or contract change')
        elif re.search(r'\b(axiom|sorry|admit|unsafe|postulate)\b', '\n'.join(added)):
            raise ValueError('unexpected proof assumption')
    if paths != {'specs/Lib.antt', 'proofs/Lib.antt', 'src/lib.rt', 'src/mem.rt'}:
        raise ValueError('wrong paths')


class RepeatOverlay(unittest.TestCase):
    def test_contract_only(self):
        raw = (HERE / 'repeat-step.patch').read_bytes()
        self.assertEqual(sha256(raw).hexdigest(), OVERLAY)
        text = raw.decode()
        check_overlay(text)
        for old, new in [
            ('+    ensures', '+    requires'),
            ('+    ensures', '+    return;\n+    ensures'),
            ('+    ensures', '+    ensures { true } return; ensures'),
            ('+unfoldable pub', '+axiom pub'),
            ('+        ensures { step_fetch_miss_data', '+        ensures { step_other_data'),
            ('+++ b/crates/n64/src/mem.rt', '+++ b/crates/n64/src/other.rt'),
        ]:
            with self.subTest(edit=new), self.assertRaises(ValueError):
                check_overlay(text.replace(old, new, 1))

    def test_recorded_proofs(self):
        report = json.loads((HERE / 'repeat-lw-proofs.json').read_bytes())
        self.assertEqual(set(report), {'base', 'overlay', 'tree', 'baseline', 'faults'})
        self.assertEqual((report['base'], report['overlay'], report['tree']), (BASE, OVERLAY, PATCHED))
        self.assertEqual(report['baseline'], {'before-n64': 'proved', 'n64': 'proved', 'cache': 'proved'})
        rows = report['faults']
        self.assertEqual(set(rows), {'before-bypass-mi', *FAULTS})
        self.assertEqual(rows['before-bypass-mi'], 'proved')
        edits = json.dumps(FAULTS, sort_keys=True, separators=(',', ':')).encode()
        self.assertEqual(sha256(edits).hexdigest(), '737620daa8e911f030f03c74173bb8cce596f9b2cd1c8d4b52704bd5b7a1e4ba')
        locations = {
            'bypass-mi': 1623, 'first-half': 199, 'count-as-length': 209,
            'no-row-wrap': 199, 'sticky-arm': 209, 'erase-count': 209, 'erase-ebus': 209,
            'consume-clean': 184, 'consume-hit': 'dcache-dcache_ensure_line_vi_mi',
        }
        for name, (path, _, _, _) in FAULTS.items():
            self.assertEqual(rows[name], dict(owner=path.split('/')[0], failed=[locations[name]], limits=[]))

    def test_bypass_diagnostic_changes(self):
        file, old, new, _ = FAULTS['bypass-mi']
        ok = CompletedProcess([], 0, '  Proved `rattlen64_n64` (55 steps, 50.0s)\n')
        fail = CompletedProcess([], 101, 'error: cannot proceed — `grind` found no proof.\n'
                                '  --> proofs/Lib.antt:1623:3\n'
                                'error: the theorem of `rattlen64_n64` failed, so nothing is proved\n')
        with TemporaryDirectory() as d, patch('prove_repeat_lw.subprocess.run') as invoke:
            logs, src = Path(d), Path(d) / 'src'
            (src / file).parent.mkdir(parents=True)
            (src / file).write_text(old)
            def check(*args, **kwargs):
                self.assertEqual((kwargs['cwd'].parent / file).read_text(), new)
                return result
            invoke.side_effect = check
            for result, label in [(ok, 'before-bypass-mi'), (fail, 'bypass-mi')]:
                row = prove(src, label, 2, logs)
                self.assertEqual(row, 'proved' if result is ok else dict(owner='n64', failed=[1623], limits=[]))
                with self.assertRaises(ValueError):
                    prove(src, 'bypass-mi' if result is ok else 'before-bypass-mi', 2, logs)
            self.assertEqual((src / file).read_text(), old)


if __name__ == '__main__':
    unittest.main()
