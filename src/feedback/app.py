from __future__ import annotations

import json
import os
from datetime import datetime, timezone

import boto3

from shared.prefs import dynamodb_to_weights, merge_feedback, tokenize, weights_to_dynamodb

dynamodb = boto3.resource("dynamodb")

USER_PREFS_TABLE = os.environ["USER_PREFS_TABLE"]
FEEDBACK_SHARED_SECRET = os.environ.get("FEEDBACK_SHARED_SECRET", "")


def _response(code: int, body: dict) -> dict:
    return {
        "statusCode": code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def lambda_handler(event, context):
    del context

    headers = {str(k).lower(): str(v) for k, v in (event.get("headers") or {}).items()}
    incoming_secret = headers.get("x-rss-agent-secret", "")
    if FEEDBACK_SHARED_SECRET and incoming_secret != FEEDBACK_SHARED_SECRET:
        return _response(401, {"ok": False, "error": "unauthorized"})

    try:
        payload = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return _response(400, {"ok": False, "error": "invalid json"})

    signal = (payload.get("signal") or "").strip().lower()
    if signal not in {"like", "dislike"}:
        return _response(400, {"ok": False, "error": "signal must be like/dislike"})

    user_id = str(payload.get("user_id") or "default").strip() or "default"
    title = str(payload.get("title") or "")
    summary = str(payload.get("summary") or "")
    tokens = tokenize(f"{title} {summary}")
    if not tokens:
        return _response(400, {"ok": False, "error": "title or summary required"})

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
            "last_item_id": payload.get("item_id"),
        }
    )

    return _response(
        200,
        {
            "ok": True,
            "user_id": user_id,
            "updated_keywords": len(next_weights),
            "signal": signal,
        },
    )
