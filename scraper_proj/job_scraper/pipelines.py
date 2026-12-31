# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html

import re
import sqlite3
from pathlib import Path

# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
from job_scraper.items import FreelancerJobItem, UpworkJobItem
from job_scraper.utils import create_db
from job_scraper.settings import OUTPUT_DB_FILE_NAME, OUTPUT_DIR_NAME


class FreelancerScraperProjectPipeline:
    def open_spider(self, spider):
        project_dir = Path(__file__).resolve().parents[1]
        
        output_dir = project_dir / OUTPUT_DIR_NAME
        output_dir.mkdir(parents=True, exist_ok=True)
        output_db_path = Path(output_dir / OUTPUT_DB_FILE_NAME).resolve()
        if not output_db_path.is_file():
            create_db(output_db_path)

        self.conn = sqlite3.connect(output_db_path)
        schema_path = project_dir / "schema.sql"
        self.conn.executescript(schema_path.read_text(encoding="utf-8"))

    def close_spider(self, spider):
        self.conn.close()

    def process_item(self, item):
        if isinstance(item, FreelancerJobItem):
            item = self.process_freelancer_item(item)
            self.save_freelancer_item_into_db(item)
            return item
        elif isinstance(item, UpworkJobItem):
            return self.process_upwork_item(item)

    def process_freelancer_item(self, item: FreelancerJobItem):
        # Make the relative url an absolute url
        item.url = "https://freelancer.com" + item.url

        # Strip the title from whitespaces
        item.title = item.title.strip()

        # Strip the descriprocess_freelancer_itemption from whitespaces
        item.description = item.description.strip()

        # check if the job is ended
        item.is_open = "end" not in item.is_open.lower() # type: ignore

        # extract the price, currency, and is_fixed
        if not item.is_private:
            price_text : str = item.average_price # type: ignore
            price_range = price_text.split("-")
            item.is_fixed = "hr" not in price_text
            if len(price_range) > 1:
                regex = r"(.)(\d*)-.(\d*)"
                regex_match = re.search(regex, price_text.replace(" ", ""))
                assert regex_match is not None# TODO: add a message
                item.currency = regex_match.group(1)
                item.min_price = int(regex_match.group(2))
                item.max_price = int(regex_match.group(3))
                item.average_price = (item.max_price + item.min_price) / 2 # type: ignore
            else:
                regex = r"(.)(\d*)"
                regex_match = re.search(regex, price_text.replace(" ", ""))
                assert regex_match is not None # TODO: add a message
                item.currency = regex_match.group(1)
                item.average_price = int(regex_match.group(2))
                item.min_price = item.average_price
                item.max_price = item.average_price

            # Cleaning the bid count
            bids_text: str = item.bids # type: ignore
            regex = r"(\d*)"
            regex_match = re.search(regex, bids_text.replace(" ", ""))
            assert regex_match is not None# TODO: add a message
            item.bids = int(regex_match.group(1))

        return item


    def save_freelancer_item_into_db(self, item: FreelancerJobItem):
        cur = self.conn.cursor()
        try:
            cur.execute("PRAGMA foreign_keys = ON")
            with self.conn:
                cur.execute(
                    """
                    INSERT INTO freelancer_jobs (
                        date_scraped, url, title, description, is_open,
                        average_price, min_price, max_price, currency,
                        is_fixed, bids, is_private
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(url) DO UPDATE SET
                        date_scraped = excluded.date_scraped,
                        title = excluded.title,
                        description = excluded.description,
                        is_open = excluded.is_open,
                        average_price = excluded.average_price,
                        min_price = excluded.min_price,
                        max_price = excluded.max_price,
                        currency = excluded.currency,
                        is_fixed = excluded.is_fixed,
                        bids = excluded.bids,
                        is_private = excluded.is_private
                    """,
                    (
                        item.date_scraped,
                        item.url,
                        item.title,
                        item.description,
                        item.is_open,
                        item.average_price,
                        item.min_price,
                        item.max_price,
                        item.currency,
                        item.is_fixed,
                        item.bids,
                        item.is_private,
                    ),
                )
                cur.execute(
                    "SELECT id FROM freelancer_jobs WHERE url = ?",
                    (item.url,),
                )
                row = cur.fetchone()
                if row is None:
                    raise RuntimeError(f"Could not retrieve saved job ID for {item.url}")
                job_id = row[0]

                cur.execute("DELETE FROM job_skills WHERE job_id = ?", (job_id,))
                for skill in item.skills:
                    skill_name = str(skill).strip()
                    if not skill_name:
                        continue
                    cur.execute(
                        "INSERT INTO skills (name) VALUES (?) ON CONFLICT(name) DO NOTHING",
                        (skill_name,),
                    )
                    cur.execute(
                        """
                        INSERT OR IGNORE INTO job_skills (job_id, skill_id)
                        SELECT ?, id FROM skills WHERE name = ?
                        """,
                        (job_id, skill_name),
                    )
        finally:
            cur.close()


    def process_upwork_item(self, item: UpworkJobItem):
        #FIXME: I'll fix it later because upwork scraper is not yet implemented
        return item

    def save_upwork_item_into_db(self, item: UpworkJobItem):
        #FIXME: I'll fix it later because upwork scraper is not yet implemented
        pass

    
