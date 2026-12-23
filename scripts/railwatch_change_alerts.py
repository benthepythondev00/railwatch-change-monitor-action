#!/usr/bin/env python3
"""Fetch structured RailWatch change diffs and write JSON, CSV, a digest and GitHub outputs."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
DEFAULT_BASE_URL = "https://alerts.listingrail.com"
USER_AGENT = f"railwatch-change-alerts-action/{VERSION}"

SUPPORTED_DATASETS: tuple[str, ...] = (
    "real-estate-rent-drops",
    "best-buy-open-box-drops",
    "tech-hiring-stack-alerts",
    "yahoo-finance-alerts",
    "reddit-alerts",
    "cars-com-alerts",
    "airbnb-search-saas",
    "aliexpress-product-saas",
    "managed-data-feed-saas",
    "1688-image-search-saas",
)

SOURCE_NAME = "RailWatch by Listingrail"
SOURCE_URL = "https://alerts.listingrail.com/"
ATTRIBUTION = f"Powered by RailWatch by Listingrail: {SOURCE_URL}"
LICENSE_NAME = "CC BY 4.0 (Creative Commons Attribution 4.0 International)"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
DIGEST_LIMIT = 25

COMMON_FIELDS = (
    "dataset_id",
    "change_type",
    "identity",
    "detected_at",
    "title",
    "previous_value",
    "current_value",
    "delta_amount",
    "delta_pct",
    "currency",
    "details",
    "source_url",
)
CSV_COLUMNS = COMMON_FIELDS + (
    "supplier_name",
    "supplier_years",
    "repeat_buyer_rate_pct",
    "previous_price_cny",
    "current_price_cny",
    "previous_price_usd",
    "current_price_usd",
    "moq_before",
    "moq_after",
    "similarity_score",
    "extra_json",
)
EXTRA_NORMALIZED_FIELDS = frozenset(
    CSV_COLUMNS
    + (
        "dataset_id",
        "dedupe_key",
        "previous_value",
        "current_value",
        "delta_amount",
    )
)


class InputError(ValueError):
    """Invalid user input or metadata."""


class ActionError(RuntimeError):
    """Network, dataset or state file failure."""


def parse_iso_utc(value: str) -> datetime:
    text = str(value).strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def iso_seconds(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_change_types(raw: str) -> list[str]:
    seen: list[str] = []
    for item in str(raw or "").split(","):
        value = item.strip().lower()
        if value and value not in seen:
            seen.append(value)
    return seen


def resolve_verticals(raw: str) -> list[str]:
    value = str(raw or "").strip().lower()
    if not value:
        raise InputError("vertical must be a dataset slug or 'all'.")
    if value == "all":
        return list(SUPPORTED_DATASETS)
    if value not in SUPPORTED_DATASETS:
        raise InputError(
            f"Unsupported vertical '{value}'. Use one of: {', '.join(SUPPORTED_DATASETS)} or all."
        )
    return [value]


def parse_limit(raw: Any) -> int:
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise InputError("limit must be an integer between 1 and 500.") from exc
    if not 1 <= value <= 500:
        raise InputError("limit must be an integer between 1 and 500.")
    return value


def parse_dedupe_days(raw: Any) -> int:
    try:
        value = int(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise InputError("dedupe_days must be an integer between 1 and 3650.") from exc
    if not 1 <= value <= 3650:
        raise InputError("dedupe_days must be an integer between 1 and 3650.")
    return value


def parse_min_delta_pct(raw: Any) -> float:
    try:
        value = float(str(raw).strip())
    except (TypeError, ValueError) as exc:
        raise InputError("min_delta_pct must be a number of 0 or more.") from exc
    if math.isnan(value) or math.isinf(value) or value < 0 or value > 100000:
        raise InputError("min_delta_pct must be a finite number between 0 and 100000.")
    return value


def parse_bool(raw: Any, name: str) -> bool:
    if isinstance(raw, bool):
        return raw
    value = str(raw).strip().lower()
    if value in ("true", "1", "yes"):
        return True
    if value in ("false", "0", "no"):
        return False
    raise InputError(f"{name} must be true or false.")


def dataset_url(base_url: str, slug: str) -> str:
    return f"{base_url.rstrip('/')}/datasets/{slug}.json"


def fetch_json(url: str, *, timeout: int = 30, retries: int = 2) -> Any:
    last_error: Exception | None = None
    attempts = retries + 1
    for attempt in range(attempts):
        request = urllib.request.Request(
            url,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
        )
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                raw = response.read()
            try:
                return json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ActionError(f"{url} did not return valid JSON.") from exc
        except urllib.error.HTTPError as exc:
            last_error = exc
            if 500 <= exc.code < 600 and attempt < attempts - 1:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise ActionError(f"{url} returned HTTP {exc.code}.") from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt < attempts - 1:
                time.sleep(0.5 * (attempt + 1))
                continue
            raise ActionError(f"Could not fetch {url}: {exc}") from exc
    raise ActionError(f"Could not fetch {url}: {last_error}")


def load_dataset(base_url: str, slug: str) -> dict[str, Any]:
    url = dataset_url(base_url, slug)
    payload = fetch_json(url)
    if not isinstance(payload, dict) or not isinstance(payload.get("records"), list):
        raise ActionError(f"{url} is not a RailWatch dataset document.")
    return payload


def dedupe_key(dataset_id: str, record: dict[str, Any]) -> str:
    identity = record.get("identity")
    if identity is None or str(identity).strip() == "":
        basis = f"{record.get('title', '')}|{record.get('source_url', '')}"
        identity = hashlib.sha1(basis.encode("utf-8")).hexdigest()[:16]
    return f"{dataset_id}:{identity}"


def numeric(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def record_matches(
    record: dict[str, Any],
    *,
    change_types: list[str],
    min_delta_pct: float,
    keyword: str,
) -> bool:
    if change_types:
        if str(record.get("change_type", "")).strip().lower() not in change_types:
            return False
    if min_delta_pct > 0:
        delta_pct = record.get("delta_pct")
        if not numeric(delta_pct) or abs(float(delta_pct)) < min_delta_pct:
            return False
    if keyword:
        haystack = " ".join(
            str(record.get(field, "") or "")
            for field in ("title", "details", "identity", "source_url", "supplier_name")
        ).lower()
        if keyword not in haystack:
            return False
    return True


def load_state(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"version": 1, "seen": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ActionError(f"State file {path} is not valid JSON.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("seen"), dict):
        raise ActionError(f"State file {path} must be a JSON object with a seen map.")
    return data


def save_json_atomic(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = path.with_name(path.name + ".tmp")
    temp_path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    os.replace(temp_path, path)


def csv_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, sort_keys=True)
    return str(value)


def row_to_csv(row: dict[str, Any]) -> dict[str, str]:
    output = {column: "" for column in CSV_COLUMNS}
    for field in COMMON_FIELDS:
        output[field] = csv_value(row.get(field))
    if not output["previous_value"] and "previous_price_cny" in row:
        output["previous_value"] = csv_value(row.get("previous_price_cny"))
    if not output["current_value"] and "current_price_cny" in row:
        output["current_value"] = csv_value(row.get("current_price_cny"))
    if not output["currency"] and "current_price_cny" in row:
        output["currency"] = "CNY"
    if not output["delta_amount"] and numeric(row.get("previous_price_cny")) and numeric(row.get("current_price_cny")):
        output["delta_amount"] = csv_value(
            round(float(row["current_price_cny"]) - float(row["previous_price_cny"]), 4)
        )
    for column in CSV_COLUMNS:
        if column in ("extra_json",) or column in COMMON_FIELDS:
            continue
        if column in row:
            output[column] = csv_value(row.get(column))
    extra = {
        key: value
        for key, value in row.items()
        if key not in EXTRA_NORMALIZED_FIELDS and value is not None
    }
    output["extra_json"] = json.dumps(extra, ensure_ascii=False, sort_keys=True) if extra else ""
    return output


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(CSV_COLUMNS), lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow(row_to_csv(row))
    text = stream.getvalue()
    temp_path = path.with_name(path.name + ".tmp")
    temp_path.write_text(text, encoding="utf-8")
    os.replace(temp_path, path)


def format_value(value: Any) -> str:
    if value is None:
        return "none"
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return str(value)


def build_digest(rows: list[dict[str, Any]], matched: int, verticals: list[str]) -> str:
    slug_label = ",".join(verticals)
    count = len(rows)
    noun = "row" if count == 1 else "rows"
    lines = [
        f"RailWatch: {count} new change {noun} ({matched} matched) from {slug_label}"
    ]
    if not rows:
        lines.append("No new rows matched the filters.")
    for row in rows[:DIGEST_LIMIT]:
        change = row.get("change_type", "change")
        title = str(row.get("title", "")).strip() or row.get("identity", "row")
        previous = row.get("previous_value", row.get("previous_price_cny"))
        current = row.get("current_value", row.get("current_price_cny"))
        currency = row.get("currency") or ("CNY" if "current_price_cny" in row else "")
        delta_pct = row.get("delta_pct")
        if previous is None:
            move = f"new: {format_value(current)}"
        else:
            move = f"{format_value(previous)} -> {format_value(current)}"
        if currency:
            move = f"{move} {currency}"
        if numeric(delta_pct):
            move = f"{move} ({delta_pct:+.2f}%)"
        lines.append(f"- [{change}] {title}: {move}")
    if count > DIGEST_LIMIT:
        lines.append(f"... and {count - DIGEST_LIMIT} more rows in the output file.")
    lines.append(f"{ATTRIBUTION} ({LICENSE_NAME})")
    return "\n".join(lines)


def markdown_cell(value: Any) -> str:
    text = format_value(value)
    return text.replace("|", "\\|").replace("\n", " ").strip()


def build_summary(rows: list[dict[str, Any]], matched: int, verticals: list[str], output_path: str) -> str:
    lines = [
        "## RailWatch field-level change diffs",
        "",
        f"Saved **{len(rows)}** rows ({matched} matched) from `{','.join(verticals)}`.",
        "",
    ]
    if rows:
        lines.extend(
            [
                "| Change | Title | Previous | Current | Delta % |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for row in rows[:DIGEST_LIMIT]:
            previous = row.get("previous_value", row.get("previous_price_cny"))
            current = row.get("current_value", row.get("current_price_cny"))
            delta_pct = row.get("delta_pct")
            delta_text = f"{delta_pct:+.2f}%" if numeric(delta_pct) else ""
            lines.append(
                "| "
                + " | ".join(
                    [
                        markdown_cell(row.get("change_type", "")),
                        markdown_cell(row.get("title", "")),
                        markdown_cell(previous),
                        markdown_cell(current),
                        markdown_cell(delta_text),
                    ]
                )
                + " |"
            )
        if len(rows) > DIGEST_LIMIT:
            lines.append("")
            lines.append(f"{len(rows) - DIGEST_LIMIT} more rows are in `{output_path}`.")
    else:
        lines.append("No new rows matched the filters.")
    lines.extend(["", f"{ATTRIBUTION} ({LICENSE_NAME})", ""])
    return "\n".join(lines)


def write_github_output(path: Path, outputs: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        for key, raw_value in outputs.items():
            value = str(raw_value)
            if "\n" in value or "\r" in value:
                marker = "__RAILWATCH_EOF__"
                while marker in value:
                    marker += "_"
                handle.write(f"{key}<<{marker}\n{value}\n{marker}\n")
            else:
                handle.write(f"{key}={value}\n")


def run(
    *,
    vertical: str,
    change_types: str = "",
    min_delta_pct: Any = 0,
    keyword: str = "",
    limit: Any = 50,
    only_new: bool = True,
    state_path: str = "railwatch-seen.json",
    dedupe_days: Any = 30,
    output_path: str = "railwatch-diffs.json",
    csv_path: str = "railwatch-diffs.csv",
    base_url: str = DEFAULT_BASE_URL,
    github_output: str | None = None,
    github_summary: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    verticals = resolve_verticals(vertical)
    parsed_change_types = parse_change_types(change_types)
    parsed_min_delta = parse_min_delta_pct(min_delta_pct)
    parsed_limit = parse_limit(limit)
    parsed_dedupe_days = parse_dedupe_days(dedupe_days)
    parsed_keyword = str(keyword or "").strip().lower()
    parsed_only_new = parse_bool(only_new, "only_new")
    generated_at_dt = now.astimezone(timezone.utc) if now else datetime.now(timezone.utc)
    generated_at = iso_seconds(generated_at_dt)

    matched_rows: list[dict[str, Any]] = []
    for slug in verticals:
        dataset = load_dataset(base_url, slug)
        for record in dataset.get("records", []):
            if not isinstance(record, dict):
                continue
            if not record_matches(
                record,
                change_types=parsed_change_types,
                min_delta_pct=parsed_min_delta,
                keyword=parsed_keyword,
            ):
                continue
            row = dict(record)
            row["dataset_id"] = slug
            row["dedupe_key"] = dedupe_key(slug, record)
            matched_rows.append(row)

    matched_rows.sort(
        key=lambda row: (
            str(row.get("detected_at", "")),
            str(row.get("dataset_id", "")),
            str(row.get("identity", "")),
        ),
        reverse=True,
    )
    matched = len(matched_rows)

    state_file = Path(state_path)
    state: dict[str, Any] | None = None
    seen: dict[str, str] = {}
    if parsed_only_new:
        state = load_state(state_file)
        cutoff = generated_at_dt - timedelta(days=parsed_dedupe_days)
        for key, stamp in state.get("seen", {}).items():
            try:
                observed = parse_iso_utc(str(stamp))
            except ValueError:
                continue
            if observed >= cutoff:
                seen[str(key)] = iso_seconds(observed)
        candidates = [row for row in matched_rows if row["dedupe_key"] not in seen]
    else:
        candidates = list(matched_rows)

    saved_rows = candidates[:parsed_limit]

    if parsed_only_new and state is not None:
        for row in saved_rows:
            seen[row["dedupe_key"]] = generated_at
        state["version"] = 1
        state["updated_at"] = generated_at
        state["seen"] = dict(sorted(seen.items()))
        save_json_atomic(state_file, state)

    document = {
        "source": SOURCE_NAME,
        "source_url": SOURCE_URL,
        "attribution": ATTRIBUTION,
        "license": LICENSE_NAME,
        "license_url": LICENSE_URL,
        "generated_at": generated_at,
        "verticals": verticals,
        "filters": {
            "change_types": parsed_change_types,
            "min_delta_pct": parsed_min_delta,
            "keyword": parsed_keyword,
        },
        "matched": matched,
        "count": len(saved_rows),
        "rows": saved_rows,
    }
    save_json_atomic(Path(output_path), document)
    write_csv(Path(csv_path), saved_rows)

    digest = build_digest(saved_rows, matched, verticals)
    outputs = {
        "count": len(saved_rows),
        "matched": matched,
        "digest": digest,
        "output_path": output_path,
        "csv_path": csv_path,
        "state_path": state_path,
        "verticals": ",".join(verticals),
        "attribution": ATTRIBUTION,
    }
    if github_output:
        write_github_output(Path(github_output), outputs)
    if github_summary:
        summary_path = Path(github_summary)
        summary_path.parent.mkdir(parents=True, exist_ok=True)
        with summary_path.open("a", encoding="utf-8") as handle:
            handle.write(build_summary(saved_rows, matched, verticals, output_path))

    return {
        "document": document,
        "rows": saved_rows,
        "matched": matched,
        "count": len(saved_rows),
        "digest": digest,
        "outputs": outputs,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch RailWatch field-level change diffs and write JSON, CSV and a digest."
    )
    parser.add_argument("--vertical", default="real-estate-rent-drops", help="Dataset slug or all.")
    parser.add_argument("--change-types", default="", help="Comma-separated change types to keep.")
    parser.add_argument("--min-delta-pct", default="0", help="Minimum absolute delta_pct, 0 disables.")
    parser.add_argument("--keyword", default="", help="Case-insensitive keyword filter.")
    parser.add_argument("--limit", default="50", help="Maximum saved rows, 1 to 500.")
    parser.add_argument("--state-path", default="railwatch-seen.json", help="Dedupe state JSON path.")
    parser.add_argument("--dedupe-days", default="30", help="Days a seen key stays suppressed, 1 to 3650.")
    parser.add_argument("--output", default="railwatch-diffs.json", help="JSON output path.")
    parser.add_argument("--csv-output", default="railwatch-diffs.csv", help="CSV output path.")
    parser.add_argument("--base-url", default=DEFAULT_BASE_URL, help="RailWatch origin URL.")
    dedupe = parser.add_mutually_exclusive_group()
    dedupe.add_argument("--only-new", dest="only_new", action="store_true", default=True)
    dedupe.add_argument("--no-only-new", dest="only_new", action="store_false")
    parser.add_argument("--github-output", default=None, help="Append outputs to this file.")
    parser.add_argument("--github-summary", default=None, help="Append a Markdown summary to this file.")
    parser.add_argument("--dry-run", action="store_true", help="Print the resolved plan and exit.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.dry_run:
            verticals = resolve_verticals(args.vertical)
            plan = {
                "verticals": verticals,
                "endpoints": [dataset_url(args.base_url, slug) for slug in verticals],
                "filters": {
                    "change_types": parse_change_types(args.change_types),
                    "min_delta_pct": parse_min_delta_pct(args.min_delta_pct),
                    "keyword": str(args.keyword or "").strip().lower(),
                },
                "limit": parse_limit(args.limit),
                "only_new": bool(args.only_new),
                "dedupe_days": parse_dedupe_days(args.dedupe_days),
                "state_path": args.state_path,
                "output": args.output,
                "csv_output": args.csv_output,
            }
            print(json.dumps(plan, indent=2))
            return 0
        result = run(
            vertical=args.vertical,
            change_types=args.change_types,
            min_delta_pct=args.min_delta_pct,
            keyword=args.keyword,
            limit=args.limit,
            only_new=args.only_new,
            state_path=args.state_path,
            dedupe_days=args.dedupe_days,
            output_path=args.output,
            csv_path=args.csv_output,
            base_url=args.base_url,
            github_output=args.github_output,
            github_summary=args.github_summary,
        )
        print(result["digest"])
        return 0
    except InputError as exc:
        print(f"railwatch action input error: {exc}", file=sys.stderr)
        return 2
    except ActionError as exc:
        print(f"railwatch action error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
