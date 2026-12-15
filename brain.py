"""The agent's 'brain': uses a free LLM to pick the most important stories and write the report."""

from __future__ import annotations

import json
import re

import config
from sources import Item


def get_client():
    if config.LLM_PROVIDER == "none":
        return None, None
    from openai import OpenAI
    import os

    p = config.PROVIDERS[config.LLM_PROVIDER]
    key = os.getenv(p["api_key_env"]) if p["api_key_env"] else "ollama"
    if not key:
        print(f"⚠ No {p['api_key_env']} set — writing report without AI.")
        return None, None
    model = config.LLM_MODEL or p["default_model"]
    return OpenAI(base_url=p["base_url"], api_key=key), model


FALLBACK_MODELS = {"gemini": ["gemini-flash-lite-latest"], "groq": ["llama-3.1-8b-instant"]}


def _ask(client, model, prompt: str, max_tokens: int = 16000) -> str:
    """Call the LLM, retrying busy/limit errors (429/5xx) and falling back to a lighter model."""
    import time

    extra = {"reasoning_effort": "low"} if config.LLM_PROVIDER == "gemini" else {}
    models = [model] + FALLBACK_MODELS.get(config.LLM_PROVIDER, [])
    last_err = None
    for m in models:
        for attempt in range(3):
            try:
                resp = client.chat.completions.create(
                    model=m,
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.3,
                    max_tokens=max_tokens,
                    **extra,
                )
                break
            except Exception as exc:
                last_err = exc
                code = getattr(exc, "status_code", None)
                if code not in (429, 500, 502, 503, 504):
                    raise
                wait = 20 * (attempt + 1)
                print(f"  … {m} busy ({code}), retrying in {wait}s")
                time.sleep(wait)
        else:
            continue
        break
    else:
        raise last_err
    choice = resp.choices[0]
    if choice.finish_reason == "length":
        print("⚠ AI reply was cut off (length limit).")
    return choice.message.content or ""


def pick_top_stories(client, model, items: list[Item], n: int) -> list[int]:
    """Step 1 of reasoning: ask the LLM to choose the most important, non-duplicate stories."""
    lines = [f"{i}. [{it.kind}] {it.title} — {it.source}" for i, it in enumerate(items)]
    prompt = (
        "You are a technology news editor. From the list below, choose the "
        f"{n} most important and interesting technology stories of the week. "
        "Skip duplicates (same story from different sites), ads, deals and minor items. "
        "Include a few YouTube videos if they are useful.\n"
        "Reply ONLY with a JSON array of the chosen numbers, e.g. [3, 7, 12].\n\n"
        + "\n".join(lines)
    )
    reply = _ask(client, model, prompt, max_tokens=4000)
    match = re.search(r"\[[\d,\s]+\]", reply)
    if not match:
        return list(range(min(n, len(items))))
    picked = [i for i in json.loads(match.group()) if 0 <= i < len(items)]
    return list(dict.fromkeys(picked))[:n]


def write_report(client, model, chosen: list[Item], week_label: str) -> str:
    """Step 2: write the newsletter in Markdown from the chosen stories."""
    # Short placeholders instead of long URLs: saves tokens and keeps links exact
    data = "\n".join(
        f"- TITLE: {it.title}\n  SOURCE: {it.source}\n  TYPE: {it.kind}\n"
        f"  URL: LINK{i}\n  INFO: {it.summary}"
        for i, it in enumerate(chosen)
    )
    prompt = (
        f"Write a weekly technology update newsletter for {week_label} in Markdown.\n"
        "Structure:\n"
        "1. '## ⚡ Quick Summary' — 5 short bullet points (one line each) covering the week's "
        "biggest news, so a busy reader gets the picture in 30 seconds. Each bullet ends with "
        "a link: [Read](URL).\n"
        "2. '## 🔥 Top 3 This Week' — 2–3 sentence summary each, ending with [🔗 Read full story](URL).\n"
        "3. Sections grouped by theme (e.g. '## 🤖 AI', '## 🔒 Security', '## 📱 Devices', "
        "'## 💼 Business'). Each item: bold headline, 1–2 sentence plain-English summary, "
        "then [🔗 Read more](URL).\n"
        "4. '## 🎥 Worth Watching' — the YouTube videos, each with one line on what it covers "
        "and [▶ Watch video](URL).\n"
        "5. End with '## 💡 Key Takeaway' — 2 sentences on the week's trend.\n"
        "EVERY story and video MUST have its link. Do not add a title line.\n"
        "Only use facts given below. Do not invent details. Write each URL exactly as "
        "given (e.g. LINK4).\n\n"
        + data
    )
    text = _ask(client, model, prompt)
    # Swap placeholders for real URLs (highest number first so LINK1 doesn't eat LINK12)
    for i in sorted(range(len(chosen)), reverse=True):
        text = text.replace(f"LINK{i}", chosen[i].url)
    return text


def simple_report(items: list[Item], week_label: str) -> str:
    """Fallback when no AI is configured: a clean list of links."""
    out = [f"# Weekly Tech Update — {week_label}\n"]
    for kind, heading in (("news", "📰 News"), ("community", "💬 Hacker News"), ("video", "🎥 YouTube")):
        group = [it for it in items if it.kind == kind]
        if group:
            out.append(f"\n## {heading}\n")
            out += [f"- **{it.title}** — {it.source} · [link]({it.url})" for it in group]
    return "\n".join(out) + "\n"
