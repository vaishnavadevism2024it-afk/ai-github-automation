"""
AI Content Scraper - Main Orchestrator
Scrapes AI content from 15+ sources, saves raw data organized by date and type.
No AI API keys needed - pure raw data collection.

Usage:
    python ai_content_scraper.py            # Full scrape (all sources)
    python ai_content_scraper.py --rss-only # Only RSS feeds
    python ai_content_scraper.py --quick    # RSS + API only (fastest)

Output structure:
    output/
      2026-06-22/
        rss/             (OpenAI, arXiv, HF Blog, etc. - JSON + raw XML)
        api/             (HF Models, HF Papers, Papers with Code - JSON)
        web_scraping/    (Anthropic, DeepMind, Meta blogs - JSON + raw HTML)
        reddit/          (r/MachineLearning, r/LocalLLaMA, etc. - JSON)
        summary_report.md
"""

import asyncio
import argparse
import io
import logging
import os
import sys
import time
from datetime import datetime

# Force UTF-8 output on Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Ensure the script's directory is in the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import OUTPUT_DIR, SOURCE_DIRS
from scrapers.rss_scraper import scrape_rss_feeds
from scrapers.api_scraper import scrape_apis
from scrapers.web_scraper import scrape_web_sources
from scrapers.reddit_scraper import scrape_reddit
from processor import generate_summary_report, generate_split_summaries

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(message)s",
    datefmt="%H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


async def run_scraper(args):
    """Main scraper orchestration."""
    print()
    print("+==============================================================+")
    print("|  AI Content Scraper v2.0 - Raw Data Collector                |")
    print("|  No AI API keys needed - just pure scraping                  |")
    print("+==============================================================+")
    print()

    start_time = time.time()
    today = datetime.now().strftime("%Y-%m-%d")

    # Create output directory structure
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for dir_path in SOURCE_DIRS.values():
        os.makedirs(dir_path, exist_ok=True)

    logger.info(f"Output directory: output/{today}/")
    logger.info("")

    # Collect all results organized by source type
    all_results = {}

    # ====================================================================
    # Phase 1: RSS Feeds (always run - fast and reliable)
    # ====================================================================
    logger.info("=" * 60)
    logger.info("[1/4] RSS FEEDS")
    logger.info("=" * 60)
    rss_results = await scrape_rss_feeds()
    all_results["rss"] = rss_results
    logger.info("")

    if args.rss_only:
        logger.info("RSS-only mode -- skipping other sources")
    else:
        # ====================================================================
        # Phase 2: API Sources
        # ====================================================================
        logger.info("=" * 60)
        logger.info("[2/4] API SOURCES")
        logger.info("=" * 60)
        api_results = await scrape_apis()
        all_results["api"] = api_results
        logger.info("")

        if not args.quick:
            # ====================================================================
            # Phase 3: Web Scraping
            # ====================================================================
            logger.info("=" * 60)
            logger.info("[3/4] WEB SCRAPING")
            logger.info("=" * 60)
            web_results = await scrape_web_sources()
            all_results["web_scraping"] = web_results
            logger.info("")

            # ====================================================================
            # Phase 4: Reddit
            # ====================================================================
            logger.info("=" * 60)
            logger.info("[4/4] REDDIT")
            logger.info("=" * 60)
            reddit_results = await scrape_reddit()
            all_results["reddit"] = reddit_results
            logger.info("")

    # ====================================================================
    # Generate Summary Report
    # ====================================================================
    logger.info("=" * 60)
    logger.info("GENERATING SUMMARY REPORT")
    logger.info("=" * 60)
    report_path = generate_summary_report(all_results, OUTPUT_DIR)
    generate_split_summaries(all_results, OUTPUT_DIR)
    logger.info("")

    # ====================================================================
    # Final Summary
    # ====================================================================
    elapsed = time.time() - start_time

    # Count totals
    total_items = 0
    total_sources = 0
    total_files = 0
    for source_type, sources in all_results.items():
        for source_name, items in sources.items():
            total_sources += 1
            total_items += len(items) if isinstance(items, list) else 0

    # Count saved files
    for dir_path in SOURCE_DIRS.values():
        if os.path.exists(dir_path):
            total_files += len(os.listdir(dir_path))

    print()
    print("+==============================================================+")
    print("|                    SCRAPING COMPLETE                         |")
    print("+==============================================================+")
    print(f"  Items scraped:  {total_items}")
    print(f"  Sources:        {total_sources}")
    print(f"  Files saved:    {total_files}")
    print(f"  Time elapsed:   {elapsed:.1f}s")
    print(f"  Output folder:  output/{today}/")
    print(f"  Report:         {report_path}")
    print()

    # Print folder breakdown
    print("  Folder breakdown:")
    for type_name, dir_path in SOURCE_DIRS.items():
        if os.path.exists(dir_path):
            files = os.listdir(dir_path)
            if files:
                total_size = sum(os.path.getsize(os.path.join(dir_path, f)) for f in files)
                size_str = f"{total_size/1024:.1f} KB" if total_size > 1024 else f"{total_size} bytes"
                print(f"    {type_name}/  ({len(files)} files, {size_str})")
    print()


def main():
    parser = argparse.ArgumentParser(
        description="AI Content Scraper - Raw data collector for AI news, models, papers, and prompt engineering",
    )
    parser.add_argument(
        "--rss-only",
        action="store_true",
        help="Only scrape RSS feeds (fastest mode)",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Quick mode: RSS + API sources only (skip web scraping, Reddit)",
    )

    args = parser.parse_args()
    asyncio.run(run_scraper(args))


if __name__ == "__main__":
    main()
