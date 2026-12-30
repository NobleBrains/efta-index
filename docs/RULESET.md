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

1. **Private repo limitation on GitHub Free:** GitHub Branch Rulesets / Branch Protection require either **GitHub Pro/Team** (for private repositories) or a **public** repository.
2. **You cannot approve your own PR:** With an empty bypass list and `Require review from Code Owners`, a sole maintainer will block themselves. While working solo, configure a temporary bypass for yourself; before going public with strict gates, add at least **one second human maintainer with write access** to `.github/CODEOWNERS`.
3. **Only approvals with write access count:** Random accounts and bot/agent accounts without write permission cannot satisfy required approvals.
4. **Private Vulnerability Reporting:** Enable *Settings → Security → Code security → Private vulnerability reporting* and replace the placeholder email in `SECURITY.md` before going public.
5. **Workflow permissions:** Under *Settings → Actions → General*, keep default `GITHUB_TOKEN` permissions **Read repository contents**.
6. **Merge method:** Prefer **Squash merge**. Note that in public PRs, intermediate commits can still remain accessible via PR commit refs—so always run `check_conventions.py --base origin/main --head HEAD --check-commits` **before pushing**.
