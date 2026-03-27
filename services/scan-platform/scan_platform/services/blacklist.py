from __future__ import annotations

import hashlib
from typing import Any
from urllib.parse import urlparse

from ..config import Settings
from ..helpers import json_safe


LOOKUP_METADATA_KEY = "__meta__#lookup_index"


def normalize_url(value: str) -> str:
    parsed = urlparse(value.strip())
    if not parsed.scheme:
        raise ValueError(f"URL is missing scheme: {value}")
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    query = parsed.query
    return f"{scheme}://{netloc}{path}" + (f"?{query}" if query else "")


def normalize_domain(value: str) -> str:
    domain = value.strip().lower().rstrip(".")
    if not domain:
        raise ValueError("Domain is empty")
    if any(token in domain for token in ("/", ":", "?", "#")):
        raise ValueError(f"Domain contains URL delimiters: {value}")
    return domain


def indicator_lookup_key(indicator_type: str, indicator: str) -> str:
    return hashlib.sha256(f"{indicator_type}#{indicator}".encode("utf-8")).hexdigest()


class BlacklistLookupService:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.table = None
        if settings.blacklist_lookup_table_name:
            self.table = session.resource("dynamodb").Table(settings.blacklist_lookup_table_name)

    def build_lookup_candidates(self, url: str) -> list[dict[str, str]]:
        normalized_url = normalize_url(url if "://" in url else f"https://{url}")
        normalized_domain = normalize_domain(urlparse(normalized_url).netloc.lower())
        return [
            {
                "indicator_type": "url",
                "indicator": normalized_url,
                "indicator_key": indicator_lookup_key("url", normalized_url),
                "matched_via": "url",
            },
            {
                "indicator_type": "domain",
                "indicator": normalized_domain,
                "indicator_key": indicator_lookup_key("domain", normalized_domain),
                "matched_via": "domain_from_url",
            },
        ]

    def lookup(self, url: str) -> dict[str, Any]:
        if self.table is None:
            return {"enabled": False, "found": False, "matches": [], "candidate_count": 0, "index_metadata": None}
        candidates = self.build_lookup_candidates(url)
        matches: list[dict[str, Any]] = []
        for candidate in candidates:
            response = self.table.get_item(Key={"indicator_key": candidate["indicator_key"]})
            item = response.get("Item")
            if not item:
                continue
            match = dict(item)
            match["matched_via"] = candidate["matched_via"]
            matches.append(json_safe(match))
        metadata = self.table.get_item(Key={"indicator_key": LOOKUP_METADATA_KEY}).get("Item")
        return {
            "enabled": True,
            "found": bool(matches),
            "matches": matches,
            "candidate_count": len(candidates),
            "index_metadata": json_safe(metadata),
        }

