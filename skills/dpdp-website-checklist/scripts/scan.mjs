#!/usr/bin/env node
// First-pass DPDP website scanner. Node 18+, no dependencies.
// Usage: node scan.mjs <url-or-html-file> [...] [--out report.json]
// Fetches each page once, inspects static HTML and response headers, and emits checklist
// items it can judge automatically. Everything it cannot observe is listed under `unmeasured`.
import { readFileSync, writeFileSync, existsSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const PERSONAL_FIELD = /\b(e-?mail|phone|mobile|tel|contact[_-]?no|full[_-]?name|first[_-]?name|last[_-]?name|\bname\b|address|street|pin[_-]?code|postcode|zip|city|dob|birth|age|gender|aadh?aa?r|\bpan\b|passport|salary|income|company|designation)\b/i;
const CONSENT_WORDS = /(consent|agree|accept|newsletter|subscribe|marketing|offers|promotion|updates|terms|privacy|whatsapp|sms)/i;
const IMPLIED_CONSENT = /by\s+(continuing|using|browsing|visiting|staying on)\s+(to\s+use\s+)?(this|our)\s+(site|website|app|page|service)/i;
const LANG_NAMES = /(हिन्दी|हिंदी|தமிழ்|తెలుగు|ಕನ್ನಡ|മലയാളം|বাংলা|मराठी|ગુજરાતી|ਪੰਜਾਬੀ|ଓଡ଼ିଆ|اردو|অসমীয়া|\bHindi\b|\bTamil\b|\bTelugu\b|\bKannada\b|\bMalayalam\b|\bBengali\b|\bMarathi\b|\bGujarati\b|\bPunjabi\b|\bOdia\b|\bUrdu\b|\bAssamese\b)/;
export const TRACKERS = {
  'google-analytics.com': 'Google Analytics', 'googletagmanager.com': 'Google Tag Manager',
  'doubleclick.net': 'Google Ads/DoubleClick', 'googleadservices.com': 'Google Ads',
  'connect.facebook.net': 'Meta Pixel', 'facebook.com/tr': 'Meta Pixel', 'hotjar.com': 'Hotjar',
  'clarity.ms': 'Microsoft Clarity', 'bat.bing.com': 'Microsoft Ads', 'snap.licdn.com': 'LinkedIn Insight',
  'analytics.tiktok.com': 'TikTok Pixel', 'static.ads-twitter.com': 'X/Twitter Pixel', 'mixpanel.com': 'Mixpanel',
  'segment.com': 'Segment', 'cdn.segment.com': 'Segment', 'posthog.com': 'PostHog', 'amplitude.com': 'Amplitude',
  'fullstory.com': 'FullStory', 'mouseflow.com': 'Mouseflow', 'webengage.com': 'WebEngage', 'clevertap': 'CleverTap',
  'moengage': 'MoEngage', 'branch.io': 'Branch', 'appsflyer': 'AppsFlyer', 'criteo': 'Criteo', 'taboola': 'Taboola',
  'outbrain': 'Outbrain', 'quantserve.com': 'Quantcast', 'scorecardresearch.com': 'Comscore'
};
const TRACKER_COOKIES = /^(_ga|_gid|_gat|_gcl_|_fbp|_fbc|_hj|_clck|_clsk|_uetsid|_uetvid|li_|_ttp|mp_|ajs_|ph_|amp_|_scid|IDE|test_cookie)/i;

const attr = (tag, name) => {
  const m = tag.match(new RegExp(`\\b${name}\\s*=\\s*("([^"]*)"|'([^']*)'|([^\\s>]+))`, 'i'));
  return m ? (m[2] ?? m[3] ?? m[4] ?? '') : null;
};
const hasAttr = (tag, name) => new RegExp(`\\s${name}(\\s|=|>|/)`, 'i').test(tag);
const text = html => html.replace(/<script[\s\S]*?<\/script>/gi, ' ').replace(/<style[\s\S]*?<\/style>/gi, ' ').replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ');

function links(html, base) {
  const out = [];
  for (const m of html.matchAll(/<a\b([^>]*)>([\s\S]*?)<\/a>/gi)) {
    const href = attr(m[0], 'href') || '';
    out.push({ href: resolve(href, base), text: text(m[2]).trim(), index: m.index });
  }
  return out;
}
function resolve(href, base) { try { return new URL(href, base).href; } catch { return href; } }
function host(u) { try { return new URL(u).hostname; } catch { return ''; } }

export function analyzeHtml(html, url = 'file://local') {
  const pageHost = host(url);
  const forms = [];
  for (const m of html.matchAll(/<form\b([^>]*)>([\s\S]*?)<\/form>/gi)) {
    const fields = [];
    const preChecked = [];
    for (const f of m[2].matchAll(/<(input|select|textarea)\b[^>]*>/gi)) {
      const tag = f[0];
      const type = (attr(tag, 'type') || f[1]).toLowerCase();
      if (['hidden', 'submit', 'button', 'image', 'reset'].includes(type)) continue;
      const key = [attr(tag, 'name'), attr(tag, 'id'), attr(tag, 'autocomplete'), attr(tag, 'placeholder'), type].filter(Boolean).join(' ');
      if (type === 'checkbox' && hasAttr(tag, 'checked')) {
        const ctx = text(m[2].slice(Math.max(0, f.index - 200), f.index + tag.length + 300));
        if (CONSENT_WORDS.test(key + ' ' + ctx)) preChecked.push(attr(tag, 'name') || attr(tag, 'id') || 'checkbox');
      }
      if (PERSONAL_FIELD.test(key) || ['email', 'tel', 'date'].includes(type)) fields.push(attr(tag, 'name') || attr(tag, 'id') || type);
    }
    forms.push({ index: m.index, method: (attr(m[0], 'method') || 'get').toLowerCase(), action: resolve(attr(m[0], 'action') || url, url), fields, preChecked, required: (m[2].match(/\srequired(\s|=|>|\/)/gi) || []).length });
  }
  const scripts = [];
  for (const m of html.matchAll(/<script\b[^>]*>/gi)) { const src = attr(m[0], 'src'); if (src) scripts.push(resolve(src, url)); }
  const inline = [...html.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/gi)].map(m => m[1]).join('\n');
  const all = scripts.join('\n') + '\n' + inline + '\n' + [...html.matchAll(/<(img|iframe)\b[^>]*>/gi)].map(m => attr(m[0], 'src') || '').join('\n');
  const trackers = [...new Set(Object.entries(TRACKERS).filter(([k]) => all.includes(k)).map(([, v]) => v))];
  const thirdParty = [...new Set(scripts.map(host).filter(h => h && h !== pageHost))];
  const ls = links(html, url);
  const find = re => ls.filter(l => re.test(l.text) || re.test(l.href));
  const body = text(html);
  return {
    url, forms, trackers, thirdParty,
    privacyLinks: find(/privacy|data[\s-]?protection/i),
    grievanceLinks: find(/grievance|complain/i),
    choicesLinks: find(/cookie[\s-]?(settings|preferences|policy)|privacy[\s-]?(choices|settings|preferences)|manage[\s-]?consent|withdraw/i),
    deleteLinks: find(/delete[\s-]?(my[\s-]?)?account|close[\s-]?account|erase|delete[\s-]?data/i),
    rightsLinks: find(/your[\s-]?rights|data[\s-]?request|access[\s-]?request|privacy[\s-]?request/i),
    accountSignals: /\b(log ?in|sign ?in|sign ?up|register|my account|create account)\b/i.test(body),
    contactSignals: /(data protection officer|\bDPO\b|grievance officer|privacy@|dpo@|grievance@)/i.test(html),
    impliedConsent: IMPLIED_CONSENT.test(body),
    languages: /hreflang\s*=/i.test(html) || LANG_NAMES.test(body),
    ageSignals: /(18 years|under 18|age of 18|parental consent|guardian|date of birth|\bdob\b)/i.test(html),
    boardMention: /data protection board/i.test(body)
  };
}

