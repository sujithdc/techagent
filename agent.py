"""Weekly Technology Update Agent.

Run:  python agent.py
Flow: collect (Google News, tech RSS, Hacker News, YouTube) -> dedupe -> AI picks top stories
      -> AI writes report -> save Markdown + HTML -> (optional) email.
"""

from __future__ import annotations

import os
import smtplib
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from difflib import SequenceMatcher
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import markdown

import brain
import config
import sources


def collect() -> list[sources.Item]:
    d = config.DAYS_BACK
    jobs = []
    for t in config.TOPICS:
        jobs.append((f"Google News: {t}", sources.search_google_news, (t, d, config.MAX_PER_TOPIC)))
        jobs.append((f"YouTube: {t}", sources.search_youtube,
                     (t, d, config.MAX_YOUTUBE_PER_TOPIC, config.YOUTUBE_API_KEY)))
    for name, url in config.RSS_FEEDS.items():
        jobs.append((f"RSS: {name}", sources.read_rss_feed, (name, url, d, config.MAX_PER_FEED)))
    jobs.append(("Hacker News", sources.search_hacker_news, (d, config.MAX_HACKER_NEWS)))

    def run(job):
        label, fn, args = job
        try:
            found = fn(*args)
            return found, f"  ✓ {label}: {len(found)}"
        except Exception as exc:  # one broken source shouldn't stop the agent
            return [], f"  ✗ {label}: {exc.__class__.__name__}: {str(exc)[:80]}"

    items = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for found, line in pool.map(run, jobs):
            print(line)
            items.extend(found)
    return items


def dedupe(items: list[sources.Item]) -> list[sources.Item]:
    kept: list[sources.Item] = []
    seen_urls = set()
    for it in items:
        if not it.title or it.url in seen_urls:
            continue
        title = it.title.lower()
        if any(SequenceMatcher(None, title, k.title.lower()).ratio() > 0.8 for k in kept):
            continue
        seen_urls.add(it.url)
        kept.append(it)
    return kept


def save(report_md: str, stamp: str) -> tuple[str, str]:
    os.makedirs(config.OUTPUT_DIR, exist_ok=True)
    md_path = os.path.join(config.OUTPUT_DIR, f"tech-update-{stamp}.md")
    html_path = md_path.replace(".md", ".html")
    with open(md_path, "w", encoding="utf-8") as f:
        f.write(report_md)
    body = markdown.markdown(report_md)
    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Weekly Tech Update {stamp}</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;
line-height:1.6;color:#222}}h1{{border-bottom:3px solid #4f46e5}}h2{{color:#4f46e5;margin-top:2rem}}
a{{color:#4f46e5;font-weight:600;text-decoration:none}}li{{margin-bottom:.6rem}}</style></head><body>{body}</body></html>"""
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(page)
    return md_path, html_path


def send_email(html_path: str, subject: str) -> None:
    if not (config.EMAIL_TO and config.EMAIL_FROM and config.EMAIL_PASSWORD):
        return
    msg = MIMEMultipart("alternative")
    msg["Subject"], msg["From"], msg["To"] = subject, config.EMAIL_FROM, config.EMAIL_TO
    with open(html_path, encoding="utf-8") as f:
        msg.attach(MIMEText(f.read(), "html"))
    with smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT) as s:
        s.login(config.EMAIL_FROM, config.EMAIL_PASSWORD)
        s.send_message(msg)
    print(f"📧 Emailed to {config.EMAIL_TO}")


def main() -> int:
    today = datetime.now()
    start = today - timedelta(days=config.DAYS_BACK)
    week_label = f"{start:%b %d} – {today:%b %d, %Y}"
    stamp = f"{today:%Y-%m-%d}"

    print(f"🔎 Collecting technology updates for {week_label} ...")
    items = dedupe(collect())
    print(f"📦 {len(items)} unique items after removing duplicates")
    if not items:
        print("No items found — check your internet connection.")
        return 1

    client, model = brain.get_client()
    if client:
        print(f"🧠 Asking {config.LLM_PROVIDER} ({model}) to choose top stories ...")
        try:
            picks = brain.pick_top_stories(client, model, items, config.TOP_STORIES)
            chosen = [items[i] for i in picks]
            # always include a few YouTube videos for the 'Worth Watching' section
            videos = [it for it in items if it.kind == "video" and it not in chosen]
            if sum(it.kind == "video" for it in chosen) < 3:
                chosen += videos[: 3 - sum(it.kind == "video" for it in chosen)]
            print(f"✍  Writing report from {len(chosen)} stories ...")
            body = brain.write_report(client, model, chosen, week_label)
            report = f"# 🗞 Weekly Tech Update — {week_label}\n\n{body}\n"
        except Exception as exc:
            print(f"⚠ AI step failed ({exc}); saving simple report instead.")
            report = brain.simple_report(items, week_label)
    else:
        report = brain.simple_report(items, week_label)

    md_path, html_path = save(report, stamp)
    print(f"✅ Saved {md_path} and {html_path}")
    send_email(html_path, f"Weekly Tech Update — {week_label}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
