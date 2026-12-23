# RailWatch Change Monitor: Field-Level Diff Alerts

RailWatch Change Monitor is a free composite GitHub Action that reads RailWatch's public change-diff datasets and turns them into filtered JSON, CSV and a Slack-ready digest. It needs no API key and no account.

The datasets cover apartment rent drops, Best Buy Open-Box arrivals, 1688 factory price and MOQ changes, tech hiring and website stack changes, Yahoo Finance signals, Reddit mentions, Cars.com price cuts, Airbnb nightly rates, AliExpress SKUs and multi-portal B2B property feeds. Rows use named fields such as `price_drop`, `new_listing`, `open_box_arrival`, `restock`, `moq_drop`, `new_job`, `tech_added`, `analyst_update`, `volume_spike` and `engagement_spike`.

Whole-page diff Actions ask you to maintain YAML URL lists and then alert on layout changes. This Action reads pre-structured change rows with before and after values, so a workflow can filter by change type, minimum percent move, keyword and run state before it posts anything.

The datasets are deterministic sample snapshots published by [RailWatch by Listingrail](https://alerts.listingrail.com/). Live monitoring of your own query with scheduled checks and Email, Slack, Discord, Telegram or HMAC-SHA256 signed webhook delivery is available on the hosted service at [alerts.listingrail.com](https://alerts.listingrail.com/).

![RailWatch hosted rent-drop monitor page](docs/screenshot-rent-drops.png)

## Quick start

Add this workflow at `.github/workflows/railwatch.yml`:

```yaml
name: RailWatch change diffs

on:
  schedule:
    - cron: "0 13 * * 1-5"
  workflow_dispatch:

jobs:
  railwatch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/cache@v4
        with:
          path: railwatch-seen.json
          key: railwatch-seen-${{ github.run_id }}
          restore-keys: railwatch-seen-
      - uses: benthepythondev00/railwatch-change-monitor-action@v1.0.0
        with:
          vertical: "real-estate-rent-drops"
          change_types: "price_drop,new_listing"
          min_delta_pct: "5"
          keyword: ""
          limit: "50"
          only_new: "true"
          state_path: "railwatch-seen.json"
          dedupe_days: "30"
          output_path: "railwatch-diffs.json"
          csv_path: "railwatch-diffs.csv"
```

The Action writes `output_path` (JSON object with metadata and a `rows` array), `csv_path` (flat CSV with named before and after columns), a Markdown summary to the job's step summary and these outputs:

| Output | Example | Meaning |
| --- | --- | --- |
| `count` | `2` | Rows saved after filters and dedupe |
| `matched` | `4` | Rows that matched filters before dedupe |
| `digest` | `RailWatch: 2 new change rows...` | Plain-text digest for Slack, Telegram, email or a pull request comment |
| `output_path` | `railwatch-diffs.json` | Path of the written JSON file |
| `csv_path` | `railwatch-diffs.csv` | Path of the written CSV file |
| `state_path` | `railwatch-seen.json` | Path of the dedupe state file |
| `verticals` | `real-estate-rent-drops` | Comma-separated dataset slugs fetched |
| `attribution` | `Powered by RailWatch by Listingrail...` | CC BY 4.0 credit line for the sample rows |

Keep `state_path` between scheduled runs with `actions/cache`, `actions/upload-artifact` and `download-artifact`, or a branch you control. Without persisted state, every run reports the same rows again.

## Inputs

| Input | Default | Description |
| --- | --- | --- |
| `vertical` | `real-estate-rent-drops` | Dataset slug or `all`. Supported: `real-estate-rent-drops`, `best-buy-open-box-drops`, `tech-hiring-stack-alerts`, `yahoo-finance-alerts`, `reddit-alerts`, `cars-com-alerts`, `airbnb-search-saas`, `aliexpress-product-saas`, `managed-data-feed-saas`, `1688-image-search-saas` |
| `change_types` | empty | Comma-separated change types to keep, for example `price_drop,new_listing` |
| `min_delta_pct` | `0` | Minimum absolute `delta_pct` to keep. `10` keeps rows that moved 10 percent or more in either direction. `0` disables it |
| `keyword` | empty | Case-insensitive keyword matched against title, details, identity, source URL and supplier name |
| `limit` | `50` | Maximum saved rows per run, `1` to `500`. Newest rows are kept first |
| `only_new` | `true` | Drop rows already recorded in `state_path` within `dedupe_days` |
| `state_path` | `railwatch-seen.json` | JSON file holding seen keys and timestamps |
| `dedupe_days` | `30` | Days a seen key stays suppressed, `1` to `3650` |
| `output_path` | `railwatch-diffs.json` | JSON output path |
| `csv_path` | `railwatch-diffs.csv` | CSV output path |
| `base_url` | `https://alerts.listingrail.com` | RailWatch origin URL, change only for a self-hosted instance or test mirror |

## Sample rows from a real run

The repository ships three full live runs from 2026-12-23 in `examples/`:

- `examples/real-run-rent-drops.json` and `.csv`: 4 Austin rental rows, including The Bowie Residences at 2,650 to 2,375 USD (-10.38%) and a new East 6th listing at 2,195 USD.
- `examples/real-run-1688.json` and `.csv`: 4 factory rows, including MagSafe travel stands at 46.5 to 38.8 CNY (-16.56%, MOQ 50) and an MOQ drop from 200 to 50 units.
- `examples/real-run-bestbuy.json` and `.csv`: 4 Best Buy rows, including a MacBook Pro 14-inch Open-Box Excellent arrival at 1,999.99 to 1,549.99 USD (-22.50%).

The JSON document shape:

```json
{
  "source": "RailWatch by Listingrail",
  "source_url": "https://alerts.listingrail.com/",
  "attribution": "Powered by RailWatch by Listingrail: https://alerts.listingrail.com/",
  "license": "CC BY 4.0 (Creative Commons Attribution 4.0 International)",
  "generated_at": "2026-12-23T12:50:00Z",
  "verticals": ["real-estate-rent-drops"],
  "filters": {"change_types": ["price_drop"], "min_delta_pct": 5.0, "keyword": ""},
  "matched": 2,
  "count": 2,
  "rows": [
    {
      "detected_at": "2026-11-24T10:15:00Z",
      "change_type": "price_drop",
      "identity": "listing:zmp-4891204",
      "title": "The Bowie Residences - 2 Bed / 2 Bath (Downtown Austin)",
      "previous_value": 2650,
      "current_value": 2375,
      "delta_amount": -275,
      "delta_pct": -10.38,
      "currency": "USD",
      "details": "2 bd / 2 ba / 1,084 sq ft / Available Dec 1",
      "source_url": "https://www.zumper.com/apartments-for-rent/austin-tx",
      "dataset_id": "real-estate-rent-drops",
      "dedupe_key": "real-estate-rent-drops:listing:zmp-4891204"
    }
  ]
}
```

Each row keeps the original dataset fields and adds `dataset_id` and `dedupe_key`. The CSV export uses fixed columns (`dataset_id`, `change_type`, `identity`, `detected_at`, `title`, `previous_value`, `current_value`, `delta_amount`, `delta_pct`, `currency`, `details`, `source_url`) plus the 1688 supplier and wholesale columns and an `extra_json` column for any future fields. For 1688 rows, `previous_value` and `current_value` map to the CNY price and `currency` is `CNY`.

The digest lists up to 25 rows, then notes how many more are in the output files.

## Run from the command line

Python 3.9 or newer is the only requirement. The runner uses the standard library.

```bash
python3 scripts/railwatch_change_alerts.py \
  --vertical real-estate-rent-drops \
  --change-types price_drop \
  --min-delta-pct 5 \
  --no-only-new \
  --output railwatch-diffs.json \
  --csv-output railwatch-diffs.csv
```

Use `--vertical all` to fetch all 10 datasets. `--dry-run` prints the resolved dataset URLs and filters without making an HTTP request. `--only-new` is the default and reads and writes `--state-path`.

## How filters and dedupe work

1. Fetch each selected dataset from `{base_url}/datasets/{vertical}.json`.
2. Keep rows that match `change_types`, then `min_delta_pct`, then `keyword`. Rows with a null `delta_pct` are dropped when `min_delta_pct` is above 0.
3. Sort matches by `detected_at` descending, then dataset and identity.
4. When `only_new` is true, drop rows whose `dataset_id:identity` key is in `state_path` within `dedupe_days`, prune older entries, then record the saved rows with the current UTC timestamp.
5. Apply `limit` and write the JSON, CSV, digest, outputs and step summary.

An invalid state file, unknown dataset, malformed dataset JSON or HTTP error exits non-zero with a message. The runner retries transient HTTP 5xx and connection failures twice before it fails.

## Hosted RailWatch plans

The GitHub Action and its sample datasets are free. Live monitors on the hosted service use these plans:

| Plan | Price | Watches | Check interval | Channels |
| --- | --- | --- | --- | --- |
| Free Trial | $0/mo, no card | 3 | 6 hours | Email |
| Starter | $9/mo ($86/yr) | 10 | 15 minutes | Email, Slack, Discord, Telegram |
| Pro | $29/mo ($278/yr) | 35 | 5 minutes | All channels plus JSON webhooks and API |
| Agency | $99/mo ($950/yr) | 150 | 5 minutes | All channels plus white-label and API |

Annual prepaid plans save 20 percent. Plans are set on the hosted site at https://alerts.listingrail.com/ and match `railwatch/config.py`.

## FAQ

**Does this Action need a RailWatch account or API key?**
No. It reads the public sample datasets at `https://alerts.listingrail.com/datasets/<slug>.json`. No account, token or secret is required.

**Is this a live website monitor?**
The Action works on RailWatch's published sample change-diff snapshots, which are refreshed with real vertical data. For live checks of your own rental search, SKU, URL or keyword with alerts to Email, Slack, Discord, Telegram or webhooks, use the hosted RailWatch service.

**How does it differ from generic page change Actions?**
Generic actions compare raw page text or screenshots and need per-page configuration. This Action reads named field changes (`price_drop`, `open_box_arrival`, `new_job`, `tech_added`, `moq_drop`, `analyst_update` and others) with before and after values, so filters and downstream steps can work on structured fields.

**How do I avoid repeat alerts on a schedule?**
Keep `state_path` between runs with `actions/cache` and leave `only_new` set to `true`. The runner stores each saved `dataset_id:identity` key with a UTC timestamp and suppresses it for `dedupe_days`.

**Which change types and datasets are supported?**
Ten datasets are supported. Change types include `price_drop`, `new_listing`, `open_box_arrival`, `restock`, `moq_drop`, `new_supplier`, `new_job`, `tech_added`, `tech_removed`, `analyst_update`, `volume_spike`, `sentiment_shift`, `valuation_change`, `news_alert`, `engagement_spike` and `details_changed`.

**What license applies to the data?**
The Action code is MIT. Sample rows from RailWatch are CC BY 4.0 and keep the attribution line `Powered by RailWatch by Listingrail: https://alerts.listingrail.com/` in the JSON document, digest and step summary.

## Support and legal

- Support: hello@listingrail.com
- Hosted service: https://alerts.listingrail.com/
- Privacy policy: https://alerts.listingrail.com/privacy
- Terms: https://alerts.listingrail.com/terms
- Dataset catalog: https://alerts.listingrail.com/datasets/

Report a bug or request a dataset at https://github.com/benthepythondev00/railwatch-change-monitor-action/issues.
