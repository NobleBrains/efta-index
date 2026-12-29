# Policy

These rules apply to all human and AI contributors, issues, pull requests, and tools.

## 1. Facts Only — Zero Accusations

- Do not make allegations, accusations, guilt assessments, or speculative claims attributing misconduct to any individual.
- A name, email address, flight entry, photo, or reference appearing in a document is **not** evidence of wrongdoing.
- Hypotheses in `hypotheses/` are limited to verifiable, non-accusatory research leads such as document cross-references, timelines, locations, entity disambiguation, or metadata consistency.

## 2. Privacy, Redactions, and Victim Protection

- Never publish, transcribe, or commit victim-identifying information.
- Never attempt to unredact, guess, infer, or cross-reference around official redactions.
- Never commit private personal contact information (email addresses, phone numbers, residential addresses, government ID numbers, financial account numbers).
- If you spot a privacy or redaction leak in this repository or an open PR, **do not open a public issue or comment quoting it**. Follow [SECURITY.md](SECURITY.md) to report it privately.

## 3. Primary Sources Only — No Raw Media

- All entries must trace to a verifiable primary public source registered in `sources/` (official URL, retrieval date, SHA-256 hash).
- Do not commit raw PDFs, scanned images, videos, audio, archives, or full copyrighted document copies. Store only structured metadata, references, and brief factual excerpts necessary for verification.
- Never rely on unverified social media claims, rumors, or AI summaries as primary sources.

## 4. Honesty About Uncertainty

- Explicitly mark unclear, damaged, or ambiguous source text (`redacted`, `illegible`, `ambiguous`, `unverified`).
- Never fabricate hashes, IDs, quotes, dates, or page numbers.

## 5. Automated Agents

- Contributors may run their own AI agents to assist with research, extraction, review, or tooling, provided they disclose `AI-assisted: yes` in the PR template and review the diff before pushing.
- Agents do not receive merge-counting approvals.
