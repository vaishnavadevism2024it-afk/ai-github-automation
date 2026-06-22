import urllib.request
import json
import os
from datetime import datetime

# =====================================================================
# Configuration
# =====================================================================
# The topics we want to search on GitHub to find automations
TOPICS = ["topic:ai-agent", "topic:automation", "topic:human-in-the-loop"]
MAX_PER_TOPIC = 20 # Maximum number of repos to fetch per topic

# Output directory (Defaults to the daily-updates folder)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "reddit", "daily-updates")

def fetch_github_repos(topic):
    """Hits the GitHub search API for a specific topic, sorted by stars."""
    # We must replace spaces or pluses properly for the API query
    encoded_topic = urllib.parse.quote(topic) if hasattr(urllib, 'parse') else topic.replace(":", "%3A")
    url = f"https://api.github.com/search/repositories?q={encoded_topic}&sort=stars&order=desc"
    
    # GitHub requires a User-Agent header
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 Automation-Tracker"})
    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode())
            return data.get("items", [])[:MAX_PER_TOPIC]
    except Exception as e:
        print(f"Error fetching topic {topic}: {e}")
        return []

def format_date(iso_date_str):
    """Converts GitHub's ISO date format into our human-readable standard."""
    if not iso_date_str:
        return "Unknown Date"
    try:
        # e.g. 2025-07-22T22:22:28Z -> Jul 22, 2025 at 22:22 UTC
        dt_str = iso_date_str.replace("Z", "+0000")
        dt = datetime.strptime(dt_str, "%Y-%m-%dT%H:%M:%S%z")
        return dt.strftime("%b %d, %Y at %H:%M UTC")
    except Exception:
        return iso_date_str

def main():
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    today = datetime.now().strftime("%Y-%m-%d")
    output_file = os.path.join(OUTPUT_DIR, f"{today}-github-raw.md")
    
    print(f"Fetching GitHub repositories across {len(TOPICS)} topics...")
    
    all_repos = {}
    for topic in TOPICS:
        print(f"  -> Scraping {topic}")
        repos = fetch_github_repos(topic)
        for repo in repos:
            repo_id = repo.get("id")
            # Deduplicate repos that might appear in multiple topics
            if repo_id not in all_repos:
                all_repos[repo_id] = repo
                
    # Sort the final combined list strictly by stars
    sorted_repos = sorted(all_repos.values(), key=lambda x: x.get("stargazers_count", 0), reverse=True)
    
    print(f"Found {len(sorted_repos)} unique viral repositories. Generating Markdown file...")
    
    # Generate the Markdown (.md) Output optimized for LLM ingestion
    with open(output_file, "w", encoding="utf-8") as f:
        f.write(f"# Raw GitHub AI Automations Data\n")
        f.write(f"**Generated Date:** {datetime.now().strftime('%B %d, %Y')}\n")
        f.write(f"*Note: This file contains raw repository data optimized for downstream LLM summarization pipelines.*\n\n")
        f.write("---\n\n")
        
        for repo in sorted_repos:
            repo_name = repo.get("full_name", "Unknown")
            repo_url = repo.get("html_url", "N/A")
            raw_desc = repo.get("description", "") or "No description provided."
            
            # Clean up newlines in description to prevent breaking the markdown card layout
            raw_desc = raw_desc.replace("\n", " ").replace("\r", " ").strip()
            
            pub_date = format_date(repo.get("created_at", ""))
            stars = repo.get("stargazers_count", 0)
            
            # Write exactly matching the specified card template
            f.write(f"**Platform:**       GitHub\n")
            f.write(f"**Source/Author:**  {repo_name}\n")
            f.write(f"**URL:**            {repo_url}\n")
            f.write(f"**Project Link:**   {repo_url}\n")
            f.write(f"**Published Date:** {pub_date}\n")
            f.write(f"**Stars:**          {stars:,}\n")
            f.write(f"**Raw Summary:**    {raw_desc}\n\n")
            f.write("---\n\n")
            
    print(f"Success! Data saved to: {output_file}")

if __name__ == "__main__":
    main()
