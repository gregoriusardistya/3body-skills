// Run: node --test tests/usage.test.mjs
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import { execFileSync, spawnSync } from 'node:child_process';
import { logPath, record, read, report, canonical, transcriptTokens, costUsd } from '../scripts/usage.mjs';

const ROOT = path.resolve(import.meta.dirname, '..');
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'usage-'));

test('log path: env wins, then 3BODY root marker, then home', () => {
  const d = tmp();
  assert.equal(logPath({ THREEBODY_USAGE_LOG: path.join(d, 'x.jsonl') }, d), path.join(d, 'x.jsonl'));
  fs.mkdirSync(path.join(d, 'state')); fs.writeFileSync(path.join(d, 'state', 'peta.json'), '{}');
  const deep = path.join(d, 'a', 'b'); fs.mkdirSync(deep, { recursive: true });
  assert.equal(logPath({}, deep), path.join(d, 'state', 'skill-usage.jsonl'));
});

test('report: counts invocations, outcomes, and flags undeclared writes as orphans', () => {
  const f = path.join(tmp(), 'u.jsonl');
  record(f, { type: 'skill', session: 's1', skill: '3body:3body-drafter' });
  record(f, { type: 'write', session: 's1', path: 'P:/p/out/sheet.pdf' });
  record(f, { type: 'write', session: 's1', path: 'P:/p/out/debug.png' });
  record(f, { type: 'outcome', session: 's1', skill: '3body-drafter', status: 'ok', outputs: ['P:/p/out/sheet.pdf'] });
  const r = report(read(f));
  assert.equal(r.skills['3body-drafter'].invocations, 1);
  assert.equal(r.skills['3body-drafter'].outcomes.ok, 1);
  assert.deepEqual(r.orphans, [{ session: 's1', path: 'P:/p/out/debug.png' }]);
  assert.deepEqual(r.open_sessions, []);
});

test('paths are canonical absolute, so relative and absolute spellings of one file match', () => {
  const d = tmp(); const f = path.join(d, 'u.jsonl');
  fs.writeFileSync(path.join(d, 'sheet.pdf'), 'x');
  record(f, { type: 'skill', session: 's5', skill: '3body-drafter' });
  record(f, { type: 'write', session: 's5', path: canonical('sheet.pdf', d) });
  record(f, { type: 'outcome', session: 's5', skill: '3body-drafter', status: 'ok', outputs: [canonical(path.join(d, 'sheet.pdf'), '/')] });
  const r = report(read(f));
  assert.deepEqual(r.orphans, []);
  assert.deepEqual(r.missing_outputs, []);
});

test('report: a declared output that does not exist is listed as missing', () => {
  const f = path.join(tmp(), 'u.jsonl');
  record(f, { type: 'skill', session: 's6', skill: '3body-peta' });
  record(f, { type: 'outcome', session: 's6', skill: '3body-peta', status: 'ok', outputs: ['Z:/nowhere/map.tif'] });
  assert.deepEqual(report(read(f)).missing_outputs, [{ session: 's6', path: 'Z:/nowhere/map.tif' }]);
});

test('report: a skill session without an outcome is open', () => {
  const f = path.join(tmp(), 'u.jsonl');
  record(f, { type: 'skill', session: 's2', skill: '3body-peta' });
  assert.deepEqual(report(read(f)).open_sessions, [{ session: 's2', skills: ['3body-peta'] }]);
});

test('hook never fails and records the skill name from stdin', () => {
  const f = path.join(tmp(), 'u.jsonl');
  const input = JSON.stringify({ session_id: 's3', cwd: 'P:/x', tool_name: 'Skill', tool_input: { skill: '3body:3body-peta', args: 'kontur' } });
  const r = spawnSync('node', [path.join(ROOT, 'hooks', 'track.mjs'), 'skill'], { input, env: { ...process.env, THREEBODY_USAGE_LOG: f } });
  assert.equal(r.status, 0);
  const bad = spawnSync('node', [path.join(ROOT, 'hooks', 'track.mjs'), 'skill'], { input: 'not json', env: { ...process.env, THREEBODY_USAGE_LOG: f } });
  assert.equal(bad.status, 0);
  const rows = read(f);
  assert.equal(rows.length, 1);
  assert.equal(rows[0].skill, '3body-peta');
});

