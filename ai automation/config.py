"""
AI Content Scraper — Configuration
All source URLs and scraper settings.
No AI API keys needed — this is a raw data collector.
"""

import os
from datetime import datetime

# ============================================================
# Output Structure
# Each day gets its own folder, with subfolders per source type
# ============================================================
BASE_OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
TODAY = datetime.now().strftime("%Y-%m-%d")
OUTPUT_DIR = os.path.join(BASE_OUTPUT_DIR, TODAY)

# Source type subdirectories
SOURCE_DIRS = {
    "rss": os.path.join(OUTPUT_DIR, "rss"),
    "api": os.path.join(OUTPUT_DIR, "api"),
    "web_scraping": os.path.join(OUTPUT_DIR, "web_scraping"),
    "reddit": os.path.join(OUTPUT_DIR, "reddit"),
}

# ============================================================
# RSS Feed Sources
# ============================================================
RSS_FEEDS = {
    "OpenAI News": {
        "url": "https://openai.com/news/rss.xml",
        "category": "model_releases",
        "priority": "high",
    },
    "arXiv cs.AI": {
        "url": "http://arxiv.org/rss/cs.AI",
        "category": "research_papers",
        "priority": "medium",
    },
    "arXiv cs.CL": {
        "url": "http://arxiv.org/rss/cs.CL",
        "category": "research_papers",
        "priority": "medium",
    },
    "arXiv cs.LG": {
        "url": "http://arxiv.org/rss/cs.LG",
        "category": "research_papers",
        "priority": "medium",
    },
    "Hugging Face Blog": {
        "url": "https://huggingface.co/blog/feed.xml",
        "category": "tools_updates",
        "priority": "high",
    },
    "MarkTechPost": {
        "url": "https://www.marktechpost.com/feed/",
        "category": "industry_trends",
        "priority": "medium",
    },
    "Google AI Blog": {
        "url": "https://blog.research.google/feeds/posts/default",
        "category": "model_releases",
        "priority": "high",
    },
    "MIT Technology Review AI": {
        "url": "https://www.technologyreview.com/feed/",
        "category": "industry_trends",
        "priority": "low",
    },
}

# ============================================================
# API Sources
# ============================================================
API_SOURCES = {
    "GitHub Trending Automations": {
        "base_url": "https://api.github.com",
        "endpoints": {
            "trending_repos": "/search/repositories?q=topic:ai-agent&sort=stars&order=desc",
        },
        "requires_key": False,
        "category": "automations",
    },
    "Hugging Face Models": {
        "base_url": "https://huggingface.co/api",
        "endpoints": {
            "trending_models": "/models?sort=likes&direction=-1&limit=20",
            "recent_models": "/models?sort=lastModified&direction=-1&limit=20",
        },
        "requires_key": False,
        "category": "model_releases",
    },
    "Hugging Face Papers": {
        "base_url": "https://huggingface.co/api",
        "endpoints": {
            "daily_papers": "/daily_papers",
        },
        "requires_key": False,
        "category": "research_papers",
    },
    "Papers with Code": {
        "base_url": "https://paperswithcode.com/api/v1",
        "endpoints": {
            "trending_papers": "/papers/?ordering=-proceeding&items_per_page=15",
        },
        "requires_key": False,
        "category": "research_papers",
    },
}

# ============================================================
# Web Scraping Sources (requires httpx + BeautifulSoup)
# ============================================================
WEB_SOURCES = {
    "Anthropic Blog": {
        "url": "https://www.anthropic.com/news",
        "selector": "article, .post, [class*='blog'], [class*='news']",
        "category": "model_releases",
        "priority": "high",
    },
    "Google DeepMind Blog": {
        "url": "https://deepmind.google/discover/blog/",
        "selector": "article, .post, [class*='blog'], [class*='card']",
        "category": "model_releases",
        "priority": "high",
    },
    "Meta AI Blog": {
        "url": "https://ai.meta.com/blog/",
        "selector": "article, .post, [class*='blog'], [class*='card']",
        "category": "model_releases",
        "priority": "high",
    },
}

# ============================================================
# Reddit Sources
# ============================================================
REDDIT_SOURCES = {
    "r/ChatGPTPro": {
        "subreddit": "ChatGPTPro",
        "sort": "hot",
        "limit": 15,
        "category": "automations",
    },
    "r/AI_Agents": {
        "subreddit": "AI_Agents",
        "sort": "hot",
        "limit": 15,
        "category": "automations",
    },
    "r/Automate": {
        "subreddit": "Automate",
        "sort": "hot",
        "limit": 15,
        "category": "automations",
    },
    "r/SideProject": {
        "subreddit": "SideProject",
        "sort": "hot",
        "limit": 10,
        "category": "automations",
    },
}

# ============================================================
# Content Categories (used in report only, no AI needed)
# ============================================================
CATEGORIES = {
    "model_releases": "New Model Releases",
    "tools_updates": "API & Tool Updates",
    "benchmarks": "Benchmarks & Comparisons",
    "industry_trends": "Industry Trends",
    "research_papers": "Research Papers & Breakthroughs",
    "automations": "AI Automations & Use Cases",
}

# ============================================================
# Scraper Settings
# ============================================================

# How many days back to look for content
LOOKBACK_DAYS = 2

# Maximum items per source
MAX_ITEMS_PER_SOURCE = 20

# Request settings
REQUEST_TIMEOUT = 30  # seconds
REQUEST_DELAY = 1.0   # seconds between requests (be polite)

# User agent for web requests
USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
