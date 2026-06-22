"""
Reddit Scraper (RSS Feed version)
Scrapes subreddits via public RSS feeds, avoiding JSON API auth/blocks.
Extracts post body selftext and fetches full article text for external links.
Saves raw XML + parsed JSON in output/{date}/reddit/
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import feedparser
import httpx
from bs4 import BeautifulSoup

from config import REDDIT_SOURCES, LOOKBACK_DAYS, USER_AGENT, REQUEST_DELAY, SOURCE_DIRS
from scrapers.content_extractor import extract_article_content

import random

logger = logging.getLogger(__name__)

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:123.0) Gecko/20100101 Firefox/123.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/122.0.0.0",
]

def _get_random_user_agent() -> str:
    return random.choice(USER_AGENTS)


def _safe_name(name: str) -> str:
    """Convert a source name to a safe filename."""
    return name.lower().replace(" ", "_").replace("/", "_").replace(".", "_")


def _parse_date(entry) -> Optional[datetime]:
    """Parse the updated/published date from a feed entry."""
    for date_field in ["updated_parsed", "published_parsed"]:
        parsed = entry.get(date_field)
        if parsed:
            try:
                from time import mktime
                dt = datetime.fromtimestamp(mktime(parsed), tz=timezone.utc)
                return dt
            except (ValueError, OverflowError):
                pass

    for date_field in ["updated", "published"]:
        date_str = entry.get(date_field, "")
        if date_str:
            try:
                from dateutil import parser as date_parser
                return date_parser.parse(date_str).replace(tzinfo=timezone.utc)
            except (ValueError, ImportError):
                pass

    return None


def _parse_entry_summary(summary_html: str) -> tuple:
    """
    Parse Reddit's RSS entry summary (which is HTML).
    Extracts selftext (inside class="md"), comments URL, and external submission link.
    """
    if not summary_html:
        return "", "", ""

    soup = BeautifulSoup(summary_html, "html.parser")
    
    # 1. Extract self text if present
    selftext = ""
    md_div = soup.find("div", class_="md")
    if md_div:
        selftext = md_div.get_text().strip()

    # 2. Extract links
    # Reddit RSS links contain text "[link]" for the post's target and "[comments]" for the reddit thread
    links = soup.find_all("a")
    external_link = ""
    comments_link = ""
    
    for a in links:
        href = a.get("href", "")
        text = a.get_text()
        if "[link]" in text:
            external_link = href
        elif "[comments]" in text:
            comments_link = href

    return selftext, comments_link, external_link


async def scrape_reddit() -> dict:
    """Scrape configured subreddits via RSS. Returns dict of {source_name: [items]}."""
    all_results = {}
    output_dir = SOURCE_DIRS["reddit"]
    os.makedirs(output_dir, exist_ok=True)
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    logger.info(f"Scraping {len(REDDIT_SOURCES)} subreddits via RSS (lookback: {LOOKBACK_DAYS} days)...")

    for idx, (source_name, config) in enumerate(REDDIT_SOURCES.items()):
        try:
            if idx > 0:
                logger.info("    Sleeping 12 seconds between subreddits to respect rate limits...")
                await asyncio.sleep(12.0)

            subreddit = config["subreddit"]
            sort = config.get("sort", "hot")
            limit = config.get("limit", 15)

            logger.info(f"  -> Fetching RSS: {source_name} ({sort})")

            # Construct RSS URL
            url = f"https://www.reddit.com/r/{subreddit}/{sort}.rss"
            
            xml_text = ""
            for attempt in range(3):
                try:
                    headers = {
                        "User-Agent": _get_random_user_agent(),
                        "Accept": "application/atom+xml,application/rss+xml,application/xml;q=0.9,*/*;q=0.8",
                        "Accept-Language": "en-US,en;q=0.9",
                        "Cache-Control": "no-cache",
                    }
                    async with httpx.AsyncClient(headers=headers, timeout=30.0, follow_redirects=True) as client:
                        response = await client.get(url)
                        if response.status_code == 200:
                            xml_text = response.text
                            break
                        elif response.status_code in [429, 403] and attempt < 2:
                            wait_time = (attempt + 1) * 15.0
                            logger.warning(f"    Subreddit {source_name} returned {response.status_code}. Retrying in {wait_time}s (attempt {attempt+1}/3)...")
                            await asyncio.sleep(wait_time)
                        else:
                            response.raise_for_status()
                except Exception as e:
                    if attempt < 2:
                        wait_time = (attempt + 1) * 15.0
                        logger.warning(f"    Error fetching {source_name}: {e}. Retrying in {wait_time}s (attempt {attempt+1}/3)...")
                        await asyncio.sleep(wait_time)
                    else:
                        raise e

            if not xml_text:
                logger.warning(f"  !! Could not retrieve feed content for {source_name} after 3 attempts.")
                continue

            # Save raw XML response
            raw_filename = f"{_safe_name(source_name)}_raw.xml"
            raw_filepath = os.path.join(output_dir, raw_filename)
            with open(raw_filepath, "w", encoding="utf-8") as f:
                f.write(xml_text)

            # Parse feed
            feed = feedparser.parse(xml_text)
            if feed.bozo and not feed.entries:
                logger.warning(f"  !! Failed to parse feed for {source_name}: {feed.bozo_exception}")
                continue

            processed = []
            
            # Fetch up to configured limit
            entries_to_process = feed.entries[:limit]
            logger.info(f"    Processing {len(entries_to_process)} posts from {source_name} RSS...")

            # We use a separate client for scraping external links of this subreddit
            async with httpx.AsyncClient(headers={"User-Agent": _get_random_user_agent()}, timeout=15.0, follow_redirects=True) as link_client:
                for entry in entries_to_process:
                    pub_date = _parse_date(entry)

                    # Filter by cutoff date if we have a valid date
                    if pub_date and pub_date < cutoff_date:
                        continue

                    title = entry.get("title", "No Title")
                    author = entry.get("author", "")
                    # Clean author format
                    if author.startswith("/u/"):
                        author = f"u/{author[3:]}"

                    # Parse HTML summary to get selftext and external URL
                    summary_html = entry.get("summary", "")
                    selftext, comments_link, external_link = _parse_entry_summary(summary_html)

                    # Fallback URL if comments link not parsed
                    permalink = comments_link or entry.get("link", "")
                    
                    # Determine if it is a link post or a self post
                    is_self = not external_link or "comments" in external_link or external_link == permalink

                    external_content = ""
                    # If it's a link post, scrape the target URL page content!
                    if not is_self and len(processed) < 8:
                        logger.info(f"      -> Scraping external link: {external_link}")
                        external_content = await extract_article_content(link_client, external_link)
                        await asyncio.sleep(REQUEST_DELAY)

                    processed.append({
                        "title": title,
                        "url": permalink,
                        "external_url": external_link if not is_self else "",
                        "source": source_name,
                        "subreddit": subreddit,
                        "category": config["category"],
                        "published_date": pub_date.isoformat() if pub_date else "",
                        "author": author,
                        "score": 0,
                        "num_comments": 0,
                        "flair": "",
                        "is_self_post": is_self,
                        "selftext": selftext[:2000] if selftext else "",
                        "external_content": external_content,
                        "summary": selftext[:400] if selftext else (external_content[:400] if external_content else "")
                    })

            all_results[source_name] = processed

            # Save processed JSON
            filename = f"{_safe_name(source_name)}.json"
            filepath = os.path.join(output_dir, filename)
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump({
                    "source": source_name,
                    "subreddit": subreddit,
                    "sort": sort,
                    "scraped_at": datetime.now(timezone.utc).isoformat(),
                    "item_count": len(processed),
                    "items": processed,
                }, f, indent=2, ensure_ascii=False, default=str)

            logger.info(f"  OK {source_name}: {len(processed)} posts -> {filename}")

        except Exception as e:
            logger.error(f"  ERROR for {source_name}: {e}")

    total = sum(len(v) for v in all_results.values())
    logger.info(f"Reddit RSS scraping complete: {total} total posts from {len(all_results)} subreddits")
    return all_results


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", datefmt="%H:%M:%S")
    results = asyncio.run(scrape_reddit())
    for source, items in results.items():
        print(f"{source}: {len(items)} posts")
