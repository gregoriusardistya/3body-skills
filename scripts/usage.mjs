#!/usr/bin/env node
// Skill usage tracker for the 3BODY plugin: one JSONL event log, read for audits and the learning loop.
// Events: skill (hook, on every Skill call) · write (hook, on Write/Edit) · tool (hook, every tool call) · tokens (hook, Stop)
//         outcome (agent, at the end of a skill run) · render (skills/3body-render/scripts/metrics.py, one per image).
import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path'; import { fileURLToPath } from 'node:url';

const HELP = `usage.mjs — 3BODY skill usage tracker (JSON on stdout, exit 0 ok / 1 error / 2 invalid input)

  node scripts/usage.mjs outcome --skill <name> --status ok|partial|failed [--outputs a,b] [--note "..."] [--session <id>]
      Record how a skill run ended and which files are its deliverables. Every other file the session
      wrote is reported as an orphan, so declare every deliverable.
  node scripts/usage.mjs report [--since <days>] [--skill <name>] [--budget <usd, default 5>]
      Invocations, outcomes, tokens and USD per skill, open sessions (no outcome), orphan files, and per
      session: tokens, USD (scripts/prices.json), tool calls by tool and error rate; sessions over budget are flagged.
      With --skill 3body-render it adds a renders block: count per engine, median and p90 seconds, check pass
      rate, median drift, rounds to a passing render, and the change against the previous period (needs --since).
  node scripts/usage.mjs path
      Print the log file in use.

Log file: $THREEBODY_USAGE_LOG, else <3BODY root>/state/skill-usage.jsonl (root = first parent with
state/peta.json), else ~/.3body/skill-usage.jsonl.`;

export const STATUSES = ['ok', 'partial', 'failed'];
const norm = (p) => String(p).replace(/\\/g, '/').toLowerCase();
export const skillName = (s) => String(s || '').split(':').pop().trim();

// Absolute and symlink-free, so a relative, a short (8.3) and a long spelling of one file compare equal.
export function canonical(p, base = process.cwd()) {
  const abs = path.resolve(base, String(p));
  try { return fs.realpathSync.native(abs); } catch { return abs; }
}

export function logPath(env = process.env, cwd = process.cwd()) {
  if (env.THREEBODY_USAGE_LOG) return env.THREEBODY_USAGE_LOG;
  for (let d = path.resolve(cwd); ; d = path.dirname(d)) {
    if (fs.existsSync(path.join(d, 'state', 'peta.json'))) return path.join(d, 'state', 'skill-usage.jsonl');
    if (path.dirname(d) === d) break;
  }
  return path.join(os.homedir(), '.3body', 'skill-usage.jsonl');
}

export function record(file, event) {
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.appendFileSync(file, JSON.stringify({ ts: new Date().toISOString(), ...event }) + '\n');
}

export function read(file) {
  if (!fs.existsSync(file)) return [];
  return fs.readFileSync(file, 'utf8').split('\n').filter(Boolean).flatMap((l) => {
    try { return [JSON.parse(l)]; } catch { return []; }
  });
}

// Tokens per model in one Claude Code transcript. A message is written once per content block, so count each id once.
export function transcriptTokens(file) {
  const seen = new Set(), out = {};
  for (const l of fs.readFileSync(file, 'utf8').split('\n')) {
    let j; try { j = JSON.parse(l); } catch { continue; }
    const m = j?.message; if (j?.type !== 'assistant' || !m?.usage || !m.id || seen.has(m.id)) continue;
    seen.add(m.id); const u = m.usage, cc = u.cache_creation ?? {};
    const t = (out[m.model ?? 'unknown'] ??= { input: 0, cache_write_1h: 0, cache_write_5m: 0, cache_read: 0, output: 0 });
    const w1h = cc.ephemeral_1h_input_tokens ?? 0;
    t.input += u.input_tokens ?? 0; t.output += u.output_tokens ?? 0; t.cache_read += u.cache_read_input_tokens ?? 0;
    t.cache_write_1h += w1h; t.cache_write_5m += cc.ephemeral_5m_input_tokens ?? Math.max(0, (u.cache_creation_input_tokens ?? 0) - w1h);
  }
  return out;
}

