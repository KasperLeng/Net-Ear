"""
mAIchael - Netgear M6 Community Forum Scraper
=============================================
Scrapes all posts + full body from:
  - mr6110 (M6 AU)
  - mr6500 (M6 Pro)
  - mr6150 (M6 US)

Output: netgear_m6_posts.json

Requirements:
    pip install selenium webdriver-manager beautifulsoup4

Usage:
    python netgear_scraper.py
"""

import json
import time
import re
from datetime import datetime

# ── dependency check ──────────────────────────────────────────────────────────
try:
    from selenium import webdriver
    from selenium.webdriver.common.by import By
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.common.exceptions import TimeoutException, NoSuchElementException
    from webdriver_manager.chrome import ChromeDriverManager
    from bs4 import BeautifulSoup
except ImportError as e:
    print("=" * 60)
    print("MISSING DEPENDENCIES — run this first:")
    print()
    print("    pip install selenium webdriver-manager beautifulsoup4")
    print()
    print(f"Missing: {e}")
    print("=" * 60)
    exit(1)

# ── config ────────────────────────────────────────────────────────────────────

TAG_URLS = {
    "mr6110": "https://community.netgear.com/tag/mr6110?nodeId=board%3Aaircard",
    "mr6500": "https://community.netgear.com/tag/mr6500?nodeId=board%3Aaircard",
    "mr6150": "https://community.netgear.com/tag/mr6150?nodeId=board%3Aaircard",
}

OUTPUT_FILE = "netgear_m6_posts.json"
HEADLESS = True          # Set False if you want to watch the browser
PAGE_LOAD_WAIT = 8       # seconds to wait for page to load
BETWEEN_POSTS_WAIT = 2   # seconds between fetching each post (be polite)


# ── driver setup ──────────────────────────────────────────────────────────────

def make_driver():
    options = webdriver.ChromeOptions()
    if HEADLESS:
        options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1280,900")
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options
    )
    return driver


# ── helpers ───────────────────────────────────────────────────────────────────

def click_show_more(driver):
    """Click 'Show More' until it disappears to load all topics."""
    clicks = 0
    while True:
        try:
            btn = WebDriverWait(driver, 5).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//*[contains(text(),'Show More') or contains(text(),'show more')]")
                )
            )
            driver.execute_script("arguments[0].scrollIntoView(true);", btn)
            time.sleep(1)
            btn.click()
            clicks += 1
            print(f"  [show more] clicked ({clicks}x), waiting for new posts...")
            time.sleep(3)
        except TimeoutException:
            break  # no more button
    print(f"  [show more] done — clicked {clicks} time(s)")


def parse_listing_page(driver):
    """
    Parse the tag listing page and return a list of dicts with
    basic metadata + post URL for each topic.
    """
    soup = BeautifulSoup(driver.page_source, "html.parser")
    posts = []

    # Real selector from inspecting rendered HTML
    items = soup.select("li.PaneledItemList_lia-panel-list-item__bV87f")
    print(f"  [parse] found {len(items)} <li> items")

    seen_urls = set()
    for item in items:
        try:
            # title + url
            title_tag = item.select_one("a.MessageViewInline_lia-subject-link__BO63O")
            if not title_tag:
                # fallback: any link to /discussions/
                title_tag = item.select_one("a[href*='/discussions/']")
            if not title_tag:
                continue

            title = title_tag.get_text(strip=True)
            url = title_tag.get("href", "")
            if not url.startswith("http"):
                url = "https://community.netgear.com" + url
            url = url.split("?")[0]  # strip sort params

            if url in seen_urls:
                continue
            seen_urls.add(url)

            # preview body text (truncated in listing)
            preview_tag = item.select_one("span.MessageViewInline_lia-body__C9SCk")
            preview = preview_tag.get_text(strip=True)[:300] if preview_tag else ""

            # author — first userLink in the byline (skip avatar link)
            author_tags = item.select("a[data-testid='userLink']")
            # byline author is the one inside lia-author-info div
            author_tag = item.select_one("div.MessageViewInline_lia-author-info__8PVPG a[data-testid='userLink']")
            if not author_tag and author_tags:
                author_tag = author_tags[-1]  # last userLink is byline
            author = author_tag.get_text(strip=True) if author_tag else "unknown"

            # date
            date_tag = item.select_one("span[data-testid='messageTime'] span[title]")
            date_str = date_tag.get("title", "") if date_tag else ""

            # stats using data-testid
            views_tag  = item.select_one("div[data-testid='ViewCount']")
            likes_tag  = item.select_one("div[data-testid='kudosCount']")
            replies_tag = item.select_one("div[data-testid='messageRepliesCount']")

            views    = extract_num(views_tag.get_text())    if views_tag   else 0
            likes    = extract_num(likes_tag.get_text())    if likes_tag   else 0
            comments = extract_num(replies_tag.get_text())  if replies_tag else 0

            # solved badge
            solved = bool(item.select_one("span[data-testid='messageSolvedBadge']"))

            posts.append({
                "title":    title,
                "url":      url,
                "author":   author,
                "date":     date_str,
                "views":    views,
                "likes":    likes,
                "comments": comments,
                "solved":   solved,
                "preview":  preview,
            })
        except Exception as e:
            print(f"  [warn] skipped a listing item: {e}")
            continue

    return posts


