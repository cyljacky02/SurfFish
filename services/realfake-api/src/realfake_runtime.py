from __future__ import annotations

import hashlib
import json
import os
import socket
import ssl
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any
from urllib.parse import urlparse

import boto3
import requests
import tldextract
from botocore.config import Config
from bs4 import BeautifulSoup


SYSTEM_PROMPT = """你是一位網頁安全分析師，負責判斷網站是否為詐騙或假冒網站。
你的輸出對象是一般民眾，所以請用自然、直白、易懂的繁體中文說明。

規則：
- 不要使用艱深技術術語。
- 不要猜測沒有觀察到的內容。
- 每個訊號都要指出你看到了什麼、為什麼不合理、代表什麼風險。
- 只輸出 JSON。

JSON 格式：
{
  "is_phishing": true,
  "risk_level": "high",
  "confidence": 0.0,
  "summary": "一句話結論",
  "signals": [
    {
      "title": "短標題",
      "detail": "自然語言說明"
    }
  ],
  "action": "建議使用者現在該做什麼"
}"""

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "zh-TW,zh;q=0.9,en-US;q=0.8,en;q=0.7",
}

KNOWN_CDNS = {
    "jsdelivr.net",
    "cdnjs.cloudflare.com",
    "unpkg.com",
    "googleapis.com",
    "gstatic.com",
    "googletagmanager.com",
    "google-analytics.com",
    "facebook.net",
    "fbcdn.net",
    "cloudflare.com",
    "cloudflareinsights.com",
    "jquery.com",
    "bootstrapcdn.com",
}

LOOKUP_METADATA_KEY = "__meta__#lookup_index"
TLD_EXTRACT = tldextract.TLDExtract(suffix_list_urls=None)

BEDROCK_REGION = os.getenv("BEDROCK_REGION") or os.getenv("AWS_REGION", "us-west-2")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "moonshotai.kimi-k2.5")
BEDROCK_MAX_TOKENS = int(os.getenv("BEDROCK_MAX_TOKENS", "1536"))
BEDROCK_TEMPERATURE = float(os.getenv("BEDROCK_TEMPERATURE", "0.1"))
BEDROCK_SERVICE_TIER = os.getenv("BEDROCK_SERVICE_TIER", "default").strip().lower()
BEDROCK_LATENCY_MODE = os.getenv("BEDROCK_LATENCY_MODE", "standard").strip().lower()
BEDROCK_GUARDRAIL_ID = os.getenv("BEDROCK_GUARDRAIL_ID", "").strip()
BEDROCK_GUARDRAIL_VERSION = os.getenv("BEDROCK_GUARDRAIL_VERSION", "").strip()
ENABLE_WHOIS_LOOKUP = os.getenv("ENABLE_WHOIS_LOOKUP", "false").lower() == "true"
ENABLE_SSL_LOOKUP = os.getenv("ENABLE_SSL_LOOKUP", "true").lower() == "true"
REQUEST_CONNECT_TIMEOUT_SECONDS = int(os.getenv("REQUEST_CONNECT_TIMEOUT_SECONDS", "3"))
REQUEST_READ_TIMEOUT_SECONDS = int(os.getenv("REQUEST_READ_TIMEOUT_SECONDS", "12"))
SSL_TIMEOUT_SECONDS = int(os.getenv("SSL_TIMEOUT_SECONDS", "5"))
PROMPT_VERSION = os.getenv("PROMPT_VERSION", "2026-03-26")

bedrock_client = boto3.client(
    "bedrock-runtime",
    region_name=BEDROCK_REGION,
    config=Config(
        retries={"max_attempts": 3, "mode": "standard"},
        connect_timeout=5,
        read_timeout=28,
    ),
)
http_session = requests.Session()


def json_safe(value: Any) -> Any:
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [json_safe(item) for item in value]
    return value


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_image_format(value: str | None, *, default: str = "png") -> str:
    candidate = str(value or "").strip().lower()
    if not candidate:
        return default
    if "/" in candidate:
        _, _, candidate = candidate.partition("/")
    if candidate == "jpg":
        return "jpeg"
    if candidate in {"jpeg", "png", "webp", "gif"}:
        return candidate
    return default


def normalize_target_url(value: str) -> str:
    candidate = value.strip()
    if "://" not in candidate:
        candidate = f"https://{candidate}"
    return normalize_url(candidate)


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


