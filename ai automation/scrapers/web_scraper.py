"""
Web Scraper
Scrapes: Anthropic Blog, Google DeepMind Blog, Meta AI Blog
Saves raw HTML + parsed JSON in output/{date}/web_scraping/
"""

import asyncio
import json
import logging
import os
import re
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup

from config import WEB_SOURCES, USER_AGENT, REQUEST_DELAY, MAX_ITEMS_PER_SOURCE, SOURCE_DIRS
from scrapers.content_extractor import extract_article_content

logger = logging.getLogger(__name__)


def _safe_name(name: str) -> str:
    """Convert a source name to a safe filename."""
    return name.lower().replace(" ", "_").replace("/", "_").replace(".", "_")


async def scrape_web_sources() -> dict:
    """Scrape all configured web sources. Returns dict of {source_name: [items]}."""
    all_results = {}
    output_dir = SOURCE_DIRS["web_scraping"]
    os.makedirs(output_dir, exist_ok=True)

    logger.info(f"Scraping {len(WEB_SOURCES)} web sources...")

    async with httpx.AsyncClient(
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        },
        timeout=30.0,
        follow_redirects=True,
    ) as client:

        for source_name, source_config in WEB_SOURCES.items():
            try:
                logger.info(f"  -> Fetching: {source_name}")
                response = await client.get(source_config["url"])
                response.raise_for_status()

                # Save raw HTML
                raw_filename = f"{_safe_name(source_name)}_raw.html"
                raw_filepath = os.path.join(output_dir, raw_filename)
                with open(raw_filepath, "w", encoding="utf-8") as f:
                    f.write(response.text)

                # Parse and extract
                soup = BeautifulSoup(response.text, "html.parser")
                items = _extract_blog_posts(soup, source_name, source_config)
                
                # Scrape full body content for top 8 posts
                logger.info(f"    Extracting full content for top 8 blog posts from {source_name}...")
                for item in items[:8]:
                    item_url = item.get("url", "")
                    if item_url:
                        logger.info(f"      -> Extracting full text: {item['title'][:40]}...")
                        full_content = await extract_article_content(client, item_url)
                        if full_content:
                            item["full_text"] = full_content
                        await asyncio.sleep(REQUEST_DELAY)

                all_results[source_name] = items

                # Save parsed data as JSON
                filename = f"{_safe_name(source_name)}.json"
                filepath = os.path.join(output_dir, filename)
                with open(filepath, "w", encoding="utf-8") as f:
                    json.dump({
                        "source": source_name,
                        "url": source_config["url"],
                        "category": source_config["category"],
                        "scraped_at": datetime.now(timezone.utc).isoformat(),
                        "item_count": len(items),
                        "items": items,
                    }, f, indent=2, ensure_ascii=False, default=str)

                logger.info(f"  OK {source_name}: {len(items)} items -> {filename} + {raw_filename}")
                await asyncio.sleep(REQUEST_DELAY)

            except httpx.HTTPStatusError as e:
                logger.error(f"  ERROR HTTP {e.response.status_code} for {source_name}")
            except httpx.RequestError as e:
                logger.error(f"  ERROR Request failed for {source_name}: {e}")
            except Exception as e:
                logger.error(f"  ERROR Unexpected for {source_name}: {e}")

    total = sum(len(v) for v in all_results.values())
    logger.info(f"Web scraping complete: {total} total items from {len(all_results)} sources")
    return all_results


def _extract_blog_posts(soup: BeautifulSoup, source_name: str, config: dict) -> list:
    """Extract blog post items from a parsed HTML page."""
    items = []
    base_url = config["url"].rstrip("/")
    domain = "/".join(base_url.split("/")[:3])

    # Try multiple selectors
    selectors = [
        "article",
        "[class*='post']",
        "[class*='blog']",
        "[class*='card']",
        "[class*='news-item']",
        "[class*='entry']",
        "[role='article']",
    ]

    found_elements = []
    for selector in selectors:
        elements = soup.select(selector)
        if elements:
            found_elements = elements
            break

    if not found_elements:
        # Fallback: heading links
        found_elements = soup.select("h2 a, h3 a")
        for elem in found_elements[:MAX_ITEMS_PER_SOURCE]:
            title = _clean(elem.get_text())
            href = elem.get("href", "")
            if not title or not href:
                continue
            url = _resolve_url(href, domain)
            items.append({
                "title": title,
                "url": url,
                "source": source_name,
                "category": config["category"],
                "priority": config.get("priority", "medium"),
            })
        return items

    for element in found_elements[:MAX_ITEMS_PER_SOURCE]:
        title_tag = element.find(["h1", "h2", "h3", "h4"])
        if title_tag:
            title = _clean(title_tag.get_text())
        else:
            title = _clean(element.get("aria-label", element.get_text()[:100]))

        if not title or len(title) < 5:
            continue

        link = element.find("a")
        if link:
            href = link.get("href", "")
        else:
            href = element.get("href", "")

        if not href:
            parent_link = element.find_parent("a")
            if parent_link:
                href = parent_link.get("href", "")

        url = _resolve_url(href, domain)

        summary = ""
        desc_tag = element.find("p")
        if desc_tag:
            summary = _clean(desc_tag.get_text())[:500]

        date_str = ""
        time_tag = element.find("time")
        if time_tag:
            date_str = time_tag.get("datetime", time_tag.get_text())
        else:
            date_tag = element.find(attrs={"class": re.compile(r"date|time|published", re.I)})
            if date_tag:
                date_str = _clean(date_tag.get_text())

        # Get all text content from the element for maximum raw data
        full_text = _clean(element.get_text())

        items.append({
            "title": title,
            "url": url,
            "source": source_name,
            "category": config["category"],
            "published_date": date_str,
            "summary": summary,
            "full_text": full_text[:1000],
            "priority": config.get("priority", "medium"),
        })

    return items


def _resolve_url(href: str, domain: str) -> str:
    """Resolve relative URLs."""
    if not href:
        return ""
    if href.startswith("http"):
        return href
    if href.startswith("//"):
        return f"https:{href}"
    if href.startswith("/"):
        return f"{domain}{href}"
    return f"{domain}/{href}"


def _clean(text: str) -> str:
    """Clean text."""
    text = re.sub(r'\s+', ' ', text).strip()
    return text


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", datefmt="%H:%M:%S")
    results = asyncio.run(scrape_web_sources())
    for source, items in results.items():
        print(f"{source}: {len(items)} items")
