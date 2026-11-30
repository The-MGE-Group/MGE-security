# MGE Security

A security tester you can switch on for any MGE Group project. It has two parts:

- **Pull-request scan:** checks the code on every pull request, in about 1 to 2 minutes.
- **Weekly scan:** checks a running **test** deployment once a week. It refuses to run against
  any address you list as production.

Each run writes one plain-English report (job summary plus a downloadable copy). Serious
findings turn the check red and open a GitHub issue, and the issue closes itself once a later
scan no longer finds the problem. Why things are built this way: [docs/DECISIONS.md](docs/DECISIONS.md).
What's next: [docs/ROADMAP.md](docs/ROADMAP.md).

Separate from the security scans: [verification-kit/](verification-kit/README.md) sets up Claude Code's
verify-before-commit workflow in any project with one command.

## What the pull-request scan checks

| Check | Tool | Turns the check red when |
|---|---|---|
| Passwords and API keys in code, now or in the PR's commits | [Gitleaks](https://github.com/gitleaks/gitleaks) 8.30.1 | always |
| Keys confirmed to still work | [TruffleHog](https://github.com/trufflesecurity/trufflehog) 3.99.3 | always |
| Packages with a published vulnerability | [OSV-Scanner](https://github.com/google/osv-scanner) 2.7.0 | high or critical advisory |
| Packages reported as malicious (OpenSSF feed) | OSV-Scanner 2.7.0 | always |
| Licenses that can force you to publish your code | OSV-Scanner 2.7.0 with [deps.dev](https://deps.dev) data | GPL, AGPL, SSPL and similar (weak copyleft such as MPL and LGPL isn't reported: it's fine for using a library unchanged, and changing it makes nothing safer) |
| Risky code patterns | [Opengrep](https://github.com/opengrep/opengrep) 1.31.0, community security rules | rule marked ERROR |
| Next.js and Supabase mistakes (MGE rules, see below) | Opengrep 1.31.0, [rules/mge.yaml](rules/mge.yaml) | secret key reachable from the browser |
| List of every package (SBOM) | OSV-Scanner 2.7.0 | never (attached to the run as `sbom.cdx.json`) |

MGE rules:
- `mge-next-public-secret`: a `NEXT_PUBLIC_` or `VITE_` variable whose name says it's a secret.
- `mge-supabase-service-role-in-browser-code`: the Supabase secret key used in a `"use client"` file.
- `mge-supabase-getsession-on-server`: `getSession()` in Next.js server files (route handlers, middleware, server actions; reported, doesn't block).

## What the weekly scan checks

| Check | Tool | Notes |
|---|---|---|
| Cross-tenant access: can tenant A's user read or change tenant B's data, through the app's routes? | MGE access test ([scripts/access_test.py](scripts/access_test.py)) | Only the routes you list. Routes in `app/` that no test covers are listed in the report. |
| Role access: can a member do what only an admin may? | MGE access test | Same |
| Database leaks: can a user read another tenant's rows in Supabase directly? | MGE access test | Every table with a `tenant_id` column, as each test user and as a logged-out visitor |
| Problems visible from outside (missing protections, unsafe settings) | [ZAP](https://www.zaproxy.org/) 2.17.0 | `baseline` only looks. `full` also attacks, so test data may change. |
| Known flaws and exposed files | [Nuclei](https://github.com/projectdiscovery/nuclei) 3.11.1, templates 10.5.0 | Denial-of-service and fuzzing templates are excluded |
| HTTPS certificate and encryption | [testssl.sh](https://github.com/testssl/testssl.sh) 3.2.4 | On a `vercel.app` address this tests Vercel's settings, not your domain's |
| Database security settings | Supabase security advisor ([API](https://supabase.com/docs/reference/api/v1-get-security-advisors)) | Needs a token (see setup). Supabase marks this API "experimental". |
| Subdomains listed in public sources | [Subfinder](https://github.com/projectdiscovery/subfinder) 2.17.0 | Information only. It reads public lists and sends nothing to your servers. |

If any check crashes or can't log in, the run says "Could not finish". A broken scan is never a pass.

## What it does NOT check

A green check means these tools found nothing. It does not mean the software is secure.

- **Production.** The weekly scan only scans the test address you give it.
- **Untested routes and unwritten rules.** The access test proves exactly what it tests and
  nothing more. Business rules nobody wrote down can't be tested.
- **Logged-in pages, for ZAP and Nuclei, unless `scan_as` is set.** Without it they scan as a
  logged-out visitor. With it they log in as that one test user and also try the API's read
  routes found by `tenant_routes`. Pages only other roles can see are still not scanned.
- **Logic mistakes in general.** Code rules only know common patterns.
- **New or unpublished problems.** Vulnerabilities and malicious packages are only caught once reported.
- **Packages without a lockfile**, and **outdated packages** (Dependabot handles those, see below).
- **Secrets in unusual formats.** TruffleHog only reports keys it proved are live.
- **Legal advice.** License results come from deps.dev and can be wrong.

## Setup, once per client GitHub account

This repository is public, so any GitHub account or organization can use the scans. In the
client's organization (or the repo, for a personal account): **Settings**, **Actions**,
**General**, then choose **Allow all actions and reusable workflows** and **Save**
([GitHub docs](https://docs.github.com/en/actions/how-tos/reuse-automations/reuse-workflows)).

## Switching on the pull-request scan in a project

1. Copy [templates/mge-security.yml](templates/mge-security.yml) to `.github/workflows/mge-security.yml` in the project.
2. Merge it. Each pull request then shows a check called **security / Security scan**. Click
   **Details**, then **Summary**, to read the report.

To make GitHub refuse merges while the check is red, private repositories need GitHub Team or
Enterprise ([GitHub docs](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets)).
On the free plan the check still turns red, but merging is not stopped.

Settings (under `with:`): `block-on` (`critical`, `high` default, `medium`, `none`), `path`
(folder to scan, default `.`), `allowed-licenses`, `create-issues` (default `true`).

## Switching on Dependabot in a project (outdated packages)

1. Copy [templates/dependabot.yml](templates/dependabot.yml) to `.github/dependabot.yml` in the project.
2. In the project, go to **Settings**, then **Advanced Security** (called **Code security** on some
   accounts), and click **Enable** next to **Dependabot security updates**.

Dependabot then opens pull requests for old packages, waiting 14 days after each release.
Security fixes come straight away ([GitHub docs](https://docs.github.com/en/code-security/dependabot/working-with-dependabot/dependabot-options-reference)).

## Switching on the weekly scan in a project

You need a test deployment that never holds real customer data: a Vercel preview for a
staging branch, and a separate test Supabase project.

1. Copy [templates/mge-security-weekly.yml](templates/mge-security-weekly.yml) to
   `.github/workflows/mge-security-weekly.yml` and fill in the lines marked `CHANGE`.
2. Copy [templates/access-test.json](templates/access-test.json) to `.mge-security/access-test.json`
   and fill it in: the two test tenants, the test users, and the routes to try. For tenant
   reads, put a unique word in each tenant's test data and list it as `marker`. That lets the
   test prove the other tenant's data came back.
3. Add the secrets below to the project (**Settings**, **Secrets and variables**, **Actions**,
   **New repository secret**). Only the owner adds secrets.

| Secret | What it is |
|---|---|
| `VERCEL_AUTOMATION_BYPASS_SECRET` | Lets the scan past Vercel's preview protection. In Vercel: the project, **Settings**, **Deployment Protection**, **Protection Bypass for Automation** ([Vercel docs](https://vercel.com/docs/deployment-protection/methods-to-bypass-deployment-protection/protection-bypass-automation)) |
| `SUPABASE_ADVISOR_TOKEN` | A Supabase access token. If Supabase offers permission choices, give it only "advisors read" |
| `MGE_TEST_PASSWORD` | The test users' password. Use this one name for every user in `access-test.json`: a repo in another organization can only pass the three secrets listed here |

Options in `access-test.json`:
- `tenant_routes`: the test reads your API code, finds every route with the tenant in its address
  (for example `/v1/tenants/:tenantId/...`), and tries each one as a user of tenant A against tenant
  B. Any success is a critical finding. New routes are covered automatically, the next run.
- `scan_as`: a test user that ZAP and Nuclei log in as. Pick the user with the most access.
- `checks`: extra requests to try by hand, for example role checks inside one tenant.
- `database_check`: asks Supabase directly for other tenants' rows. Turn it off (`false`) when the
  app's tables are not exposed through Supabase's public API.
- Emails and the Supabase public key may be written in the file; passwords always come from secrets.

Rules for the access test:
- Use test users and test data only. A `DELETE` or `POST` check that wrongly succeeds really
  changes the test data.
- Each test user needs at least one `"expect": "allowed"` check. If that fails, the login is
  broken and the run says "Could not finish" instead of passing.

## Seeing results in MGE Admin

MGE Admin's **Security** page reads every repository in the organization through GitHub's API:
the newest run of `mge-security.yml` and `mge-security-weekly.yml` on the default branch, the
`findings.json` inside that run's report (`mge-security-report` or `mge-security-weekly-report`),
Dependabot's open pull requests and alerts, and the issues labelled `mge-security`. It shows them in
plain words, says what needs doing first, and can merge Dependabot updates and start a scan
(`workflow_dispatch`, so keep that trigger in both templates).

`findings.json` is therefore read by another program. Keep these fields and their meaning:
`tools` (tool name to `ok...`, `skipped...` or a failure message), `blocking`, and per finding
`tool`, `severity`, `title`, `where`, `proof`, `fix`, `id`, `blocks`. Adding fields is fine. Titles
starting `Risky code pattern: <rule>` and `License risk: <package> uses <license>` are matched to
plain explanations there (`src/lib/security/report.ts` in mge-sign).

## Fixing findings with Claude

**Any repository, nothing to install:** MGE Admin starts [fix-repo.yml](.github/workflows/fix-repo.yml)
here with the repository's name. It checks that repository out with the organization's MGE Admin
token, runs Claude on it, pushes a branch and opens the pull request there; the repository's own scan
and build run on it, and MGE Admin shows Merge once they pass. MGE Admin writes the two secrets it
needs here (`ANTHROPIC_API_KEY` and `MGE_FIX_TOKEN`, its GitHub token) each time it starts a fix, so
a new client repository works as soon as it has a code scan. Only workflows in this repository can
use those secrets, and only organization members can change them. The per-repository
[fix.yml](.github/workflows/fix.yml) below still works where it is installed.


Lower-level notes pile up (hundreds of "HTML built from text" and the like) and nobody opens a code
editor for them. MGE Admin's Security page has **Fix with Claude** for them: it starts
[fix.yml](.github/workflows/fix.yml) in the project, which

1. takes the findings you picked from the newest scan of the default branch,
2. has Claude ([Claude Code GitHub Action](https://github.com/anthropics/claude-code-action) v1.0.290)
   fix each real problem with the smallest change, or mark a false alarm with a `nosemgrep` comment and
   a reason, then run the project's own type check, lint and tests,
3. opens a pull request labelled `mge-security-fix` with a plain-English summary, and
4. starts the MGE Security scan on it. Merge it from MGE Admin once the scan and the build pass.

Claude only edits files and runs the project's checks: no git, no `gh`, no token. It can't change
`.github/`, `package.json` or the lockfile (the workflow drops such changes). Licenses and leaked keys
are never handed to it: a person decides those.

Switch it on in a project:
1. Copy [templates/mge-security-fix.yml](templates/mge-security-fix.yml) to `.github/workflows/mge-security-fix.yml`.
2. Add an `ANTHROPIC_API_KEY` secret: once for the organization (**Organization settings**, **Secrets and
   variables**, **Actions**, **New organization secret**, repository access: all private repositories), or
   per project.
3. Once for the organization: **Settings**, **Actions**, **General**, tick **Allow GitHub Actions to create
   and approve pull requests**, and Save. Without it the workflow can't open the pull request.

Each run costs Claude usage on that key; a few hundred notes is one run.

## When a finding is a false alarm

- Gitleaks: add the line shown in the report to `.gitleaksignore` in the project.
- Opengrep: put `// nosemgrep: <rule-name> -- <reason>` on the flagged line or the line above. The rule
  name must come first, because every word after the colon is read as a rule name.
- OSV-Scanner: add the advisory to `osv-scanner.toml` next to the lockfile, with a reason and an
  end date (`ignoreUntil`) ([how](https://google.github.io/osv-scanner/configuration/)). If it has no
  fix and can't be triggered in any project, add it once to [rules/osv-exceptions.toml](rules/osv-exceptions.toml)
  instead: that list applies to every project, and each entry must end within 90 days.
  Every report lists the advisories allowed this way.
- Then close the GitHub issue. A closed issue is never reopened for the same finding.

## How we know it works

The [Self-test](.github/workflows/self-test.yml) runs on every change here and fails unless
every planted problem is found and the clean versions pass:

- [fixtures/vulnerable](fixtures/vulnerable) and [fixtures/clean](fixtures/clean) test the pull-request scan.
- [fixtures/live](fixtures/live) is a small fake app and fake Supabase. It is started with planted
  problems and then locked down, to test the weekly scan.
- The production guard is tested separately, and so is the issue code, against a fake GitHub
  (opening once, never reopening a closed issue, closing only when the tool ran cleanly).
- The Supabase advisor can't run without a real project, so only its report handling is tested,
  using sample output.

## Files

- `.github/workflows/pr-scan.yml` and `weekly-scan.yml` are what projects call. Blocks between
  `>>> BEGIN` and `<<< END` lines are copied in from `scripts/` and `rules/`: edit those files,
  then run `python3 scripts/build.py`.
- `templates/` holds the files a project copies.
- `fixtures/` holds the test projects.
