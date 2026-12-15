"""Settings for the weekly tech update agent. Edit this file to change topics and sources."""

import os
from dotenv import load_dotenv

load_dotenv()

# How many days back to look (7 = one week)
DAYS_BACK = int(os.getenv("DAYS_BACK", "7"))

# Topics searched on Google News and YouTube
TOPICS = [
    "artificial intelligence",
    "cybersecurity",
    "smartphones",
    "cloud computing",
    "software development",
    "startups funding",
]

# Free RSS feeds from technology news sites (no API key needed)
RSS_FEEDS = {
    "TechCrunch": "https://techcrunch.com/feed/",
    "The Verge": "https://www.theverge.com/rss/index.xml",
    "Ars Technica": "https://feeds.arstechnica.com/arstechnica/index",
    "Wired": "https://www.wired.com/feed/rss",
    "Engadget": "https://www.engadget.com/rss.xml",
}

# Max items kept per source type before the AI picks the best
MAX_PER_TOPIC = 8
MAX_PER_FEED = 10
MAX_HACKER_NEWS = 15
MAX_YOUTUBE_PER_TOPIC = 5

# How many top stories go into the final report
TOP_STORIES = 15

# ---- AI model (all free options, OpenAI-compatible) ----
# LLM_PROVIDER: "gemini" (free key from aistudio.google.com),
#               "groq"   (free key from console.groq.com),
#               "ollama" (runs on your own computer, no key),
#               "none"   (no AI, just a list of links)
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()

PROVIDERS = {
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "api_key_env": "GEMINI_API_KEY",
        "default_model": "gemini-flash-latest",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key_env": "GROQ_API_KEY",
        "default_model": "llama-3.3-70b-versatile",
    },
    "ollama": {
        "base_url": "http://localhost:11434/v1",
        "api_key_env": None,
        "default_model": "llama3.2",
    },
}

LLM_MODEL = os.getenv("LLM_MODEL", "")  # leave blank to use the default above

# Optional: YouTube Data API key (free 10,000 units/day). Without it, yt-dlp is used.
YOUTUBE_API_KEY = os.getenv("YOUTUBE_API_KEY", "")

# Optional: email the report (Gmail needs an "App password")
EMAIL_TO = os.getenv("EMAIL_TO", "")
EMAIL_FROM = os.getenv("EMAIL_FROM", "")
EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD", "")
SMTP_HOST = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT = int(os.getenv("SMTP_PORT", "465"))

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "reports")
