"""
Content Extractor Helper
Fetches target web pages and extracts clean, readable main body text using BeautifulSoup.
"""

import logging
import re
import httpx
from bs4 import BeautifulSoup

from config import USER_AGENT

logger = logging.getLogger(__name__)


async def extract_article_content(client: httpx.AsyncClient, url: str) -> str:
    """
    Fetch a URL and extract the main article text.
    Handles redirects, avoids binary/PDF files, and uses heuristics to find the body.
    """
    if not url or not url.startswith("http"):
        return ""

    # Skip PDF files
    if url.lower().endswith(".pdf") or ".pdf?" in url.lower():
        logger.info(f"  -> Skipping PDF download for content extraction: {url}")
        return f"[PDF link: {url}]"

    try:
        # Fetch the webpage
        response = await client.get(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            },
            timeout=15.0,
            follow_redirects=True
        )

        if response.status_code != 200:
            logger.warning(f"  -> HTTP {response.status_code} when fetching {url}")
            return ""

        # Check content type to make sure it's HTML
        content_type = response.headers.get("content-type", "").lower()
        if "text/html" not in content_type:
            logger.info(f"  -> Skipping non-HTML content type '{content_type}' for: {url}")
            return ""

        soup = BeautifulSoup(response.text, "html.parser")

        # Decompose elements that don't contain the primary article text
        for element in soup(["script", "style", "nav", "footer", "header", "aside", "form", "noscript", "iframe"]):
            element.decompose()

        # Target selection heuristics
        content_area = None

        # Look for article tags first
        content_area = soup.find("article")
        if not content_area:
            content_area = soup.find("main")
        if not content_area:
            # Common class/id names for main content
            content_area = soup.find("div", class_=re.compile(r"post|entry|content|body|article|story|main-content", re.I))
        if not content_area:
            content_area = soup.find("div", id=re.compile(r"post|entry|content|body|article|story|main-content", re.I))
        if not content_area:
            content_area = soup.body

        if not content_area:
            return ""

        # Extract text from standard paragraph and heading elements
        elements = content_area.find_all(["p", "h1", "h2", "h3", "h4", "h5", "h6", "li"])
        
        text_blocks = []
        for elem in elements:
            # Ensure we're not grabbing text from elements that should have been decomposed
            # BS4 find_all might find nested elements, check if they are still attached
            if not elem.parent:
                continue
                
            text = re.sub(r"\s+", " ", elem.get_text()).strip()
            # Only include non-empty paragraphs and ignore short navigation/utility-like texts
            if text and len(text) > 10:
                # Avoid duplicates if a nested tag was already handled (some overlap is possible)
                if text not in text_blocks:
                    text_blocks.append(text)

        full_text = "\n\n".join(text_blocks)
        
        # Return truncated content (up to 8000 characters)
        return full_text[:8000]

    except httpx.HTTPError as e:
        logger.warning(f"  -> HTTP error extraction failed for {url}: {e}")
        return ""
    except Exception as e:
        logger.warning(f"  -> Unexpected error extracting content from {url}: {e}")
        return ""
