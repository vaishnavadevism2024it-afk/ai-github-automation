"""
Report Generator
No AI API needed. Generates a summary markdown report from raw scraped data.
"""

import json
import logging
import os
from datetime import datetime

from config import CATEGORIES, OUTPUT_DIR

logger = logging.getLogger(__name__)


def generate_summary_report(all_results: dict, output_dir: str) -> str:
    """
    Generate a simple summary markdown report from all scraped data.
    No AI processing - just organized raw data counts and highlights.
    """
    report_path = os.path.join(output_dir, "summary_report.md")
    today = datetime.now().strftime("%B %d, %Y")
    now = datetime.now().strftime("%H:%M:%S")

    lines = []
    lines.append(f"# AI Content Scrape Report - {today}")
    lines.append("")
    lines.append(f"*Scraped at {now} IST*")
    lines.append("")

    # Count totals
    total_items = 0
    total_sources = 0
    for source_type, sources in all_results.items():
        for source_name, items in sources.items():
            total_sources += 1
            total_items += len(items) if isinstance(items, list) else 0

    lines.append(f"**Total items scraped:** {total_items} from {total_sources} sources")
    lines.append("")

    # Folder structure
    lines.append("---")
    lines.append("## Data Files")
    lines.append("")
    lines.append("```")
    lines.append(f"output/{datetime.now().strftime('%Y-%m-%d')}/")

    for source_type in ["rss", "api", "web_scraping", "reddit"]:
        type_dir = os.path.join(output_dir, source_type)
        if os.path.exists(type_dir):
            files = sorted(os.listdir(type_dir))
            lines.append(f"  {source_type}/")
            for f_name in files:
                f_path = os.path.join(type_dir, f_name)
                size = os.path.getsize(f_path)
                size_str = f"{size:,} bytes" if size < 1024 else f"{size/1024:.1f} KB"
                lines.append(f"    {f_name} ({size_str})")
    lines.append("```")
    lines.append("")

    # Per source type breakdown
    for source_type, sources in all_results.items():
        if not sources:
            continue

        type_total = sum(len(v) if isinstance(v, list) else 0 for v in sources.values())
        type_label = source_type.replace("_", " ").title()

        lines.append("---")
        lines.append(f"## {type_label} ({type_total} items)")
        lines.append("")

        for source_name, items in sources.items():
            if not isinstance(items, list):
                continue

            lines.append(f"### {source_name} ({len(items)} items)")
            lines.append("")

            # Show top items (by score for Reddit, by title otherwise)
            display_items = items[:10]

            if source_type == "reddit":
                display_items = sorted(items, key=lambda x: x.get("score", 0), reverse=True)[:10]

            for item in display_items:
                title = item.get("title", "Untitled")
                url = item.get("url", "")

                if url:
                    lines.append(f"- [{title}]({url})")
                else:
                    lines.append(f"- {title}")

                # Add metadata based on source type
                meta_parts = []
                if item.get("published_date"):
                    date = item["published_date"][:10] if len(item["published_date"]) > 10 else item["published_date"]
                    meta_parts.append(f"Date: {date}")
                if item.get("score"):
                    meta_parts.append(f"Score: {item['score']}")
                if item.get("num_comments"):
                    meta_parts.append(f"Comments: {item['num_comments']}")
                if item.get("downloads"):
                    meta_parts.append(f"Downloads: {item['downloads']:,}")
                if item.get("likes"):
                    meta_parts.append(f"Likes: {item['likes']:,}")
                if item.get("authors") and isinstance(item["authors"], str):
                    meta_parts.append(f"By: {item['authors']}")
                if item.get("pdf_url"):
                    meta_parts.append(f"[PDF]({item['pdf_url']})")

                if meta_parts:
                    lines.append(f"  - {' | '.join(meta_parts)}")

                # Show summary if available
                summary = item.get("summary", item.get("selftext", ""))
                if summary:
                    lines.append(f"  - {summary[:200]}...")

            lines.append("")

    # Footer
    lines.append("---")
    lines.append(f"*Raw data files saved in: `output/{datetime.now().strftime('%Y-%m-%d')}/`*")
    lines.append("*Each subfolder contains both raw responses and parsed JSON files.*")

    report_content = "\n".join(lines)

    os.makedirs(os.path.dirname(report_path), exist_ok=True)
    with open(report_path, "w", encoding="utf-8") as f:
        f.write(report_content)

    logger.info(f"Report written to: {report_path}")
    return report_path