test('CLI: --help exits 0; outcome validates status with exit 2', () => {
  const f = path.join(tmp(), 'u.jsonl'); const env = { ...process.env, THREEBODY_USAGE_LOG: f };
  const cli = path.join(ROOT, 'scripts', 'usage.mjs');
  assert.match(execFileSync('node', [cli, '--help'], { env }).toString(), /outcome/);
  assert.equal(spawnSync('node', [cli, 'outcome', '--skill', 'x', '--status', 'meh'], { env }).status, 2);
  const ok = spawnSync('node', [cli, 'outcome', '--skill', '3body-peta', '--status', 'ok', '--outputs', 'a.tif,b.svg', '--session', 's4'], { env });
  assert.equal(ok.status, 0);
  assert.deepEqual(read(f)[0].outputs, ['a.tif', 'b.svg'].map((o) => canonical(o)));
  const rep = JSON.parse(execFileSync('node', [cli, 'report'], { env }).toString());
  assert.equal(rep.skills['3body-peta'].outcomes.ok, 1);
});

// V0: cost per request. Transcript lines repeat one message once per content block: count each message id once.
const turn = (id, model, u) => JSON.stringify({ type: 'assistant', message: { id, model, usage: u } });
const U = { input_tokens: 10, cache_read_input_tokens: 1000, output_tokens: 100, cache_creation_input_tokens: 2000,
  cache_creation: { ephemeral_1h_input_tokens: 2000, ephemeral_5m_input_tokens: 0 } };

test('transcript tokens: summed per model, each message id counted once', () => {
  const f = path.join(tmp(), 't.jsonl');
  fs.writeFileSync(f, [turn('m1', 'claude-sonnet-5-5', U), turn('m1', 'claude-sonnet-5-5', U), turn('m2', 'claude-sonnet-5-5', U),
    JSON.stringify({ type: 'user', message: { content: 'x' } }), 'not json'].join('\n'));
  assert.deepEqual(transcriptTokens(f), { 'claude-sonnet-5-5': { input: 20, cache_write_1h: 4000, cache_write_5m: 0, cache_read: 2000, output: 200 } });
});

test('cost: USD from the price table; unknown model is reported, not guessed', () => {
  const prices = { 'claude-sonnet-5-5': { input: 2, output: 10, cache_read: 0.1, cache_write_5m: 2.5, cache_write_1h: 4 } };
  const t = { 'claude-sonnet-5-5': { input: 1e6, cache_write_1h: 1e6, cache_write_5m: 0, cache_read: 1e6, output: 1e6 }, 'x-model': { input: 5, output: 5 } };
  const c = costUsd(t, prices);
  assert.equal(c.usd, 2 + 4 + 0.1 + 10);
  assert.deepEqual(c.unpriced, ['x-model']);
});

test('report: per-session cost from the latest tokens event, flags sessions over budget', () => {
  const f = path.join(tmp(), 'u.jsonl');
  const big = { 'claude-opus-5-5': { input: 0, cache_write_1h: 0, cache_write_5m: 0, cache_read: 0, output: 300000 } };
  record(f, { type: 'tokens', session: 'a', models: { 'claude-opus-5-5': { input: 0, cache_write_1h: 0, cache_write_5m: 0, cache_read: 0, output: 1000 } } });
  record(f, { type: 'tokens', session: 'a', models: big });
  record(f, { type: 'tokens', session: 'b', models: { 'claude-opus-5-5': { input: 0, cache_write_1h: 0, cache_write_5m: 0, cache_read: 0, output: 1000 } } });
  const r = report(read(f), { budget: 5 });
  assert.equal(r.cost.sessions.a.usd, 6);
  assert.equal(r.cost.sessions.b.usd, 0.02);
  assert.deepEqual(r.cost.over_budget, ['a']);
  assert.equal(r.cost.total_usd, 6.02);
});

