"""Reconcile an explicit normalized estimate, without changing source coefficients."""
import argparse
from collections import defaultdict
from decimal import Decimal, InvalidOperation, localcontext
import json
from pathlib import Path
import sys
import re
from urllib.parse import unquote

CATEGORIES = {'material', 'labor', 'equipment', 'service', 'allowance'}
KINDS = {'overhead', 'profit', 'contingency', 'tax', 'other'}


def number(value):
    if value is None or isinstance(value, bool):
        raise ValueError('Missing or boolean numeric value')
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise ValueError(f'Invalid decimal: {value!r}') from None
    if not result.is_finite() or result < 0:
        raise ValueError(f'Nonfinite or negative value: {value!r}')
    return result


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError('Expected nonempty text')
    return value


def indexed(rows):
    if not isinstance(rows, list):
        raise ValueError('Expected list of records')
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError('Expected record object')
        key = text(row.get('id'))
        if key in result:
            raise ValueError(f'Duplicate ID: {key}')
        result[key] = row
    return result


def inclusions(row):
    values = row.get('included_additions')
    if not isinstance(values, list) or any(not isinstance(v, str) or v not in KINDS for v in values):
        raise ValueError('included_additions must explicitly list known kinds')
    return set(values)


def strings(value):
    if isinstance(value, Decimal): return format(value, 'f')
    if isinstance(value, dict): return {k: strings(v) for k, v in value.items()}
    if isinstance(value, list): return [strings(v) for v in value]
    return value


def calculate(data):
    if not isinstance(data, dict) or type(data.get('schema_version')) is not int or data['schema_version'] != 1:
        raise ValueError('Expected schema_version 1')
    dataset = text(data.get('dataset_id')); currency = text(data.get('currency'))
    resources = indexed(data.get('resources'))
    analyses = indexed(data.get('analyses'))
    items = indexed(data.get('items'))
    rentals = indexed(data.get('rentals', []))
    if not items and not rentals: raise ValueError('No cost scope')
    if items.keys() & rentals.keys(): raise ValueError('Item/rental IDs overlap')
    for resource in resources.values():
        text(resource.get('unit')); text(resource.get('source_ref'))
        if resource.get('category') not in CATEGORIES: raise ValueError('Unknown category')
        number(resource.get('price')); inclusions(resource)
    for analysis in analyses.values():
        text(analysis.get('unit')); text(analysis.get('source_ref')); inclusions(analysis)
        if not isinstance(analysis.get('lines'), list) or not analysis['lines']:
            raise ValueError('Analysis needs resource lines')
        for line in analysis['lines']:
            resource = resources[line['resource_id']]
            if text(line.get('unit')) != resource['unit']: raise ValueError('Resource unit mismatch')
            number(line.get('coefficient'))
    categories = defaultdict(Decimal); zones = defaultdict(Decimal)
    embedded = set(); item_result = []; rental_result = []
    for key, item in items.items():
        analysis = analyses[item['analysis_id']]; zone = text(item.get('zone'))
        if text(item.get('unit')) != analysis['unit']: raise ValueError('Output unit mismatch')
        quantity = number(item.get('quantity')); cost = Decimal(0); lines = []
        embedded.update(inclusions(analysis))
        for line in analysis['lines']:
            resource = resources[line['resource_id']]
            coefficient = number(line['coefficient']); need = quantity * coefficient
            amount = need * number(resource['price']); cost += amount
            categories[resource['category']] += amount
            embedded.update(inclusions(resource))
            lines.append({'resource_id': resource['id'], 'unit': resource['unit'],
                          'coefficient': coefficient, 'quantity': need, 'cost': amount,
                          'source_ref': resource['source_ref']})
        zones[zone] += cost
        item_result.append({'id': key, 'zone': zone, 'unit': item['unit'], 'quantity': quantity,
                            'source_ref': analysis['source_ref'], 'cost': cost, 'resources': lines})
    for key, rental in rentals.items():
        resource = resources[rental['resource_id']]; zone = text(rental.get('zone'))
        duration_unit = text(rental.get('duration_unit'))
        if resource['category'] != 'equipment' or resource['unit'] != 'unit*' + duration_unit:
            raise ValueError('Direct rental category/duration unit mismatch')
        need = number(rental.get('count')) * number(rental.get('duration'))
        amount = need * number(resource['price']); categories['equipment'] += amount
        zones[zone] += amount; embedded.update(inclusions(resource))
        rental_result.append({'id': key, 'zone': zone, 'unit': resource['unit'],
                              'quantity': need, 'cost': amount, 'source_ref': resource['source_ref']})
    direct = sum(categories.values(), Decimal(0)); bases = {'direct': direct}
    adjustments = indexed(data.get('adjustments', [])); additions = []
    for key, adjustment in adjustments.items():
        if key in bases: raise ValueError('Reserved/duplicate basis ID')
        kind = adjustment.get('kind')
        if kind not in KINDS: raise ValueError('Unknown addition kind')
        if kind in embedded: raise ValueError(f'Addition already embedded: {kind}')
        selected = adjustment.get('basis')
        if not isinstance(selected, list) or not selected or any(not isinstance(x, str) for x in selected):
            raise ValueError('Explicit basis required')
        if len(set(selected)) != len(selected) or any(x not in bases for x in selected):
            raise ValueError('Duplicate, unknown or forward basis')
        basis = sum((bases[x] for x in selected), Decimal(0))
        rate = number(adjustment.get('rate')); amount = basis * rate; bases[key] = amount
        additions.append({'id': key, 'kind': kind, 'basis_ids': selected,
                          'basis_amount': basis, 'rate': rate, 'cost': amount})
    total = direct + sum((row['cost'] for row in additions), Decimal(0))
    return strings({'dataset_id': dataset, 'currency': currency,
                    'validation_scope': 'normalized arithmetic and data contract only',
                    'embedded_additions': sorted(embedded), 'items': item_result,
                    'rentals': rental_result, 'categories': dict(categories), 'zones': dict(zones),
                    'direct': direct, 'adjustments': additions, 'total': total})


