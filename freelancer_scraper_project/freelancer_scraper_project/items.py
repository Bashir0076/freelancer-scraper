# Define here the models for your scraped items
#
# See documentation in:
# https://docs.scrapy.org/en/latest/topics/items.html

from dataclasses import dataclass
from re import S


@dataclass
class FreelancerScraperProjectItem:
    # define the fields for your item here like:
    # name: str | None = None
    pass


@dataclass
class FreelancerJobItem:
    date_scraped: str
    url: str
    title: str
    description: str
    is_open: bool
    average_price: int
    min_price: int
    max_price: int
    currency: str
    is_fixed: bool
    bids: int
    skills: list
    is_private: bool

@dataclass
class UpworkJobItem:
    # FIXME: add appropriate fields
    url: str
    title: str
    description: str
    rating: float

    client_spent_min: int
    client_spent_max: int

    location: str

    experience_level: str

    estimated_time_min: str
    estimated_time_max: str
    
    estimated_budget_min: str
    estimated_budget_max: str
        

    average_price: int
    min_price: int
    max_price: int
    currency: str
    is_fixed: bool

    bids_min: int
    bids_max: int

    skills: list

    post_date_min: str
    post_date_max: str
    date_scraped: str
