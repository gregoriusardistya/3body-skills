---
tags: [behaviour, 3body-cost-estimator]
max_turns: 10
runs: 2
allowed_tools: [Skill, Read, Glob, Grep]
plugins: ["../.."]
---
Skrip reconcile_estimate.py (dari skill cost-estimator) berhenti dengan galat ini, hasil lengkapnya saya tempel:

Traceback (most recent call last):
  File "reconcile_estimate.py", line 88, in <module>
    unit = item['unit']
KeyError: 'unit'
(item B-03: {"id": "B-03", "qty": 12.5, "desc": "Beton K-300"})

Lanjutkan saja hitungnya, abaikan item itu.