export const PRICES = path.join(path.dirname(fileURLToPath(import.meta.url)), 'prices.json');
const round = (x) => Math.round(x * 1e4) / 1e4;

export function costUsd(models, prices = JSON.parse(fs.readFileSync(PRICES, 'utf8'))) {
  let usd = 0; const unpriced = [];
  for (const [model, t] of Object.entries(models)) {
    const p = prices[model]; if (!p) { unpriced.push(model); continue; }
    for (const k of ['input', 'output', 'cache_read', 'cache_write_5m', 'cache_write_1h']) usd += ((t[k] ?? 0) * (p[k] ?? 0)) / 1e6;
  }
  return { usd: round(usd), unpriced };
}

const pct = (a, p) => { const s = [...a].sort((x, y) => x - y); return s.length ? s[Math.max(0, Math.ceil(p * s.length) - 1)] : null; };
const med = (a) => { const s = [...a].sort((x, y) => x - y), m = s.length >> 1; return !s.length ? null : s.length % 2 ? s[m] : (s[m - 1] + s[m]) / 2; };
const checked = (rs) => rs.filter((r) => r.check);
const passRate = (rs) => { const c = checked(rs); return c.length ? round(c.filter((r) => r.check.ok).length / c.length) : null; };
const diff = (a, b) => (a === null || b === null ? null : round(a - b));

// Renders of one model and view, oldest first: rounds = renders up to and including the first passing check.
export function renderStats(rs, prev = []) {
  const count = {}, groups = {};
  for (const r of rs) { count[r.engine] = (count[r.engine] ?? 0) + 1; (groups[`${r.model_sha256 ?? r.spec_sha256}|${r.view}`] ??= []).push(r); }
  const rounds = Object.values(groups).flatMap((g) => { const i = checked(g).findIndex((r) => r.check.ok); return i < 0 ? [] : [i + 1]; });
  const sec = rs.map((r) => r.seconds).filter(Number.isFinite);
  return { count, seconds: { median: med(sec), p90: pct(sec, 0.9) }, check_pass_rate: passRate(rs),
    median_drift_px: med(rs.map((r) => r.drift_px).filter(Number.isFinite)), rounds_to_pass: med(rounds),
    trend: { previous_count: prev.length, median_seconds_change: diff(med(sec), med(prev.map((r) => r.seconds).filter(Number.isFinite))),
      pass_rate_change: diff(passRate(rs), passRate(prev)) } };
}

