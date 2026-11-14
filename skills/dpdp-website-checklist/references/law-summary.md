# DPDP law summary for website audits

Compliance aid, not legal advice. Verify against the Gazette text before relying on any detail.

## Instruments

- **Digital Personal Data Protection Act, 2023** (Act No. 22 of 2023).
- **Digital Personal Data Protection Rules, 2025**, notified 13 November 2025.

## Who is who

| Term | Meaning on a website |
|---|---|
| Data Principal | The visitor, user or customer. For a child under 18, also the parent or guardian. |
| Data Fiduciary | The business that decides why and how data is processed (the site owner). |
| Data Processor | Vendors processing on the owner's behalf: hosting, CRM, email, analytics, payment, chat. |
| Consent Manager | A Board-registered platform for giving, reviewing and withdrawing consent. |
| Significant Data Fiduciary (SDF) | A fiduciary designated by the government. It must have a DPO based in India, an independent auditor and periodic impact assessments. |
| Data Protection Board | The adjudicator. It receives complaints and imposes penalties. Appeals go to TDSAT. |

## Commencement (verify current position)

| Phase | Date | In force |
|---|---|---|
| 1 | 13 Nov 2025 | Definitions; the Data Protection Board |
| 2 | 13 Nov 2026 | Consent Manager registration and obligations (Rule 4) |
| 3 | ~13 May 2027 | Notice, consent, security, breach notification, children, erasure, rights, SDF duties, penalties |

A January 2026 proposal to shorten the phase-3 transition to 12 months was reported; no amending
notification had been identified as of September 2026. Treat phase-3 items as "due by ~May 2027
unless accelerated" and recommend implementing them now.

## Core obligations (what a website must do)

- **Lawful ground (s.4, s.7).** Consent, or a listed legitimate use. Legitimate uses include data the
  principal voluntarily provides for a specified purpose, legal obligations, medical emergencies,
  employment and certain state functions. There is no general "legitimate interest" ground.
- **Notice (s.5, Rule 3).** Given before or with the consent request. It must stand on its own, be
  in clear and plain language, and itemise the data and the specific purposes. It must give links to
  withdraw consent, exercise rights and complain to the Board. It must be available in English or any
  Eighth Schedule language.
- **Consent (s.6).** Free, specific, informed, unconditional, unambiguous, by clear affirmative
  action, and limited to data necessary for the purpose. It can be withdrawn as easily as it was given.
  The fiduciary bears the burden of proving that notice and consent were given (s.6(10)).
- **Accuracy (s.8(3)).** Data used for decisions, or disclosed to others, must be complete, accurate
  and consistent.
- **Security (s.8(5), Rule 6).** Reasonable safeguards: encryption, obfuscation or masking; access
  control; visibility of access through logs; continuity and backups. Logs are kept for at least one
  year. Contracts with processors must include safeguards.
- **Breach (s.8(6), Rule 7).** Inform each affected principal without delay: the nature, the likely
  consequences, the mitigation, safety steps and a contact. Inform the Board without delay, with a
  detailed report within 72 hours (extendable by the Board).
- **Erasure (s.8(7), Rule 8).** Erase data when the purpose is no longer served or consent is
  withdrawn, unless the law requires retention, and have processors erase it too. Large e-commerce
  and social media platforms (about 2 crore or more users in India) and online gaming (about 50 lakh
  or more) must erase data after a period of inactivity set in the Rules, with prior notice to the
  user. Verify the thresholds and periods in the Third Schedule.
- **Contact (s.8(9), Rule 9).** Publish prominently the business contact of the DPO (for SDFs) or of a
  person able to answer questions about processing.
- **Grievances (s.8(10), s.13).** An effective grievance mechanism, with responses within the period
  in the Rules. The principal must exhaust this mechanism before approaching the Board.
- **Children (s.9, Rule 10).** Verifiable parental consent for under-18s. No processing that is
  likely to harm a child's well-being. No tracking, behavioural monitoring or targeted advertising
  directed at children (subject to notified exemptions).
- **Rights (s.11–14).** Summary of the data and of who it was shared with; correction, completion,
  updating and erasure; grievance redressal; nomination.
- **Cross-border (s.16).** Transfers are allowed except to countries the government restricts by
  notification. Check for any current list.
- **SDF (s.10).** A DPO based in India, an independent data auditor, periodic DPIAs and audits.

## Penalties (Schedule; maximum per instance)

| Breach | Up to |
|---|---|
| Reasonable security safeguards | Rs 250 crore |
| Breach notification | Rs 200 crore |
| Children's data obligations | Rs 200 crore |
| SDF obligations | Rs 150 crore |
| Breach of an undertaking accepted by the Board | Rs 250 crore |
| Any other provision | Rs 50 crore |
| Data principal's own duties (s.15) | Rs 10,000 |

## Related Indian law relevant to websites

- **Consumer Protection Act 2019 and CCPA's Guidelines for Prevention and Regulation of Dark Patterns,
  2023.** These prohibit patterns such as pre-ticked consent, confirm-shaming, forced action and
  disguised ads. Consent UIs should also be checked against them.
- **IT Act 2000 and the CERT-In Directions of 2022.** Cyber incidents must be reported to CERT-In
  within 6 hours. This is separate from DPDP breach reporting.

## Sources

- PIB release on notification of the DPDP Rules: https://www.pib.gov.in/PressReleasePage.aspx?PRID=2190014
- Mondaq summary of the Rules: https://www.mondaq.com/india/data-protection/1708164/digital-personal-data-protection-rules-2025-notified
- Grant Thornton brochure on the Rules: https://www.grantthornton.in/globalassets/1.-member-firms/india/assets/pdfs/flyers/dpdpa-rules-detailed-brochure_final-25th-november-2025-1.pdf
- MirvoLegal compliance timeline (Sept 2026): https://www.mirvolegal.com/insights/dpdp-rules-2025-compliance-timeline/
- Section 15 text: https://www.dpdpa.com/dpdpa2023/chapter-3/section15.html

Retrieved November 2026. Re-check when applying.
