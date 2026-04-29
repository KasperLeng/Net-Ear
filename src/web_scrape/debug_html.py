"""
mAIchael - Debug: Dump rendered HTML from listing page
Run this to help fix the CSS selectors in netgear_scraper.py

Usage:
    python debug_html.py
"""

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager
import time

options = webdriver.ChromeOptions()
options.add_argument("--headless=new")
options.add_argument("--no-sandbox")
options.add_argument("--disable-dev-shm-usage")
options.add_argument("--window-size=1280,900")

driver = webdriver.Chrome(
    service=Service(ChromeDriverManager().install()),
    options=options
)

url = "https://community.netgear.com/tag/mr6110?nodeId=board%3Aaircard"
print(f"Loading {url} ...")
driver.get(url)
time.sleep(8)

html = driver.page_source
driver.quit()

with open("debug_page.html", "w", encoding="utf-8") as f:
    f.write(html)

print("Saved to debug_page.html")
print(f"File size: {len(html):,} characters")
