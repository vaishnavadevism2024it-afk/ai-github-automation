"""
API Scraper
Scrapes: Hugging Face Models/Papers API, Papers with Code API
Saves raw JSON responses in output/{date}/api/
"""

import asyncio
import json
import logging
import os
from datetime import datetime, timezone

import httpx

from config import API_SOURCES, USER_AGENT, REQUEST_DELAY, MAX_ITEMS_PER_SOURCE, SOURCE_DIRS

logger = logging.getLogger(__name__)


def _safe_name(name: str) -> str:
    """Convert a source name to a safe filename."""
    return name.lower().replace(" ", "_").replace("/", "_").replace(".", "_")


async def scrape_apis() -> dict:
    """Scrape all configured API sources. Returns dict of {source_name: data}."""
    all_results = {}
    output_dir = SOURCE_DIRS["api"]
    os.makedirs(output_dir, exist_ok=True)

    logger.info(f"Scraping {len(API_SOURCES)} API sources...")

    async with httpx.AsyncClient(
        headers={"User-Agent": USER_AGENT},
        timeout=30.0,
        follow_redirects=True,
    ) as client:

        # 1. Hugging Face Trending Models
        hf_models = await _scrape_hf_models(client, output_dir)
        if hf_models:
            all_results["Hugging Face Models"] = hf_models

        await asyncio.sleep(REQUEST_DELAY)

        # 2. Hugging Face Daily Papers
        hf_papers = await _scrape_hf_papers(client, output_dir)
        if hf_papers:
            all_results["Hugging Face Daily Papers"] = hf_papers

        await asyncio.sleep(REQUEST_DELAY)

        # 3. Papers with Code
        pwc = await _scrape_papers_with_code(client, output_dir)
        if pwc:
            all_results["Papers with Code"] = pwc

        await asyncio.sleep(REQUEST_DELAY)

        # 4. GitHub Repos
        github_repos = await _scrape_github_repos(client, output_dir)
        if github_repos:
            all_results["GitHub Trending Automations"] = github_repos

    total = sum(len(v) if isinstance(v, list) else 1 for v in all_results.values())
    logger.info(f"API scraping complete: {total} total items from {len(all_results)} sources")
    return all_results


async def _scrape_hf_models(client: httpx.AsyncClient, output_dir: str) -> list:
    """Scrape trending models from Hugging Face API."""
    try:
        logger.info("  -> Fetching: Hugging Face Models (trending + recent)")
        config = API_SOURCES["Hugging Face Models"]

        all_models = {}

        for endpoint_name, endpoint_path in config["endpoints"].items():
            url = f"{config['base_url']}{endpoint_path}"
            response = await client.get(url)
            response.raise_for_status()
            raw_data = response.json()

            # Save raw API response
            raw_file = os.path.join(output_dir, f"hf_models_{endpoint_name}_raw.json")
            with open(raw_file, "w", encoding="utf-8") as f:
                json.dump(raw_data, f, indent=2, ensure_ascii=False, default=str)

            all_models[endpoint_name] = raw_data
            logger.info(f"    {endpoint_name}: {len(raw_data)} models")
            await asyncio.sleep(REQUEST_DELAY)

        # Save combined processed data
        processed = []
        seen_ids = set()
        for endpoint_name, models in all_models.items():
            for model in models[:MAX_ITEMS_PER_SOURCE]:
                model_id = model.get("modelId", model.get("id", "unknown"))
                if model_id in seen_ids:
                    continue
                seen_ids.add(model_id)

                processed.append({
                    "model_id": model_id,
                    "pipeline_tag": model.get("pipeline_tag", ""),
                    "downloads": model.get("downloads", 0),
                    "likes": model.get("likes", 0),
                    "last_modified": model.get("lastModified", ""),
                    "author": model.get("author", ""),
                    "tags": model.get("tags", []),
                    "library_name": model.get("library_name", ""),
                    "url": f"https://huggingface.co/{model_id}",
                    "found_via": endpoint_name,
                })

        filepath = os.path.join(output_dir, "hf_models.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({
                "source": "Hugging Face Models",
                "scraped_at": datetime.now(timezone.utc).isoformat(),
                "item_count": len(processed),
                "items": processed,
            }, f, indent=2, ensure_ascii=False, default=str)

        logger.info(f"  OK HF Models: {len(processed)} unique models -> hf_models.json")
        return processed

    except Exception as e:
        logger.error(f"  ERROR HF Models: {e}")
        return []


