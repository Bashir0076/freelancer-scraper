import subprocess
import os
from pathlib import Path

os.chdir(Path(__file__).parent / "scraper_proj")
scraper_proc = subprocess.Popen(["", "crawl", "freelancerspider"], executable="scrapy")
scraper_proc.wait()
print("Scraper process done.")

analyzer_proc = subprocess.Popen(["", "analyzer.py"], executable="python")
analyzer_proc.wait()
print("Analyzer process done.")

print("scraper and analyzer have ran correctly... I hope.")
