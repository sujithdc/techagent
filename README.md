# 🗞 Weekly Tech Update Agent (Python, 100% free tools)

An AI agent that searches **Google News, YouTube, tech news sites and Hacker News** every week,
picks the most important stories with a free AI model, and writes a newsletter (Markdown + HTML,
optionally emailed to you).

## How the agent works

```
 ┌──────────── TOOLS (collect) ────────────┐
 │ Google News RSS  │ YouTube  │ Tech RSS   │
 │ (per topic)      │ (per topic) │ feeds   │
 │ Hacker News top stories (Algolia API)    │
 └───────────────────┬──────────────────────┘
                     ▼
          Remove duplicates (similar titles)
                     ▼
     🧠 AI brain step 1: pick top 15 stories
                     ▼
     🧠 AI brain step 2: write the newsletter
                     ▼
     Save reports/*.md + *.html → (optional) email
```

| Part | Free tool | Key needed? |
|---|---|---|
| Google search | Google News RSS | No |
| YouTube | yt-dlp (or YouTube Data API, free quota) | No (optional) |
| Tech news | RSS: TechCrunch, The Verge, Ars Technica, Wired, Engadget | No |
| Developer community | Hacker News Algolia API | No |
| AI brain | Google Gemini free tier / Groq free tier / Ollama (local) | Free key, or none for Ollama |
| Scheduling | GitHub Actions (free) or cron / Task Scheduler | No |

> Why not the Google Custom Search API? Google closed it to new users and shuts it down on
> 1 Jan 2027, so this agent uses Google News RSS instead.

---

## Step-by-step setup

### Step 1 — Install Python
Install Python 3.10 or newer from https://python.org (on Windows, tick **"Add Python to PATH"**).
Check it: `python --version`

### Step 2 — Get the project
Unzip this folder, then open a terminal inside it:
```bash
cd tech_update_agent
```

### Step 3 — Create a virtual environment and install the packages
```bash
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS / Linux:
source venv/bin/activate

pip install -r requirements.txt
```

### Step 4 — Get a free AI key (pick ONE)
- **Gemini (recommended):** go to https://aistudio.google.com → *Get API key* → *Create API key*.
- **Groq:** https://console.groq.com → *API Keys* → *Create*.
- **Ollama (offline, no key):** install from https://ollama.com, then run `ollama pull llama3.2`.

### Step 5 — Create your `.env` file
```bash
cp .env.example .env        # Windows: copy .env.example .env
```
Open `.env` and set, for example:
```
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
```

### Step 6 (optional) — YouTube API key
Without a key the agent uses **yt-dlp**, which works fine. To use the official API instead, which gives
better ranking by views: go to https://console.cloud.google.com → create a project → enable
**YouTube Data API v3** → *Credentials* → *Create API key*. Then put it in `YOUTUBE_API_KEY`.

### Step 7 — Choose your topics
Edit `config.py`, changing `TOPICS` and `RSS_FEEDS` to whatever you care about.

### Step 8 — Run the agent
```bash
python agent.py
```
You will see each tool report what it found, then the report is saved in `reports/`.
Open the `.html` file in your browser.

> Tip: run `LLM_PROVIDER=none python agent.py` to test collection without any AI.

### Step 9 (optional) — Email the report to yourself
For Gmail: turn on 2-Step Verification, then create an **App password** at
https://myaccount.google.com/apppasswords. In `.env`:
```
EMAIL_TO=you@gmail.com
EMAIL_FROM=you@gmail.com
EMAIL_PASSWORD=the_16_character_app_password
```

### Step 10 — Run it automatically every week
**Option A: GitHub Actions (free, runs in the cloud, your PC can be off)**
1. Create a new GitHub repository and upload this folder (do **not** upload `.env`).
2. Repo → *Settings* → *Secrets and variables* → *Actions* → *New repository secret*:
   add `GEMINI_API_KEY` (and the email/YouTube secrets if used).
3. The included `.github/workflows/weekly.yml` runs every **Monday 8:00 AM Sri Lanka time**
   and commits the report into `reports/`. Test it now: *Actions* tab → *Weekly Tech Update* → *Run workflow*.

**Option B: Your own computer**
- Linux/macOS: `crontab -e` and add
  `0 8 * * 1 cd /path/to/tech_update_agent && venv/bin/python agent.py`
- Windows: Task Scheduler → *Create Basic Task* → Weekly → Program:
  `C:\path\to\tech_update_agent\venv\Scripts\python.exe`, Arguments: `agent.py`,
  Start in: `C:\path\to\tech_update_agent`

---

## Files

| File | What it does |
|---|---|
| `agent.py` | Main agent: runs the tools, removes duplicates, calls the AI, saves and emails the report |
| `sources.py` | The tools: Google News, RSS, Hacker News, YouTube |
| `brain.py` | AI reasoning: picks the top stories and writes the newsletter |
| `config.py` | Topics, feeds, limits, AI provider settings |
| `.env.example` | Template for your keys |
| `.github/workflows/weekly.yml` | Free weekly scheduler |

## Troubleshooting
- **`429` / quota error from the AI:** the free-tier limit was hit, so wait a minute or switch
  `LLM_PROVIDER` to `groq`. Gemini model names change over time; set `LLM_MODEL` in `.env` to a
  model listed in AI Studio if the default stops working.
- **YouTube shows 0 results:** update yt-dlp (`pip install -U yt-dlp`) or add a `YOUTUBE_API_KEY`.
- **A feed fails (`✗`):** the agent keeps going with the other sources; remove or replace that
  feed in `config.py`.

## Ideas to extend
- Post the report to Telegram, Discord or Slack using a webhook
- Add Reddit (`https://www.reddit.com/r/technology/top/.rss?t=week`) or GitHub Trending
- Get YouTube video transcripts (`youtube-transcript-api`) for richer summaries