async def _scrape_hf_papers(client: httpx.AsyncClient, output_dir: str) -> list:
    """Scrape daily papers from Hugging Face API."""
    try:
        logger.info("  -> Fetching: Hugging Face Daily Papers")
        config = API_SOURCES["Hugging Face Papers"]
        url = f"{config['base_url']}{config['endpoints']['daily_papers']}"
        response = await client.get(url)
        response.raise_for_status()
        raw_data = response.json()

        # Save raw API response (this is the full unprocessed data)
        raw_file = os.path.join(output_dir, "hf_daily_papers_raw.json")
        with open(raw_file, "w", encoding="utf-8") as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False, default=str)

        # Process into structured items
        processed = []
        for paper_entry in raw_data[:MAX_ITEMS_PER_SOURCE]:
            paper = paper_entry.get("paper", paper_entry)
            paper_id = paper.get("id", "")
            title = paper.get("title", "Untitled Paper")
            summary = paper.get("summary", "")
            authors_list = paper.get("authors", [])
            authors = [
                a.get("name", a.get("user", {}).get("fullname", ""))
                for a in authors_list
            ]
            published = paper.get("publishedAt", paper_entry.get("publishedAt", ""))
            upvotes = paper_entry.get("paper", {}).get("upvotes", 0) if isinstance(paper_entry.get("paper"), dict) else 0

            processed.append({
                "paper_id": paper_id,
                "title": title,
                "summary": summary,
                "authors": authors,
                "published_date": published,
                "upvotes": upvotes,
                "url": f"https://huggingface.co/papers/{paper_id}" if paper_id else "",
                "arxiv_url": f"https://arxiv.org/abs/{paper_id}" if paper_id else "",
                "pdf_url": f"https://arxiv.org/pdf/{paper_id}" if paper_id else "",
            })

        filepath = os.path.join(output_dir, "hf_daily_papers.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({
                "source": "Hugging Face Daily Papers",
                "scraped_at": datetime.now(timezone.utc).isoformat(),
                "item_count": len(processed),
                "items": processed,
            }, f, indent=2, ensure_ascii=False, default=str)

        logger.info(f"  OK HF Daily Papers: {len(processed)} papers -> hf_daily_papers.json")
        return processed

    except Exception as e:
        logger.error(f"  ERROR HF Papers: {e}")
        return []


async def _scrape_papers_with_code(client: httpx.AsyncClient, output_dir: str) -> list:
    """Scrape trending papers from Papers with Code API."""
    try:
        logger.info("  -> Fetching: Papers with Code")
        config = API_SOURCES["Papers with Code"]
        url = f"{config['base_url']}{config['endpoints']['trending_papers']}"
        response = await client.get(url)
        response.raise_for_status()
        raw_data = response.json()

        # Save raw API response
        raw_file = os.path.join(output_dir, "papers_with_code_raw.json")
        with open(raw_file, "w", encoding="utf-8") as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False, default=str)

        papers = raw_data.get("results", raw_data) if isinstance(raw_data, dict) else raw_data

        processed = []
        for paper in papers[:MAX_ITEMS_PER_SOURCE]:
            title = paper.get("title", "Untitled")
            abstract = paper.get("abstract", "")
            paper_url = paper.get("url_abs", paper.get("paper_url", ""))
            if paper_url and not paper_url.startswith("http"):
                paper_url = f"https://paperswithcode.com{paper_url}"

            authors_list = paper.get("authors", [])
            if isinstance(authors_list, list) and authors_list:
                if isinstance(authors_list[0], str):
                    authors = authors_list
                else:
                    authors = [a.get("name", "") for a in authors_list]
            else:
                authors = []

            processed.append({
                "title": title,
                "abstract": abstract,
                "authors": authors,
                "published_date": paper.get("published", ""),
                "url": paper_url,
                "url_pdf": paper.get("url_pdf", ""),
                "repository_url": paper.get("repository_url", ""),
                "stars": paper.get("stars", 0),
                "framework": paper.get("framework", ""),
            })

        filepath = os.path.join(output_dir, "papers_with_code.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({
                "source": "Papers with Code",
                "scraped_at": datetime.now(timezone.utc).isoformat(),
                "item_count": len(processed),
                "items": processed,
            }, f, indent=2, ensure_ascii=False, default=str)

        logger.info(f"  OK Papers with Code: {len(processed)} papers -> papers_with_code.json")
        return processed

    except Exception as e:
        logger.error(f"  ERROR Papers with Code: {e}")
        return []


async def _scrape_github_repos(client: httpx.AsyncClient, output_dir: str) -> list:
    """Scrape trending repositories from GitHub API."""
    try:
        logger.info("  -> Fetching: GitHub Trending Automations")
        config = API_SOURCES["GitHub Trending Automations"]
        url = f"{config['base_url']}{config['endpoints']['trending_repos']}"
        response = await client.get(url)
        response.raise_for_status()
        raw_data = response.json()

        raw_file = os.path.join(output_dir, "github_repos_raw.json")
        with open(raw_file, "w", encoding="utf-8") as f:
            json.dump(raw_data, f, indent=2, ensure_ascii=False, default=str)

        items = raw_data.get("items", [])
        processed = []
        for repo in items[:MAX_ITEMS_PER_SOURCE]:
            processed.append({
                "repo_name": repo.get("full_name", ""),
                "description": repo.get("description", ""),
                "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0),
                "language": repo.get("language", ""),
                "url": repo.get("html_url", ""),
                "published_date": repo.get("created_at", "")
            })

        filepath = os.path.join(output_dir, "github_repos.json")
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump({
                "source": "GitHub Trending Automations",
                "scraped_at": datetime.now(timezone.utc).isoformat(),
                "item_count": len(processed),
                "items": processed,
            }, f, indent=2, ensure_ascii=False, default=str)

        logger.info(f"  OK GitHub: {len(processed)} repos -> github_repos.json")
        return processed

    except Exception as e:
        logger.error(f"  ERROR GitHub: {e}")
        return []


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s", datefmt="%H:%M:%S")
    results = asyncio.run(scrape_apis())
    for source, items in results.items():
        print(f"{source}: {len(items)} items")
