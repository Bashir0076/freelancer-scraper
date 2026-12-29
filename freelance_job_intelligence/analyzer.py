"""Analyze USD Freelancer jobs and export consolidated skill reports."""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import os
import re

import dotenv
import supabase


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DB = PROJECT_DIR / "scraper_output" / "scraped_jobs.db"
DEFAULT_OUTPUT = PROJECT_DIR / "analyzer_output"
STATE_FILE = ".analyzer_state.json"

AGGREGATE_SQL = """
WITH
prices AS (
    SELECT js.skill_id, j.average_price AS value,
           ROW_NUMBER() OVER (PARTITION BY js.skill_id ORDER BY j.average_price) AS pos,
           COUNT(*) OVER (PARTITION BY js.skill_id) AS n
    FROM job_skills AS js
    JOIN freelancer_jobs AS j ON j.id = js.job_id
    WHERE j.is_private = 0 AND j.currency = '$' AND j.average_price IS NOT NULL
      {period_filter}
),
price_medians AS (
    SELECT skill_id, AVG(value) AS median_price FROM prices
    WHERE pos IN ((n + 1) / 2, (n + 2) / 2) GROUP BY skill_id
),
bids AS (
    SELECT js.skill_id, j.bids AS value,
           ROW_NUMBER() OVER (PARTITION BY js.skill_id ORDER BY j.bids) AS pos,
           COUNT(*) OVER (PARTITION BY js.skill_id) AS n
    FROM job_skills AS js
    JOIN freelancer_jobs AS j ON j.id = js.job_id
    WHERE j.is_private = 0 AND j.currency = '$' AND j.bids IS NOT NULL
      {period_filter}
),
bid_medians AS (
    SELECT skill_id, AVG(value) AS median_offer FROM bids
    WHERE pos IN ((n + 1) / 2, (n + 2) / 2) GROUP BY skill_id
),
totals AS (
    SELECT s.id, s.name, COUNT(DISTINCT j.id) AS demand, SUM(j.bids) AS total_offers
    FROM skills AS s
    JOIN job_skills AS js ON js.skill_id = s.id
    JOIN freelancer_jobs AS j ON j.id = js.job_id
    WHERE j.is_private = 0 AND j.currency = '$' {period_filter}
    GROUP BY s.id, s.name
)
SELECT t.id, t.name, t.demand, t.total_offers,
       pm.median_price, bm.median_offer
FROM totals AS t
LEFT JOIN price_medians AS pm ON pm.skill_id = t.id
LEFT JOIN bid_medians AS bm ON bm.skill_id = t.id
ORDER BY t.name COLLATE NOCASE
"""


def _write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as output:
        json.dump(data, output, indent=2, ensure_ascii=False)
        output.write("\n")
    temporary.replace(path)


def _write_period_report(
    connection: sqlite3.Connection,
    output_dir: Path,
    period: str,
    label: str,
    width: int,
    analyzed_at: str,
) -> None:
    """Write analytics and metadata for one month or year."""
    analytics = _analyze(connection, period)
    total_jobs, private_jobs, jobs_analyzed = connection.execute(
        f"""
        SELECT COUNT(*),
               COALESCE(SUM(is_private), 0),
               COALESCE(SUM(is_private = 0 AND currency = '$'), 0)
        FROM freelancer_jobs
        WHERE substr(date_scraped, 1, {width}) = ?
        """,
        (period,),
    ).fetchone()

    report_dir = output_dir / label / period
    _write_json(report_dir / "analytics.json", analytics)
    _write_json(report_dir / "metadata.json", {
        "period": period,
        "period_type": label.removesuffix("ly"),
        "analyzed_at": analyzed_at,
        "total_jobs": total_jobs,
        "jobs_analyzed": jobs_analyzed,
        "jobs_not_analyzed": total_jobs - jobs_analyzed,
        "private_jobs": private_jobs,
        "skills_analyzed": len(analytics),
    })


