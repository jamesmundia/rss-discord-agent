from __future__ import annotations

import html
import re
import urllib.parse
import urllib.request
from typing import Dict, List


DDG_SEARCH_URL = "https://duckduckgo.com/html/?q={query}"
DDG_RESULT_LINK_RE = re.compile(r'class="result__a"[^>]+href="([^"]+)"[^>]*>(.*?)</a>', re.IGNORECASE)

FEED_PATH_HINTS = (
    "/feed",
    "/rss",
    "/rss.xml",
    "/feed.xml",
    "/atom.xml",
    "/index.xml",
)


def _strip_tags(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text or "")


def _decode_ddg_target(href: str) -> str:
    parsed = urllib.parse.urlparse(href)
    query = urllib.parse.parse_qs(parsed.query)
    if "uddg" in query:
        return urllib.parse.unquote(query["uddg"][0])
    return href


def _search_web(topic: str, max_results: int = 8) -> List[Dict[str, str]]:
    q = urllib.parse.quote_plus(f"{topic} rss feed")
    url = DDG_SEARCH_URL.format(query=q)
    req = urllib.request.Request(url, headers={"User-Agent": "rss-agent/0.2"})
    with urllib.request.urlopen(req, timeout=6) as resp:  # nosec B310
        html_text = resp.read().decode("utf-8", errors="replace")

    results: List[Dict[str, str]] = []
    for href, title_html in DDG_RESULT_LINK_RE.findall(html_text):
        target = _decode_ddg_target(href)
        title = html.unescape(_strip_tags(title_html)).strip()
        if target.startswith(("http://", "https://")):
            results.append({"title": title, "url": target})
        if len(results) >= max_results:
            break
    return results


def _site_root(url: str) -> str:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        return ""
    return f"{parsed.scheme}://{parsed.netloc}"


def build_candidate_feed_urls(source_url: str) -> List[str]:
    source_url = (source_url or "").strip()
    if not source_url.startswith(("http://", "https://")):
        return []

    out: List[str] = []
    lower = source_url.lower()
    if any(h in lower for h in ("/feed", "rss", "atom.xml", "feed.xml", "index.xml")):
        out.append(source_url)

    root = _site_root(source_url)
    if root:
        for hint in FEED_PATH_HINTS:
            out.append(urllib.parse.urljoin(root + "/", hint.lstrip("/")))

    # Keep order, remove duplicates.
    seen = set()
    uniq = []
    for u in out:
        if u not in seen:
            uniq.append(u)
            seen.add(u)
    return uniq


def discover_feed_candidates(topic: str, max_candidates: int = 8) -> List[Dict[str, object]]:
    topic = (topic or "").strip()
    if not topic:
        return []

    candidates: List[Dict[str, object]] = []
    google_news_feed = f"https://news.google.com/rss/search?q={urllib.parse.quote_plus(topic)}"
    candidates.append(
        {
            "feed_url": google_news_feed,
            "source_url": "https://news.google.com",
            "reason": "Google News RSS search feed",
            "score": 0.9,
        }
    )

    try:
        web_hits = _search_web(topic, max_results=6)
    except Exception:
        web_hits = []

    topic_words = {w for w in re.findall(r"[a-z0-9]{3,}", topic.lower())}
    for hit in web_hits:
        for feed_url in build_candidate_feed_urls(hit["url"]):
            title_words = {w for w in re.findall(r"[a-z0-9]{3,}", hit["title"].lower())}
            overlap = len(topic_words.intersection(title_words))
            feed_hint_bonus = 0.2 if any(x in feed_url.lower() for x in ("rss", "feed", "atom")) else 0.0
            score = min(1.0, 0.35 + overlap * 0.15 + feed_hint_bonus)
            candidates.append(
                {
                    "feed_url": feed_url,
                    "source_url": hit["url"],
                    "reason": f"Discovered from web result: {hit['title'][:80]}",
                    "score": round(score, 3),
                }
            )

    # Deduplicate + sort by score.
    merged: Dict[str, Dict[str, object]] = {}
    for c in candidates:
        key = str(c["feed_url"]).strip()
        if not key:
            continue
        existing = merged.get(key)
        if not existing or float(c.get("score", 0)) > float(existing.get("score", 0)):
            merged[key] = c

    ranked = sorted(merged.values(), key=lambda x: float(x.get("score", 0)), reverse=True)
    return ranked[: max(1, min(max_candidates, 20))]
