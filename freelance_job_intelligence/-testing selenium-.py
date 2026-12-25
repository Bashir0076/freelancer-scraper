import time
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By


options = Options()

options.binary_location = "/bin/brave-browser"

options.add_argument(
    "--user-data-dir='/home/bashir/.config/BraveSoftware/Brave-Browser'"
)
# options.add_argument("--headless=new")
# options.add_argument("--window-size=1920,1080") # Optional: Set viewport size

options.add_argument("--profile-directory=Default")

# this will disable image loading
options.add_argument('--blink-settings=imagesEnabled=false')

service = Service("/home/bashir/chrome-driver/chromedriver")

driver = webdriver.Chrome(
    service=service,
    options=options
)

print("Started...")
# driver.get("https://www.upwork.com/nx/search/jobs?q=&sort=recency&page=40&per_page=50")
driver.get("http://localhost")
print("Ended...")
time.sleep(3)
# print(len(driver.find_elements(By.CSS_SELECTOR, "article.job-tile")))
driver.quit()