def _remove_stale_period_reports(
    output_dir: Path, label: str, current_periods: set[str]
) -> None:
    """Remove generated reports for periods no longer present in the database."""
    period_dir = output_dir / label
    if not period_dir.is_dir():
        return

    for report_dir in period_dir.iterdir():
        if not report_dir.is_dir() or report_dir.name in current_periods:
            continue
        for filename in ("analytics.json", "metadata.json"):
            (report_dir / filename).unlink(missing_ok=True)
        try:
            report_dir.rmdir()
        except OSError:
            pass


def _analyze(connection: sqlite3.Connection, period: str | None = None) -> list[dict]:
    length = 7 if period and len(period) == 7 else 4
    period_filter = f"AND substr(j.date_scraped, 1, {length}) = ?" if period else ""
    rows = connection.execute(
        AGGREGATE_SQL.format(period_filter=period_filter),
        (period, period, period) if period else (),
    )
    skills = [
        {
            "id": row["id"],
            "name": row["name"],
            "demand": row["demand"],
            "median_price": row["median_price"],
            "median_offer": row["median_offer"],
            "total_offers": row["total_offers"] or 0,
            "demand_to_offer": (
                row["demand"] / row["total_offers"]
                if row["total_offers"] and row["total_offers"] > 0
                else None
            ),
        }
        for row in rows
    ]

    metrics = ("median_price", "demand", "median_offer", "demand_to_offer")
    for metric in metrics:
        ranked = sorted(
            (skill for skill in skills if skill[metric] is not None),
            key=lambda skill: (-skill[metric], skill["name"].casefold()),
        )
        ranks = {skill["id"]: index for index, skill in enumerate(ranked, 1)}
        for skill in skills:
            skill[f"{metric}_rank"] = ranks.get(skill["id"])
    return skills


