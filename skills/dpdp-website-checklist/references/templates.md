# Templates

Adapt these to the site's real processing. Replace every `[placeholder]`, and never publish a
placeholder or an invented fact.

## 1. Notice at the point of collection (short form, shown with the form)

> **How we use what you give us here**
> We collect your [name, email, phone] to [respond to your enquiry / create your account / deliver your order].
> [Optional: With your permission, we will also send you offers by email.]
> You can withdraw consent at any time from [Privacy choices link]. You can ask for a copy,
> correction or deletion of your data, or raise a complaint, at [rights page link]. If we do
> not resolve your complaint, you can approach the Data Protection Board of India.
> Full notice: [privacy notice link] · Read this in: [English | हिन्दी | ...]

## 2. Consent controls

- Use one unticked checkbox per optional purpose. Never pre-tick:
  - `[ ] Send me offers and updates by email`
  - `[ ] Use my activity to personalise recommendations`
- The service's required processing (fulfilling the request) needs no extra checkbox if it relies on
  the s.7(a) voluntary-provision legitimate use. Say so in the notice.
- The cookie banner has **Accept all**, **Reject all** and **Choose**, all on the first layer with
  equal prominence. Non-essential scripts load only after consent.
- A persistent footer link, **Privacy choices**, reopens the same controls so users can withdraw.
- Store each consent event: subject ID, notice version, purposes, timestamp, channel, and withdrawal
  timestamp.

## 3. Full privacy notice outline

1. Who we are, and the contact for privacy questions (name, email, address) [DPO if SDF]
2. What data we collect, item by item, and where it comes from
3. Why we use it: each purpose, and the ground for each (consent or the specific legitimate use)
4. Who we share it with (categories of processors) and the countries involved
5. How long we keep each category
6. Your rights: summary, correction, erasure, grievance, nomination, and how to exercise each
7. How to withdraw consent (as easy as giving it)
8. Children: how we determine age; parental consent
9. Security measures, in summary
10. Complaints: our grievance process and response time; then the Data Protection Board of India
11. Languages available; version and date

## 4. Rights and grievance page

- Fields: request type (copy/summary, correction, erasure, grievance, nomination), contact detail,
  and a description. Collect only what is needed to verify identity.
- Show the response time the site commits to, which must be within the period the Rules set, and an
  acknowledgement number.
- Explain the escalation to the Data Protection Board once the internal process is exhausted.

## 5. Breach notice to affected users

> On [date] we became aware of [description]. The data involved: [categories]. Likely consequences:
> [risks]. What we have done: [mitigation]. What you can do: [steps, e.g. change password, watch for
> phishing]. Contact: [name, email, phone].

Notify the Data Protection Board without delay, and send the detailed report within 72 hours. Report
cyber incidents to CERT-In within 6 hours.

## 6. Retention schedule

| Data category | Purpose | Ground | Retention | Deletion method | Processors |
|---|---|---|---|---|---|
| Enquiry form | Respond to enquiry | s.7(a) | [e.g. 12 months after last contact] | Scheduled job | [CRM] |
| Marketing email | Offers | Consent | Until withdrawal | Unsubscribe + suppression list | [ESP] |
| Access logs | Security | Rule 6 | ≥ 1 year | Log rotation | [Hosting] |
