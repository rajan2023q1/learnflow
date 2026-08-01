/**
 * Generate Jira-importable test cases from the Playwright specs.
 *
 *   node e2e/jira/generate-testcases.mjs
 *
 * Emits, next to this script:
 *   • learnflow-frontend-testcases.csv  — Jira CSV import (Issues → Import CSV)
 *   • learnflow-frontend-testcases.md   — human-readable review copy
 *
 * Each `test(...)` becomes one row: a readable summary, derived Given/When/Then
 * steps, labels, component, and a link back to the automating spec file:line.
 */
import { readFileSync, writeFileSync, readdirSync, statSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const specRoot = join(here, '..');
const repoFrontend = join(here, '..', '..');

// ---- collect spec files ----------------------------------------------------
function walk(dir) {
  return readdirSync(dir).flatMap((name) => {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) return walk(p);
    return p.endsWith('.spec.ts') ? [p] : [];
  });
}

// ---- tiny helpers ----------------------------------------------------------
const camel = (s) => s.replace(/([A-Z])/g, ' $1').replace(/^./, (c) => c.toLowerCase()).trim();

function fieldLabel(fn) {
  return (
    { email: 'Email address', password: 'Password', confirmPassword: 'Confirm password', newPassword: 'New password', confirmNewPassword: 'Confirm new password' }[
      fn
    ] || camel(fn)
  );
}