def extract_domain(url_str: str) -> str:
    ext = TLD_EXTRACT(url_str)
    return f"{ext.domain}.{ext.suffix}" if ext.suffix else ext.domain


def is_external(href: str, page_domain: str) -> bool:
    if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
        return False
    try:
        href_domain = extract_domain(href)
        return href_domain != page_domain and href_domain != ""
    except Exception:
        return False


def is_known_cdn(domain: str) -> bool:
    return any(domain.endswith(cdn) for cdn in KNOWN_CDNS)


def fetch_page(url: str) -> dict[str, Any]:
    try:
        response = http_session.get(
            url,
            headers=HEADERS,
            timeout=(REQUEST_CONNECT_TIMEOUT_SECONDS, REQUEST_READ_TIMEOUT_SECONDS),
            allow_redirects=True,
        )
        response.encoding = response.apparent_encoding or "utf-8"
        redirects = [item.url for item in response.history] if response.history else []
        return {
            "html": response.text,
            "final_url": response.url,
            "redirects": redirects,
            "status": response.status_code,
        }
    except Exception as exc:
        return {
            "html": "",
            "final_url": url,
            "redirects": [],
            "status": None,
            "error": str(exc),
        }


def extract_hidden_text(soup: BeautifulSoup) -> list[str]:
    hidden: list[str] = []
    for element in soup.find_all(style=True):
        style = element.get("style", "").lower()
        is_hidden = any(
            pattern in style
            for pattern in (
                "display:none",
                "display: none",
                "visibility:hidden",
                "visibility: hidden",
                "font-size:0",
                "font-size: 0",
                "opacity:0",
                "opacity: 0",
                "color:#fff",
                "color: #fff",
                "color:white",
                "color: white",
            )
        )
        if is_hidden:
            text = element.get_text(strip=True)
            if text and len(text) > 3:
                hidden.append(text[:200])
    for element in soup.find_all(attrs={"hidden": True}):
        text = element.get_text(strip=True)
        if text and len(text) > 3:
            hidden.append(text[:200])
    deduped: list[str] = []
    seen: set[str] = set()
    for item in hidden:
        if item not in seen:
            seen.add(item)
            deduped.append(item)
    return deduped[:20]


def extract_html_signals(html: str, url: str) -> dict[str, Any]:
    soup = BeautifulSoup(html, "lxml")
    page_domain = extract_domain(url)

    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    meta_desc = ""
    meta_tag = soup.find("meta", attrs={"name": "description"})
    if meta_tag:
        meta_desc = meta_tag.get("content", "")

    forms: list[dict[str, Any]] = []
    for form in soup.find_all("form"):
        action = form.get("action", "")
        inputs: list[dict[str, str]] = []
        for input_tag in form.find_all("input"):
            inputs.append(
                {
                    "type": input_tag.get("type", "text"),
                    "name": input_tag.get("name", ""),
                    "placeholder": input_tag.get("placeholder", ""),
                }
            )
        forms.append({"action": action, "inputs": inputs})

    seen_domains: set[str] = set()
    external_links: list[dict[str, str]] = []
    for anchor in soup.find_all("a", href=True):
        href = anchor.get("href", "")
        if is_external(href, page_domain):
            domain = extract_domain(href)
            if domain not in seen_domains:
                seen_domains.add(domain)
                external_links.append(
                    {
                        "text": anchor.get_text(strip=True)[:50],
                        "domain": domain,
                    }
                )

    script_domains: set[str] = set()
    for script in soup.find_all("script", src=True):
        src = script.get("src", "")
        if src.startswith("http"):
            domain = extract_domain(src)
            if not is_known_cdn(domain):
                script_domains.add(domain)

    iframes: list[str] = []
    for iframe in soup.find_all("iframe", src=True):
        src = iframe.get("src", "")
        if src.startswith("http") and is_external(src, page_domain):
            iframes.append(src[:200])

    lines = soup.get_text(separator="\n", strip=True).split("\n")
    deduped_lines: list[str] = []
    seen_lines: set[str] = set()
    for line in lines:
        candidate = line.strip()
        if candidate and candidate not in seen_lines:
            seen_lines.add(candidate)
            deduped_lines.append(candidate)
    visible_text = "\n".join(deduped_lines)
    if len(visible_text) > 2000:
        visible_text = visible_text[:2000] + "\n...(truncated)"

    return {
        "title": title,
        "meta_description": meta_desc,
        "forms": forms,
        "external_links": external_links[:30],
        "external_script_domains": sorted(script_domains),
        "iframes": iframes[:10],
        "hidden_text": extract_hidden_text(soup),
        "visible_text": visible_text,
    }


