import copy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('reconcile', ROOT / 'scripts/reconcile_estimate.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class EstimateTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / 'tests/fixtures/basic.json').read_text())

    def test_known_costs_small_coefficient_and_input_immutability(self):
        before = copy.deepcopy(self.data)
        r = module.reconcile(self.data)
        self.assertEqual(r['direct'], '1430.00000')
        self.assertEqual(r['categories']['labor'], '80.00000')
        self.assertEqual(r['rentals'][0]['cost'], '300')
        self.assertEqual(r['total'], '1651.650000000')
        self.assertEqual(self.data, before)

    def test_price_change_preserves_coefficients(self):
        self.data['resources'][0]['price'] = '200'
        r = module.reconcile(self.data)
        self.assertEqual(r['items'][0]['cost'], '2180.00000')
        self.assertEqual(self.data['analyses'][0]['lines'][0]['coefficient'], '1.05')

    def test_analysis_version_can_change(self):
        self.data['analyses'][0]['source_ref'] = 'fixture/new-version'
        self.data['analyses'][0]['lines'][0]['coefficient'] = '1.10'
        self.assertEqual(module.reconcile(self.data)['items'][0]['cost'], '1180.00000')

    def test_incompatible_output_unit_is_rejected(self):
        self.data['items'][0]['unit'] = 'kg'
        with self.assertRaises(ValueError): module.reconcile(self.data)

    def test_resource_unit_requires_explicit_normalization(self):
        self.data['analyses'][0]['lines'][0]['unit'] = 'batang'
        with self.assertRaises(ValueError): module.reconcile(self.data)

    def test_embedded_markup_cannot_be_added_globally(self):
        self.data['resources'][0]['included_additions'] = ['overhead']
        with self.assertRaises(ValueError): module.reconcile(self.data)

    def test_unknown_inclusions_are_not_assumed_empty(self):
        del self.data['analyses'][0]['included_additions']
        with self.assertRaises(ValueError): module.reconcile(self.data)

    def test_duplicate_and_forward_basis_rejected(self):
        for basis in [['direct', 'direct'], ['PROFIT']]:
            self.data['adjustments'][0]['basis'] = basis
            with self.assertRaises(ValueError): module.reconcile(self.data)

    def test_missing_nonfinite_negative_and_boolean_values(self):
        for bad in [None, '', 'NaN', 'Infinity', '-1', True]:
            self.data['items'][0]['quantity'] = bad
            with self.assertRaises(ValueError): module.reconcile(self.data)

    def test_zero_is_explicitly_allowed(self):
        self.data['items'][0]['quantity'] = '0'
        self.assertEqual(module.reconcile(self.data)['direct'], '300.00000')

    def test_no_existing_rab_or_adjustments_required(self):
        self.data.pop('adjustments'); self.data.pop('rentals')
        self.assertEqual(module.reconcile(self.data)['total'], '1130.00000')

    def test_duplicate_and_unknown_ids_rejected(self):
        self.data['resources'].append(copy.deepcopy(self.data['resources'][0]))
        with self.assertRaises(ValueError): module.reconcile(self.data)
        self.data['resources'].pop()
        self.data['items'][0]['analysis_id'] = 'missing'
        with self.assertRaises(ValueError): module.reconcile(self.data)

    def test_rental_duration_unit_mismatch_rejected(self):
        self.data['rentals'][0]['duration_unit'] = 'month'
        with self.assertRaises(ValueError): module.reconcile(self.data)


if __name__ == '__main__':
    unittest.main()