def extract_num(text):
    """Extract first integer found in a string."""
    m = re.search(r"(\d+)", text)
    return int(m.group(1)) if m else 0


def scrape_post_body(driver, url):
    """
    Visit a single post page and return the full body text
    plus all replies/comments.
    """
    try:
        driver.get(url)
        WebDriverWait(driver, PAGE_LOAD_WAIT).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, "body"))
        )
        time.sleep(2)
        soup = BeautifulSoup(driver.page_source, "html.parser")

        # All message items on the page (OP + replies share same li class)
        all_items = soup.select("li.PaneledItemList_lia-panel-list-item__bV87f")

        body_text = ""
        replies = []

        for i, item in enumerate(all_items):
            # body text lives in the lia-g-message-body span
            body_tag = item.select_one(
                "div.MessageViewInline_lia-main__H_QLJ, "
                "section.MessageViewInline_lia-section__mP71c"
            )
            # get full text from the content link aria-label (most complete)
            content_link = item.select_one("a.MessageViewInline_lia-content__wPIos")
            text = ""
            if content_link:
                # aria-label has the full preview text
                text = content_link.get("aria-label", "").strip()
                # also grab the visible span text which may be fuller
                span = content_link.select_one("span.MessageViewInline_lia-body__C9SCk")
                if span:
                    text = span.get_text("\n", strip=True)

            author_tag = item.select_one(
                "div.MessageViewInline_lia-author-info__8PVPG a[data-testid='userLink']"
            )
            author = author_tag.get_text(strip=True) if author_tag else "unknown"

            date_tag = item.select_one("span[data-testid='messageTime'] span[title]")
            date_str = date_tag.get("title", "") if date_tag else ""

            if i == 0:
                body_text = text
            else:
                if text:
                    replies.append({
                        "author": author,
                        "date": date_str,
                        "text": text
                    })

        return body_text, replies

    except Exception as e:
        print(f"  [warn] failed to scrape body for {url}: {e}")
        return "", []