test('hook stop: records the transcript tokens of the session', () => {
  const d = tmp(); const f = path.join(d, 'u.jsonl'); const t = path.join(d, 't.jsonl');
  fs.writeFileSync(t, turn('m1', 'claude-haiku-5-5', U));
  const input = JSON.stringify({ session_id: 's9', cwd: d, transcript_path: t, hook_event_name: 'Stop' });
  const r = spawnSync('node', [path.join(ROOT, 'hooks', 'track.mjs'), 'stop'], { input, env: { ...process.env, THREEBODY_USAGE_LOG: f } });
  assert.equal(r.status, 0);
  assert.equal(read(f)[0].models['claude-haiku-5-5'].output, 100);
});

const hook = (kind, payload, log) => spawnSync('node', [path.join(ROOT, 'hooks', 'track.mjs'), kind],
  { input: typeof payload === 'string' ? payload : JSON.stringify(payload), env: { ...process.env, THREEBODY_USAGE_LOG: log }, encoding: 'utf8' });

test('hook tool: records every tool with ok flag, MCP included; failure hook and bad input exit 0', () => {
  const f = path.join(tmp(), 'u.jsonl');
  assert.equal(hook('tool', { session_id: 't1', tool_name: 'mcp__rhino__run_python', tool_response: { ok: 1 } }, f).status, 0);
  assert.equal(hook('tool', { session_id: 't1', tool_name: 'Bash', tool_response: { is_error: true } }, f).status, 0);
  assert.equal(hook('toolfail', { session_id: 't1', tool_name: 'Read', error: 'x' }, f).status, 0);
  assert.equal(hook('tool', 'not json', f).status, 0);
  const ev = read(f).map((e) => [e.type, e.tool, e.ok]);
  assert.deepEqual(ev, [['tool', 'mcp__rhino__run_python', true], ['tool', 'Bash', false], ['tool', 'Read', false]]);
});

test('report: per session calls by tool, error rate and USD; per skill tokens and USD', () => {
  const f = path.join(tmp(), 'u.jsonl');
  record(f, { type: 'skill', session: 'a', skill: '3body-render' });
  for (const [tool, ok] of [['Bash', true], ['Bash', false], ['Read', true], ['Read', true]]) record(f, { type: 'tool', session: 'a', tool, ok });
  record(f, { type: 'tokens', session: 'a', models: { 'claude-sonnet-5-5': { input: 1e6, output: 0, cache_read: 0, cache_write_5m: 0, cache_write_1h: 0 } } });
  const r = report(read(f));
  const s = r.cost.sessions.a;
  assert.deepEqual(s.calls, { Bash: 2, Read: 2 });
  assert.equal(s.total_calls, 4); assert.equal(s.error_rate, 0.25); assert.equal(s.usd, 2);
  assert.deepEqual([r.skills['3body-render'].tokens, r.skills['3body-render'].usd], [1e6, 2]);
});

test('report --skill 3body-render: renders block with medians, p90, pass rate, rounds and trend', () => {
  const f = path.join(tmp(), 'u.jsonl'); const day = 864e5;
  const ev = (ago, o) => fs.appendFileSync(f, JSON.stringify({ ts: new Date(Date.now() - ago * day).toISOString(), type: 'render', engine: 'rhino', view: 'v', model_sha256: 'm', ...o }) + '\n');
  ev(10, { seconds: 100, drift_px: 1, check: { ok: true } });          // previous period
  ev(3, { seconds: 10, drift_px: 4, check: { ok: false } });           // round 1 fails
  ev(2, { seconds: 20, drift_px: 2, check: { ok: true } });            // round 2 passes
  ev(1, { seconds: 30, drift_px: 0 });                                 // no check: ignored for pass rate
  const r = report(read(f), { since: 7, skill: '3body-render' }).renders;
  assert.deepEqual(r.count, { rhino: 3 });
  assert.equal(r.seconds.median, 20); assert.equal(r.seconds.p90, 30);
  assert.equal(r.check_pass_rate, 0.5); assert.equal(r.median_drift_px, 2);
  assert.equal(r.rounds_to_pass, 2);
  assert.deepEqual(r.trend, { previous_count: 1, median_seconds_change: -80, pass_rate_change: -0.5 });
  assert.equal(report(read(f), { since: 7 }).renders, undefined);
});
