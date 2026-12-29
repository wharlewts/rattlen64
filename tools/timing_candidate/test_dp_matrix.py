"""Regression bounds for the complete historical matrix."""
import json
import unittest

import dp_matrix
from dp_score import ROOT, jobs, valid_hash


class Matrix(unittest.TestCase):
    def test_device_corrections(self):
        doc = json.loads((ROOT / 'matrix.json').read_bytes())
        device = json.loads((ROOT / 'device-matrix.json').read_bytes())
        self.assertEqual(set(device), {'overlap', 'wait'})
        for key, model in device.items():
            self.assertEqual(model['changes'], doc[key]['changes'])
            self.assertEqual(model['jobs'], 336)
            self.assertEqual(model['passed'], 256)
            self.assertEqual(len(set(model['runners'])), 2)
            self.assertTrue(all(map(valid_hash, model['runners'])))

    def test_frozen_matrix(self):
        doc = json.loads((ROOT / 'matrix.json').read_bytes())
        self.assertEqual(set(doc), {'mi', 'overlap', 'wait'})
        book = dp_matrix.log.ledger()
        for key, record in doc.items():
            self.assertEqual(record['jobs'], len(book))
            self.assertEqual(len(set(record['runners'])), 2)
            self.assertTrue(all(map(valid_hash, record['runners'])))
            self.assertEqual(record['passed'], 336 if key == 'mi' else 256)
            changes = record['changes']
            if key == 'mi':
                self.assertFalse(changes)
                continue
            self.assertEqual(len(changes), 31)
            changed = {k: v['changes'] for k, v in changes.items() if not v['identical_fields']}
            self.assertEqual(changed, {k: next(n for group, n in
                             [('progress', 12), ('earlyack', 38), ('terminal', 30)] if group in k)
                             for k in jobs() if 'flush' not in k})
            for job, row in changes.items():
                self.assertIn(job, book)
                self.assertTrue(valid_hash(row['sha256']))
                self.assertTrue(job.endswith('-pipeline'))
                self.assertEqual(row['rows'][0], row['rows'][1])
                if job not in changed:
                    self.assertEqual(row['changes'], 0)
                    self.assertNotEqual(row['steps'], [0, 0])