def identify_issues(title, body, replies):
    """
    Rule-based issue tagger.
    Returns a list of issue category strings found in the post.
    """
    all_text = f"{title} {body} " + " ".join(r["text"] for r in replies)
    all_text = all_text.lower()

    issue_patterns = {
        "firmware_update":      r"firmware|update|upgrade|ntgx",
        "boot_loop_bricked":    r"brick|boot loop|stuck on logo|won.t boot|won't boot|freez",
        "wifi_not_working":     r"wifi|wi-fi|ssid|wireless|hotspot.*not work|no.*signal",
        "5g_connectivity":      r"5g|five.?g|nr|n78|n77|n48|n28|standalone|nsa|sa mode",
        "network_searching":    r"searching|no connection|can.t connect|unable to connect|keeps search",
        "esim_issue":           r"esim|e-sim|sim.*profile|sim.*lost|sim.*corrupt",
        "sim_card_issue":       r"sim card|sim slot|sim not|sim detect|sim crash",
        "ethernet_port":        r"ethernet|eth port|wired connection|passthrough",
        "battery_issue":        r"battery|puff|swollen|charge|power adapter|power supply",
        "band_lock":            r"band lock|band select|carrier aggregat|b66|b2|n48|lock.*band",
        "app_not_working":      r"app.*not|mobile app|nighthawk app|not supported.*app",
        "settings_greyed_out":  r"grey|grayed|disabled.*setting|can.t change|setting.*locked",
        "slow_speed":           r"slow|speed|mbps|packet loss|latency|ping|throttl",
        "overheating":          r"heat|hot|overheat|thermal|temperature",
        "power_cycle":          r"power cycle|reboot|restart|reset",
        "factory_reset":        r"factory reset|hard reset",
        "carrier_issue":        r"carrier|att|t-mobile|verizon|optus|telstra|provider",
        "ip_passthrough":       r"passthrough|ip pass|static ip|public ip|routable",
    }

    found = []
    for category, pattern in issue_patterns.items():
        if re.search(pattern, all_text):
            found.append(category)

    return found if found else ["other"]


# ── main scraper ──────────────────────────────────────────────────────────────

def scrape_tag(driver, tag, url):
    print(f"\n{'='*60}")
    print(f"Scraping tag: {tag}")
    print(f"URL: {url}")
    print('='*60)

    driver.get(url)
    time.sleep(PAGE_LOAD_WAIT)

    # expand all topics
    click_show_more(driver)

    # parse listing
    posts = parse_listing_page(driver)
    print(f"  Found {len(posts)} posts on listing page")

    # fetch each post's full body
    for i, post in enumerate(posts):
        print(f"  [{i+1}/{len(posts)}] {post['title'][:60]}...")
        body, replies = scrape_post_body(driver, post["url"])
        post["body"] = body
        post["replies"] = replies
        post["tag"] = tag
        post["issues"] = identify_issues(post["title"], body, replies)
        post["scraped_at"] = datetime.utcnow().isoformat() + "Z"
        time.sleep(BETWEEN_POSTS_WAIT)

    return posts


def summarize(all_posts):
    """Build an issue frequency summary across all posts."""
    from collections import Counter
    counter = Counter()
    for post in all_posts:
        for issue in post.get("issues", []):
            counter[issue] += 1

    summary = {
        "total_posts_scraped": len(all_posts),
        "scraped_at": datetime.utcnow().isoformat() + "Z",
        "issue_frequency": dict(counter.most_common()),
        "top_issues": [
            {"issue": issue, "count": count}
            for issue, count in counter.most_common(10)
        ],
        "by_tag": {}
    }

    for tag in TAG_URLS:
        tag_posts = [p for p in all_posts if p.get("tag") == tag]
        tag_counter = Counter()
        for post in tag_posts:
            for issue in post.get("issues", []):
                tag_counter[issue] += 1
        summary["by_tag"][tag] = {
            "total_posts": len(tag_posts),
            "issue_frequency": dict(tag_counter.most_common())
        }

    return summary


def main():
    print("mAIchael — Netgear M6 Community Scraper")
    print("Starting Chrome...")

    driver = make_driver()
    all_posts = []

    try:
        for tag, url in TAG_URLS.items():
            posts = scrape_tag(driver, tag, url)
            all_posts.extend(posts)
    finally:
        driver.quit()

    # build summary
    summary = summarize(all_posts)

    # save output
    output = {
        "summary": summary,
        "posts": all_posts
    }

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    print(f"\n{'='*60}")
    print(f"Done! Scraped {len(all_posts)} posts total.")
    print(f"Output saved to: {OUTPUT_FILE}")
    print()
    print("Top Issues Found:")
    for item in summary["top_issues"]:
        print(f"  {item['count']:>3}x  {item['issue']}")
    print('='*60)


if __name__ == "__main__":
    main()