def generate_split_summaries(all_results: dict, output_dir: str):
    """
    Generate separate markdown summaries for Reddit, Papers, and Web content
    and store them in separate subdirectories.
    """
    today = datetime.now().strftime("%B %d, %Y")
    
    # 1. Define paths
    summaries_base = os.path.join(output_dir, "summaries")
    reddit_dir = os.path.join(summaries_base, "reddit")
    papers_dir = os.path.join(summaries_base, "papers")
    web_dir = os.path.join(summaries_base, "web")
    
    os.makedirs(reddit_dir, exist_ok=True)
    os.makedirs(papers_dir, exist_ok=True)
    os.makedirs(web_dir, exist_ok=True)
    
    # 2. Extract Reddit items
    reddit_items = []
    reddit_results = all_results.get("reddit", {})
    for source_name, items in reddit_results.items():
        if isinstance(items, list):
            reddit_items.extend(items)
            
    # Sort by published_date if available
    reddit_items = sorted(reddit_items, key=lambda x: x.get("published_date", ""), reverse=True)
    
    # Write Reddit summary
    reddit_file = os.path.join(reddit_dir, "summary.md")
    with open(reddit_file, "w", encoding="utf-8") as f:
        f.write(f"# Reddit Content Summary — {today}\n\n")
        f.write(f"Scraped {len(reddit_items)} discussions from Machine Learning, LocalLLaMA, and artificial subreddits.\n\n")
        f.write("---\n\n")
        for item in reddit_items:
            f.write(f"### {item.get('title', 'Untitled')}\n")
            f.write(f"- **Subreddit**: r/{item.get('subreddit', 'unknown')}\n")
            f.write(f"- **Author**: {item.get('author', 'unknown')}\n")
            f.write(f"- **URL**: {item.get('url', '')}\n")
            if item.get('external_url'):
                f.write(f"- **Link submitted**: {item.get('external_url')}\n")
            f.write(f"- **Published Date**: {item.get('published_date', '')[:10]}\n\n")
            
            # Post body/selftext
            selftext = item.get('selftext', '')
            if selftext:
                f.write(f"**Post Body Snippet**:\n> {selftext[:1000]}...\n\n")
                
            # Scraped external link content
            ext_content = item.get('external_content', '')
            if ext_content:
                f.write(f"**Scraped Link Content**:\n> {ext_content[:1500]}...\n\n")
            f.write("---\n\n")
            
    # 3. Extract Papers items
    papers_items = []
    # From APIs
    api_results = all_results.get("api", {})
    if "Hugging Face Daily Papers" in api_results:
        papers_items.extend(api_results["Hugging Face Daily Papers"])
    if "Papers with Code" in api_results:
        papers_items.extend(api_results["Papers with Code"])
        
    # From RSS (arxiv)
    rss_results = all_results.get("rss", {})
    for source_name, items in rss_results.items():
        if "arXiv" in source_name and isinstance(items, list):
            papers_items.extend(items)
            
    # Write Papers summary
    papers_file = os.path.join(papers_dir, "summary.md")
    with open(papers_file, "w", encoding="utf-8") as f:
        f.write(f"# Academic Papers Summary — {today}\n\n")
        f.write(f"Scraped {len(papers_items)} daily research papers and trending implementations.\n\n")
        f.write("---\n\n")
        for item in papers_items:
            f.write(f"### {item.get('title', 'Untitled')}\n")
            if item.get('authors'):
                authors_str = ", ".join(item['authors']) if isinstance(item['authors'], list) else item['authors']
                f.write(f"- **Authors**: {authors_str}\n")
            f.write(f"- **URL**: {item.get('url', '')}\n")
            if item.get('arxiv_url'):
                f.write(f"- **arXiv**: {item['arxiv_url']}\n")
            if item.get('pdf_url') or item.get('url_pdf'):
                f.write(f"- **PDF**: {item.get('pdf_url', item.get('url_pdf', ''))}\n")
            f.write(f"- **Published Date**: {item.get('published_date', '')[:10]}\n\n")
            
            # Abstract/summary
            abstract = item.get('summary', item.get('abstract', ''))
            if abstract:
                f.write(f"**Abstract**:\n> {abstract}\n\n")
            f.write("---\n\n")

    # 4. Extract Web content items
    web_items = []
    # From Web scraping
    web_results = all_results.get("web_scraping", {})
    for source_name, items in web_results.items():
        if isinstance(items, list):
            web_items.extend(items)
            
    # From RSS (blogs / news)
    for source_name, items in rss_results.items():
        if "arXiv" not in source_name and isinstance(items, list):
            web_items.extend(items)
            
    # Write Web summary
    web_file = os.path.join(web_dir, "summary.md")
    with open(web_file, "w", encoding="utf-8") as f:
        f.write(f"# Web Blogs & News Summary — {today}\n\n")
        f.write(f"Scraped {len(web_items)} updates from OpenAI, Anthropic, DeepMind, and industry news feeds.\n\n")
        f.write("---\n\n")
        for item in web_items:
            f.write(f"### {item.get('title', 'Untitled')}\n")
            f.write(f"- **Source**: {item.get('source', 'unknown')}\n")
            f.write(f"- **URL**: {item.get('url', '')}\n")
            f.write(f"- **Date**: {item.get('published_date', '')[:10]}\n\n")
            
            # Summary
            summary = item.get('summary', '')
            if summary:
                f.write(f"**Description Snippet**:\n> {summary}\n\n")
                
            # Full text
            full_text = item.get('full_text', item.get('full_content', ''))
            if full_text:
                f.write(f"**Full Page Scraped Text**:\n{full_text[:2000]}...\n\n")
            f.write("---\n\n")
            
    logger.info(f"Split summaries generated successfully under: {summaries_base}")