def analyze(db_path: str | Path = DEFAULT_DB, output_dir: str | Path = DEFAULT_OUTPUT) -> dict:
    """Write all-time, monthly, yearly, and run-metadata reports."""
    db_path, output_dir = Path(db_path), Path(output_dir)
    if not db_path.is_file():
        raise FileNotFoundError(f"Scraped jobs database not found: {db_path}")
    output_dir.mkdir(parents=True, exist_ok=True)
    state_path = output_dir / STATE_FILE
    previous_state = fetch_state_from_cloud()

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        total_jobs, private_jobs, max_id = connection.execute(
            "SELECT COUNT(*), SUM(is_private), COALESCE(MAX(id), 0) FROM freelancer_jobs"
        ).fetchone()
        analyzed_jobs = connection.execute(
            "SELECT COUNT(*) FROM freelancer_jobs WHERE is_private = 0 AND currency = '$'"
        ).fetchone()[0]
        skills_all = _analyze(connection)
        _write_json(output_dir / "skills_all.json", skills_all)

        months = [row[0] for row in connection.execute(
            "SELECT DISTINCT substr(date_scraped, 1, 7) FROM freelancer_jobs "
            "WHERE is_private = 0 AND currency = '$' ORDER BY 1"
        )]
        years = [row[0] for row in connection.execute(
            "SELECT DISTINCT substr(date_scraped, 1, 4) FROM freelancer_jobs "
            "WHERE is_private = 0 AND currency = '$' ORDER BY 1"
        )]
        analyzed_at = datetime.now(timezone.utc).isoformat()
        for month in months:
            _write_period_report(connection, output_dir, month, "monthly", 7, analyzed_at)
        for year in years:
            _write_period_report(connection, output_dir, year, "yearly", 4, analyzed_at)

        new_jobs = None
        if previous_state is not None:
            new_jobs = connection.execute(
                "SELECT COUNT(*) FROM freelancer_jobs WHERE id > ?",
                (previous_state["max_job_id"],),
            ).fetchone()[0]
        metadata = {
            "analyzed_at": analyzed_at,
            "total_jobs": total_jobs,
            "jobs_analyzed": analyzed_jobs,
            "skills_analyzed": len(skills_all),
            "jobs_not_analyzed": total_jobs - analyzed_jobs,
            "private_jobs": private_jobs or 0,
            "new_jobs_since_previous_analysis": new_jobs,
            "previous_analysis_exists": previous_state is not None,
            "monthly_reports": len(months),
            "yearly_reports": len(years),
            "monthly_periods": months,
            "yearly_periods": years,
        }
        _write_json(output_dir / "analysis_metadata.json", metadata)

        expected = {
            "skills_all.json",
            "analysis_metadata.json",
        }

        # Remove obsolete flat-format files left by earlier analyzer versions.
        for path in output_dir.glob("*.json"):
            if path.name not in expected and (
                path.name.startswith("skills_by_highest_")
                or path.name.startswith("skills_by_lowest_")
                or path.name.startswith("skills_by_month_")
                or path.name.startswith("skills_by_year_")
            ):
                path.unlink()

        existing_metadata = _fetch_metadata_from_cloud()
        if existing_metadata is None:
            existing_metadata = _read_local_metadata(output_dir)

        merged_months = _merge_period_catalog(
            existing_metadata,
            "monthly_periods",
            months,
            output_dir,
            "monthly",
            r"\d{4}-\d{2}",
        )
        merged_years = _merge_period_catalog(
            existing_metadata,
            "yearly_periods",
            years,
            output_dir,
            "yearly",
            r"\d{4}",
        )

        metadata = dict(existing_metadata or {})
        metadata.update({
            "analyzed_at": analyzed_at,
            "total_jobs": total_jobs,
            "jobs_analyzed": analyzed_jobs,
            "skills_analyzed": len(skills_all),
            "jobs_not_analyzed": total_jobs - analyzed_jobs,
            "private_jobs": private_jobs or 0,
            "new_jobs_since_previous_analysis": new_jobs,
            "previous_analysis_exists": previous_state is not None,
            "monthly_reports": len(merged_months),
            "yearly_reports": len(merged_years),
            "monthly_periods": merged_months,
            "yearly_periods": merged_years,
        })
        _write_json(output_dir / "analysis_metadata.json", metadata)

        # Remove obsolete flat-format files left by earlier analyzer versions.
        for path in output_dir.glob("*.json"):
            if path.name not in expected and (
                path.name.startswith("skills_by_highest_")
                or path.name.startswith("skills_by_lowest_")
                or path.name.startswith("skills_by_month_")
                or path.name.startswith("skills_by_year_")
            ):
                path.unlink()

        # Preserve every period in the merged catalog, even if it is absent
        # from the current database scrape.
        _remove_stale_period_reports(output_dir, "monthly", set(merged_months))
        _remove_stale_period_reports(output_dir, "yearly", set(merged_years))

        _write_json(state_path, {"max_job_id": max_id, "analyzed_at": analyzed_at})
        return metadata
    finally:
        connection.close()


def create_supabase_client():
    dotenv.load_dotenv(Path(__file__).resolve().parents[1] / ".env")

    required = ("AUTH_EMAIL", "AUTH_PASSWORD")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise RuntimeError(f"Missing cloud configuration: {', '.join(missing)}")

    
    print("Connnecting to cloud...")
    client = supabase.create_client(
        "https://zhrgryayukvyylismfcs.supabase.co", 
        "sb_publishable_6rvhPadK6I_GIgqG-I0E6A_LB5qHLuA"
    )
    client.auth.sign_in_with_password({
        "email": os.environ["AUTH_EMAIL"],
        "password": os.environ["AUTH_PASSWORD"],
    })

    return client


