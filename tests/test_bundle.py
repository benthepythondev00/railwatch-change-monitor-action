#!/usr/bin/env python3
"""Offline tests for the RailWatch Change Monitor GitHub Action bundle."""
from __future__ import annotations

import csv
import contextlib
import io
import json
import pathlib
import re
import subprocess
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import railwatch_change_alerts as rw  # noqa: E402


def dataset(slug: str, records: list[dict]) -> dict:
    return {
        "dataset_id": slug,
        "name": f"{slug} sample dataset",
        "description": "Fixture dataset for offline tests.",
        "version": "2026-12-23",
        "license": rw.LICENSE_URL,
        "license_name": rw.LICENSE_NAME,
        "is_accessible_for_free": True,
        "publisher": rw.SOURCE_NAME,
        "records": records,
    }


RENT_RECORDS = [
    {
        "detected_at": "2026-11-24T10:15:00Z",
        "change_type": "price_drop",
        "identity": "listing:zmp-4891204",
        "title": "The Bowie Residences — 2 Bed / 2 Bath (Downtown Austin)",
        "previous_value": 2650,
        "current_value": 2375,
        "delta_amount": -275,
        "delta_pct": -10.38,
        "currency": "USD",
        "details": "2 bd · 2 ba · 1,084 sq ft · Available Dec 1",
        "source_url": "https://www.zumper.com/apartments-for-rent/austin-tx",
    },
    {
        "detected_at": "2026-11-24T10:05:00Z",
        "change_type": "price_drop",
        "identity": "listing:zmp-4890991",
        "title": "Mueller Park Flats — 1 Bed / 1 Bath (Mueller)",
        "previous_value": 1825,
        "current_value": 1695,
        "delta_amount": -130,
        "delta_pct": -7.12,
        "currency": "USD",
        "details": "1 bd · 1 ba",
        "source_url": "https://www.zumper.com/apartments-for-rent/austin-tx",
    },
    {
        "detected_at": "2026-11-24T09:30:00Z",
        "change_type": "new_listing",
        "identity": "listing:zmp-4894812",
        "title": "East 6th Loft — 2 Bed / 1.5 Bath (East Cesar Chavez)",
        "previous_value": None,
        "current_value": 2195,
        "delta_amount": None,
        "delta_pct": None,
        "currency": "USD",
        "details": "2 bd · 1.5 ba · Pet friendly",
        "source_url": "https://www.zumper.com/apartments-for-rent/austin-tx",
    },
]

BESTBUY_RECORDS = [
    {
        "detected_at": "2026-11-24T10:10:00Z",
        "change_type": "open_box_arrival",
        "identity": "sku:6602741:ob:Excellent",
        "title": 'Apple MacBook Pro 14" M4 Pro (24GB / 1TB) — Open-Box Excellent',
        "previous_value": 1999.99,
        "current_value": 1549.99,
        "delta_amount": -450.0,
        "delta_pct": -22.5,
        "currency": "USD",
        "details": "SKU 6602741 · Open-Box Excellent",
        "source_url": "https://www.bestbuy.com/site/6602741.p",
    }
]

DATA_1688_RECORDS = [
    {
        "detected_at": "2026-12-09T09:15:00Z",
        "change_type": "price_drop",
        "identity": "evt_1688_001",
        "title": "MagSafe Aluminum Foldable Travel Stand (3-in-1 Qi2)",
        "supplier_name": "Dongguan Keyuan Precision Electronics Co., Ltd.",
        "supplier_years": 6,
        "repeat_buyer_rate_pct": 38.4,
        "previous_price_cny": 46.5,
        "current_price_cny": 38.8,
        "previous_price_usd": 6.41,
        "current_price_usd": 5.35,
        "delta_pct": -16.56,
        "moq_before": 50,
        "moq_after": 50,
        "similarity_score": 0.96,
        "details": "Factory unit price dropped to ¥38.80 at MOQ 50.",
        "source_url": "https://detail.1688.com/offer/782941052318.html",
    }
]