async function load(target) {
  if (!/^https?:\/\//i.test(target)) {
    if (!existsSync(target)) throw new Error(`not found: ${target}`);
    return { url: pathToFileURL(target).href, html: readFileSync(target, 'utf8'), headers: {}, cookies: [], https: null };
  }
  const res = await fetch(target, { redirect: 'follow', headers: { 'user-agent': 'dpdp-website-checklist-scanner/1.0' } });
  const cookies = typeof res.headers.getSetCookie === 'function' ? res.headers.getSetCookie() : (res.headers.get('set-cookie') ? [res.headers.get('set-cookie')] : []);
  return {
    url: res.url, status: res.status, html: await res.text(), https: res.url.startsWith('https://'),
    headers: { hsts: res.headers.get('strict-transport-security') }, cookies: cookies.map(c => c.split('=')[0].trim())
  };
}

const item = (id, title, status, phase, basis, evidence, recommendation = '') => ({ id, title, status, phase, basis, evidence, recommendation });

export function buildItems(pages) {
  const items = [];
  const formPages = pages.filter(p => p.a.forms.some(f => f.fields.length));
  const fieldList = formPages.flatMap(p => p.a.forms.filter(f => f.fields.length).map(f => `${p.url}: form fields [${f.fields.join(', ')}]`));
  const trackerList = pages.flatMap(p => p.a.trackers.map(t => `${p.url}: ${t}`));
  items.push(item('A1', 'Inventory of personal-data collection points', 'warning', 'P3', 's.4, s.5',
    [...fieldList, ...trackerList].length ? [...fieldList, ...trackerList] : [`No personal-data form fields or known trackers in static HTML of ${pages.length} page(s)`],
    'Map every field and tracker to purpose, lawful ground, retention and processor; extend with browser and code review.'));

  const pre = pages.flatMap(p => p.a.forms.flatMap(f => f.preChecked.map(n => `${p.url}: checkbox "${n}" is checked by default`)));
  const implied = pages.filter(p => p.a.impliedConsent).map(p => `${p.url}: implied-consent wording ("by continuing/using this site...")`);
  items.push(pre.length || implied.length
    ? item('C1', 'Affirmative consent, no pre-ticked boxes or implied consent', 'fail', 'P3', 's.6(1); CCPA dark-pattern guidelines', [...pre, ...implied], 'Remove default-checked consent boxes and implied-consent wording; use separate unticked opt-ins.')
    : item('C1', 'Affirmative consent, no pre-ticked boxes or implied consent', 'pass', 'P3', 's.6(1)', [`No pre-checked consent checkbox or implied-consent wording in static HTML of ${pages.length} page(s)`]));

  const formNoNotice = formPages.filter(p => !p.a.forms.some(f => f.fields.length && p.a.privacyLinks.some(l => Math.abs(l.index - f.index) < 4000)));
  items.push(formPages.length === 0
    ? item('B1', 'Notice at the point of collection', 'unmeasured', 'P3', 's.5(1), Rule 3', ['No forms collecting personal data found on scanned pages'], 'Scan the pages that collect data (signup, checkout, contact).')
    : formNoNotice.length
      ? item('B1', 'Notice at the point of collection', 'warning', 'P3', 's.5(1), Rule 3', formNoNotice.map(p => `${p.url}: no privacy/notice link near the form`), 'Show a short notice with the form (see templates) linking to the full notice.')
      : item('B1', 'Notice at the point of collection', 'warning', 'P3', 's.5(1), Rule 3', formPages.map(p => `${p.url}: privacy link near form; content not yet reviewed`), 'Read the linked notice against B2 (itemised data, specific purposes).'));

  const boardLinks = pages.some(p => p.a.boardMention);
  items.push(item('B3', 'Notice links to withdraw consent, exercise rights, and complain to the Board',
    boardLinks && pages.some(p => p.a.choicesLinks.length) && pages.some(p => p.a.rightsLinks.length || p.a.grievanceLinks.length) ? 'pass' : 'warning', 'P3', 's.5(1), Rule 3',
    [`Board mentioned: ${boardLinks}`, `Withdraw/choices link: ${pages.some(p => p.a.choicesLinks.length)}`, `Rights/grievance link: ${pages.some(p => p.a.rightsLinks.length || p.a.grievanceLinks.length)}`],
    'Add all three: a privacy-choices control, a rights/grievance route, and a mention of the Data Protection Board.'));

  items.push(pages.some(p => p.a.languages)
    ? item('B4', 'Notice available in English or Eighth Schedule languages', 'pass', 'P3', 's.5(3)', pages.filter(p => p.a.languages).map(p => `${p.url}: hreflang or Indian-language option present`))
    : item('B4', 'Notice available in English or Eighth Schedule languages', 'warning', 'P3', 's.5(3)', ['No hreflang or Indian-language option found'], 'Offer the notice in the Indian languages your users read.'));

  const cookieTrackers = pages.flatMap(p => p.cookies.filter(c => TRACKER_COOKIES.test(c)).map(c => `${p.url}: Set-Cookie "${c}" on first response`));
  items.push(cookieTrackers.length
    ? item('C3', 'No non-essential tracking before consent', 'fail', 'P3', 's.6', cookieTrackers, 'Do not set analytics/advertising cookies server-side before consent.')
    : trackerList.length
      ? item('C3', 'No non-essential tracking before consent', 'warning', 'P3', 's.6', trackerList, 'Trackers are present in page HTML; verify in a browser that they load only after consent and not after rejection.')
      : item('C3', 'No non-essential tracking before consent', 'unmeasured', 'P3', 's.6', ['No known trackers in static HTML; JavaScript-set cookies and requests not observed'], 'Verify with a browser capture before/after consent.'));

  items.push(pages.some(p => p.a.choicesLinks.length)
    ? item('C5', 'Persistent control to withdraw consent', 'pass', 'P3', 's.6(4)', pages.flatMap(p => p.a.choicesLinks.slice(0, 1).map(l => `${p.url}: "${l.text || l.href}"`)))
    : item('C5', 'Persistent control to withdraw consent', 'warning', 'P3', 's.6(4)', ['No "privacy choices", "cookie settings" or "withdraw consent" link found'], 'Add a persistent footer link that reopens consent controls.'));

  const hasAccounts = pages.some(p => p.a.accountSignals);
  items.push(!hasAccounts
    ? item('D3', 'Erasure / account deletion', 'unmeasured', 'P3', 's.12, s.8(7)', ['No account/login signals on scanned pages'], 'If users have accounts, scan the account settings page.')
    : pages.some(p => p.a.deleteLinks.length)
      ? item('D3', 'Erasure / account deletion', 'pass', 'P3', 's.12, s.8(7)', pages.flatMap(p => p.a.deleteLinks.slice(0, 1).map(l => `${p.url}: "${l.text || l.href}"`)))
      : item('D3', 'Erasure / account deletion', 'warning', 'P3', 's.12, s.8(7)', ['Account signals found but no deletion/erasure link on scanned pages'], 'Provide an account deletion or erasure request route; it may sit behind login, so verify there.'));

  items.push(pages.some(p => p.a.grievanceLinks.length)
    ? item('D4', 'Grievance mechanism', 'pass', 'P3', 's.8(10), s.13', pages.flatMap(p => p.a.grievanceLinks.slice(0, 1).map(l => `${p.url}: "${l.text || l.href}"`)))
    : item('D4', 'Grievance mechanism', 'warning', 'P3', 's.8(10), s.13', ['No grievance/complaint link found'], 'Publish a grievance route with a response time.'));

  items.push(pages.some(p => p.a.contactSignals)
    ? item('D6', 'Published contact for privacy questions (DPO or designated person)', 'pass', 'P3', 's.8(9), Rule 9', pages.filter(p => p.a.contactSignals).map(p => `${p.url}: DPO/grievance/privacy contact text present`))
    : item('D6', 'Published contact for privacy questions (DPO or designated person)', 'warning', 'P3', 's.8(9), Rule 9', ['No DPO, grievance officer or privacy@ contact found'], 'Publish the business contact of the person who answers processing questions.'));

  items.push(pages.some(p => p.a.ageSignals)
    ? item('E1', 'Age determination for children (under 18)', 'warning', 'P3', 's.9', pages.filter(p => p.a.ageSignals).map(p => `${p.url}: age or parental-consent signal present`), 'Confirm verifiable parental consent works (E2) if under-18s can use the service.')
    : item('E1', 'Age determination for children (under 18)', 'warning', 'P3', 's.9', ['No age gate, date of birth or parental-consent wording found'], 'State the audience; if minors may use the service, add age determination and parental consent.'));

  const insecure = pages.filter(p => p.https === false).map(p => `${p.url}: served over HTTP`);
  const noHsts = pages.filter(p => p.https && !p.headers.hsts).map(p => `${p.url}: no Strict-Transport-Security header`);
  const getForms = pages.flatMap(p => p.a.forms.filter(f => f.fields.length && f.method === 'get').map(f => `${p.url}: personal-data form uses GET (data in URL)`));
  items.push(insecure.length || getForms.length
    ? item('F1', 'HTTPS, HSTS, no personal data in URLs', 'fail', 'P3', 's.8(5), Rule 6', [...insecure, ...getForms, ...noHsts], 'Serve only over HTTPS with HSTS; submit personal data with POST.')
    : noHsts.length
      ? item('F1', 'HTTPS, HSTS, no personal data in URLs', 'warning', 'P3', 's.8(5), Rule 6', noHsts, 'Add a Strict-Transport-Security header.')
      : item('F1', 'HTTPS, HSTS, no personal data in URLs', pages.some(p => p.https) ? 'pass' : 'unmeasured', 'P3', 's.8(5), Rule 6', [pages.some(p => p.https) ? 'HTTPS with HSTS; no GET personal-data forms' : 'Local files: transport not observed'],
        pages.some(p => p.https) ? '' : 'Scan the deployed URL to check HTTPS and HSTS.'));

  const tp = [...new Set(pages.flatMap(p => p.a.thirdParty))];
  items.push(item('H2', 'Third-party scripts known and covered by contracts', tp.length ? 'warning' : 'pass', 'P3', 's.8(2)',
    tp.length ? tp.map(h => `third-party script host: ${h}`) : ['No third-party script hosts in static HTML'],
    tp.length ? 'Check each host against the vendor register and processor contracts; remove unused ones.' : ''));
  return items;
}

