#!/usr/bin/env node
// Validate a DPDP checklist report and fail on any `fail` item.
// Usage: node gate.mjs report.json   -> exit 0 (no fail), 1 (fail present), 2 (invalid report)
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const STATUSES = ['pass', 'warning', 'fail', 'not_applicable', 'unmeasured'];
const PHASES = ['P2', 'P3', 'GP'];
const nonempty = v => typeof v === 'string' && v.trim().length > 0;
const object = v => v !== null && typeof v === 'object' && !Array.isArray(v);
const evidence = v => nonempty(v) || (Array.isArray(v) && v.length > 0 && v.every(nonempty));

export function validateReport(r) {
  if (!object(r)) return 'report must be an object';
  if (r.schemaVersion !== 1) return 'unsupported schemaVersion';
  if (typeof r.generatedAt !== 'string' || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(r.generatedAt) || Number.isNaN(Date.parse(r.generatedAt))) return 'invalid generatedAt';
  for (const k of ['site', 'scope', 'disclaimer']) if (!nonempty(r[k])) return `missing ${k}`;
  if (!Array.isArray(r.items) || !r.items.length) return 'missing or empty items';
  if (!Array.isArray(r.unmeasured) || !r.unmeasured.every(nonempty)) return 'invalid unmeasured';
  const seen = new Set();
  for (const [i, it] of r.items.entries()) {
    if (!object(it)) return `items[${i}] must be an object`;
    if (!nonempty(it.id) || !/^[A-J][0-9]+$/.test(it.id)) return `items[${i}] invalid id`;
    if (seen.has(it.id)) return `duplicate id ${it.id}`;
    seen.add(it.id);
    if (!nonempty(it.title) || !nonempty(it.basis)) return `items[${i}] needs title and basis`;
    if (!STATUSES.includes(it.status)) return `items[${i}] invalid status`;
    if (!PHASES.includes(it.phase)) return `items[${i}] invalid phase`;
    if (!evidence(it.evidence)) return `items[${i}] needs evidence`;
    if (!['pass', 'not_applicable'].includes(it.status) && !nonempty(it.recommendation)) return `items[${i}] needs recommendation`;
  }
  return null;
}

const q = v => JSON.stringify(v);
export function gate(r, write = l => process.stderr.write(l + '\n')) {
  const bad = validateReport(r);
  if (bad) { write(`DPDP_CONTRACT ${bad}`); return 2; }
  const n = Object.fromEntries(STATUSES.map(s => [s, 0]));
  for (const it of r.items) {
    n[it.status]++;
    if (it.status === 'fail' || it.status === 'warning') write(`DPDP_${it.status.toUpperCase()} ${it.id} ${q(it.title)}`);
  }
  write(`DPDP_GATE items=${r.items.length} pass=${n.pass} warning=${n.warning} fail=${n.fail} unmeasured=${n.unmeasured} not_applicable=${n.not_applicable}`);
  return n.fail ? 1 : 0;
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  const file = process.argv[2];
  if (!file) { console.error('usage: node gate.mjs report.json'); process.exit(2); }
  let report;
  try { report = JSON.parse(readFileSync(file, 'utf8')); } catch (e) { console.error(`DPDP_CONTRACT unreadable report: ${e.message}`); process.exit(2); }
  process.exit(gate(report));
}
