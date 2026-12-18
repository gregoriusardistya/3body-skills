"""Decision checks for alternative QS scenarios."""
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from compare_options import compare


class Options(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'tests/fixtures/options.json').read_text())
        self.b = self.data['options'][1]

    def test_parallel_and_serial(self):
        result = compare(self.data)
        a, b = result['options']
        self.assertEqual((a['days'], b['days'], b['peak']), (66, 56, 18))
        self.assertEqual(b['activities']['deck']['start'], 35)
        self.assertEqual(b['peak_days'], [[35, 37]])
        self.assertEqual(b['direct'], '99.250')
        self.assertEqual(b['delta_direct'], '-0.750')
        self.assertTrue(b['within_target'])
        self.b['activities'][2]['after'] = ['deck']
        serial = compare(self.data)['options'][1]
        self.assertEqual((serial['days'], serial['peak']), (59, 16))

    def test_crew_and_price_switch(self):
        self.b['activities'][0]['days'] = 36
        self.b['activities'][1]['crew'] = 10
        self.b['activities'][2]['crew'] = 4
        self.b['activities'][3]['crew'] = 4
        self.b['activities'][4]['crew'] = 11
        self.b['activities'][6]['crew'] = 10
        self.b['costs'][1]['quantity'] = 32
        self.b['costs'][2]['quantity'] = 28
        b = compare(self.data)['options'][1]
        self.assertEqual((b['days'], b['peak'], b['peak_days']), (60, 14, [[37, 39]]))
        self.assertEqual(b['delta_direct'], '0.750')
        self.b['activities'][2]['after'] = ['deck']
        b = compare(self.data)['options'][1]
        self.assertEqual(b['days'], 63)
        self.assertFalse(b['within_target'])

    def test_invalid(self):
        for field, value in [('crew', 0), ('crew', True), ('oh', '-2'),
                             ('oh', 'NaN'), ('after', ['bad']), ('after', ['deck']),
                             ('days', 1), ('coefficient', 3)]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.setUp()
                self.b['activities'][1][field] = value
                compare(self.data)

    def test_scope_and_cost_controls(self):
        for field, value in [('scope', 'different'), ('currency', 'USD'),
                             ('costs', []), ('activities', []), ('source_ref', '')]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.setUp()
                self.b[field] = value
                compare(self.data)
        self.setUp()
        self.b['costs'].append(self.b['costs'][0])
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_unsurveyed_access_blocks_recommendation(self):
        self.b['checks']['access'] = 'unknown'
        self.assertEqual(compare(self.data)['options'][1]['status'], 'conditional')
        self.b['checks']['access'] = 'fail'
        self.assertEqual(compare(self.data)['options'][1]['status'], 'blocked')

    def test_precision_wait_and_conflict(self):
        self.b['activities'][1]['oh'] = '36.00001'
        b = compare(self.data)['options'][1]
        self.assertEqual(b['days'], 57)
        self.assertEqual(b['activities']['wait']['crew'], 0)
        self.b['activities'][1]['exclusive'] = 'transfer'
        self.b['activities'][2]['exclusive'] = 'transfer'
        with self.assertRaisesRegex(ValueError, 'transfer'):
            compare(self.data)

    def test_care_inside_fixed_hold(self):
        wait = self.b['activities'][5]
        wait.update(crew=2, fixed_oh='2.5')
        b = compare(self.data)['options'][1]
        self.assertEqual(b['days'], 56)
        self.assertEqual(b['explicit_oh'], '94.0')
        wait['fixed_oh'] = 25
        with self.assertRaises(ValueError):
            compare(self.data)
