---
name: ai-automation-updates
description: Use this skill to compile, summarize, and display practical AI automation workflows, human-in-the-loop systems, and productivity use cases from X (Twitter) and Reddit. Trigger when the user asks for "AI automations", "viral AI use cases", "productivity workflows", or "how people are using AI". Outputs must strictly conform to the actionable card template.
---

# AI Automation & Use Case Updates Skill

Fetches, filters, and displays the latest practical AI automations—focusing on "I automated X and got Y result" workflows, agentic systems, and human-in-the-loop applications—scraped from X and Reddit in a structured card format.

---

## Sources Portfolio

The skill monitors and pulls updates from platforms where builders share their workflows:

### 1. GitHub (Trending & Search)
- **Topic Searches**: `topic:ai-agent`, `topic:automation`.
- **Criteria**: Filtering for repositories with high star counts to find open-source automation projects that users can fork and deploy immediately.

### 2. X (Twitter)
- **Keyword Searches**: `AI automation`, `human in the loop`, `automated my workflow`, `built an AI agent`, `career-ops`.
- **Viral AI Builders**: Monitoring trending tweets and threads from the AI engineering and productivity community showcasing real-world builds.

### 3. Reddit Communities
- **r/ChatGPTPro**: For advanced, practical prompt engineering and workflow automation.
- **r/AI_Agents**: For discussions on autonomous and human-in-the-loop agents (like automating job applications).
- **r/Automate**: For general process automation using AI tools.
- **r/SideProject**: For indie hackers sharing their newly built AI productivity tools and scripts.

---

## Output Format

All compiled updates must be rendered as a vertical list of structured cards. Each card must use this exact template:

```
**Platform:**       <X or Reddit>
**Source/Author:**  <@username or r/subreddit (u/username)>
**URL:**            <permalink_url>
**Project Link:**   <Direct GitHub/YouTube/Tool Link> (or N/A)
**Published Date:** MMM DD, YYYY at HH:MM UTC
**Summary:**        2–3 sentence plain-English summary of the automation. Detail the task automated, the tools/mechanism used (e.g., human-in-the-loop), and the final result or efficiency gained.
```

*Note: Separate individual cards with a horizontal rule (`---`).*

---

## Workflow

### Step 1 — Fetch Data
- **GitHub**: Hit the GitHub Search API for trending AI agent and automation repositories.
- **X (Twitter)**: Use the X MCP tool, API, or scraper to search for top tweets matching automation keywords over the last 24-48 hours.
- **Reddit**: Retrieve recent top posts from the target subreddits using JSON/RSS feeds.

### Step 2 — Filter for Actionable Use Cases
- Filter out general AI news, model benchmark announcements, and generic AI hype.
- Retain posts that demonstrate a clear use case (e.g., "Automated my entire job application process with Claude Code", "Used AI to sort my inbox and saved 5 hours").

### Step 3 — Extract Project/Repo References
- Scan the tweet or post body for links to GitHub (e.g., `github.com/santifer/career-ops`), YouTube Shorts/tutorials, or the actual deployed tool. Map this to the `Project Link` field.

### Step 4 — Format Dates
- Convert timestamps to human-readable: `MMM DD, YYYY at HH:MM UTC`.

### Step 5 — Write Summaries
- For each post, generate a 2-3 sentence, high-density summary:
  - **Sentence 1**: The problem and the specific task that was automated.
  - **Sentence 2**: The mechanism (e.g., local LLMs, human-in-the-loop approval, specific chaining frameworks like LangChain/n8n).
  - **Sentence 3**: The outcome, time saved, or viral engagement context.

---

## Edge Cases

- **Video-Only Content**: For YouTube Shorts or video tweets without much text, extract the core claim from the title and any visible project links.
- **Vague Claims**: If a post claims a massive result without sharing the method, note the outcome but mention that the exact workflow wasn't detailed.
- **Rate Limits**: If X or Reddit APIs rate limit the request, gracefully degrade to using RSS feeds or notify the user.
