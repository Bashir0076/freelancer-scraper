"""
Analyze scraped Freelancer jobs and export skill statistics as JSON.

The analyzer reads the SQLite database created by the Scrapy pipeline and
writes one JSON file for each supported ranking to ``analyzer_output``.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Callable


PROJECT_DIR = Path(__file__).resolve().parent
DEFAULT_DB_PATH = PROJECT_DIR / "scraper_output" / "scraped_jobs.db"
DEFAULT_OUTPUT_DIR = PROJECT_DIR / "analyzer_output"

skills: dict[str, dict] = {}


def get_skills(db_path: str | Path = DEFAULT_DB_PATH) -> dict[str, dict]:
    """Aggregate skill metrics in SQLite and store only compact scalar results."""
    global skills

    db_path = Path(db_path).resolve()
    if not db_path.is_file():
        raise FileNotFoundError(f"Scraped jobs database not found: {db_path}")

    aggregated: dict[str, dict] = {}
    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row

    try:
        cursor = connection.execute(
            """
            WITH
            ranked_prices AS (
                SELECT js.skill_id,
                       j.average_price AS value,
                       ROW_NUMBER() OVER (
                           PARTITION BY js.skill_id
                           ORDER BY j.average_price
                       ) AS position,
                       COUNT(*) OVER (PARTITION BY js.skill_id) AS value_count
                FROM job_skills AS js
                JOIN freelancer_jobs AS j ON j.id = js.job_id
                WHERE j.is_private = 0 AND j.average_price IS NOT NULL
            ),
            median_prices AS (
                SELECT skill_id,
                       AVG(value) AS median_price
                FROM ranked_prices
                WHERE position IN ((value_count + 1) / 2,
                                   (value_count + 2) / 2)
                GROUP BY skill_id
            ),
            ranked_bids AS (
                SELECT js.skill_id,
                       j.bids AS value,
                       ROW_NUMBER() OVER (
                           PARTITION BY js.skill_id
                           ORDER BY j.bids
                       ) AS position,
                       COUNT(*) OVER (PARTITION BY js.skill_id) AS value_count
                FROM job_skills AS js
                JOIN freelancer_jobs AS j ON j.id = js.job_id
                WHERE j.is_private = 0 AND j.bids IS NOT NULL
            ),
            median_bids AS (
                SELECT skill_id,
                       AVG(value) AS median_offer
                FROM ranked_bids
                WHERE position IN ((value_count + 1) / 2,
                                   (value_count + 2) / 2)
                GROUP BY skill_id
            ),
            base_counts AS (
                SELECT s.id AS skill_id,
                       s.name AS skill_name,
                       COUNT(DISTINCT j.id) AS occurrences,
                       SUM(j.bids) AS total_offers
                FROM skills AS s
                JOIN job_skills AS js ON js.skill_id = s.id
                JOIN freelancer_jobs AS j ON j.id = js.job_id
                WHERE j.is_private = 0
                GROUP BY s.id, s.name
            )
            SELECT bc.skill_id,
                   bc.skill_name,
                   bc.occurrences,
                   mp.median_price,
                   mb.median_offer,
                   bc.total_offers
            FROM base_counts AS bc
            LEFT JOIN median_prices AS mp ON mp.skill_id = bc.skill_id
            LEFT JOIN median_bids AS mb ON mb.skill_id = bc.skill_id
            ORDER BY bc.skill_name COLLATE NOCASE
            """
        )

        for row in cursor:
            occurrences = int(row["occurrences"])
            total_offers = row["total_offers"]
            total_offers = int(total_offers) if total_offers is not None else 0
            demand_to_offer = occurrences / total_offers if total_offers > 0 else None

            skill_id = str(row["skill_id"])
            aggregated[skill_id] = {
                "id": row["skill_id"],
                "name": row["skill_name"],
                "prices": [],
                "median_price": row["median_price"],
                "occurences": occurrences,
                "demand": occurrences,
                "bids": [],
                "median_offer": row["median_offer"],
                "total_offers": total_offers,
                "demand_to_offer": demand_to_offer,
            }
    finally:
        connection.close()

    skills = aggregated
    return skills


def _skill_list() -> list[dict]:
    return list(skills.values())


def _sort_skills(key: Callable[[dict], float | int | None], *, reverse: bool = True) -> list[dict]:
    """Sort skills while keeping skills with no usable metric at the end."""
    ranked: list[tuple[float | int, dict]] = []
    unranked: list[dict] = []

    for skill in skills.values():
        metric = key(skill)
        if metric is None:
            unranked.append(skill)
        else:
            ranked.append((metric, skill))

    ranked.sort(key=lambda item: (item[0], str(item[1]["name"]).lower()), reverse=reverse)
    unranked.sort(key=lambda skill: str(skill["name"]).lower())
    return [skill for _, skill in ranked] + unranked


def get_skills_by_median_price() -> list[dict]:
    """Return skills ordered by highest median price."""
    return _sort_skills(lambda skill: skill["median_price"])


def get_skills_by_lowest_median_price() -> list[dict]:
    """Return skills ordered by lowest median price."""
    return sorted(
        (skill for skill in _skill_list() if skill["median_price"] is not None),
        key=lambda skill: (skill["median_price"], str(skill["name"]).lower()),
    )


def get_skills_by_highest_demand() -> list[dict]:
    """Return skills ordered by job occurrence count."""
    return _sort_skills(lambda skill: skill["demand"])


def get_skills_by_highest_price() -> list[dict]:
    """Backward-compatible alias for demand ranking."""
    return get_skills_by_highest_demand()


def get_skills_by_highest_offer() -> list[dict]:
    """Return skills ordered by highest median bid count per job."""
    return _sort_skills(lambda skill: skill["median_offer"])


def get_skills_by_lowest_offer() -> list[dict]:
    """Return skills ordered by lowest median bid count per job."""
    return sorted(
        (skill for skill in _skill_list() if skill["median_offer"] is not None),
        key=lambda skill: (skill["median_offer"], str(skill["name"]).lower()),
    )


def get_skills_by_highest_demand_to_offer() -> list[dict]:
    """Return skills ordered by demand divided by total bids/offers."""
    return _sort_skills(lambda skill: skill["demand_to_offer"])


def get_skills_by_lowest_demand_to_offer() -> list[dict]:
    """Return skills ordered by lowest demand-to-offer ratio."""
    return sorted(
        (skill for skill in _skill_list() if skill["demand_to_offer"] is not None),
        key=lambda skill: (skill["demand_to_offer"], str(skill["name"]).lower()),
    )


def get_all_skills() -> list[dict]:
    """Return all skills with demand, median offer, median price, and ranks."""
    ranked: dict[str, list[dict]] = {
        "median_price": get_skills_by_median_price(),
        "demand": get_skills_by_highest_demand(),
        "offer": get_skills_by_highest_offer(),
        "demand_to_offer": get_skills_by_highest_demand_to_offer(),
    }

    rank_maps = {}
    for rank_name, ranking in ranked.items():
        rank_maps[rank_name] = {
            str(skill["id"]): position
            for position, skill in enumerate(ranking, start=1)
        }

    return [
        {
            **skill,
            "median_price_rank": rank_maps["median_price"].get(str(skill["id"])),
            "demand_rank": rank_maps["demand"].get(str(skill["id"])),
            "median_offer_rank": rank_maps["offer"].get(str(skill["id"])),
            "demand_to_offer_rank": rank_maps["demand_to_offer"].get(str(skill["id"])),
        }
        for skill in sorted(_skill_list(), key=lambda item: str(item["name"]).lower())
    ]


def write_json(output_dir: str | Path = DEFAULT_OUTPUT_DIR) -> dict[str, Path]:
    """Generate all requested analyzer JSON files."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rankings = (
        ("skills_by_highest_median_price.json", get_skills_by_median_price()),
        ("skills_by_highest_demand.json", get_skills_by_highest_demand()),
        ("skills_by_highest_offer.json", get_skills_by_highest_offer()),
        ("skills_by_highest_demand_to_offer.json", get_skills_by_highest_demand_to_offer()),
        ("skills_all.json", get_all_skills()),
        ("skills_by_lowest_median_price.json", get_skills_by_lowest_median_price()),
        ("skills_by_lowest_offer.json", get_skills_by_lowest_offer()),
        ("skills_by_lowest_demand_to_offer.json", get_skills_by_lowest_demand_to_offer()),
    )

    written: dict[str, Path] = {}
    for filename, data in rankings:
        destination = output_dir / filename
        temporary = destination.with_suffix(destination.suffix + ".tmp")
        with temporary.open("w", encoding="utf-8") as output:
            json.dump(data, output, indent=2, ensure_ascii=False)
            output.write("\n")
        temporary.replace(destination)
        written[filename] = destination

    return written


def analyze(
    db_path: str | Path = DEFAULT_DB_PATH,
    output_dir: str | Path = DEFAULT_OUTPUT_DIR,
) -> dict[str, Path]:
    """Load the database and write every JSON ranking."""
    get_skills(db_path)
    return write_json(output_dir)


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze scraped Freelancer job skills")
    parser.add_argument("--database", type=Path, default=DEFAULT_DB_PATH, help="Path to scraped_jobs.db")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_DIR, help="JSON output directory")
    args = parser.parse_args()

    written = analyze(args.database, args.output)
    print(f"Analyzed {len(skills)} skills")
    for filename, path in written.items():
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
