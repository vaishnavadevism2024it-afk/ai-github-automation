"""
RSS Feed Scraper
Scrapes: OpenAI News, arXiv cs.AI/CL/LG, Hugging Face Blog, MarkTechPost, Google AI Blog
Saves raw data as JSON files in output/{date}/rss/
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timedelta, timezone
from typing import Optional

import feedparser
import httpx

from config import RSS_FEEDS, LOOKBACK_DAYS, MAX_ITEMS_PER_SOURCE, USER_AGENT, REQUEST_DELAY, SOURCE_DIRS
from scrapers.content_extractor import extract_article_content

logger = logging.getLogger(__name__)


def _safe_name(name: str) -> str:
    """Convert a source name to a safe filename."""
    return name.lower().replace(" ", "_").replace("/", "_").replace(".", "_")


async def scrape_rss_feeds() -> dict:
    """Scrape all configured RSS feeds. Returns dict of {source_name: [items]}."""
    all_results = {}
    output_dir = SOURCE_DIRS["rss"]
    os.makedirs(output_dir, exist_ok=True)
    cutoff_date = datetime.now(timezone.utc) - timedelta(days=LOOKBACK_DAYS)

    logger.info(f"Scraping {len(RSS_FEEDS)} RSS feeds (lookback: {LOOKBACK_DAYS} days)...")

    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        timeout=30.0,
        follow_redirects=True,
    ) as client:
        for feed_name, feed_config in RSS_FEEDS.items():
            try:
                logger.info(f"  -> Fetching: {feed_name}")
                response = await client.get(feed_config["url"])
                response.raise_for_status()

                feed = feedparser.parse(response.text)

                if feed.bozo and not feed.entries:
                    logger.warning(f"  !! Failed to parse {feed_name}: {feed.bozo_exception}")
                    continue

                items = []
                for entry in feed.entries[:MAX_ITEMS_PER_SOURCE]:
                    pub_date = _parse_date(entry)

                    # Filter by cutoff date if we have a valid date
                    if pub_date and pub_date < cutoff_date:
                        continue

                    entry_link = entry.get("link", "")
                    full_content = ""
                    if entry_link:
                        logger.info(f"    -> Extracting full article text from: {entry_link}")
                        full_content = await extract_article_content(client, entry_link)
                        await asyncio.sleep(REQUEST_DELAY)

                    item = {
                        "title": _clean_text(entry.get("title", "No title")),
                        "url": entry_link,
                        "source": feed_name,
                        "category": feed_config["category"],
                        "published_date": pub_date.isoformat() if pub_date else "",
                        "summary": _clean_text(entry.get("summary", entry.get("description", ""))),
                        "full_content": full_content or (entry.get("content", [{}])[0].get("value", "") if entry.get("content") else ""),
                        "authors": _get_authors(entry),
                        "tags": _get_tags(entry),
                        "priority": feed_config.get("priority", "medium"),
                        "raw_entry_keys": list(entry.keys()),
                    }
                    items.append(item)

                all_results[feed_name] = items

                # Save raw data to JSON file
                filename = f"{_safe_name(feed_name)}.json"
                filepath = os.path.join(output_dir, filename)
                with open(filepath, "w", encoding="utf-8") as f:
                    json.dump({
                        "source": feed_name,
                        "url": feed_config["url"],
                        "category": feed_config["category"],
                        "scraped_at": datetime.now(timezone.utc).isoformat(),
                        "item_count": len(items),
                        "items": items,
                    }, f, indent=2, ensure_ascii=False, default=str)

                logger.info(f"  OK {feed_name}: {len(items)} items -> {filename}")

                # Also save the raw XML/feed response
                raw_filename = f"{_safe_name(feed_name)}_raw.xml"
                raw_filepath = os.path.join(output_dir, raw_filename)
                with open(raw_filepath, "w", encoding="utf-8") as f:
                    f.write(response.text)

                await asyncio.sleep(REQUEST_DELAY)

            except httpx.HTTPStatusError as e:
                logger.error(f"  ERROR HTTP {e.response.status_code} for {feed_name}")
            except httpx.RequestError as e:
                logger.error(f"  ERROR Request failed for {feed_name}: {e}")
            except Exception as e:
                logger.error(f"  ERROR Unexpected for {feed_name}: {e}")

    total = sum(len(v) for v in all_results.values())
    logger.info(f"RSS scraping complete: {total} total items from {len(all_results)} feeds")
    return all_results


def _parse_date(entry) -> Optional[datetime]:
    """Parse the published date from a feed entry."""
    for date_field in ["published_parsed", "updated_parsed", "created_parsed"]:
        parsed = entry.get(date_field)
        if parsed:
            try:
                from time import mktime
                dt = datetime.fromtimestamp(mktime(parsed), tz=timezone.utc)
                return dt
            except (ValueError, OverflowError):
                pass

    for date_field in ["published", "updated", "created"]:
        date_str = entry.get(date_field, "")
        if date_str:
            try:
                from dateutil import parser as date_parser
                return date_parser.parse(date_str).replace(tzinfo=timezone.utc)
            except (ValueError, ImportError):
                pass

    return None


def _clean_text(text: str) -> str:
    """Remove HTML tags and clean up text."""
    import re
    clean = re.sub(r'<[^>]+>', '', text)
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean


def _get_authors(entry) -> str:
    """Extract author names from a feed entry."""
    if "author" in entry:
        return entry["author"]
    if "authors" in entry:
        return ", ".join(a.get("name", "") for a in entry["authors"] if a.get("name"))
    return ""


def _get_tags(entry) -> list:
    """Extract tags from a feed entry."""
    tags = []
    if "tags" in entry:
        for tag in entry["tags"]:
            term = tag.get("term", "")
            if term:
                tags.append(term)
    return tags[:10]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", datefmt="%H:%M:%S")
    results = asyncio.run(scrape_rss_feeds())
    for source, items in results.items():
        print(f"{source}: {len(items)} items")