def get_whois_age(domain: str) -> dict[str, Any]:
    if not ENABLE_WHOIS_LOOKUP:
        return {"creation_date": None, "age_days": None, "registrar": None}
    try:
        import whois

        lookup = whois.whois(domain)
        creation = lookup.creation_date
        if isinstance(creation, list):
            creation = creation[0]
        if creation:
            age_days = (datetime.now(timezone.utc) - creation.replace(tzinfo=timezone.utc)).days
            return {
                "creation_date": creation.isoformat(),
                "age_days": age_days,
                "registrar": lookup.registrar or "unknown",
            }
    except Exception:
        pass
    return {"creation_date": None, "age_days": None, "registrar": None}


def get_ssl_info(domain: str) -> dict[str, Any]:
    if not ENABLE_SSL_LOOKUP:
        return {"issuer": None, "not_before": None}
    try:
        context = ssl.create_default_context()
        with context.wrap_socket(socket.socket(), server_hostname=domain) as sock:
            sock.settimeout(SSL_TIMEOUT_SECONDS)
            sock.connect((domain, 443))
            cert = sock.getpeercert()
            issuer = dict(item[0] for item in cert.get("issuer", []))
            return {
                "issuer": issuer.get("organizationName", "unknown"),
                "not_before": cert.get("notBefore", ""),
            }
    except Exception:
        return {"issuer": None, "not_before": None}


def get_url_intelligence(url: str) -> dict[str, Any]:
    domain = extract_domain(url)
    parsed = urlparse(url)
    ext = TLD_EXTRACT(url)

    whois_info = get_whois_age(domain)
    ssl_info = get_ssl_info(parsed.hostname or domain)

    return {
        "domain": domain,
        "subdomain": ext.subdomain or None,
        "tld": f".{ext.suffix}",
        "domain_age_days": whois_info["age_days"],
        "creation_date": whois_info["creation_date"],
        "registrar": whois_info["registrar"],
        "ssl_issuer": ssl_info["issuer"],
        "ssl_not_before": ssl_info["not_before"],
    }


def build_user_prompt(
    url: str,
    page_data: dict[str, Any],
    html_signals: dict[str, Any],
    url_intel: dict[str, Any],
    blacklist_context: dict[str, Any] | None = None,
) -> str:
    parts: list[str] = []
    parts.append("請分析以下網站是否為詐騙網站。\n")

    parts.append("== 網址資訊 ==")
    parts.append(f"原始網址：{url}")
    if page_data["final_url"] != url:
        parts.append(f"跳轉後網址：{page_data['final_url']}")
    if page_data["redirects"]:
        parts.append(f"跳轉過程：{' -> '.join(page_data['redirects'])}")

    parts.append("\n== 網址背景調查 ==")
    parts.append(f"網站名稱所屬：{url_intel['domain']}")
    parts.append(f"頂級域名：{url_intel['tld']}")
    if url_intel["subdomain"]:
        parts.append(f"子域名：{url_intel['subdomain']}")
    if url_intel["domain_age_days"] is not None:
        parts.append(f"網址註冊天數：{url_intel['domain_age_days']} 天")
        parts.append(f"註冊日期：{url_intel['creation_date']}")
    else:
        parts.append("網址註冊天數：查詢失敗")
    if url_intel["registrar"]:
        parts.append(f"註冊商：{url_intel['registrar']}")
    if url_intel["ssl_issuer"]:
        parts.append(f"安全憑證簽發者：{url_intel['ssl_issuer']}")

    if blacklist_context and blacklist_context.get("matches"):
        parts.append("\n== 黑名單比對 ==")
        parts.append("系統在既有黑名單資料中找到以下命中結果：")
        for match in blacklist_context["matches"][:5]:
            indicator = match.get("indicator", "")
            indicator_type = match.get("indicator_type", "")
            matched_via = match.get("matched_via", "")
            parts.append(f"- {indicator_type} {indicator} (matched_via={matched_via})")

    parts.append("\n== 網頁內容分析 ==")
    parts.append(f"網頁標題：{html_signals['title']}")
    if html_signals["meta_description"]:
        parts.append(f"網頁描述：{html_signals['meta_description']}")

    if html_signals["forms"]:
        parts.append(f"\n表單（共 {len(html_signals['forms'])} 個）：")
        for index, form in enumerate(html_signals["forms"], start=1):
            parts.append(f"  表單 {index}: 資料送往 {form['action'] or '(同頁面)'}")
            input_desc = [item["name"] or item["placeholder"] or item["type"] for item in form["inputs"]]
            if input_desc:
                parts.append(f"    要求填寫：{', '.join(input_desc)}")

    if html_signals["external_links"]:
        parts.append("\n外部連結：")
        for link in html_signals["external_links"]:
            parts.append(f"  [{link['text']}] -> {link['domain']}")

    if html_signals["external_script_domains"]:
        parts.append(f"\n載入外部程式來源：{', '.join(html_signals['external_script_domains'])}")

    if html_signals["iframes"]:
        parts.append("\n嵌入外部頁面：")
        for src in html_signals["iframes"]:
            parts.append(f"  {src}")

    if html_signals["hidden_text"]:
        parts.append("\n隱藏文字（使用者看不到但網頁中存在）：")
        for text in html_signals["hidden_text"]:
            parts.append(f"  「{text}」")

    parts.append("\n== 網頁可見文字內容 ==")
    parts.append(html_signals["visible_text"])
    return "\n".join(parts)


