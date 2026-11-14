# Report format

`scripts/gate.mjs` validates this contract. `scripts/scan.mjs` emits the same shape, covering the
items it can check automatically. Merge scanner output with your browser, code and owner findings
into one report.

```json
{
  "schemaVersion": 1,
  "checklistVersion": "2026-11",
  "generatedAt": "2026-11-14T10:00:00Z",
  "site": "https://example.com",
  "scope": "Public marketing site and signup flow; no admin area",
  "fiduciary": "Example Pvt Ltd",
  "sdf": false,
  "items": [
    {
      "id": "C1",
      "title": "Affirmative consent, no pre-ticked boxes",
      "status": "fail",
      "phase": "P3",
      "basis": "s.6(1)",
      "evidence": ["https://example.com/signup input[name=newsletter] is checked by default"],
      "recommendation": "Remove the default checked state; make marketing consent a separate, unticked opt-in."
    }
  ],
  "unmeasured": ["F4 breach runbook not provided by owner"],
  "disclaimer": "Compliance aid, not legal advice."
}
```

## Rules

- `schemaVersion` must be `1`.
- `generatedAt` is an ISO-8601 timestamp.
- `site`, `scope` and `disclaimer` are non-empty strings.
- `items` is non-empty. Each item has:
  - an `id` matching `^[A-J][0-9]+$`;
  - a `title`;
  - a `status` of `pass`, `warning`, `fail`, `not_applicable` or `unmeasured`;
  - a `phase` of `P2`, `P3` or `GP`;
  - a `basis`; and
  - `evidence`: a non-empty string or array. For `not_applicable`, this is the reason.
- `recommendation` is required unless the status is `pass` or `not_applicable`.
- Duplicate `id`s are not allowed.
- `unmeasured` is an array of strings and may be empty.

Exit codes: `0` means no `fail`, `1` means at least one `fail`, and `2` means the report is invalid.
