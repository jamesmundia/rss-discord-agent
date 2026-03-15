from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Dict, List, Optional

import boto3
from boto3.dynamodb.conditions import Key
from botocore.config import Config

from shared.feeds import fetch_url, load_feed_urls, parse_feed
from shared.prefs import dynamodb_to_weights, keyword_score, profile_text, tokenize

dynamodb = boto3.resource("dynamodb")
bedrock_runtime = boto3.client(
    "bedrock-runtime",
    config=Config(
        connect_timeout=2,
        read_timeout=5,
        retries={"max_attempts": 1},
    ),
)

USER_PREFS_TABLE = os.environ["USER_PREFS_TABLE"]
FEED_CATALOG_TABLE = os.environ.get("FEED_CATALOG_TABLE", "")
SEEN_ITEMS_TABLE = os.environ["SEEN_ITEMS_TABLE"]
DISCORD_WEBHOOK_URL = os.environ["DISCORD_WEBHOOK_URL"]
BEDROCK_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "").strip()
FEED_FILE = os.environ.get("FEED_FILE", "/var/task/aggregator/feeds.json")
MAX_POSTS = int(os.environ.get("MAX_POSTS", "5"))
DEFAULT_USER_ID = os.environ.get("DEFAULT_USER_ID", "default")
MAX_ITEMS_PER_FEED = int(os.environ.get("MAX_ITEMS_PER_FEED", "20"))
MAX_FRESH_ITEMS = int(os.environ.get("MAX_FRESH_ITEMS", "80"))
BEDROCK_MAX_ITEMS = int(os.environ.get("BEDROCK_MAX_ITEMS", "6"))


def _load_prefs(user_id: str) -> Dict[str, float]:
    item = dynamodb.Table(USER_PREFS_TABLE).get_item(Key={"user_id": user_id}).get("Item", {})
    return dynamodb_to_weights(item.get("keyword_weights"))


def _is_seen(item_id: str) -> bool:
    resp = dynamodb.Table(SEEN_ITEMS_TABLE).get_item(Key={"item_id": item_id})
    return "Item" in resp


def _load_approved_feeds(user_id: str) -> List[str]:
    if not FEED_CATALOG_TABLE:
        return []
    table = dynamodb.Table(FEED_CATALOG_TABLE)
    resp = table.query(KeyConditionExpression=Key("user_id").eq(user_id))
    items = resp.get("Items", [])
    return [i["feed_url"] for i in items if i.get("status") == "approved" and i.get("feed_url")]


def _mark_seen(item_id: str, days: int = 30) -> None:
    ttl = int(time.time()) + (days * 24 * 60 * 60)
    dynamodb.Table(SEEN_ITEMS_TABLE).put_item(
        Item={
            "item_id": item_id,
            "expires_at": ttl,
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
    )


def _bedrock_score(item: Dict[str, str], weights: Dict[str, float]) -> Optional[float]:
    if not BEDROCK_MODEL_ID:
        return None

    prompt = (
        "Score relevance for this article from 0 to 1 for the user profile.\n"
        "Return only a numeric score.\n\n"
        f"User profile:\n{profile_text(weights)}\n\n"
        f"Title: {item.get('title', '')}\n"
        f"Summary: {item.get('summary', '')[:700]}\n"
        f"Source: {item.get('source', '')}\n"
    )
    try:
        response = bedrock_runtime.converse(
            modelId=BEDROCK_MODEL_ID,
            messages=[{"role": "user", "content": [{"text": prompt}]}],
            inferenceConfig={"temperature": 0.0, "maxTokens": 16},
        )
        text = response["output"]["message"]["content"][0]["text"]
        match = re.search(r"(0(\.\d+)?|1(\.0+)?)", text)
        if not match:
            return None
        return float(match.group(1))
    except Exception:
        return None


def _rank_items(
    items: List[Dict[str, str]],
    weights: Dict[str, float],
    remaining_ms_fn=None,
) -> List[Dict[str, object]]:
    ranked: List[Dict[str, object]] = []
    for item in items:
        if not item.get("url"):
            continue
        tokens = tokenize(f"{item.get('title', '')} {item.get('summary', '')}")
        keyword = keyword_score(tokens, weights)
        ranked.append(
            {
                "item": item,
                "score": round(float(keyword), 4),
                "keyword_score": round(float(keyword), 4),
                "llm_score": None,
            }
        )

    ranked.sort(key=lambda r: r["keyword_score"], reverse=True)

    if BEDROCK_MODEL_ID:
        for entry in ranked[:BEDROCK_MAX_ITEMS]:
            if remaining_ms_fn and remaining_ms_fn() < 9000:
                break
            llm = _bedrock_score(entry["item"], weights)
            if llm is not None:
                entry["llm_score"] = round(float(llm), 4)
                entry["score"] = round(0.6 * float(entry["keyword_score"]) + 0.4 * float(llm), 4)

    ranked.sort(key=lambda r: r["score"], reverse=True)
    return ranked


def _post_to_discord(webhook_url: str, picks: List[Dict[str, object]]) -> Dict[str, object]:
    if not picks:
        return {"ok": True, "sent": 0}

    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"RSS picks ({now})"]
    for idx, entry in enumerate(picks, start=1):
        item = entry["item"]
        lines.append(
            f"{idx}. {item['title']} ({entry['score']:.2f})\n{item['url']}"
        )

    payload = {"content": "\n\n".join(lines)[:1900]}
    req = urllib.request.Request(
        webhook_url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": "rss-agent/0.3 (+aws-lambda)",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10):  # nosec B310
            return {"ok": True, "sent": len(picks)}
    except urllib.error.HTTPError as exc:
        body = ""
        try:
            body = exc.read().decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return {"ok": False, "status_code": exc.code, "error": str(exc), "body": body[:400]}
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def lambda_handler(event, context):
    del event

    feeds = _load_approved_feeds(DEFAULT_USER_ID) or load_feed_urls(FEED_FILE)
    fresh_items: List[Dict[str, str]] = []

    for feed_url in feeds:
        try:
            xml = fetch_url(feed_url)
            parsed_items = parse_feed(xml, feed_url)[:MAX_ITEMS_PER_FEED]
            for item in parsed_items:
                if not _is_seen(item["id"]):
                    fresh_items.append(item)
                if len(fresh_items) >= MAX_FRESH_ITEMS:
                    break
        except (urllib.error.URLError, TimeoutError, ValueError):
            continue
        except Exception:
            continue
        if len(fresh_items) >= MAX_FRESH_ITEMS:
            break

    if not fresh_items:
        return {"ok": True, "message": "No fresh items"}

    weights = _load_prefs(DEFAULT_USER_ID)
    ranked = _rank_items(fresh_items, weights, remaining_ms_fn=context.get_remaining_time_in_millis)
    picks = ranked[:MAX_POSTS]
    post_result = _post_to_discord(DISCORD_WEBHOOK_URL, picks)

    if post_result.get("ok"):
        for entry in picks:
            _mark_seen(entry["item"]["id"])

    return {
        "ok": True,
        "fresh_items": len(fresh_items),
        "sent_items": len(picks) if post_result.get("ok") else 0,
        "model_id": BEDROCK_MODEL_ID or None,
        "discord_post": post_result,
    }
