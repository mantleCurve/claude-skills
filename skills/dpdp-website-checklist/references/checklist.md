# DPDP website checklist

Each item has an ID, a legal basis, a phase, a check on a website, the evidence to record, and a typical fix.

- **Phase.** P2 means in force from 13 Nov 2026. P3 means due around 13 May 2027 unless accelerated. "GP" means good practice, not a legal requirement.
- **Auto.** "scan" means `scripts/scan.mjs` gives a first signal. "browser" needs a live browser. "code" needs the repository. "owner" needs the owner to confirm.

## A. Inventory and lawful ground

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| A1 | Inventory every personal-data collection point and field: forms, checkout, accounts, chat, uploads, analytics, pixels, session replay, embeds | s.4, s.5 | P3 | Crawl key pages; list forms and fields; list third-party scripts; trace fields in code | scan, code |
| A2 | Each purpose has a lawful ground: consent, or a specific s.7 legitimate use. "Legitimate interest" is not a ground in India | s.4, s.7 | P3 | Map each purpose to a ground in a table | owner |
| A3 | Data minimisation: only the fields needed for the stated purpose are mandatory; optional fields are labelled | s.6(1) | P3 | Inspect required attributes and validation; compare with purpose | scan, code |
| A4 | Service not conditioned on consent to unnecessary processing (e.g. sign-up does not require marketing consent) | s.6(1), s.6(2) | P3 | Try submitting without optional consents | browser |

**Fix:** keep a data map (field → purpose → ground → retention → processors). Remove or make
optional any field not needed. Split service consent from marketing and analytics consent.

## B. Notice

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| B1 | A notice is shown before or together with each consent request, at the point of collection, not only in a footer policy | s.5(1), Rule 3 | P3 | Look at forms and banners for a linked or inline notice | scan, browser |
| B2 | The notice stands on its own, uses plain language, and itemises the data and each specific purpose | Rule 3 | P3 | Read the notice; vague purposes ("to improve services") fail | browser |
| B3 | The notice links to withdrawing consent, exercising rights, and complaining to the Data Protection Board | s.5(1), Rule 3 | P3 | Find the three links | scan, browser |
| B4 | The notice is available in English or any Eighth Schedule language; Indian-language options are offered where the audience needs them | s.5(3) | P3 | Language switcher, `hreflang`, or translated notice | scan |
| B5 | Users whose data was collected before commencement receive a notice as soon as reasonably practicable | s.5(2) | P3 | Check whether an email or in-app notice is planned | owner |

## C. Consent and cookies/trackers

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| C1 | Consent needs a clear affirmative action: no pre-ticked boxes, no "by continuing you agree", no consent hidden in terms | s.6(1); CCPA dark-pattern guidelines | P3 | Find checked consent checkboxes; read banner copy | scan |
| C2 | Separate consent for each distinct purpose (service, marketing, analytics, personalisation, sharing) | s.6(1) | P3 | Inspect consent options | browser |
| C3 | Non-essential cookies, pixels and trackers do not load before consent, or after rejection | s.6; interpretation | P3 | Network and cookie capture before, after reject, and after accept | browser |
| C4 | Reject is as easy as accept: same layer, same prominence | s.6(4); dark-pattern guidelines | P3 | Compare banner buttons | browser |
| C5 | Withdrawal is as easy as giving consent, from a persistent control (e.g. a "Privacy choices" link); processing and processor use stop on withdrawal | s.6(4)–(6) | P3 | Find the control; withdraw; confirm trackers stop | scan, browser |
| C6 | Consent records kept: identity or pseudonym, notice version, purposes, timestamp, method, withdrawal | s.6(10) | P3 | Inspect the consent store in code or the CMP configuration | code |
| C7 | If offered, a Consent Manager integration uses a Board-registered Consent Manager | s.6(7)–(9), Rule 4 | P2 | Check the integration and the registry | owner |