def call_bedrock(
    system: str,
    user_text: str,
    image_bytes: bytes | None = None,
    *,
    image_format: str = "png",
) -> str:
    user_content: list[dict[str, Any]] = []
    if image_bytes:
        user_content.append(
            {
                "image": {
                    "format": normalize_image_format(image_format, default="png"),
                    "source": {"bytes": image_bytes},
                }
            }
        )
    user_content.append({"text": user_text})

    request: dict[str, Any] = {
        "modelId": BEDROCK_MODEL_ID,
        "system": [{"text": system}],
        "messages": [{"role": "user", "content": user_content}],
        "inferenceConfig": {
            "maxTokens": BEDROCK_MAX_TOKENS,
            "temperature": BEDROCK_TEMPERATURE,
        },
        "requestMetadata": {
            "app": "surffish-serverless",
            "prompt_version": PROMPT_VERSION,
        },
        "additionalModelRequestFields": {
            "response_format": {"type": "json_object"}
        },
    }
    if BEDROCK_SERVICE_TIER:
        request["serviceTier"] = {"type": BEDROCK_SERVICE_TIER}
    if BEDROCK_LATENCY_MODE:
        request["performanceConfig"] = {"latency": BEDROCK_LATENCY_MODE}
    if BEDROCK_GUARDRAIL_ID and BEDROCK_GUARDRAIL_VERSION:
        request["guardrailConfig"] = {
            "guardrailIdentifier": BEDROCK_GUARDRAIL_ID,
            "guardrailVersion": BEDROCK_GUARDRAIL_VERSION,
        }

    response = bedrock_client.converse(**request)
    return response["output"]["message"]["content"][0]["text"]


def parse_vlm_response(raw: str) -> dict[str, Any]:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        text = "\n".join(lines)
    return json.loads(text)


def build_analysis_cache_key(url: str, screenshot_hash: str) -> str:
    key_payload = {
        "url": url,
        "screenshot_hash": screenshot_hash,
        "model_id": BEDROCK_MODEL_ID,
        "prompt_version": PROMPT_VERSION,
    }
    return sha256_hex(json.dumps(key_payload, sort_keys=True).encode("utf-8"))


def indicator_lookup_key(indicator_type: str, indicator: str) -> str:
    identity = f"{indicator_type}#{indicator}".encode("utf-8")
    return sha256_hex(identity)


def build_lookup_candidates(url: str) -> list[dict[str, str]]:
    normalized_url = normalize_target_url(url)
    parsed = urlparse(normalized_url)
    return [
        {
            "indicator_type": "url",
            "indicator": normalized_url,
            "indicator_key": indicator_lookup_key("url", normalized_url),
            "matched_via": "url",
        },
        {
            "indicator_type": "domain",
            "indicator": parsed.netloc.lower(),
            "indicator_key": indicator_lookup_key("domain", parsed.netloc.lower()),
            "matched_via": "domain_from_url",
        },
    ]
