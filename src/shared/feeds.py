from __future__ import annotations

import json
import urllib.request
import xml.etree.ElementTree as ET
from typing import Dict, List


def load_feed_urls(feed_file: str) -> List[str]:
    with open(feed_file, "r", encoding="utf-8") as f:
        payload = json.load(f)

    if isinstance(payload, list):
        return [str(u).strip() for u in payload if str(u).strip()]

    feeds = payload.get("feeds", [])
    return [str(u).strip() for u in feeds if str(u).strip()]


def fetch_url(url: str, timeout: int = 15) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "rss-agent/0.1 (+https://github.com/)",
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # nosec B310
        return resp.read().decode("utf-8", errors="replace")


def _get_text(node: ET.Element | None, path: str, default: str = "", ns: Dict[str, str] | None = None) -> str:
    if node is None:
        return default
    child = node.find(path, ns or {})
    if child is None:
        return default
    return (child.text or "").strip()


def parse_feed(xml_text: str, source_url: str) -> List[Dict[str, str]]:
    root = ET.fromstring(xml_text)
    items: List[Dict[str, str]] = []

    # RSS 2.0
    channel = root.find("channel")
    if channel is not None:
        for item in channel.findall("item"):
            guid = _get_text(item, "guid")
            link = _get_text(item, "link")
            title = _get_text(item, "title", "Untitled")
            summary = _get_text(item, "description")
            published = _get_text(item, "pubDate")
            item_id = guid or link or f"{source_url}:{title}"
            items.append(
                {
                    "id": item_id,
                    "url": link,
                    "title": title,
                    "summary": summary,
                    "published": published,
                    "source": source_url,
                }
            )
        return items

    # Atom
    ns = {"atom": "http://www.w3.org/2005/Atom"}
    for entry in root.findall("atom:entry", ns):
        title = _get_text(entry, "atom:title", "Untitled", ns)
        summary = _get_text(entry, "atom:summary", "", ns) or _get_text(entry, "atom:content", "", ns)
        published = _get_text(entry, "atom:published", "", ns) or _get_text(entry, "atom:updated", "", ns)

        link = ""
        for link_node in entry.findall("atom:link", ns):
            rel = (link_node.attrib.get("rel") or "alternate").strip()
            href = (link_node.attrib.get("href") or "").strip()
            if rel == "alternate" and href:
                link = href
                break
            if not link and href:
                link = href

        entry_id = _get_text(entry, "atom:id", "", ns)
        item_id = entry_id or link or f"{source_url}:{title}"
        items.append(
            {
                "id": item_id,
                "url": link,
                "title": title,
                "summary": summary,
                "published": published,
                "source": source_url,
            }
        )

    return items
