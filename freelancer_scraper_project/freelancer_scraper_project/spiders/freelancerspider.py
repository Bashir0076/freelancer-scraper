import datetime as dt
import time

import scrapy
from scrapy.http.response import Response

from freelancer_scraper_project.items import FreelancerJobItem
from freelancer_scraper_project.utils import add_params, mail_admin




class FreelancerspiderSpider(scrapy.Spider):
    name = "freelancerspider"
    allowed_domains = ["freelancer.com"]
    start_urls = ["https://freelancer.com/jobs"]

    handle_httpstatus_list = [403, 401, 418, 500, 429, 408]

    def parse(self, response: Response):
        match response.status:
            case 403:
                mail_admin(is_blocked=True, response=response)
                return
            case 401:
                mail_admin(is_blocked=True, response=response)
                return
            case 418:
                mail_admin(is_blocked=True, response=response)
                return
            case 500:
                mail_admin(is_server_error=True, response=response)
                return
            case 429:
                wait_time = response.headers.get("Retry-After")
                if not wait_time:
                    time.sleep(10)
                else:
                    time.sleep(int(wait_time))
                yield response.follow(url=response.url, callback=self.parse)
                return
            case 408:
                yield response.follow(url=response.url, callback=self.parse)
                return


        job_cards = response.css(".JobSearchCard-item")
        for job_card in job_cards:
            title_item = job_card.css("a.JobSearchCard-primary-heading-link")[0]

            title = None
            rel_item_url = None
            if title_item:
                rel_item_url = title_item.css("::attr(href)").get()
                title = title_item.css("::text").get()

            price = None
            description = None
            bids = None
            is_private = True
            if title and not "private project or contest" in title.lower():
                is_private = False
                price = job_card.css("div.JobSearchCard-secondary-price::text").get()
                description = job_card.css("p.JobSearchCard-primary-description::text").get()
                bids = job_card.css("div.JobSearchCard-secondary-entry::text").get()

            days = job_card.css("span.JobSearchCard-primary-heading-days::text").get()
            skills = job_card.css("a.JobSearchCard-primary-tagsLink::text").getall()

            # check for layout changes
            if None in (title_item, title, rel_item_url, days, skills):
                mail_admin(is_html_change=True, response=response)
                return
            elif (not is_private) and None in (price, bids, description):
                mail_admin(is_html_change=True, response=response)
                return

            yield FreelancerJobItem(
                url=rel_item_url, # type: ignore
                title=title, # type: ignore
                description=description, # type: ignore
                is_open=days, # type: ignore
                average_price=price, # type: ignore
                bids=bids, # type: ignore
                skills=skills, # type: ignore
                is_private=is_private, # type: ignore
                min_price=price, # type: ignore
                max_price=None, # type: ignore
                is_fixed=None, # type: ignore
                currency=None, # type: ignore
                date_scraped=dt.datetime.now().isoformat()
            )

        # Getting the next page URL
        pagination = response.xpath("//div[@id='top-pagination']/div/a")
        next_btn_text = pagination[-2].css("::text").get()
        next_btn_rel_url = pagination[-2].css("::attr(href)").get()\

        # Check if there was an HTML layout change
        if next_btn_rel_url == None or next_btn_text == None:
            mail_admin(is_html_change=True, response=response)
            return
        next_btn_url = "https://freelancer.com" + next_btn_rel_url

        if "next" in next_btn_text.lower():
            yield response.follow(url=next_btn_url, callback=self.parse)


        # print(len(response.css(".Pagination")))
        # print(len(response.css(".Pagination a")))
        # print(response.css(".Pagination")[0].css("a")[-2].attrib["href"]) # relative url
        # print(response.css(".Pagination")[0].css("a")[-2].xpath("text()").get()) # next
        # print("END" + "_" * 10)
        # print("cookies:" + str(response.request.cookies))
    