export const UNMEASURED = [
  'Cookies and requests set by JavaScript before/after consent (C3, C4) - needs browser capture',
  'Content quality of the privacy notice (B2) - needs reading',
  'Consent records and withdrawal effect (C6, C5 effect) - needs code review',
  'Rights request handling and timelines (D1, D2, D5, D7) - needs browser and owner',
  'Parental consent verification (E2, E3) - needs browser and code',
  'Encryption, access control, log retention (F2, F3) - needs code/infrastructure',
  'Breach runbook and processor contracts (F4, F5) - needs owner',
  'Retention schedule and deletion jobs (G1, G2) - needs code and owner',
  'Data locations and transfers (H1) - needs owner'
];

export async function scan(targets) {
  const pages = [];
  for (const t of targets) {
    const p = await load(t);
    pages.push({ ...p, a: analyzeHtml(p.html, p.url) });
  }
  return {
    schemaVersion: 1, checklistVersion: '2026-11', generatedAt: new Date().toISOString(),
    site: pages[0]?.url || targets[0], scope: `Automated static scan of ${pages.length} page(s): ${pages.map(p => p.url).join(', ')}`,
    items: buildItems(pages), unmeasured: UNMEASURED,
    disclaimer: 'Automated first pass; compliance aid, not legal advice. Complete browser, code and owner checks before relying on it.'
  };
}

if (import.meta.url === pathToFileURL(process.argv[1] || '').href) {
  const args = process.argv.slice(2);
  const outIdx = args.indexOf('--out');
  const out = outIdx >= 0 ? args.splice(outIdx, 2)[1] : null;
  if (!args.length) { console.error('usage: node scan.mjs <url-or-html-file> [...] [--out report.json]'); process.exit(2); }
  scan(args).then(report => {
    const json = JSON.stringify(report, null, 2);
    if (out) writeFileSync(out, json + '\n'); else process.stdout.write(json + '\n');
    for (const i of report.items) console.error(`${i.status.toUpperCase().padEnd(13)} ${i.id.padEnd(3)} ${i.title}`);
  }).catch(e => { console.error(`scan failed: ${e.message}`); process.exit(2); });
}
