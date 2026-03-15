from __future__ import annotations

import base64
import json
import os
from datetime import datetime, timezone
from typing import Dict, List, Tuple
from urllib.parse import urlparse

import boto3
from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

from shared.discovery import discover_feed_candidates
from shared.prefs import dynamodb_to_weights, merge_feedback, tokenize, weights_to_dynamodb
from shared.store import (
    add_interest,
    get_feed,
    get_interests,
    list_feeds,
    normalize_feed_url,
    remove_interest,
    upsert_feed,
)

dynamodb = boto3.resource("dynamodb")
lambda_client = boto3.client("lambda")

USER_PREFS_TABLE = os.environ["USER_PREFS_TABLE"]
USER_INTERESTS_TABLE = os.environ["USER_INTERESTS_TABLE"]
FEED_CATALOG_TABLE = os.environ["FEED_CATALOG_TABLE"]
DISCORD_APP_PUBLIC_KEY = os.environ["DISCORD_APP_PUBLIC_KEY"]
DISCORD_CONTROL_CHANNEL_ID = os.environ.get("DISCORD_CONTROL_CHANNEL_ID", "").strip()
DEFAULT_USER_ID = os.environ.get("DEFAULT_USER_ID", "default")
AGGREGATOR_FUNCTION_NAME = os.environ.get("AGGREGATOR_FUNCTION_NAME", "")
DISCORD_SKIP_SIGNATURE_VERIFY = os.environ.get("DISCORD_SKIP_SIGNATURE_VERIFY", "").lower() == "true"


def _json_response(status_code: int, body_obj: Dict[str, object]) -> Dict[str, object]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body_obj),
    }


def _text_response(status_code: int, text: str) -> Dict[str, object]:
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "text/plain"},
        "body": text,
    }


def _interaction_message(content: str, ephemeral: bool = True) -> Dict[str, object]:
    payload = {"type": 4, "data": {"content": content[:1900]}}
    if ephemeral:
        payload["data"]["flags"] = 64
    return payload


def _extract_body_bytes(event: Dict[str, object]) -> bytes:
    body = event.get("body") or ""
    if event.get("isBase64Encoded"):
        return base64.b64decode(body)
    return str(body).encode("utf-8")


def _verify_discord_signature(event: Dict[str, object], body_bytes: bytes) -> bool:
    if DISCORD_SKIP_SIGNATURE_VERIFY:
        return True
    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    signature = headers.get("x-signature-ed25519", "")
    timestamp = headers.get("x-signature-timestamp", "")
    if not signature or not timestamp:
        return False

    try:
        verify_key = VerifyKey(bytes.fromhex(DISCORD_APP_PUBLIC_KEY))
        verify_key.verify(timestamp.encode("utf-8") + body_bytes, bytes.fromhex(signature))
        return True
    except (ValueError, BadSignatureError):
        return False


def _get_user_id(payload: Dict[str, object]) -> str:
    if DEFAULT_USER_ID:
        return DEFAULT_USER_ID
    member = payload.get("member") or {}
    user = member.get("user") or payload.get("user") or {}
    return str(user.get("id") or "default")


def _get_subcommand(data: Dict[str, object]) -> Tuple[str, Dict[str, object]]:
    options = data.get("options") or []
    if options and int(options[0].get("type", 0)) == 1:
        sub = str(options[0].get("name") or "")
        sub_opts = options[0].get("options") or []
    else:
        sub = ""
        sub_opts = options
    parsed = {str(o.get("name")): o.get("value") for o in sub_opts if o.get("name")}
    return sub, parsed


def _is_valid_http_url(url: str) -> bool:
    parsed = urlparse((url or "").strip())
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def _handle_interest_command(user_id: str, data: Dict[str, object]) -> Dict[str, object]:
    sub, opts = _get_subcommand(data)
    topic = str(opts.get("topic") or "").strip().lower()

    if sub == "add":
        if not topic:
            return _interaction_message("`topic` is required.")
        interests = add_interest(USER_INTERESTS_TABLE, user_id, topic)
        return _interaction_message(f"Added interest: `{topic}`\nCurrent interests: {', '.join(interests) or '(none)'}")

    if sub == "remove":
        if not topic:
            return _interaction_message("`topic` is required.")
        interests = remove_interest(USER_INTERESTS_TABLE, user_id, topic)
        return _interaction_message(f"Removed interest: `{topic}`\nCurrent interests: {', '.join(interests) or '(none)'}")

    interests = get_interests(USER_INTERESTS_TABLE, user_id)
    return _interaction_message(f"Current interests: {', '.join(interests) or '(none)'}")


