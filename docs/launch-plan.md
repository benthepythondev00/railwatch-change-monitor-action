# Launch week: RailWatch Change Monitor: Field-Level Diff Alerts (GitHub Marketplace Actions)

Date: 2026-12-23

## Day 1

- Engine job creates the public repository https://github.com/benthepythondev00/railwatch-change-monitor-action, pushes the verified bundle (root `action.yml`, runner, tests, examples, README, LICENSE, llms.txt), waits for CI and Release CI to pass and creates the non-draft `v1.0.0` release.
- Ben accepts the GitHub Marketplace Developer Agreement and completes the interactive 2FA release publish step for `v1.0.0` on https://github.com/benthepythondev00/railwatch-change-monitor-action/releases/edit/v1.0.0: check "Publish this Action to the GitHub Marketplace", set Primary category `Monitoring`, Another category `Utilities`, keep tag `v1.0.0` and title `v1.0.0: RailWatch Change Monitor: Field-Level Diff Alerts`, then click `Publish release`.
- Engine job verifies anonymously that https://github.com/marketplace/actions/railwatch-change-monitor-action returns HTTP 200 and shows the expected action name, description, categories, README and repository link before reporting a live listing.

## Day 2-3

- Engine job reads GitHub repository traffic (views, clones), stars, forks and issue activity for `railwatch-change-monitor-action`.
- Engine job checks Marketplace search ranks for `railwatch`, `change monitor`, `website change monitor`, `price monitor`, `urlwatch` and `monitor website` and updates `docs/listing-research.md`.
- Engine job confirms the live listing page renders the README screenshot and action description, and confirms `https://alerts.listingrail.com/datasets/` still returns all 10 datasets with matching `change_type` and field names.
- Draft for Ben only: one short factual note in a GitHub Actions or monitoring community thread where someone asks about urlwatch alternatives or structured change diffs, disclosing authorship and linking the Marketplace listing. No unsolicited posts, no fake stars or reviews.

## Day 4-7

- Engine job runs one live check with `scripts/railwatch_change_alerts.py --vertical all --no-only-new` and refreshes `examples/` if live dataset rows changed.
- Engine job reads repository views and clones again, checks new issues for setup questions and fixes any reported dataset or runner problem in main.
- Engine job reads reference visits from `github.com`, `github.com/marketplace/actions/railwatch-change-monitor-action` or `utm_source=github_marketplace` on https://alerts.listingrail.com/, plus free-watch signups and checkout starts. Mark live QA with `X-IE-Probe: 1` and exclude probes, QA and internal users.
- Draft for Ben only: one follow-up post with a real sample row (The Bowie Residences 2650 to 2375 USD, -10.38 percent) once external usage data exists. Do not claim users, stars or revenue that are not measured.

## Measure

- Public Marketplace listing HTTP 200 with the correct action name, categories and repository link by day 2 after Ben's publish.
- GitHub repository views: at least 40 by day 7.
- GitHub clones: at least 8 by day 7.
- External first use: at least 1 workflow reference or repository clone from another account by day 30.
- Attributed landing or signup: at least 1 attributed visit or free-watch signup on https://alerts.listingrail.com/ by day 30.
- Spend: $0; kill threshold: if 0 external uses after 30 days live, keep the repository and listing live at $0 and do not build additional Marketplace Actions without a separate approved job.
