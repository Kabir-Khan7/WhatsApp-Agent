import re
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any


class MessageDeduplicator:
    """Bounded in-memory message_id deduplicator (moved to DB in Milestone 2)."""

    def __init__(self, max_size: int = 2000) -> None:
        self.max_size = max_size
        self._seen: OrderedDict[str, None] = OrderedDict()

    def is_duplicate(self, message_id: str) -> bool:
        if message_id in self._seen:
            return True
        self._seen[message_id] = None
        if len(self._seen) > self.max_size:
            self._seen.popitem(last=False)
        return False


def extract_sender_id(data: dict[str, Any]) -> str:
    """Extract sender JID/LID reliably across WAHA WEBJS payloads."""
    if data.get("participant"):
        return str(data["participant"])
    if data.get("author"):
        return str(data["author"])
    msg_id = str(data.get("id", ""))
    parts = msg_id.split("_")
    if len(parts) >= 4:
        return parts[-1]
    return str(data.get("from", ""))


@dataclass
class GateResult:
    accepted: bool
    reason: str
    reply_notice: str | None = None
    message_id: str = ""
    group_id: str = ""
    sender_id: str = ""
    clean_text: str = ""


def evaluate_message(
    event: str,
    data: dict[str, Any],
    allowed_group_id: str,
    bot_mention_id: str,
    dedup: MessageDeduplicator,
) -> GateResult:
    if event != "message":
        return GateResult(False, "ignored_event")

    message_id = str(data.get("id") or "")
    if not message_id:
        return GateResult(False, "missing_message_id")

    if dedup.is_duplicate(message_id):
        return GateResult(False, "duplicate")

    if data.get("fromMe"):
        return GateResult(False, "from_me")

    group_id = str(data.get("from") or "")
    if not group_id.endswith("@g.us"):
        return GateResult(False, "not_a_group")

    if allowed_group_id and group_id != allowed_group_id:
        return GateResult(False, "wrong_group")

    body = str(data.get("body") or "").strip()
    has_media = bool(data.get("hasMedia"))
    sender_id = extract_sender_id(data)

    # Check @mention via body token OR WAHA's mentionedIds list if present
    mentioned_ids = [str(m) for m in (data.get("mentionedIds") or [])]
    mention_token = f"@{bot_mention_id}" if bot_mention_id else ""
    is_mentioned = bool(
        (mention_token and mention_token in body)
        or any(bot_mention_id and bot_mention_id in mid for mid in mentioned_ids)
    )

    if not is_mentioned:
        return GateResult(False, "not_mentioned")

    if has_media:
        return GateResult(
            False,
            "media_not_supported",
            reply_notice="MIS Agent v1 supports plain text queries only. Please send your request as text.",
            message_id=message_id,
            group_id=group_id,
            sender_id=sender_id,
        )

    clean_text = re.sub(rf"@{re.escape(bot_mention_id)}\b", "", body).strip() if bot_mention_id else body
    if not clean_text:
        return GateResult(
            False,
            "empty_query",
            reply_notice="Hi! Please include your query after tagging me (for example: `@bot daily sales today`).",
            message_id=message_id,
            group_id=group_id,
            sender_id=sender_id,
        )

    return GateResult(
        accepted=True,
        reason="accepted",
        message_id=message_id,
        group_id=group_id,
        sender_id=sender_id,
        clean_text=clean_text,
    )