def _handle_discover_command(user_id: str, data: Dict[str, object]) -> Dict[str, object]:
    _sub, opts = _get_subcommand(data)
    topic = str(opts.get("topic") or "").strip()
    max_results = int(opts.get("max") or 8)
    max_results = max(2, min(max_results, 12))

    if not topic:
        interests = get_interests(USER_INTERESTS_TABLE, user_id)
        if not interests:
            return _interaction_message("Provide a topic, or add interests first with `/interest add topic:<value>`.")
        topic = " ".join(interests[:4])

    candidates = discover_feed_candidates(topic, max_candidates=max_results)
    if not candidates:
        return _interaction_message("No candidates found. Try a more specific topic.")

    for c in candidates:
        feed_url = normalize_feed_url(str(c["feed_url"]).strip())
        if not _is_valid_http_url(feed_url):
            continue
        existing = get_feed(FEED_CATALOG_TABLE, user_id, feed_url)
        if existing and existing.get("status") == "approved":
            continue
        upsert_feed(
            FEED_CATALOG_TABLE,
            user_id,
            feed_url=feed_url,
            status="candidate",
            discovered_topic=topic,
            source_url=str(c.get("source_url") or ""),
            reason=str(c.get("reason") or ""),
            score=float(c.get("score") or 0.0),
        )

    lines = [f"Discovered {len(candidates)} candidate feeds for topic `{topic}`:"]
    for idx, c in enumerate(candidates[:6], start=1):
        lines.append(f"{idx}. {c['feed_url']} (score {float(c['score']):.2f})")
    lines.append("")
    lines.append("Approve one with `/feed approve url:<feed-url>`.")
    lines.append("See all candidates with `/feed list status:candidate`.")
    return _interaction_message("\n".join(lines))


def _handle_feed_command(user_id: str, data: Dict[str, object]) -> Dict[str, object]:
    sub, opts = _get_subcommand(data)
    if sub in {"approve", "reject"}:
        url = normalize_feed_url(str(opts.get("url") or "").strip())
        if not _is_valid_http_url(url):
            return _interaction_message("Provide a valid `http(s)` feed URL.")
        status = "approved" if sub == "approve" else "rejected"
        upsert_feed(FEED_CATALOG_TABLE, user_id, feed_url=url, status=status)
        return _interaction_message(f"Feed status updated: `{status}`\n{url}")

    status = str(opts.get("status") or "approved").strip().lower()
    if status not in {"approved", "candidate", "rejected", "all"}:
        status = "approved"

    items = list_feeds(FEED_CATALOG_TABLE, user_id, status=None if status == "all" else status, limit=30)
    if not items:
        return _interaction_message(f"No feeds found for status `{status}`.")

    lines: List[str] = [f"Feeds ({status}):"]
    for idx, item in enumerate(items[:15], start=1):
        lines.append(f"{idx}. [{item.get('status', '?')}] {item.get('feed_url', '')}")
    return _interaction_message("\n".join(lines))


def _handle_signal_command(user_id: str, data: Dict[str, object]) -> Dict[str, object]:
    _sub, opts = _get_subcommand(data)
    signal = str(opts.get("signal") or "").strip().lower()
    title = str(opts.get("title") or "")
    summary = str(opts.get("summary") or "")
    if signal not in {"like", "dislike"}:
        return _interaction_message("`signal` must be `like` or `dislike`.")
    if not title and not summary:
        return _interaction_message("Provide at least a title.")

    tokens = tokenize(f"{title} {summary}")
    if not tokens:
        return _interaction_message("No meaningful tokens found from the provided text.")

    table = dynamodb.Table(USER_PREFS_TABLE)
    current = table.get_item(Key={"user_id": user_id}).get("Item", {})
    current_weights = dynamodb_to_weights(current.get("keyword_weights"))
    next_weights = merge_feedback(current_weights, tokens, signal)
    table.put_item(
        Item={
            "user_id": user_id,
            "keyword_weights": weights_to_dynamodb(next_weights),
            "updated_at": datetime.now(timezone.utc).isoformat(),
            "last_signal": signal,
            "last_source": "discord-command",
        }
    )
    return _interaction_message(f"Preference updated with `{signal}`. Keyword count: {len(next_weights)}.")


def _handle_run_command() -> Dict[str, object]:
    if not AGGREGATOR_FUNCTION_NAME:
        return _interaction_message("Aggregator function name is not configured in Lambda env.")
    lambda_client.invoke(
        FunctionName=AGGREGATOR_FUNCTION_NAME,
        InvocationType="Event",
        Payload=b"{}",
    )
    return _interaction_message("Digest run queued.")


def _route_command(payload: Dict[str, object]) -> Dict[str, object]:
    if DISCORD_CONTROL_CHANNEL_ID:
        channel_id = str(payload.get("channel_id") or "")
        if channel_id != DISCORD_CONTROL_CHANNEL_ID:
            return _interaction_message("Use this command in the configured control channel.")

    data = payload.get("data") or {}
    name = str(data.get("name") or "")
    user_id = _get_user_id(payload)

    if name == "interest":
        return _handle_interest_command(user_id, data)
    if name == "discover":
        return _handle_discover_command(user_id, data)
    if name == "feed":
        return _handle_feed_command(user_id, data)
    if name == "signal":
        return _handle_signal_command(user_id, data)
    if name == "run":
        return _handle_run_command()
    return _interaction_message(f"Unknown command `{name}`.")


def lambda_handler(event, context):
    del context

    body_bytes = _extract_body_bytes(event)
    if not _verify_discord_signature(event, body_bytes):
        return _text_response(401, "invalid request signature")

    try:
        payload = json.loads(body_bytes.decode("utf-8"))
    except json.JSONDecodeError:
        return _json_response(400, {"error": "invalid json"})

    interaction_type = int(payload.get("type", 0))
    if interaction_type == 1:
        return _json_response(200, {"type": 1})
    if interaction_type != 2:
        return _json_response(200, _interaction_message("Unsupported interaction type."))

    return _json_response(200, _route_command(payload))
