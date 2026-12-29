"""Published warm observations and synthetic corruptions of the transfer measurements."""
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import restore
import restore_transfer
from restore_transfer_score import COLUMNS, prefill_scores, read, transfer_scores


def observations(name):
    with (restore.TABLES / f'restore-{name}-observations.csv').open(newline='') as stream:
        return list(read(stream))


class TestTransferScore(unittest.TestCase):
    def setUp(self):
        self.rows = observations('transfer')

    def test_published(self):
        scores = transfer_scores(reversed(self.rows))
        expected = {'original': (18, 24, 18), 'short': (21, 21, 27),
                    'sample': (30, 30, 30), 'stall': (30, 30, 30)}
        self.assertEqual(scores.keys(), expected.keys())
        for model, (selected, aux, cause) in expected.items():
            score = scores[model]
            self.assertEqual(score['trials'], 30)
            self.assertEqual(score['selected_matches'], selected)
            self.assertEqual(score['field_matches'],
                             dict(aux=aux, cause=cause, epc1=30, epc2=30, compare=30))
            self.assertEqual(score['full_matches'], 0)
            self.assertEqual(score['full_hits'], [])

    def test_independent_fields_and_digest(self):
        row = self.rows[0]
        name, repeat = row['layout'], row['repeat']
        row['digest'] = restore_transfer.inventory()[name, 'sample']['records_sha256']
        for field in ('before', 'cause', 'epc1', 'epc2', 'compare'):
            altered = dict(row)
            altered[field] = f"{int(row[field], 16) ^ 1:08x}"
            score = transfer_scores([altered] + self.rows[1:])['sample']
            key = 'aux' if field == 'before' else field
            self.assertEqual(score['misses'], [[name, repeat, [key]]])
            self.assertEqual(score['selected_matches'], 29)
            self.assertEqual(score['full_matches'], 1)
            self.assertEqual(score['full_hits'], [[name, repeat]])

    def test_aux_source_and_swap(self):
        row = next(r for r in self.rows if r['layout'] == 'mt9' and r['repeat'] == '1')
        row['before2011'] = 'deadbeef'
        self.assertEqual(transfer_scores(self.rows)['sample']['selected_matches'], 30)
        row['before'], row['before2011'] = row['before2011'], row['before']
        misses = transfer_scores(self.rows)['sample']['misses']
        self.assertEqual(misses, [['mt9', '1', ['aux']]])

    def test_swapped_aux_between_layouts(self):
        a, b = (next(r for r in self.rows if r['layout'] == n and r['repeat'] == '2')
                for n in ('mt9', 'adjacent'))
        a['before'], b['before'] = b['before'], a['before']
        misses = transfer_scores(self.rows)['sample']['misses']
        self.assertEqual(misses, [['adjacent', '2', ['aux']], ['mt9', '2', ['aux']]])

    def test_invalid_trials(self):
        bad = [self.rows[1:], self.rows + self.rows[:1]]
        wrong = next(r for r in self.rows if r['layout'] != self.rows[0]['layout'])
        for edits in (dict(rom_sha256=wrong['rom_sha256']), dict(repeat='4'),
                      dict(layout='dmt9'), dict(digest='0'*63), dict(before='-1')):
            bad.append([dict(self.rows[0], **edits)] + self.rows[1:])
        for rows in bad:
            with self.assertRaises(ValueError):
                transfer_scores(rows)

    def test_schema(self):
        header = ','.join(COLUMNS)
        for text in (header + ',before\n', header.replace('before,', 'before2011,') + '\n',
                     header + '\nmt9\n', header + '\n' + ',' * len(COLUMNS) + '\n'):
            with self.assertRaises(ValueError):
                list(read(StringIO(text)))

    def test_frozen_inputs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for src in ('restore-transfer.csv', 'restore-transfer-silent.csv', 'restore-fill.csv'):
                data = (restore.TABLES/src).read_bytes()
                (root/src).write_bytes(data)
            filled = observations('filled')
            for filename in root.iterdir():
                data = filename.read_bytes()
                filename.write_bytes(data + b'\n')
                with patch.object(restore, 'TABLES', root), self.assertRaisesRegex(ValueError, 'frozen'):
                    if filename.name == 'restore-fill.csv':
                        prefill_scores(filled)
                    else:
                        transfer_scores(self.rows)
                filename.write_bytes(data)

    def test_prefill_split(self):
        rows = observations('filled')
        score = prefill_scores(rows)
        self.assertEqual(score['held'], dict(trials=18, matches=18, misses=[]))
        expected = [['g10-first', r, dict(counts=False, ip7=True, match=False)] for r in '123']
        self.assertEqual(score['calibration'], dict(trials=48, matches=45, misses=expected))
        row = next(r for r in rows if r['layout'] == 'g11-dummy')
        row['before2011'] = '00000000'
        changed = prefill_scores(rows)
        self.assertEqual(changed['held']['matches'], 17)
        self.assertEqual(changed['calibration'], score['calibration'])
