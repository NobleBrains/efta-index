# Contributing

Thank you for contributing. This repository uses structured pull requests, automated convention checks, and human review (see [Review & Approval Tiers](#review--approval-tiers) for what is enforced today).

## Before You Start

1. Read [POLICY.md](POLICY.md), [AGENTS.md](AGENTS.md), and [docs/CONVENTIONS.md](docs/CONVENTIONS.md).
2. Configure a GitHub noreply email in your local clone so your private email is never pushed:
   ```bash
   git config user.email "<id>+<username>@users.noreply.github.com"
   ```
3. Pick an open issue (or open one with the Task template). Comment to claim it before starting so contributors do not duplicate work.

## Tiered Open PR Limit

To keep reviews manageable and ensure quality:

| Merged PRs to `main` | Allowed open PRs |
| --- | --- |
| 0 | 1 |
| 1–19 | 20 |
| 20+ | Unlimited |

PRs opened above the limit are automatically closed with a comment by `.github/workflows/open-pr-limit.yml`. Once one of your open PRs is merged or closed, ask there for the PR to be reopened, or open a new one.

## Contribution Workflow

1. Create a branch from current `main` (one topic per PR).
2. Use the existing tools in [`tools/`](tools/README.md) whenever possible.
3. Run checks **locally before pushing** (remember: PRs become public immediately, and every individual commit is scanned for PII and noreply emails):
   ```bash
   python3 -I tools/check_conventions.py --working-tree
   python3 -I tools/check_conventions.py --base origin/main --head HEAD --check-commits
   python3 -I -m unittest discover -s tests -v
   ```
4. Open a PR using [`.github/pull_request_template.md`](.github/pull_request_template.md). Disclose `AI-assisted: yes` or `no`.

## Review & Approval Tiers

- **Community & AI agent reviews:** Everyone may run checks, verify quotes against sources, suggest improvements, or flag problems with comments / change requests.
- **Merge-counting approvals:** Required by the branch ruleset (see [docs/RULESET.md](docs/RULESET.md)), but the sole maintainer can currently bypass it, so a merged PR may have no approval. Only human `CODEOWNERS` with write access count toward required approvals.
- **Change requests:** Any unresolved review conversation blocks merging until addressed and resolved.
- **Important note for maintainers:** With required Code Owner review and an empty bypass list, a PR author cannot approve their own PR. The bypass can only be removed once there is a second human maintainer with write access.

## Contributing Tools

Tools in `tools/` are deterministic, reusable CLI scripts:

- Python standard library only (must run with `python3 -I`).
- Must include `unittest` coverage in `tests/`.
- Must be documented in `tools/README.md`.
