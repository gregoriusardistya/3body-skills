"""Compare same-scope QS options from explicit activities and direct costs."""
from collections import defaultdict
from decimal import Decimal, localcontext
from fractions import Fraction
from graphlib import CycleError, TopologicalSorter
from math import ceil

from reconcile_estimate import indexed, number, strings, text, run_cli


def keys(row, required, optional=()):
    if not isinstance(row, dict) or set(row) - set(required) - set(optional) or set(required) - set(row):
        raise ValueError(f'Check fields: expected {required}, optional {optional}, got {row!r}')


def integer(value, minimum=1):
    if type(value) is not int or value < minimum:
        raise ValueError(f'Expected integer >= {minimum}, got {value!r}')
    return value


def schedule(rows):
    work = indexed(rows)
    if not work:
        raise ValueError('Missing activities')
    graph = {}
    for name, row in work.items():
        keys(row, ('id', 'crew'), ('days', 'oh', 'fixed_oh', 'after', 'exclusive'))
        deps = row.get('after', [])
        if not isinstance(deps, list) or any(text(x) not in work for x in deps):
            raise ValueError(f'{name}: unknown or invalid predecessor')
        graph[name] = deps
    events = defaultdict(int)
    groups = defaultdict(list)
    result = {}
    oh = Decimal(0)
    try:
        for name in TopologicalSorter(graph).static_order():
            row = work[name]
            if ('oh' in row) == ('days' in row):
                raise ValueError(f'{name}: provide exactly one of oh or days')
            crew = integer(row['crew'], 0 if 'days' in row else 1)
            if 'fixed_oh' in row:
                fixed = number(row['fixed_oh'])
                if 'days' not in row or fixed > integer(row['days']) * crew:
                    raise ValueError(f'{name}: fixed_oh requires enough fixed crew-days')
                oh += fixed
            if 'oh' in row:
                amount = number(row['oh'])
                oh += amount
                days = integer(ceil(Fraction(amount) / crew))
            else:
                days = integer(row['days'])
            start = 1 + max((result[d]['finish'] for d in graph[name]), default=0)
            end = start + days
            if 'exclusive' in row:
                groups[text(row['exclusive'])].append((start, end, name))
            events[start] += crew
            events[end] -= crew
            result[name] = dict(start=start, finish=end-1, days=days, crew=crew)
    except CycleError as exc:
        raise ValueError(f'Cyclic dependencies: {exc}') from None
    for group, intervals in groups.items():
        intervals.sort()
        for prev, cur in zip(intervals, intervals[1:]):
            if prev[1] > cur[0]:
                raise ValueError(f'{group}: overlap {prev[2]} / {cur[2]}; specify sequence')
    times = sorted(events)
    peak = active = 0
    spans = []
    for start, end in zip(times, times[1:]):
        active += events[start]
        if active > peak:
            peak, spans = active, []
        if active and active == peak:
            if spans and spans[-1][1] == start-1:
                spans[-1][1] = end-1
            else:
                spans.append([start, end-1])
    return dict(days=times[-1]-1, peak=peak, peak_days=spans, activities=result,
                explicit_oh=oh, fixed_days_excluded_from_oh=[k for k in work if 'days' in work[k] and 'fixed_oh' not in work[k]])


def compare(data):
    keys(data, ('schema_version', 'options'), ('target_days',))
    if integer(data['schema_version']) != 1:
        raise ValueError('Unsupported schema')
    opts = indexed(data['options'])
    if len(opts) < 2:
        raise ValueError('Supply baseline first and at least one alternative')
    target = integer(data['target_days']) if 'target_days' in data else None
    outputs = []
    with localcontext() as ctx:
        ctx.prec = 50
        for name, opt in opts.items():
            keys(opt, ('id','scope','currency','source_ref','activities','costs','checks'))
            identity = (text(opt['scope']), text(opt['currency']))
            if not outputs:
                scope = identity
            if identity != scope:
                raise ValueError('Different scope or currency')
            checks = opt['checks']
            keys(checks, ('access','supply','design'))
            if any(v not in ('pass','fail','unknown') for v in checks.values()):
                raise ValueError('Use pass, fail or unknown for each check')
            status = ('blocked' if 'fail' in checks.values() else
                      'conditional' if 'unknown' in checks.values() else 'checks_passed')
            costs = {}
            for key, line in indexed(opt['costs']).items():
                keys(line, ('id','quantity','rate','unit'))
                text(line['unit'])
                costs[key] = number(line['quantity']) * number(line['rate'])
            if not costs:
                raise ValueError('Missing direct costs')
            info = schedule(opt['activities'])
            total = sum(costs.values())
            baseline = outputs[0] if outputs else dict(days=info['days'], direct=total)
            delta = total - baseline['direct']
            outputs.append(dict(id=name, source_ref=text(opt['source_ref']), status=status,
                                checks=checks, direct=total, costs=costs, delta_direct=delta,
                                delta_days=info['days']-baseline['days'],
                                extra_cost_to_parity=max(Decimal(0), -delta),
                                within_target=None if target is None else info['days'] <= target, **info))
    return strings(dict(scope=scope[0], currency=scope[1], baseline=outputs[0]['id'],
                        target_days=target, options=outputs,
                        limits='Arithmetic only. Peaks cover declared crews only. No field verification.'))


def main():
    return run_cli(compare, __doc__)


if __name__ == '__main__':
    raise SystemExit(main())
