from urllib.parse import urlencode
import re

import scrapy
from scrapy.http.response import Response
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By

from job_scraper.items import UpworkJobItem


# FIXME this only works on my machine so we need to fix it if we would run upwork spider
def setup_selenium():
    options = Options()
    options.binary_location = "/bin/brave-browser"
    options.add_argument(
        "--user-data-dir=/home/bashir/.config/BraveSoftware/Brave-Browser"
    )
    options.add_argument("--headless=new")
    options.add_argument("--window-size=1920,1080") # Optional: Set viewport size
    options.add_argument("--profile-directory=Default")
    options.add_argument('--blink-settings=imagesEnabled=false')

    service = Service("/home/bashir/chrome-driver/chromedriver")

    driver = webdriver.Chrome(
        service=service,
        options=options
    )

    return driver


class UpworkspiderSpider(scrapy.Spider):
    name = "upworkspider"
    allowed_domains = ["upwork.com"]
    # start_urls = ["https://upwork.com"]

    def start_requests(self):
        print("Setting up Selenium...")
        self.driver = setup_selenium()
        print("Selenium setup complete")

        self.driver.get(
            "https://www.upwork.com/nx/search/jobs?q=&" \
            "sort=recency&page=1&per_page=50"
        )
        logged_in = self.check_logged_in()

        if not logged_in:
            pass

        self.parse_driver()
        

    def check_logged_in(self):
        selector = "#nav-main > div > a.up-n-link.nav-item.login-link.d-none.d-md-block.px-6x"
        pass


    def parse_driver(self):
        job_items: list[UpworkJobItem]

        # Getting Job Posts
        job_posts = self.driver.find_elements(By.CSS_SELECTOR, "article.job-tile")
        # TODO: extract all possible job data

        # Getting page number
        url = self.driver.current_url
        regex_match = re.search(r"[&|\?]page=(\d*)", url)
        if not regex_match: # Propably caught by Captcha
            # No regex match found, which means we are propably captured by Captcha
            # which means the data collected above is garbage and we should not return it
            # FIXME
            pass

        else: # If we were able to get the current page number
            # TODO: yield extracted job items
            page_number = int(regex_match.group(1))
            if page_number + 1 <= 100: # If we haven't reached page 100
                self.driver.get(
                    "https://www.upwork.com/nx/search/jobs?q=&" \
                    f"sort=recency&page={page_number + 1}&per_page=50"
                )
                self.parse_driver()

            else: # If we reached page 100
                print("Finished")
                self.driver.quit()