supabase_client = create_supabase_client()
def upload_to_cloud(db_path: str | Path = DEFAULT_DB, output_dir: str | Path = DEFAULT_OUTPUT):
    """Upload generated JSON reports, preserving their paths in the bucket."""
    global supabase_client

    output_dir = Path(output_dir).resolve()
    _merge_metadata_before_upload(output_dir)

    files_to_upload = sorted(
        path for path in output_dir.rglob("*.json")
        if path.is_file()
    )
    if not files_to_upload:
        return 0

    print("Uploading to cloud...")
    files_uploaded = 0
    bucket = supabase_client.storage.from_("analytics")
    for local_file in files_to_upload:
        object_path = local_file.relative_to(output_dir).as_posix()
        bucket.upload(
            object_path,
            local_file.read_bytes(),
            {"content-type": "application/json", "upsert": "true"},
        )
        files_uploaded += 1
        print(f"Uploaded {round((files_uploaded / len(files_to_upload)) * 100, 1)}%")

    print("Uploaded to cloud successfully")

    return len(files_to_upload)


def fetch_state_from_cloud():
    global supabase_client

    bucket = supabase_client.storage.from_("analytics")
    try:
        state_file = bucket.download(STATE_FILE)
        return json.loads(state_file.decode("utf-8"))
    except Exception as e:
        print(f"Failed to fetch state from cloud: {e}")
        return None


def _read_local_metadata(output_dir: Path) -> dict | None:
    """Read the existing local root metadata when available."""
    metadata_path = output_dir / "analysis_metadata.json"
    if not metadata_path.is_file():
        return None
    try:
        with metadata_path.open("r", encoding="utf-8") as metadata_file:
            data = json.load(metadata_file)
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, OSError):
        return None


def _fetch_metadata_from_cloud() -> dict | None:
    """Fetch the existing root metadata from the Supabase bucket."""
    try:
        bucket = supabase_client.storage.from_("analytics")
        data = bucket.download("analysis_metadata.json")
        if isinstance(data, bytes):
            return json.loads(data.decode("utf-8"))
        if isinstance(data, str):
            return json.loads(data)
    except Exception:
        return None
    return None


def _merge_period_catalog(
    existing_metadata: dict | None,
    catalog_key: str,
    current_periods: list[str],
    output_dir: Path,
    label: str,
    period_pattern: str,
) -> list[str]:
    """Merge cloud/local/current period names and existing report directories."""
    periods = set(current_periods)

    if existing_metadata:
        existing_periods = existing_metadata.get(catalog_key)
        if isinstance(existing_periods, list):
            periods.update(existing_periods)

    local_metadata = _read_local_metadata(output_dir)
    if local_metadata:
        local_periods = local_metadata.get(catalog_key)
        if isinstance(local_periods, list):
            periods.update(local_periods)

    period_dir = output_dir / label
    if period_dir.is_dir():
        periods.update(
            path.name for path in period_dir.iterdir()
            if path.is_dir()
        )

    return sorted(
        period for period in periods
        if isinstance(period, str) and re.fullmatch(period_pattern, period)
    )


def _merge_metadata_before_upload(output_dir: Path) -> dict:
    """Merge existing cloud/local period catalogs into metadata before upload."""
    metadata_path = output_dir / "analysis_metadata.json"
    cloud_metadata = _fetch_metadata_from_cloud()
    local_metadata = _read_local_metadata(output_dir)
    existing_metadata = cloud_metadata or local_metadata or {}

    monthly = _merge_period_catalog(
        existing_metadata,
        "monthly_periods",
        [],
        output_dir,
        "monthly",
        r"\d{4}-\d{2}",
    )
    yearly = _merge_period_catalog(
        existing_metadata,
        "yearly_periods",
        [],
        output_dir,
        "yearly",
        r"\d{4}",
    )

    metadata = dict(cloud_metadata or local_metadata or {})
    if local_metadata:
        metadata.update(local_metadata)
    metadata["monthly_periods"] = monthly
    metadata["yearly_periods"] = yearly
    metadata["monthly_reports"] = len(monthly)
    metadata["yearly_reports"] = len(yearly)
    _write_json(metadata_path, metadata)

    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze scraped USD Freelancer jobs")
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    metadata = analyze(args.database, args.output)
    metadata = _merge_metadata_before_upload(args.output)
    upload_to_cloud(args.database, args.output)
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()