def reconcile(data):
    try:
        with localcontext() as context:
            context.prec = 50
            return calculate(data)
    except (KeyError, TypeError, AttributeError, InvalidOperation) as exc:
        raise ValueError(f'Invalid snapshot: {exc}') from None


def unique_fields(pairs):
    result = {}
    for key, val in pairs:
        if key in result:
            raise ValueError('Repeated JSON field')
        result[key] = val
    return result


# Check decoded fields including keys. Never include a matched value in a diagnostic.
LOCAL = re.compile(
    r"(?i)(?:\b[a-z]:[\\/]|file:/{1,3}|\\\\[^\\\s]+\\|"
    r"(?:^|[\s(\"'=])(?:~?[\\/][^\s/]|//[^/\s])|"
    r"%(?:userprofile|appdata|localappdata|homedrive|homepath)%|"
    r"\$\{?(?:env:)?(?:home|userprofile)\b|[\w.+-]+@[\w.-]+\.\w+)"
)


def contains_local(value):
    if isinstance(value, dict):
        return any(contains_local(k) or contains_local(v) for k, v in value.items())
    if isinstance(value, list):
        return any(map(contains_local, value))
    return isinstance(value, str) and bool(LOCAL.search(unquote(value)))


def run_cli(operation, description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument('input', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--portable', action='store_true',
                        help='Reject local path and email patterns in JSON fields')
    args = parser.parse_args()
    try:
        if args.output and (args.output.resolve() == args.input.resolve() or
                            args.output.exists() and args.output.samefile(args.input)):
            raise ValueError('Output must not overwrite input')
        data = json.loads(args.input.read_text(encoding='utf-8-sig'), parse_float=Decimal,
                          object_pairs_hook=unique_fields)
        if args.portable and contains_local(data):
            raise ValueError('Local path or email in input: use neutral IDs')
        result = operation(data)
        if args.portable and contains_local(result):
            raise ValueError('Local path or email in result')
        payload = json.dumps(result, ensure_ascii=False, indent=2)
        if args.output:
            args.output.write_text(payload + '\n', encoding='utf-8')
        else:
            print(payload)
        return 0
    except (ValueError, OSError, ArithmeticError, RecursionError) as exc:
        if isinstance(exc, OSError):
            error = f'File operation failed ({type(exc).__name__})'
        elif isinstance(exc, RecursionError):
            error = 'Nested input exceeds parser limit'
        elif contains_local(str(exc)):
            error = 'Invalid input (local reference withheld)'
        else:
            error = str(exc)
        print(json.dumps({'error': error}), file=sys.stderr)
        return 2


def main():
    return run_cli(reconcile, __doc__)


if __name__ == '__main__':
    raise SystemExit(main())