## D. Rights and grievances

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| D1 | A way to request a summary of personal data and of the parties it was shared with | s.11 | P3 | Find the request route (form, email, account page) | scan, browser |
| D2 | Correction, completion and updating of data | s.12 | P3 | Account settings or request route | browser |
| D3 | Erasure, including account deletion, that also reaches processors | s.12, s.8(7) | P3 | "Delete account" flow; trace processor deletion | scan, browser, code |
| D4 | A grievance mechanism with a published response time within the period the Rules prescribe | s.8(10), s.13 | P3 | Grievance page or contact; stated timelines | scan |
| D5 | A nomination option (someone to exercise rights on death or incapacity) | s.14 | P3 | A form or process | owner |
| D6 | Business contact of the DPO (SDF) or a person who answers processing questions, published prominently | s.8(9), Rule 9 | P3 | Contact on the notice, footer or privacy page | scan |
| D7 | Identity verification for rights requests is proportionate, with no excess data demanded | s.6(1) spirit | P3 | Inspect the request form fields | browser |

## E. Children

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| E1 | Determines whether users may be under 18 (age question, date of birth, product audience) | s.9 | P3 | Age gate or audience statement | scan |
| E2 | Verifiable parental consent before processing a child's data | s.9(1), Rule 10 | P3 | Parental consent flow and verification method | browser, owner |
| E3 | No tracking, behavioural monitoring or targeted advertising directed at children | s.9(3) | P3 | Ad and analytics configuration for child accounts | code |

## F. Security and breach

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| F1 | HTTPS everywhere with HSTS; no personal data in URLs or query strings | s.8(5), Rule 6 | P3 | Response headers; form `method` and `action` | scan |
| F2 | Encryption at rest, access control, least privilege, secrets management | s.8(5), Rule 6 | P3 | Code and infrastructure review | code, owner |
| F3 | Access logs kept for at least one year, so that misuse can be detected and investigated | Rule 6 | P3 | Logging configuration and retention | code, owner |
| F4 | Breach plan: notify affected users without delay, and the Board with a detailed report within 72 hours; CERT-In within 6 hours for cyber incidents | s.8(6), Rule 7; CERT-In Directions 2022 | P3 | Written runbook, contacts, templates | owner |
| F5 | Processor contracts include security and erasure obligations; vendor list maintained | s.8(2), s.8(5) | P3 | Vendor register and DPAs | owner |

## G. Retention

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| G1 | A retention period is defined for each data category, with erasure when the purpose ends or consent is withdrawn | s.8(7) | P3 | Retention schedule; deletion jobs | code, owner |
| G2 | Large e-commerce, social media or gaming platforms erase inactive users' data after the period in the Rules, with prior notice | Rule 8, Third Schedule | P3 | Inactivity job and notice email | code |

## H. Transfers and processors

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| H1 | Countries where data is stored or processed are recorded; none is on a government restriction list | s.16 | P3 | Hosting and vendor regions | scan, owner |
| H2 | Third-party scripts are known, necessary and covered by contracts | s.8(2) | P3 | Script inventory against the vendor register | scan |

## I. Significant Data Fiduciary (only if designated)

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| I1 | DPO based in India, answerable to the board, contact published | s.10(2) | P3 | Appointment and contact | owner |
| I2 | Independent data auditor; periodic DPIA and audit | s.10(2), Rule 13 | P3 | Reports | owner |

## J. Fair treatment (good practice)

| ID | Item | Basis | Phase | How to check | Auto |
|---|---|---|---|---|---|
| J1 | Copy does not threaten users with penalties or imply that they must give unnecessary data | s.15 context | GP | Read forms and notices | browser |
| J2 | Personalised pricing based on personal data is disclosed, and avoided for essentials | none in DPDP | GP | Pricing logic review | code, owner |
| J3 | Data portability offered (export in a machine-readable format) | none in DPDP | GP | Export feature | browser |

## Risk ordering for the report

1. F1–F5 (security and breach; highest penalties)
2. E1–E3 (children; up to Rs 200 crore)
3. C1–C5 (consent; most visible and most often complained about)
4. B1–B4 and D1–D6 (notice and rights)
5. G, H, A, then J
