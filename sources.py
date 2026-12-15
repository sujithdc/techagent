"""Tools the agent uses to collect news. All are free."""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from time import mktime
from urllib.parse import quote_plus

import feedparser
import requests

HEADERS = {"User-Agent": "Mozilla/5.0 (WeeklyTechAgent/1.0)"}


@dataclass
class Item:
    title: str
    url: str
    source: str
    kind: str  # "news", "video", "community"
    published: datetime | None = None
    summary: str = ""
    extra: dict = field(default_factory=dict)


def _clean(text: str, limit: int = 400) -> str:
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:limit]


def _entry_date(entry) -> datetime | None:
    for key in ("published_parsed", "updated_parsed"):
        value = entry.get(key)
        if value:
            return datetime.fromtimestamp(mktime(value), tz=timezone.utc)
    return None


def _recent(dt: datetime | None, since: datetime) -> bool:
    return dt is None or dt >= since


def _parse_feed(url: str):
    import time

    for attempt in range(3):
        resp = requests.get(url, headers=HEADERS, timeout=20)
        if resp.status_code != 429:
            break
        time.sleep(10 * (attempt + 1))  # Google News rate limit: wait and retry
    resp.raise_for_status()
    return feedparser.parse(resp.content)


# ---------- Tool 1: Google News (free RSS, no key) ----------
def search_google_news(topic: str, days: int, limit: int) -> list[Item]:
    query = quote_plus(f"{topic} when:{days}d")
    url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
    since = datetime.now(timezone.utc) - timedelta(days=days)
    items = []
    for e in _parse_feed(url).entries:
        dt = _entry_date(e)
        if not _recent(dt, since):
            continue
        publisher = e.get("source", {}).get("title", "Google News")
        items.append(Item(
            title=_clean(e.get("title", ""), 200),
            url=e.get("link", ""),
            source=f"Google News · {publisher}",
            kind="news",
            published=dt,
            summary=_clean(e.get("summary", "")),
            extra={"topic": topic},
        ))
        if len(items) >= limit:
            break
    return items


# ---------- Tool 2: Tech site RSS feeds ----------
def read_rss_feed(name: str, url: str, days: int, limit: int) -> list[Item]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    items = []
    for e in _parse_feed(url).entries:
        dt = _entry_date(e)
        if not _recent(dt, since):
            continue
        items.append(Item(
            title=_clean(e.get("title", ""), 200),
            url=e.get("link", ""),
            source=name,
            kind="news",
            published=dt,
            summary=_clean(e.get("summary", "")),
        ))
        if len(items) >= limit:
            break
    return items


# ---------- Tool 3: Hacker News (free Algolia API, no key) ----------
def search_hacker_news(days: int, limit: int) -> list[Item]:
    since_ts = int((datetime.now(timezone.utc) - timedelta(days=days)).timestamp())
    url = (
        "https://hn.algolia.com/api/v1/search?tags=story"
        f"&numericFilters=created_at_i>{since_ts},points>100&hitsPerPage=100"
    )
    hits = requests.get(url, headers=HEADERS, timeout=20).json().get("hits", [])
    hits.sort(key=lambda h: h.get("points", 0), reverse=True)
    items = []
    for h in hits[:limit]:
        link = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
        items.append(Item(
            title=h.get("title", ""),
            url=link,
            source="Hacker News",
            kind="community",
            published=datetime.fromtimestamp(h.get("created_at_i", since_ts), tz=timezone.utc),
            summary=f"{h.get('points', 0)} points, {h.get('num_comments', 0)} comments",
            extra={"points": h.get("points", 0)},
        ))
    return items


# ---------- Tool 4: YouTube ----------
def search_youtube(topic: str, days: int, limit: int, api_key: str = "") -> list[Item]:
    if api_key:
        return _youtube_api(topic, days, limit, api_key)
    return _youtube_ytdlp(topic, limit)


def _youtube_api(topic: str, days: int, limit: int, api_key: str) -> list[Item]:
    """Official YouTube Data API v3 (free quota). Each search costs 100 of 10,000 daily units."""
    since = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
    params = {
        "part": "snippet", "q": f"{topic} news", "type": "video",
        "order": "viewCount", "publishedAfter": since,
        "maxResults": limit, "relevanceLanguage": "en", "key": api_key,
    }
    resp = requests.get("https://www.googleapis.com/youtube/v3/search", params=params, timeout=20)
    resp.raise_for_status()
    items = []
    for v in resp.json().get("items", []):
        s = v["snippet"]
        items.append(Item(
            title=_clean(s.get("title", ""), 200),
            url=f"https://www.youtube.com/watch?v={v['id']['videoId']}",
            source=f"YouTube · {s.get('channelTitle', '')}",
            kind="video",
            published=datetime.fromisoformat(s["publishedAt"].replace("Z", "+00:00")),
            summary=_clean(s.get("description", "")),
            extra={"topic": topic},
        ))
    return items


def _youtube_ytdlp(topic: str, limit: int) -> list[Item]:
    """No-key fallback: yt-dlp reads YouTube's own search page, filtered to 'This week'."""
    import yt_dlp

    # sp=EgIIAw%3D%3D is YouTube's "Upload date: This week" filter
    url = ("https://www.youtube.com/results?search_query="
           f"{quote_plus(topic + ' tech news')}&sp=EgIIAw%3D%3D")
    opts = {"quiet": True, "extract_flat": True, "skip_download": True,
            "no_warnings": True, "playlistend": limit}
    with yt_dlp.YoutubeDL(opts) as ydl:
        result = ydl.extract_info(url, download=False)
    items = []
    for v in (result or {}).get("entries", []) or []:
        if not v:
            continue
        items.append(Item(
            title=v.get("title", ""),
            url=v.get("url") or f"https://www.youtube.com/watch?v={v.get('id')}",
            source=f"YouTube · {v.get('channel') or v.get('uploader') or ''}".strip(" ·"),
            kind="video",
            summary=_clean(v.get("description") or ""),
            extra={"topic": topic, "views": v.get("view_count")},
        ))
    return items
