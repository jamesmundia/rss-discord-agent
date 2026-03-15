from __future__ import annotations

from datetime import datetime, timezone
from typing import Dict, List, Optional
from urllib.parse import urlparse

import boto3
from boto3.dynamodb.conditions import Key

dynamodb = boto3.resource("dynamodb")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_feed_url(url: str) -> str:
    parsed = urlparse((url or "").strip())
    if parsed.scheme not in {"http", "https"}:
        return ""
    clean = f"{parsed.scheme}://{parsed.netloc}{parsed.path or '/'}"
    clean = clean.rstrip("/")
    if parsed.query:
        clean = f"{clean}?{parsed.query}"
    return clean


def get_interests(table_name: str, user_id: str) -> List[str]:
    table = dynamodb.Table(table_name)
    item = table.get_item(Key={"user_id": user_id}).get("Item", {})
    raw = item.get("interests", [])
    return sorted({str(v).strip().lower() for v in raw if str(v).strip()})


def put_interests(table_name: str, user_id: str, interests: List[str]) -> List[str]:
    normalized = sorted({str(v).strip().lower() for v in interests if str(v).strip()})
    table = dynamodb.Table(table_name)
    table.put_item(
        Item={
            "user_id": user_id,
            "interests": normalized,
            "updated_at": now_iso(),
        }
    )
    return normalized


def add_interest(table_name: str, user_id: str, topic: str) -> List[str]:
    current = get_interests(table_name, user_id)
    current.append(topic)
    return put_interests(table_name, user_id, current)


def remove_interest(table_name: str, user_id: str, topic: str) -> List[str]:
    t = topic.strip().lower()
    current = [v for v in get_interests(table_name, user_id) if v != t]
    return put_interests(table_name, user_id, current)


def get_feed(table_name: str, user_id: str, feed_url: str) -> Optional[Dict[str, object]]:
    table = dynamodb.Table(table_name)
    resp = table.get_item(Key={"user_id": user_id, "feed_url": feed_url})
    return resp.get("Item")


def upsert_feed(
    table_name: str,
    user_id: str,
    feed_url: str,
    status: str,
    discovered_topic: str = "",
    source_url: str = "",
    reason: str = "",
    score: float = 0.0,
) -> Dict[str, object]:
    table = dynamodb.Table(table_name)
    existing = get_feed(table_name, user_id, feed_url) or {}
    item = {
        "user_id": user_id,
        "feed_url": feed_url,
        "status": status,
        "discovered_topic": discovered_topic or existing.get("discovered_topic", ""),
        "source_url": source_url or existing.get("source_url", ""),
        "reason": reason or existing.get("reason", ""),
        "score": str(score if score else existing.get("score", "0")),
        "updated_at": now_iso(),
        "created_at": existing.get("created_at", now_iso()),
    }
    table.put_item(Item=item)
    return item


def list_feeds(
    table_name: str,
    user_id: str,
    status: Optional[str] = None,
    limit: int = 50,
) -> List[Dict[str, object]]:
    table = dynamodb.Table(table_name)
    resp = table.query(KeyConditionExpression=Key("user_id").eq(user_id), Limit=max(1, limit))
    items = resp.get("Items", [])
    if status:
        items = [i for i in items if i.get("status") == status]
    items.sort(key=lambda i: str(i.get("updated_at", "")), reverse=True)
    return items[:limit]


def approved_feeds(table_name: str, user_id: str, limit: int = 200) -> List[str]:
    return [i["feed_url"] for i in list_feeds(table_name, user_id, status="approved", limit=limit) if i.get("feed_url")]