// Turn one statement into a readable step, or null to drop it.
function toStep(line) {
  const s = line.trim().replace(/;$/, '');

  let m;
  if ((m = s.match(/\.goto\(\s*['"]([^'"]+)['"]/)))
    return `Open \`${m[1]}\``;

  if (/installAuthMock\(\s*page\s*\)/.test(s)) return 'Given the auth API returns its default success responses';
  if ((m = s.match(/installAuthMock\(\s*page\s*,\s*\{\s*'?([\w/-]+)'?\s*:\s*\{\s*status:\s*(\d+)/)))
    return `Given \`POST /auth/${m[1]}\` returns HTTP ${m[2]}`;
  if (/installAuthMock\(\s*page\s*,\s*\{/.test(s)) return 'Given the auth API is stubbed for this case';
  if (/route\(.*abort/.test(s)) return 'Given the auth request fails at the network layer';

  if ((m = s.match(/ui\.(\w+)\(page\)\.fill\(\s*(?:strongPassword|['"]([^'"]*)['"])/)))
    return `Enter "${m[2] ?? '<strong password>'}" in the ${fieldLabel(m[1])} field`;

  if ((m = s.match(/getByRole\(\s*['"]button['"]\s*,\s*\{\s*name:\s*['"]([^'"]+)['"].*\.click\(\)/)))
    return `Click the "${m[1]}" button`;
  if ((m = s.match(/getByRole\(\s*['"]link['"]\s*,\s*\{\s*name:\s*['"]([^'"]+)['"].*\.click\(\)/)))
    return `Click the "${m[1]}" link`;
  if ((m = s.match(/getByText\(\s*['"]([^'"]+)['"]\)\.click\(\)/)))
    return `Click "${m[1]}"`;
  if ((m = s.match(/getByTestId\(\s*['"]([^'"]+)['"]\)\.click\(\)/)))
    return `Click element [${m[1]}]`;
  if (/dispatchEvent\(\s*['"]mousedown/.test(s)) return 'Press the button (mousedown)';

  if ((m = s.match(/toContainText\(\s*['"]([^'"]+)['"]/)))
    return `Then the message "${m[1]}" is shown`;
  if (s.includes('toBeVisible')) {
    if ((m = s.match(/getByRole\(\s*['"]heading['"]\s*,\s*\{\s*name:\s*['"]([^'"]+)['"]/)))
      return `Then the "${m[1]}" screen is shown`;
    if ((m = s.match(/getByText\(\s*['"]([^'"]+)['"]/))) return `Then "${m[1]}" is visible`;
    if ((m = s.match(/ui\.(\w+)\(page\)/))) return `Then the ${fieldLabel(m[1])} field is visible`;
    return 'Then the expected element is visible';
  }
  if (s.includes('toBeHidden')) {
    if ((m = s.match(/getByText\(\s*['"]([^'"]+)['"]/))) return `Then "${m[1]}" is no longer shown`;
    return 'Then the element is hidden';
  }
  if (s.includes('toBeChecked')) return s.includes('not.') ? 'Then the checkbox is unchecked' : 'Then the checkbox is checked';
  if ((m = s.match(/toHaveAttribute\(\s*['"]([^'"]+)['"]\s*,\s*['"]([^'"]+)['"]/)))
    return `Then its ${m[1]} attribute is "${m[2]}"`;
  if (/toHaveCount\(\s*0\s*\)/.test(s)) return 'Then no such element is present';
  if ((m = s.match(/count\(\s*['"]([\w/-]+)['"]\)\).*toBe\(\s*0\s*\)/)))
    return `Then no request is sent to \`/auth/${m[1]}\``;

  return null;
}

// ---- parse specs -----------------------------------------------------------
const cases = [];
for (const file of walk(specRoot).sort()) {
  const rel = relative(repoFrontend, file);
  const lines = readFileSync(file, 'utf8').split('\n');
  let describe = '';
  for (let i = 0; i < lines.length; i++) {
    const d = lines[i].match(/test\.describe\(\s*['"](.+?)['"]/);
    if (d) describe = d[1];
    const t = lines[i].match(/^\s*test\(\s*(['"])(.*?)\1\s*,/);
    if (!t) continue;
    const title = t[2];
    // collect body by brace balance
    let depth = 0,
      started = false,
      body = [];
    for (let j = i; j < lines.length; j++) {
      for (const ch of lines[j]) {
        if (ch === '{') {
          depth++;
          started = true;
        } else if (ch === '}') depth--;
      }
      if (j > i) body.push(lines[j]);
      if (started && depth === 0) break;
    }
    const steps = body.map(toStep).filter(Boolean);
    cases.push({ describe, title, file: rel, line: i + 1, steps });
  }
}

// ---- labels ----------------------------------------------------------------
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/(^-|-$)/g, '');
function labelsFor(c) {
  const set = new Set(['playwright', 'e2e', 'frontend', 'uc1-auth', `screen-${slug(c.describe).replace(/-screen$/, '')}`]);
  return [...set];
}

// ---- CSV -------------------------------------------------------------------
const q = (v) => `"${String(v).replace(/"/g, '""')}"`;
const MAXL = Math.max(...cases.map((c) => labelsFor(c).length));
const header = ['Issue Type', 'Summary', 'Description', 'Component', 'Priority', ...Array(MAXL).fill('Labels')];
const rows = [header.map(q).join(',')];
for (const c of cases) {
  const desc = [
    `Automated UI test (Playwright).`,
    `Area: ${c.describe}`,
    `Automation: ${c.file}:${c.line}`,
    ``,
    `Steps:`,
    ...c.steps.map((s, i) => `${i + 1}. ${s}`),
  ].join('\n');
  const labels = labelsFor(c);
  const row = ['Test', `${c.describe} — ${c.title}`, desc, 'Frontend', 'Medium', ...labels, ...Array(MAXL - labels.length).fill('')];
  rows.push(row.map(q).join(','));
}
writeFileSync(join(here, 'learnflow-frontend-testcases.csv'), rows.join('\n') + '\n');

// ---- JSON (for API/MCP creation) ------------------------------------------
const json = cases.map((c) => ({
  summary: `${c.describe} — ${c.title}`,
  labels: labelsFor(c),
  description: [
    `**Automated UI test (Playwright).**`,
    ``,
    `- **Area:** ${c.describe}`,
    `- **Automation:** \`${c.file}:${c.line}\``,
    ``,
    `**Steps**`,
    ...c.steps.map((s, i) => `${i + 1}. ${s}`),
  ].join('\n'),
}));
writeFileSync(join(here, 'learnflow-frontend-testcases.json'), JSON.stringify(json, null, 2) + '\n');

// ---- Markdown --------------------------------------------------------------
const md = ['# LearnFlow frontend — UI test cases', '', `Generated from Playwright specs. ${cases.length} test cases.`, ''];
let cur = '';
for (const c of cases) {
  if (c.describe !== cur) {
    cur = c.describe;
    md.push(`## ${cur}`, '');
  }
  md.push(`### ${c.title}`);
  md.push(`- **Automation:** \`${c.file}:${c.line}\``);
  md.push(`- **Labels:** ${labelsFor(c).join(', ')}`);
  md.push(`- **Steps:**`);
  c.steps.forEach((s, i) => md.push(`  ${i + 1}. ${s}`));
  md.push('');
}
writeFileSync(join(here, 'learnflow-frontend-testcases.md'), md.join('\n') + '\n');

console.log(`Wrote ${cases.length} test cases:`);
console.log(`  ${relative(repoFrontend, join(here, 'learnflow-frontend-testcases.csv'))}`);
console.log(`  ${relative(repoFrontend, join(here, 'learnflow-frontend-testcases.md'))}`);