FIXTURES: dict[str, list[dict]] = {
    "real-estate-rent-drops": RENT_RECORDS,
    "best-buy-open-box-drops": BESTBUY_RECORDS,
    "1688-image-search-saas": DATA_1688_RECORDS,
    "tech-hiring-stack-alerts": [
        {
            "detected_at": "2026-11-24T10:05:00Z",
            "change_type": "tech_added",
            "identity": "domain:ramp.com",
            "title": "ramp.com — Tech Stack Change (+Snowflake, +Segment)",
            "previous_value": "Mixpanel",
            "current_value": "Snowflake, Segment",
            "delta_amount": None,
            "delta_pct": None,
            "currency": "USD",
            "details": "Added: Snowflake, Segment",
            "source_url": "https://ramp.com/",
        }
    ],
    "yahoo-finance-alerts": [
        {
            "detected_at": "2026-12-05T15:30:00Z",
            "change_type": "analyst_update",
            "identity": "symbol:nvda",
            "title": "NVDA — NVIDIA Corporation (Consensus Target Raised)",
            "previous_value": 162.5,
            "current_value": 178.4,
            "delta_amount": 15.9,
            "delta_pct": 9.78,
            "currency": "USD",
            "details": "58 covering analysts",
            "source_url": "https://finance.yahoo.com/quote/NVDA",
        }
    ],
    "reddit-alerts": [
        {
            "detected_at": "2026-12-09T14:20:00Z",
            "change_type": "new_listing",
            "identity": "id:1ygp9k2",
            "title": "Anyone switched off Visualping?",
            "previous_value": "New thread",
            "current_value": "r/SaaS · 14 upvotes",
            "delta_amount": None,
            "delta_pct": None,
            "currency": "",
            "details": "u/ops_dan · Keywords: visualping",
            "source_url": "https://www.reddit.com/r/SaaS/comments/1ygp9k2/",
        }
    ],
    "cars-com-alerts": [
        {
            "detected_at": "2026-12-09T15:10:00Z",
            "change_type": "price_drop",
            "identity": "vin:4t1g11bk4mu046182",
            "title": "USED 2021 Toyota Camry SE AWD — 67,953 mi",
            "previous_value": 23494,
            "current_value": 21994,
            "delta_amount": -1500,
            "delta_pct": -6.38,
            "currency": "USD",
            "details": "Great Deal",
            "source_url": "https://www.cars.com/vehicledetail/4t1g11bk4mu046182/",
        }
    ],
    "airbnb-search-saas": [
        {
            "detected_at": "2026-12-10T10:20:00Z",
            "change_type": "price_drop",
            "identity": "listing_id:1461455355273609571",
            "title": "Mitte Loft Apartment — 2 Nights Total",
            "previous_value": 284,
            "current_value": 242,
            "delta_amount": -42,
            "delta_pct": -14.79,
            "currency": "USD",
            "details": "2 nights · 2 adults",
            "source_url": "https://www.airbnb.com/rooms/1461455355273609571",
        }
    ],
    "aliexpress-product-saas": [
        {
            "detected_at": "2026-12-10T09:20:00Z",
            "change_type": "price_drop",
            "identity": "sku:1005006959700436:12000045348692436",
            "title": "QCY MeloBuds Pro ANC Bluetooth 5.3 Earbuds",
            "previous_value": 31.74,
            "current_value": 25.47,
            "delta_amount": -6.27,
            "delta_pct": -19.75,
            "currency": "USD",
            "details": "QCY Official Store",
            "source_url": "https://www.aliexpress.com/item/1005006959700436.html",
        }
    ],
    "managed-data-feed-saas": [
        {
            "detected_at": "2026-12-10T06:20:13Z",
            "change_type": "price_drop",
            "identity": "feed:rightmove:95591955",
            "title": "Flat 9 David Mews, Manchester",
            "previous_value": 90000,
            "current_value": 80000,
            "delta_amount": -10000,
            "delta_pct": -11.11,
            "currency": "GBP",
            "details": "source: rightmove",
            "source_url": "https://www.rightmove.co.uk/properties/95591955",
        }
    ],
}


