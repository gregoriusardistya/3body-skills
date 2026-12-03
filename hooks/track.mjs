// Plugin hook: logs Skill calls and file writes to the usage log. Never blocks the session: always exit 0.
import { logPath, record, skillName, canonical, transcriptTokens } from '../scripts/usage.mjs';

const kind = process.argv[2];
let raw = '';
process.stdin.on('data', (c) => (raw += c));
process.stdin.on('end', () => {
  try {
    const h = JSON.parse(raw);
    const file = logPath(process.env, h.cwd || process.cwd());
    const base = { session: h.session_id, cwd: h.cwd };
    if (kind === 'skill' && h.tool_input?.skill) {
      record(file, { type: 'skill', ...base, skill: skillName(h.tool_input.skill), args: String(h.tool_input.args ?? '').slice(0, 200) });
    } else if (kind === 'write') {
      const p = h.tool_input?.file_path ?? h.tool_input?.notebook_path;
      if (p) record(file, { type: 'write', ...base, path: canonical(p, h.cwd || process.cwd()) });
    } else if ((kind === 'tool' || kind === 'toolfail') && h.tool_name) {
      const r = h.tool_response, bad = kind === 'toolfail' || r?.is_error === true || Boolean(r?.error);
      record(file, { type: 'tool', session: h.session_id, tool: h.tool_name, ok: !bad });
    } else if (kind === 'stop' && h.transcript_path) {
      record(file, { type: 'tokens', session: h.session_id, models: transcriptTokens(h.transcript_path) });
    }
  } catch { /* tracking must never break the session */ }
  process.exit(0);
});
