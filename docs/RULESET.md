# GitHub Branch Ruleset Setup

Repository files such as `.github/CODEOWNERS` do **not** enforce approvals on their own. After pushing this repository to GitHub, configure a **Branch Ruleset** targeting `main` so approvals and change requests are technically enforced.

## Recommended Ruleset (`protect-main`)

- **Target branch:** Default branch (`main`)
- **Enforcement status:** `Active`
- **Bypass list:** **Empty** (nobody bypasses reviews or checks, including admins)
- **Rules enabled:**
  - [x] Restrict deletions
  - [x] Block force pushes
  - [x] Require a pull request before merging
    - Required approving reviews: `1` (recommended: `2` once there are enough maintainers)
    - [x] Dismiss stale pull request approvals when new commits are pushed
    - [x] Require review from Code Owners (`.github/CODEOWNERS`)
    - [x] Require conversation resolution before merging
    - [x] Require approval of the most recent reviewable push
  - [x] Require status checks to pass before merging
    - Required checks:
      - `conventions` (from `.github/workflows/conventions.yml`)
      - `tests` (from `.github/workflows/tests.yml`)
    - [x] Require branches to be up to date before merging (optional, stricter)

## Important Practical Notes

1. **You cannot approve your own PR:** With an empty bypass list and `Require review from Code Owners`, a sole maintainer will block themselves. Add at least **one second human maintainer with write access** to `.github/CODEOWNERS`.
2. **Only approvals with write access count:** Random accounts and bot/agent accounts without write permission cannot satisfy required approvals.
3. **Private Vulnerability Reporting:** Enable *Settings → Security → Code security → Private vulnerability reporting* so PII/redaction leaks are never posted publicly.
4. **Workflow permissions:** Under *Settings → Actions → General*, keep default `GITHUB_TOKEN` permissions **Read repository contents** (each workflow explicitly requests only what it needs).
5. **Merge method:** Prefer **Squash merge** (the range convention check inspects the final PR state, not intermediate commits that added and later removed a file).
6. **Untested until pushed:** The workflows and ruleset settings in this scaffold have **not** been executed on GitHub yet—verify them with a test PR after publishing.