class Handler(BaseHTTPRequestHandler):
    requests: list[dict] = []
    fail_paths: dict[str, list[int]] = {}

    def log_message(self, *args):  # noqa: ANN002
        return

    def do_GET(self):  # noqa: N802
        type(self).requests.append({"path": self.path, "ua": self.headers.get("User-Agent", "")})
        plans = self.fail_paths.get(self.path)
        if plans:
            code = plans.pop(0)
            self.send_response(code)
            self.end_headers()
            self.wfile.write(b'{"detail":"fixture"}')
            return
        slug = self.path.rsplit("/", 1)[-1]
        if not self.path.startswith("/datasets/") or not slug.endswith(".json"):
            self.send_response(404)
            self.end_headers()
            return
        slug = slug[:-5]
        if slug == "bad-json":
            body = b"not-json"
        elif slug == "bad-shape":
            body = json.dumps({"dataset_id": slug, "records": "nope"}).encode()
        elif slug in FIXTURES:
            body = json.dumps(dataset(slug, FIXTURES[slug])).encode()
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b'{"detail":"Dataset not found"}')
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def parse_github_output(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = lines[index]
        if "<<" in line:
            key, marker = line.split("<<", 1)
            index += 1
            body = []
            while index < len(lines) and lines[index] != marker:
                body.append(lines[index])
                index += 1
            values[key] = "\n".join(body)
        elif "=" in line:
            key, value = line.split("=", 1)
            values[key] = value
        index += 1
    return values


class ActionBundleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{cls.server.server_port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def setUp(self):
        Handler.requests = []
        Handler.fail_paths = {}
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tmp = pathlib.Path(self.temp.name)

    def path(self, name: str) -> str:
        return str(self.tmp / name)

    def test_parse_and_validation_helpers(self):
        self.assertEqual(rw.parse_change_types(" Price_Drop, new_listing ,price_drop,"), ["price_drop", "new_listing"])
        self.assertEqual(rw.resolve_verticals("1688-image-search-saas"), ["1688-image-search-saas"])
        self.assertEqual(rw.resolve_verticals("all"), list(rw.SUPPORTED_DATASETS))
        with self.assertRaises(rw.InputError):
            rw.resolve_verticals("nope")
        self.assertEqual(rw.parse_limit(500), 500)
        for bad in ("0", "501", "x"):
            with self.assertRaises(rw.InputError):
                rw.parse_limit(bad)
        self.assertEqual(rw.parse_dedupe_days(3650), 3650)
        for bad in ("0", "3651", "x"):
            with self.assertRaises(rw.InputError):
                rw.parse_dedupe_days(bad)
        self.assertEqual(rw.parse_min_delta_pct("10.5"), 10.5)
        for bad in ("-1", "nan", "inf", "x", "100001"):
            with self.assertRaises(rw.InputError):
                rw.parse_min_delta_pct(bad)
        self.assertTrue(rw.parse_bool("TRUE", "flag"))
        self.assertFalse(rw.parse_bool("false", "flag"))
        with self.assertRaises(rw.InputError):
            rw.parse_bool("maybe", "flag")
        parsed = rw.parse_iso_utc("2026-12-23T12:00:00Z")
        self.assertEqual(parsed, datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc))

    def test_filter_dedupe_outputs_and_digest(self):
        result = rw.run(
            vertical="real-estate-rent-drops",
            change_types="price_drop",
            min_delta_pct="10",
            output_path=self.path("diffs.json"),
            csv_path=self.path("diffs.csv"),
            state_path=self.path("seen.json"),
            github_output=self.path("gh-output.txt"),
            github_summary=self.path("summary.md"),
            base_url=self.base_url,
            only_new=False,
        )
        self.assertEqual(result["matched"], 1)
        self.assertEqual(result["count"], 1)
        self.assertEqual(result["rows"][0]["identity"], "listing:zmp-4891204")
        self.assertEqual(result["rows"][0]["dataset_id"], "real-estate-rent-drops")
        self.assertEqual(
            result["rows"][0]["dedupe_key"], "real-estate-rent-drops:listing:zmp-4891204"
        )
        self.assertEqual(Handler.requests[0]["path"], "/datasets/real-estate-rent-drops.json")
        self.assertIn("railwatch-change-alerts-action/", Handler.requests[0]["ua"])

        document = json.loads(pathlib.Path(self.path("diffs.json")).read_text(encoding="utf-8"))
        self.assertEqual(document["source"], rw.SOURCE_NAME)
        self.assertEqual(document["license"], rw.LICENSE_NAME)
        self.assertEqual(document["matched"], 1)
        self.assertEqual(document["count"], 1)
        self.assertEqual(document["filters"]["change_types"], ["price_drop"])
        self.assertEqual(document["filters"]["min_delta_pct"], 10.0)
        self.assertEqual(document["rows"][0]["previous_value"], 2650)
        self.assertEqual(document["rows"][0]["current_value"], 2375)

        with open(self.path("diffs.csv"), newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["dataset_id"], "real-estate-rent-drops")
        self.assertEqual(rows[0]["change_type"], "price_drop")
        self.assertEqual(rows[0]["previous_value"], "2650")
        self.assertEqual(rows[0]["current_value"], "2375")
        self.assertEqual(rows[0]["currency"], "USD")

        digest = result["digest"]
        self.assertIn("RailWatch: 1 new change row (1 matched) from real-estate-rent-drops", digest)
        self.assertIn("The Bowie Residences", digest)
        self.assertIn("2650 -> 2375 USD (-10.38%)", digest)
        self.assertIn("Powered by RailWatch by Listingrail", digest)

        outputs = parse_github_output(pathlib.Path(self.path("gh-output.txt")).read_text(encoding="utf-8"))
        self.assertEqual(outputs["count"], "1")
        self.assertEqual(outputs["matched"], "1")
        self.assertEqual(outputs["verticals"], "real-estate-rent-drops")
        self.assertEqual(outputs["digest"], digest)
        self.assertEqual(outputs["output_path"], self.path("diffs.json"))
        summary = pathlib.Path(self.path("summary.md")).read_text(encoding="utf-8")
        self.assertIn("Saved **1** rows (1 matched)", summary)
        self.assertIn("| price_drop | The Bowie Residences", summary)

    def test_keyword_and_1688_csv_columns(self):
        result = rw.run(
            vertical="1688-image-search-saas",
            keyword="dongguan",
            output_path=self.path("1688.json"),
            csv_path=self.path("1688.csv"),
            state_path=self.path("seen.json"),
            base_url=self.base_url,
            only_new=False,
        )
        self.assertEqual(result["count"], 1)
        row = result["rows"][0]
        self.assertEqual(row["supplier_name"], "Dongguan Keyuan Precision Electronics Co., Ltd.")
        self.assertEqual(row["current_price_cny"], 38.8)
        with open(self.path("1688.csv"), newline="", encoding="utf-8") as handle:
            rows = list(csv.DictReader(handle))
        self.assertEqual(rows[0]["previous_value"], "46.5")
        self.assertEqual(rows[0]["current_value"], "38.8")
        self.assertEqual(rows[0]["currency"], "CNY")
        self.assertEqual(rows[0]["delta_amount"], "-7.7")
        self.assertEqual(rows[0]["supplier_name"], "Dongguan Keyuan Precision Electronics Co., Ltd.")
        self.assertEqual(rows[0]["extra_json"], "")
        self.assertEqual(row["previous_price_cny"], 46.5)

        none_word = rw.run(
            vertical="real-estate-rent-drops",
            keyword="does-not-exist",
            output_path=self.path("none.json"),
            csv_path=self.path("none.csv"),
            state_path=self.path("none-seen.json"),
            base_url=self.base_url,
            only_new=False,
        )
        self.assertEqual(none_word["count"], 0)
        self.assertIn("No new rows matched the filters.", none_word["digest"])

    def test_all_verticals_sorting_and_limit(self):
        result = rw.run(
            vertical="all",
            limit="3",
            output_path=self.path("all.json"),
            csv_path=self.path("all.csv"),
            state_path=self.path("seen.json"),
            base_url=self.base_url,
            only_new=False,
        )
        self.assertEqual(len(Handler.requests), len(rw.SUPPORTED_DATASETS))
        self.assertEqual(result["matched"], 12)
        self.assertEqual(result["count"], 3)
        timestamps = [row["detected_at"] for row in result["rows"]]
        self.assertEqual(timestamps, sorted(timestamps, reverse=True))
        self.assertEqual(result["rows"][0]["dataset_id"], "airbnb-search-saas")
        with open(self.path("all.csv"), newline="", encoding="utf-8") as handle:
            csv_rows = list(csv.DictReader(handle))
        self.assertEqual(len(csv_rows), 3)

    def test_only_new_state_dedupe_and_prune(self):
        first_now = datetime(2026, 12, 23, 12, 0, tzinfo=timezone.utc)
        state_path = self.path("seen.json")
        first = rw.run(
            vertical="real-estate-rent-drops",
            only_new=True,
            dedupe_days="30",
            state_path=state_path,
            output_path=self.path("first.json"),
            csv_path=self.path("first.csv"),
            base_url=self.base_url,
            now=first_now,
        )
        self.assertEqual(first["count"], 3)
        state = json.loads(pathlib.Path(state_path).read_text(encoding="utf-8"))
        self.assertEqual(state["version"], 1)
        self.assertEqual(state["updated_at"], "2026-12-23T12:00:00Z")
        self.assertIn("real-estate-rent-drops:listing:zmp-4891204", state["seen"])

        second = rw.run(
            vertical="real-estate-rent-drops",
            only_new=True,
            dedupe_days="30",
            state_path=state_path,
            output_path=self.path("second.json"),
            csv_path=self.path("second.csv"),
            base_url=self.base_url,
            now=first_now,
        )
        self.assertEqual(second["matched"], 3)
        self.assertEqual(second["count"], 0)
        self.assertIn("0 new change rows (3 matched)", second["digest"])

        later = rw.run(
            vertical="real-estate-rent-drops",
            only_new=True,
            dedupe_days="30",
            state_path=state_path,
            output_path=self.path("later.json"),
            csv_path=self.path("later.csv"),
            base_url=self.base_url,
            now=datetime(2027, 2, 1, 12, 0, tzinfo=timezone.utc),
        )
        self.assertEqual(later["count"], 3)
        state = json.loads(pathlib.Path(state_path).read_text(encoding="utf-8"))
        self.assertEqual(state["updated_at"], "2027-02-01T12:00:00Z")

    def test_only_new_false_leaves_state_untouched(self):
        state_path = self.path("seen.json")
        rw.run(
            vertical="real-estate-rent-drops",
            only_new=False,
            state_path=state_path,
            output_path=self.path("a.json"),
            csv_path=self.path("a.csv"),
            base_url=self.base_url,
        )
        self.assertFalse(pathlib.Path(state_path).exists())

    def test_invalid_state_file_errors(self):
        state_path = pathlib.Path(self.path("seen.json"))
        state_path.write_text("{oops", encoding="utf-8")
        with self.assertRaises(rw.ActionError):
            rw.run(
                vertical="real-estate-rent-drops",
                state_path=str(state_path),
                output_path=self.path("a.json"),
                csv_path=self.path("a.csv"),
                base_url=self.base_url,
            )
        state_path.write_text(json.dumps({"seen": []}), encoding="utf-8")
        with self.assertRaises(rw.ActionError):
            rw.run(
                vertical="real-estate-rent-drops",
                state_path=str(state_path),
                output_path=self.path("a.json"),
                csv_path=self.path("a.csv"),
                base_url=self.base_url,
            )

    def test_http_retry_and_error_messages(self):
        Handler.fail_paths = {"/datasets/real-estate-rent-drops.json": [500, 503]}
        result = rw.run(
            vertical="real-estate-rent-drops",
            only_new=False,
            output_path=self.path("retry.json"),
            csv_path=self.path("retry.csv"),
            base_url=self.base_url,
        )
        self.assertEqual(result["count"], 3)
        self.assertEqual(len(Handler.requests), 3)

        with self.assertRaisesRegex(rw.ActionError, "HTTP 404"):
            rw.load_dataset(self.base_url, "tech-hiring-stack-alerts-does-not-exist")
        with self.assertRaisesRegex(rw.ActionError, "HTTP 404"):
            rw.fetch_json(f"{self.base_url}/datasets/missing.json")
        with self.assertRaisesRegex(rw.ActionError, "not a RailWatch dataset"):
            rw.load_dataset(self.base_url, "bad-shape")
        with self.assertRaisesRegex(rw.ActionError, "valid JSON"):
            rw.load_dataset(self.base_url, "bad-json")

    def test_cli_dry_run_and_exit_codes(self):
        env = {"PYTHONPATH": str(ROOT / "scripts")}
        script = str(ROOT / "scripts" / "railwatch_change_alerts.py")
        dry = subprocess.run(
            [sys.executable, script, "--dry-run", "--vertical", "real-estate-rent-drops"],
            capture_output=True,
            text=True,
            env={**__import__("os").environ, **env},
        )
        self.assertEqual(dry.returncode, 0, dry.stderr)
        plan = json.loads(dry.stdout)
        self.assertEqual(plan["verticals"], ["real-estate-rent-drops"])
        self.assertEqual(plan["endpoints"], [f"{rw.DEFAULT_BASE_URL}/datasets/real-estate-rent-drops.json"])

        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            bad = rw.main(["--vertical", "nope"])
        self.assertEqual(bad, 2)
        with contextlib.redirect_stderr(stderr):
            offline = rw.main(
                [
                    "--vertical",
                    "real-estate-rent-drops",
                    "--base-url",
                    "http://127.0.0.1:9",
                    "--output",
                    self.path("x.json"),
                    "--csv-output",
                    self.path("x.csv"),
                    "--state-path",
                    self.path("x-seen.json"),
                ]
            )
        self.assertEqual(offline, 1)
        self.assertIn("Unsupported vertical", stderr.getvalue())
        self.assertIn("Could not fetch", stderr.getvalue())

        with tempfile.TemporaryDirectory() as workdir:
            run = subprocess.run(
                [
                    sys.executable,
                    script,
                    "--vertical",
                    "best-buy-open-box-drops",
                    "--no-only-new",
                    "--base-url",
                    self.base_url,
                    "--output",
                    "out.json",
                    "--csv-output",
                    "out.csv",
                    "--state-path",
                    "seen.json",
                ],
                cwd=workdir,
                capture_output=True,
                text=True,
                env={**__import__("os").environ, **env},
            )
            self.assertEqual(run.returncode, 0, run.stderr)
            self.assertIn("RailWatch: 1 new change row", run.stdout)
            self.assertTrue(pathlib.Path(workdir, "out.json").exists())
            self.assertTrue(pathlib.Path(workdir, "out.csv").exists())

    def test_action_metadata_contract(self):
        text = (ROOT / "action.yml").read_text(encoding="utf-8")
        self.assertFalse((ROOT / "action.yaml").exists())
        self.assertIn('name: "RailWatch Change Monitor: Field-Level Diff Alerts"', text)
        self.assertIn("author: benthepythondev", text)
        self.assertIn("icon: activity", text)
        self.assertIn("color: orange", text)
        self.assertIn("using: composite", text)
        self.assertIn('python3 "${{ github.action_path }}/scripts/railwatch_change_alerts.py"', text)
        self.assertIn('--github-output "$GITHUB_OUTPUT"', text)
        self.assertIn('--github-summary "$GITHUB_STEP_SUMMARY"', text)
        self.assertIn("no API key", text.splitlines()[1])
        for input_id in (
            "vertical",
            "change_types",
            "min_delta_pct",
            "keyword",
            "limit",
            "only_new",
            "state_path",
            "dedupe_days",
            "output_path",
            "csv_path",
            "base_url",
        ):
            block = re.search(rf"^  {input_id}:\n((?:    .*\n)+)", text, re.M)
            self.assertIsNotNone(block, input_id)
            body = block.group(1)
            self.assertIn("description:", body)
            self.assertIn("required: false", body)
            self.assertIn("default:", body)
            self.assertIn(f"RW_{input_id.upper()}:", text)
        for output_id in (
            "count",
            "matched",
            "digest",
            "output_path",
            "csv_path",
            "state_path",
            "verticals",
            "attribution",
        ):
            self.assertIn(f"  {output_id}:\n", text)
            self.assertIn(f"value: ${{{{ steps.run.outputs.{output_id} }}}}", text)
        self.assertTrue((ROOT / "scripts" / "railwatch_change_alerts.py").exists())

    def test_supported_datasets_are_documented_in_action(self):
        text = (ROOT / "action.yml").read_text(encoding="utf-8")
        description = re.search(r"^  vertical:\n    description: (.*)$", text, re.M).group(1)
        for slug in rw.SUPPORTED_DATASETS:
            self.assertIn(slug, description)

    def test_action_name_and_metadata_limits(self):
        text = (ROOT / "action.yml").read_text(encoding="utf-8")
        name = re.search(r"^name: (.*)$", text, re.M).group(1).strip('"')
        description = re.search(r"^description: (.*)$", text, re.M).group(1)
        self.assertEqual(name, "RailWatch Change Monitor: Field-Level Diff Alerts")
        self.assertLessEqual(len(name), 100)
        self.assertLessEqual(len(description), 180)
        self.assertNotEqual(name.lower(), "railwatch")
        categories = {
            "agent apps",
            "ai assisted",
            "api management",
            "backup utilities",
            "chat",
            "code quality",
            "code review",
            "code scanning ready",
            "code search",
            "container ci",
            "continuous integration",
            "dependency management",
            "deployment",
            "deployment protection rules",
            "desktop tools",
            "game ci",
            "github sponsors",
            "ides",
            "learning",
            "localization",
            "mobile",
            "mobile ci",
            "monitoring",
            "open source management",
            "project management",
            "publishing",
            "reporting",
            "security",
            "support",
            "sustainability",
            "testing",
            "time tracking",
            "utilities",
        }
        self.assertNotIn(name.lower(), categories)

    def test_readme_license_llms_workflows_and_examples(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(
            "uses: benthepythondev00/railwatch-change-monitor-action@v1.0.0", readme
        )
        self.assertIn("https://alerts.listingrail.com/", readme)
        self.assertIn("Free Trial", readme)
        self.assertIn("$9/mo ($86/yr)", readme)
        self.assertIn("$29/mo ($278/yr)", readme)
        self.assertIn("$99/mo ($950/yr)", readme)
        self.assertIn("hello@listingrail.com", readme)
        self.assertIn("https://alerts.listingrail.com/privacy", readme)
        self.assertIn("https://alerts.listingrail.com/terms", readme)
        self.assertIn("CC BY 4.0", readme)
        self.assertNotRegex(readme, r"[\u2014\u2013]")
        self.assertNotIn("delve", readme.lower())
        self.assertNotIn("seamless", readme.lower())
        self.assertNotIn("tapestry", readme.lower())

        license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)
        self.assertNotIn("CC BY 4.0", license_text)
        notice = (ROOT / "NOTICE").read_text(encoding="utf-8")
        self.assertIn("CC BY 4.0", notice)
        self.assertIn("https://alerts.listingrail.com/", notice)

        llms = (ROOT / "llms.txt").read_text(encoding="utf-8")
        self.assertIn("railwatch-change-monitor-action@v1.0.0", llms)
        self.assertIn("No API key", llms)
        self.assertIn("https://alerts.listingrail.com/", llms)

        ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
        self.assertIn("python3 -m unittest discover -s tests -v", ci)
        self.assertIn("branches: [main]", ci)
        release = (ROOT / ".github" / "workflows" / "release.yml").read_text(encoding="utf-8")
        self.assertIn('tags: ["v*"]', release)
        self.assertIn("python3 -m unittest discover -s tests -v", release)
        self.assertIn('name: "RailWatch Change Monitor: Field-Level Diff Alerts"', release)
        for path in (ROOT / ".github" / "workflows").glob("*.yml"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("secrets.", text)
            self.assertNotIn("pull_request_target", text)
            self.assertNotIn("${{ inputs.", text)

        expected = {
            "rent-drops": ("real-estate-rent-drops", "listing:zmp-4891204", 2650, 2375, -10.38),
            "1688": ("1688-image-search-saas", "evt_1688_001", None, 38.8, -16.56),
            "bestbuy": ("best-buy-open-box-drops", "sku:6602741:ob:Excellent", 1999.99, 1549.99, -22.5),
        }
        for name, (slug, identity, previous, current, delta_pct) in expected.items():
            doc = json.loads((ROOT / "examples" / f"real-run-{name}.json").read_text(encoding="utf-8"))
            self.assertEqual(doc["source"], rw.SOURCE_NAME)
            self.assertEqual(doc["license"], rw.LICENSE_NAME)
            self.assertEqual(doc["verticals"], [slug])
            self.assertGreaterEqual(doc["count"], 4)
            row = next(row for row in doc["rows"] if row["identity"] == identity)
            if previous is not None:
                self.assertEqual(row["previous_value"], previous)
            self.assertEqual(row.get("current_value", row.get("current_price_cny")), current)
            self.assertEqual(row["delta_pct"], delta_pct)
            self.assertEqual(row["dataset_id"], slug)
            with open(ROOT / "examples" / f"real-run-{name}.csv", newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                self.assertEqual(reader.fieldnames, list(rw.CSV_COLUMNS))
                rows = list(reader)
            self.assertEqual(len(rows), doc["count"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
