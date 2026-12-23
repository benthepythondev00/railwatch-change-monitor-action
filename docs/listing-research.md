# Listing research: RailWatch Change Monitor: Field-Level Diff Alerts (GitHub Marketplace Actions)

Date: 2026-12-23
Store: GitHub Marketplace Actions (https://github.com/marketplace?type=actions)

## Search terms

- `railwatch`: rank before: not found of 0 (GitHub Marketplace Actions search returned "No results" on 2026-12-23)
- `listingrail`: rank before: not found of 0
- `change monitor`: rank before: not found of 19
- `website change monitor`: rank before: not found of 3
- `price monitor`: rank before: not found of 4
- `urlwatch`: rank before: not found of 1

The Monitoring category lists 839 actions and Utilities lists 10,922 actions on 2026-12-23.

## Rivals

Opened on GitHub Marketplace on 2026-12-23:

- [URLWatch Website Change Detector](https://github.com/marketplace/actions/urlwatch-website-change-detector): "Monitor web pages for changes using urlwatch with GitHub Actions"; free Marketplace Action ($0, GitHub Actions runner minutes depend on the GitHub plan); 2 GitHub stars, 0 forks, 1 open issue (Renovate dependency dashboard) and 3 open pull requests; leads with full urlwatch YAML configuration (`urls` and `settings` inputs) and cache preservation.
- [Website change monitor action](https://github.com/marketplace/actions/website-change-monitor-action): "Monitors the contents of a website and sends you a notification whenever it changes"; free Marketplace Action; 1 GitHub star, repository archived, 0 open issues; leads with free scheduled page checks, Discord and Slack webhooks, and requires a personal access token with read and write access to Variables.
- [Page Change Monitor: Website Diff Alerts](https://github.com/marketplace/actions/page-change-monitor-website-diff-alerts): "Detect changes on any web page (text, prices, terms) on a schedule; get the diff as outputs or a failing check"; free Action with Apify Actor usage (README: about $0.11 per month for 5 pages once daily plus $0.01 per real change); 0 GitHub stars; leads with text, price and screenshot diffs, noise filtering and Apify-backed runs.
- [ComparEdge SaaS Price Check](https://github.com/marketplace/actions/comparedge-saas-price-check): "Check current SaaS pricing data from ComparEdge. Monitor price changes for your tech stack"; free Action, says no API key required; 4 GitHub stars; leads with SaaS vendor price checks against the ComparEdge catalog.

## Applied

- Title: `RailWatch Change Monitor: Field-Level Diff Alerts` (49 characters)
- Repository: `benthepythondev00/railwatch-change-monitor-action` with root `action.yml`, tag `v1.0.0`, `uses: benthepythondev00/railwatch-change-monitor-action@v1.0.0`
- Headline (169 characters): `Fetch structured RailWatch change diffs (rent drops, Best Buy Open-Box, 1688 price cuts, jobs and stock signals) as JSON, CSV and a Slack-ready digest. Free, no API key.`
- Description: leads with structured field-level change rows instead of whole-page text diffs; covers 10 keyless datasets, named change types with before and after values, change type, minimum percent and keyword filters, local JSON dedupe state, JSON and CSV exports, a Slack-ready digest and GitHub step summary; hosted plans $0/$9/$29/$99.
- Categories: Primary `Monitoring`, Another category `Utilities`
- Why: the main Marketplace search `website change monitor` has only 3 actions, all generic page or urlwatch diffs. One repository is archived, one requires a paid Apify account and token, and none publishes named change types or before and after fields with a local dedupe state. This Action is keyless, filters on named fields and ships CC BY 4.0 sample rows, while pointing to the hosted RailWatch service for live alerts.

## Feature baseline

- Free GitHub Marketplace Action: baseline (4 of 4 rivals are free to add on Marketplace); ours: yes, no payment and no API key, tested by `tests/test_bundle.py::test_action_metadata_contract` and the three live runs in `examples/`.
- Runs on a schedule in GitHub Actions: baseline (4 of 4 rivals run inside workflows with schedule snippets in their READMEs); ours: yes, cron quick start with `actions/cache` for state, tested by the live runner runs in `examples/`.
- No external account or paid run service required: baseline (1 of 4 rivals says no API key; Website change monitor needs a personal access token with Variables write, Page Change Monitor needs an Apify account and token, URLWatch can hold secrets for filters); ours: yes, public datasets need no key or account, tested by live dataset fetches on 2026-12-23.
- Page, text or catalog change detection: baseline (3 of 4 rivals detect page or urlwatch changes; ComparEdge checks a SaaS price catalog); ours: yes, structured field-level rows with named `change_type` values, tested by `test_filter_dedupe_outputs_and_digest` and the live examples.
- Automation outputs or notifications: baseline (3 of 4 rivals publish outputs, webhooks or cost reports); ours: yes, eight GitHub outputs, JSON and CSV files, plain-text digest and Markdown step summary, tested by `test_filter_dedupe_outputs_and_digest`.
- Named field-level change types with before and after values: differentiator (0 of 4 rivals publishes named change types or before and after field values); ours: yes, 16 change types across 10 datasets, tested by `test_supported_datasets_are_documented_in_action` and the live examples.
- Local JSON dedupe state with configurable window: differentiator (0 of 4 rivals exposes a local seen-key state file with a retention window); ours: yes, `state_path` and `dedupe_days`, tested by `test_only_new_state_dedupe_and_prune`.
- Wholesale 1688 supplier, MOQ and CNY price fields: differentiator (0 of 4 rivals covers 1688 factory MOQ or supplier fields); ours: yes, dedicated 1688 columns and CSV fallback, tested by `test_keyword_and_1688_csv_columns`.
- Hosted upgrade with Slack, Discord, Telegram and signed webhooks: differentiator among these open-source Actions (0 of 4 lists a hosted chat and signed webhook plan); ours: yes, README hosted plans table matches `railwatch/config.py` and live https://alerts.listingrail.com/ plans, tested by `test_readme_license_llms_workflows_and_examples`.

## AI search (GEO/AEO)

- "Is there a GitHub Action for structured website change alerts instead of screenshots?": answered by the README first paragraph, `action.yml` description and README FAQ "How does it differ from generic page change Actions?"
- "Does a website change monitor GitHub Action need an API key or account?": answered by the README quick start and README FAQ "Does this Action need a RailWatch account or API key?"
- "How do I get rent drop or Best Buy Open-Box alerts as JSON or CSV in GitHub Actions?": answered by the README sample rows section and `examples/real-run-rent-drops.json`, `examples/real-run-bestbuy.json`.
- "How do I avoid duplicate change alerts across scheduled runs?": answered by the README inputs and dedupe section and FAQ "How do I avoid repeat alerts on a schedule?"
- "How much does RailWatch cost and is there a free tier?": answered by the README hosted plans table ($0, $9/mo or $86/yr, $29/mo or $278/yr, $99/mo or $950/yr) and `llms.txt`.
- "What change types can RailWatch detect?": answered by the README change types paragraph and FAQ "Which change types and datasets are supported?"

## Rank after live

(staged 2026-12-23: public repository https://github.com/benthepythondev00/railwatch-change-monitor-action has root action.yml, CI and Release CI workflows, a non-draft v1.0.0 release and a verified live run. The Marketplace publish checkbox requires the repository owner to accept the GitHub Marketplace Developer Agreement and complete the interactive 2FA release step "Publish this Action to the GitHub Marketplace", so the listing is not live yet. Day 7 and day 30 rank reads are appended here by the engine after the public listing renders.)
