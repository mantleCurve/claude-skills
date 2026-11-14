// Run: node --test skills/dpdp-website-checklist/scripts/
import test from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { scan, analyzeHtml } from './scan.mjs';
import { gate, validateReport } from './gate.mjs';

const here = dirname(fileURLToPath(import.meta.url));
const status = (r, id) => r.items.find(i => i.id === id)?.status;
const silent = () => {};

test('bad fixture: pre-ticked consent, implied consent, trackers and GET form are flagged', async () => {
  const r = await scan([join(here, 'fixtures', 'bad.html')]);
  assert.equal(validateReport(r), null);
  assert.equal(status(r, 'C1'), 'fail');
  assert.equal(status(r, 'C3'), 'warning');
  assert.equal(status(r, 'F1'), 'fail');
  assert.equal(status(r, 'C5'), 'warning');
  assert.equal(status(r, 'D4'), 'warning');
  assert.equal(status(r, 'D3'), 'warning');
  assert.equal(gate(r, silent), 1);
});

test('good fixture: notice, choices, rights, grievance, deletion and languages are found', async () => {
  const r = await scan([join(here, 'fixtures', 'good.html')]);
  assert.equal(validateReport(r), null);
  for (const id of ['C1', 'B3', 'B4', 'C5', 'D3', 'D4', 'D6']) assert.equal(status(r, id), 'pass', id);
  assert.equal(status(r, 'F1'), 'unmeasured');
  assert.equal(gate(r, silent), 0);
});

test('analyzeHtml finds personal fields and ignores hidden inputs', () => {
  const a = analyzeHtml('<form method="post"><input type="hidden" name="csrf"><input name="mobile"><input type="email" name="x"></form>', 'https://e.com/');
  assert.deepEqual(a.forms[0].fields, ['mobile', 'x']);
});

test('unrelated checked checkbox is not treated as consent', () => {
  const a = analyzeHtml('<form method="post"><label><input type="checkbox" name="size_large" checked> Large size</label><input name="email"></form>', 'https://e.com/');
  assert.deepEqual(a.forms[0].preChecked, []);
});

test('gate rejects malformed reports', () => {
  assert.equal(gate({ schemaVersion: 1 }, silent), 2);
  const base = { schemaVersion: 1, generatedAt: '2026-11-14T10:00:00Z', site: 's', scope: 's', disclaimer: 'd', unmeasured: [] };
  assert.match(validateReport({ ...base, items: [{ id: 'C1', title: 't', status: 'fail', phase: 'P3', basis: 'b', evidence: ['e'] }] }), /recommendation/);
  assert.match(validateReport({ ...base, items: [{ id: 'Z9', title: 't', status: 'pass', phase: 'P3', basis: 'b', evidence: 'e' }] }), /invalid id/);
  assert.match(validateReport({ ...base, items: [{ id: 'C1', title: 't', status: 'pass', phase: 'P3', basis: 'b', evidence: [] }] }), /evidence/);
  const dup = { id: 'C1', title: 't', status: 'pass', phase: 'P3', basis: 'b', evidence: 'e' };
  assert.match(validateReport({ ...base, items: [dup, dup] }), /duplicate/);
});
