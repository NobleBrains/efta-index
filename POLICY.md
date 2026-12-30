# Policy

These rules apply to all human and AI contributors, issues, pull requests, and tools.

## 1. Document Observations Only — Zero Accusations

- Entries in `facts/` record **what a document contains** (`document_type` + `attribution`), **not** whether a claim inside that document is true. Official releases contain unverified or fabricated third-party submissions alongside official logs.
- Status `"excerpt-verified"` may only be set after a **second human reviewer** confirms the excerpt/observation matches the cited source; it certifies transcription accuracy, never factual truth.
- **No accusations — not even quoted:** Do not make allegations, imply wrongdoing, or transcribe third-party accusations of misconduct from documents. Repeating unverified allegations of third parties can itself be unlawful (e.g., defamation / § 186 StGB; not legal advice).
- A name, reference, flight entry, or photo appearing in a document is **never** evidence of wrongdoing.
- Hypotheses in `hypotheses/` are limited to verifiable, non-accusatory research leads (locations, timelines, document links, entity disambiguation, metadata/signal audits).

## 2. Name Allowlist, Pseudonyms, and Privacy

All naming must follow [`schemas/allowed_names.json`](schemas/allowed_names.json):

- **Public figures & institutions:** Only explicitly approved public figures, courts, agencies, institutions, and places in `schemas/allowed_names.json` may be named directly.
- **Recurring non-public figures:** Must use consistent project-internal pseudonyms (`NICK-...`) registered in `schemas/allowed_names.json` without real names.
- **One-off bystanders:** Must only be referenced by unassignable generic roles (e.g., `"unnamed bystander"`, `"unnamed clerk"`).
- **Victim data & PII:** Never publish, transcribe, or commit victim-identifying information or private contact details (emails, phone numbers, residential addresses, government IDs, financial accounts).
- If you spot a privacy or redaction leak in this repository, commit history, or an open PR, **do not open a public issue or comment quoting it**. Follow [SECURITY.md](SECURITY.md) privately.

## 3. Replaced / Re-Redacted Sources (Case-by-Case Policy)

Agencies periodically replace released files (for example, adding redactions to protect victims):

- Always update the source record (`status: "replaced"` and `replacement_reason`) and mark dependent `facts/` entries `status: "needs-recheck"`.
- **Victim or PII redactions (and `unknown` replacements):** `archive_urls` pointing to prior versions **must be removed immediately** (enforced by `check_conventions.py`). Newly redacted victim/PII details must never be used, quoted, or restored.
- **Non-victim, non-PII technical/structural leads:** Handled strictly **case-by-case by human maintainers**. A prior lead may only remain if a human reviewer confirms it contains zero victim-identifying information, zero private PII, and zero accusations.

## 4. Images and Videos

- Raw images, videos, and audio are never committed to Git.
- Never register, reference mirrors of, or analyze images/videos that depict or could identify victims or contain sensitive/explicit material.
- Initial ingestion should prioritize text/PDF documents; registering any `image` or `video` source requires explicit human maintainer review.

## 5. Primary Sources Only — No Raw Media

- All entries must trace to a verifiable primary public source registered in `sources/` (prefer official EFTA IDs like `SRC-EFTA00000001`, optional unique `nickname`, official URL, retrieval date, SHA-256).
- Do not commit raw PDFs, scanned images, videos, audio, archives, or full document copies.
- Never rely on unverified social media claims, rumors, or AI summaries as primary sources.

## 6. Honesty About Uncertainty & Automated Agents

- Explicitly mark unclear, damaged, or unreadable source text (`status: "unverified"` + details in `notes`). Never fabricate hashes, IDs, quotes, dates, or page numbers.
- Contributors may run their own AI agents provided they disclose `AI-assisted: yes` in the PR template and review the diff before pushing. Agents do not receive merge-counting approvals.
