"""Analyze USD Freelancer jobs and export consolidated skill reports."""

from __future__ import annotations

import argparse
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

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
    temporary = path.with_suffix(path.suffix + ".tmp")
    with temporary.open("w", encoding="utf-8") as output:
        json.dump(data, output, indent=2, ensure_ascii=False)
        output.write("\n")
    temporary.replace(path)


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
    previous = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else None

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
        for month in months:
            _write_json(output_dir / f"skills_by_month_{month}.json", _analyze(connection, month))
        for year in years:
            _write_json(output_dir / f"skills_by_year_{year}.json", _analyze(connection, year))

        analyzed_at = datetime.now(timezone.utc).isoformat()
        new_jobs = None
        if previous is not None:
            new_jobs = connection.execute(
                "SELECT COUNT(*) FROM freelancer_jobs WHERE id > ?",
                (previous["max_job_id"],),
            ).fetchone()[0]
        metadata = {
            "analyzed_at": analyzed_at,
            "total_jobs": total_jobs,
            "jobs_analyzed": analyzed_jobs,
            "skills_analyzed": len(skills_all),
            "jobs_not_analyzed": total_jobs - analyzed_jobs,
            "private_jobs": private_jobs or 0,
            "new_jobs_since_previous_analysis": new_jobs,
            "previous_analysis_exists": previous is not None,
            "monthly_reports": len(months),
            "yearly_reports": len(years),
        }
        _write_json(output_dir / "analysis_metadata.json", metadata)

        expected = {
            "skills_all.json",
            "analysis_metadata.json",
            *(f"skills_by_month_{month}.json" for month in months),
            *(f"skills_by_year_{year}.json" for year in years),
        }

        # Remove obsolete ranking files and stale period reports from earlier runs.
        for path in output_dir.glob("*.json"):
            if path.name not in expected and (
                path.name.startswith("skills_by_highest_")
                or path.name.startswith("skills_by_lowest_")
                or path.name.startswith("skills_by_month_")
                or path.name.startswith("skills_by_year_")
            ):
                path.unlink()

        _write_json(state_path, {"max_job_id": max_id, "analyzed_at": analyzed_at})
        return metadata
    finally:
        connection.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze scraped USD Freelancer jobs")
    parser.add_argument("--database", type=Path, default=DEFAULT_DB)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    metadata = analyze(args.database, args.output)
    print(json.dumps(metadata, indent=2))


if __name__ == "__main__":
    main()