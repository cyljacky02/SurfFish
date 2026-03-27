from __future__ import annotations

import json
import uuid
from typing import Any

from ..config import Settings
from ..helpers import json_dumps, utc_now_iso


class FeedbackStoreUnavailable(RuntimeError):
    """Raised when feedback storage is not configured."""


class DynamoFeedbackStore:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.table = None
        if settings.feedback_table_name:
            self.table = session.resource("dynamodb").Table(settings.feedback_table_name)

    def _ensure_table(self):
        if self.table is None:
            raise FeedbackStoreUnavailable("SCAN_PLATFORM_FEEDBACK_TABLE is not configured.")
        return self.table

    def create_feedback(self, record: dict[str, Any]) -> dict[str, Any]:
        table = self._ensure_table()
        feedback_id = record.get("feedback_id") or uuid.uuid4().hex
        created_at = record.get("created_at") or utc_now_iso()
        stored = {
            "feedback_id": feedback_id,
            "created_at": created_at,
            "url": record.get("url", ""),
            "kind": record.get("kind", ""),
            "source": record.get("source", ""),
            "record_json": json_dumps({**record, "feedback_id": feedback_id, "created_at": created_at}),
        }
        table.put_item(Item=stored)
        return {**record, "feedback_id": feedback_id, "created_at": created_at}

    def list_feedback(self, *, limit: int = 50) -> list[dict[str, Any]]:
        table = self._ensure_table()
        items = table.scan().get("Items", [])
        parsed = [json.loads(item["record_json"]) for item in items]
        parsed.sort(key=lambda item: item.get("created_at", ""), reverse=True)
        return parsed[:limit]

    def get_feedback(self, feedback_id: str) -> dict[str, Any] | None:
        table = self._ensure_table()
        item = table.get_item(Key={"feedback_id": feedback_id}).get("Item")
        if not item:
            return None
        return json.loads(item["record_json"])

