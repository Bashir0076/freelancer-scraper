# Freelancer Scraper

A Python/Scrapy project that collects publicly accessible job listings from Freelancer.com, follows the site's job-listing pagination, normalizes listing fields, and stores listings and their skills in a local SQLite database. It also contains an **unfinished Upwork/Selenium prototype**; that spider is not ready for use.

> Use this project only where permitted. Check the target site's current Terms of Service and `robots.txt`, comply with applicable laws, and keep request rates conservative. The scraper is configured to obey `robots.txt`. Do not use it to access private data or bypass access controls.

## Requirements

- Python 3.10 or newer
- pip

The optional Upwork prototype also needs a compatible browser and WebDriver, but its current paths and implementation require development before use.

## Setup

From the repository root, create and activate a virtual environment, then install the dependencies:

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

On Windows, activate the environment with `.venv\Scripts\activate` instead.

Email notifications are optional. To enable them, copy `.env.example` to `.env` in the repository root and provide a Gmail account, a Gmail app password, and the recipient address. Do not commit `.env`. Without these settings, scraping can proceed, but email alerts are not sent.

## Run the Freelancer spider

From the repository root, activate the virtual environment and run:

```sh
cd freelancer_scraper_project
scrapy list
scrapy crawl freelancerspider
```

The spider may stop or report an alert if the site blocks a request or its page layout changes. Site markup can change at any time; a successful launch does not guarantee that listings are being extracted correctly.

## Data and schema

The active pipeline creates the SQLite database automatically and initializes its schema from `freelancer_scraper_project/schema.sql` on spider startup. The database is written to:

`freelancer_scraper_project/freelancer_scraper_project/output/scraped_jobs.db`

The schema stores jobs in `freelancer_jobs`, skill names in `skills`, and the many-to-many relationship in `job_skills`. Repeated listings are updated by URL. The database and scraped exports are local artifacts and are excluded from Git.

## Project status

- **Freelancer spider:** implemented with CSS/XPath selectors; selectors may need maintenance as the site changes.
- **SQLite pipeline:** initializes the included schema and saves Freelancer listings.
- **Email alerts:** optional Gmail SMTP notifications for selected errors and detected page-layout changes.
- **Upwork spider:** experimental and incomplete; currently relies on machine-specific Selenium/browser assumptions and does not yield extracted job records.
- **Tests:** no automated test suite is currently included. `test.py` is a local Selenium smoke script, not a portable test suite.

## Configuration and privacy

- Do not add account cookies, session tokens, passwords, or personal browser profiles to source control.
- Email alerts can include a URL and up to 5,000 characters of the HTTP response body. Configure the recipient accordingly and avoid sending sensitive page content.
- Scraped listings may contain personal or copyrighted material. Handle and retain collected data responsibly.
- The Upwork prototype has local browser and driver paths that must be configured before attempting to use it.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE).