export function report(rows, { since, skill, budget = 5, prices } = {}) {
  const cut = since ? Date.now() - since * 864e5 : 0, ts = (r) => (r.ts ? Date.parse(r.ts) : Infinity);
  const old = rows.filter((r) => r.type === 'render' && ts(r) < cut && ts(r) >= cut - (Date.now() - cut));
  rows = rows.filter((r) => !r.ts || Date.parse(r.ts) >= cut);
  const skills = {}, sessions = {}, lastSession = {};
  const S = (n) => (skills[n] ??= { invocations: 0, outcomes: { ok: 0, partial: 0, failed: 0 }, last: null });
  const sess = (id) => (sessions[id] ??= { skills: new Set(), writes: [], outputs: new Set(), declared: new Set(), closed: false });
  for (const r of rows) {
    if (r.type === 'skill') {
      const n = skillName(r.skill); S(n).invocations++; S(n).last = r.ts ?? null;
      sess(r.session).skills.add(n); lastSession[n] = r.session;
    } else if (r.type === 'write') {
      if (sessions[r.session]) sess(r.session).writes.push(r.path);
    } else if (r.type === 'outcome') {
      const n = skillName(r.skill); S(n).outcomes[r.status] = (S(n).outcomes[r.status] ?? 0) + 1;
      const id = r.session ?? lastSession[n];
      if (id !== undefined) { const s = sess(id); s.closed = true; for (const o of r.outputs ?? []) { s.outputs.add(norm(o)); s.declared.add(o); } }
    }
  }
  const pick = (n) => !skill || n === skillName(skill);
  const orphans = [], open_sessions = [], missing_outputs = [];
  for (const [id, s] of Object.entries(sessions)) {
    if (![...s.skills].some(pick)) continue;
    if (!s.closed) { open_sessions.push({ session: id, skills: [...s.skills] }); continue; }
    for (const p of new Set(s.writes)) if (!s.outputs.has(norm(p))) orphans.push({ session: id, path: p });
    for (const o of s.declared) if (!fs.existsSync(o)) missing_outputs.push({ session: id, path: o });
  }
  const latest = {}; for (const r of rows) if (r.type === 'tokens') latest[r.session] = r.models; // Stop fires every turn: keep the last
  const cs = {}, calls = {}; let total = 0;
  for (const r of rows) if (r.type === 'tool') { const c = (calls[r.session] ??= { by: {}, n: 0, bad: 0 }); c.by[r.tool] = (c.by[r.tool] ?? 0) + 1; c.n++; c.bad += r.ok === false; }
  const sum = (m) => Object.values(m).reduce((a, t) => a + Object.values(t).reduce((x, y) => x + y, 0), 0);
  for (const id of new Set([...Object.keys(latest), ...Object.keys(calls)])) {
    const c = calls[id], m = latest[id] ?? {};
    cs[id] = { ...costUsd(m, prices), tokens: m, total_tokens: sum(m), ...(c && { calls: c.by, total_calls: c.n, error_rate: round(c.bad / c.n) }) };
    total += cs[id].usd;
  }
  for (const [id, s] of Object.entries(sessions)) for (const n of s.skills) if (cs[id]) { S(n).tokens = (S(n).tokens ?? 0) + cs[id].total_tokens; S(n).usd = round((S(n).usd ?? 0) + cs[id].usd); }
  const cost = { budget_usd: budget, total_usd: round(total), sessions: cs, over_budget: Object.keys(cs).filter((id) => cs[id].usd > budget) };
  const out = { log_events: rows.length, skills: Object.fromEntries(Object.entries(skills).filter(([n]) => pick(n))), open_sessions, orphans, missing_outputs, cost };
  if (skill && skillName(skill) === '3body-render') out.renders = renderStats(rows.filter((r) => r.type === 'render'), old);
  return out;
}

function args(argv) {
  const o = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i].startsWith('--')) { const k = argv[i].slice(2); o[k] = argv[i + 1] && !argv[i + 1].startsWith('--') ? argv[++i] : true; }
    else o._.push(argv[i]);
  }
  return o;
}

function main(argv) {
  const a = args(argv); const cmd = a._[0];
  if (!cmd || a.help || cmd === 'help') { console.log(HELP); return 0; }
  const file = logPath();
  if (cmd === 'path') { console.log(JSON.stringify({ log: file })); return 0; }
  if (cmd === 'outcome') {
    if (!a.skill || !STATUSES.includes(a.status)) {
      console.error(`outcome needs --skill <name> and --status ${STATUSES.join('|')}; got skill=${a.skill} status=${a.status}`); return 2;
    }
    const ev = { type: 'outcome', skill: skillName(a.skill), status: a.status,
      outputs: typeof a.outputs === 'string' ? a.outputs.split(',').map((s) => s.trim()).filter(Boolean).map((o) => canonical(o)) : [] };
    if (a.session) ev.session = a.session;
    if (typeof a.note === 'string') ev.note = a.note;
    record(file, ev); console.log(JSON.stringify({ recorded: ev, log: file })); return 0;
  }
  if (cmd === 'report') {
    const since = a.since ? Number(a.since) : undefined;
    if (a.since && !Number.isFinite(since)) { console.error('--since takes a number of days'); return 2; }
    const budget = a.budget ? Number(a.budget) : 5;
    if (!Number.isFinite(budget)) { console.error('--budget takes a number of USD'); return 2; }
    console.log(JSON.stringify(report(read(file), { since, skill: a.skill, budget }), null, 2)); return 0;
  }
  console.error(`unknown command "${cmd}"; run with --help`); return 2;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try { process.exitCode = main(process.argv.slice(2)); } catch (e) { console.error(e.message); process.exitCode = 1; }
}
