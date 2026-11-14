---
name: dpdp-website-checklist
description: Audit a website or web app against India's Digital Personal Data Protection Act 2023 and DPDP Rules 2025 and produce an evidence-backed checklist report with fixes. Use for "is my site DPDP compliant", privacy notice and consent reviews, cookie/tracker consent, data-subject rights flows, children's data, breach readiness and retention, for sites serving users in India.
---

# DPDP website checklist

Turn India's DPDP regime into a concrete, evidence-backed checklist for one website or web app, then help fix what fails. Adapt to the stack: static site, CMS, SPA, or a codebase you can read. This skill is a compliance aid, not legal advice. Say so in the report.

## Establish scope

1. Identify the target: live URLs, a repository, or both. Read repository instructions first if a codebase is present.
2. Record who runs the site (the Data Fiduciary), which users it serves in India, and whether it may be a Significant Data Fiduciary, or a large e-commerce, social media or online-gaming platform. These change the obligations.
3. List every collection point: sign-up, login, contact and lead forms, checkout, newsletters, chat widgets, file uploads, analytics, advertising pixels, session replay, embedded third parties, mobile SDKs if the web app shares a backend.
4. Note today's date and check the commencement position in [law summary](references/law-summary.md). Consent Manager rules apply from 13 Nov 2026; most obligations and rights from about 13 May 2027 unless the government has accelerated them. Verify against the Gazette or MeitY before stating a deadline.

## Run the checklist

Use [the checklist](references/checklist.md). Every item has an ID, legal basis, how to verify on a website, and a typical fix. Mark each item `pass`, `warning`, `fail`, `not_applicable` or `unmeasured`, always with evidence: a URL, a selector, a code path, a screenshot path or a request log. An item without evidence is `unmeasured`, never `pass`.

### Automated first pass

```bash
node scripts/scan.mjs https://example.com https://example.com/signup --out dpdp-scan.json
```

The scanner fetches pages with no dependencies (Node 18+). It reports:
- forms and personal-data fields;
- pre-ticked consent boxes;
- third-party and tracking scripts;
- cookies set in HTTP responses;
- links to the privacy notice, grievance contact, deletion and cookie settings;
- language options and age signals.

It cannot see cookies set by JavaScript, requests fired before consent, server-side retention, contracts or breach plans. It lists these under `unmeasured`. Local HTML files can also be scanned: `node scripts/scan.mjs ./dist/index.html`.

### Browser checks (when a browser is available)

Load each key page in a fresh profile. Record cookies and network requests:
- **before** interacting with any consent banner;
- after **reject**; and
- after **accept**.

Any non-essential tracker that fires before consent, or after rejection, is a `fail` for C3. Check that rejecting is as easy as accepting (same layer, same prominence). Submit a test form with a disposable identity and confirm what is stored.

### Code and process checks

In a repository, trace each collected field to storage. Check for:
- a recorded purpose and retention period for each field;
- consent records (who, what notice version, which purposes, when, how withdrawn);
- deletion jobs;
- access logs kept for at least one year;
- encryption at rest and in transit;
- processor contracts.

Ask the owner only for facts that cannot be observed: the breach-response plan, vendor contracts, the DPO's appointment, and Significant Data Fiduciary designation.

## Report

Write a JSON report following the contract in [report format](references/report-format.md), then gate it:

```bash
node scripts/gate.mjs dpdp-report.json
```

Exit code 0 means no `fail` items, 1 means at least one `fail`, and 2 means the report is malformed. Also give the user a short Markdown summary:
- the overall position;
- failures, ordered by risk and by penalty exposure (security safeguards and breach notification are the highest, up to Rs 250 crore and Rs 200 crore);
- quick fixes;
- items that need the owner; and
- items not measured.

The scanner and gate have tests: `node --test scripts/scan.test.mjs`.

## Fix, when asked

Use [templates](references/templates.md) for the privacy notice, consent controls, the rights and grievance page, the breach notice, and the retention schedule. Implement fixes in the site's own stack. Re-run the scanner and browser checks afterwards and update the report. Do not mark an item `pass` on the strength of a code change alone; verify the rendered result.

## Rules

- Indian law has no "legitimate interest" ground. Processing needs consent or a listed legitimate use (Section 7). Do not import GDPR concepts without saying they differ.
- Consent must be free, specific, informed, unconditional, unambiguous and given by clear affirmative action. Pre-ticked boxes, bundled purposes, and "by using this site you agree" fail.
- Withdrawal must be as easy as giving consent.
- Never invent facts about the owner's processing, vendors, locations or retention. Mark unknowns.
- Do not collect real personal data while testing. Use disposable test identities, and delete them afterwards.
- Users' duties under Section 15 (maximum penalty Rs 10,000) are narrow. Site copy must not threaten users with penalties or imply that they must give data the service does not need.
- Good practice beyond the law, such as disclosing personalised pricing or offering data portability, can be recommended but must be labelled "good practice, not a legal requirement".
- Re-check primary sources when applying this skill; the regime is being phased in and may change. Sources are listed in the law summary.
