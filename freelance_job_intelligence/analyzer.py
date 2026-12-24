"""
This is the analyzer script.
Its job is to make analytics and extract sorted job data in json format.
example output:
- skills_by_highest_median_price.json
- skills_by_highest_demand.json
- skills_by_highest_offer.json
- skills_by_highest_demand_to_offer.json
- skills_all.json (contains all of the above)

then those files would be able to be sent though an API to the front-end and get organized.
"""

def get_skills():
    pass

# TODO: Fill this up in the above function
skills = {
    "SKILL_ID": {
        "name": "",
        "prices": [],
        "occurence": 0,
        "bids": []
    },
}

# skills with highest median price
def get_skills_by_median_price():
    pass

# skills with highest demand
def get_skills_by_highest_price():
    pass

# skills with highest offer
# skills with lowest offer

# skills with highest demand to offer
# skills with lowest demand to offer

# all skills with demand, median offer, median price, and demand to offer rank.
