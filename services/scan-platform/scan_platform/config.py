from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


def _as_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return int(value)


def _as_float(name: str, default: float) -> float:
    value = os.getenv(name)
    if value is None or not value.strip():
        return default
    return float(value)


def _discover_workspace_root() -> Path:
    current = Path(__file__).resolve()
    for candidate in current.parents:
        monorepo_layout = (candidate / "packages").exists() and (candidate / "services").exists()
        container_layout = (candidate / "packages").exists() and (candidate / "scan_platform").exists()
        if monorepo_layout or container_layout:
            return candidate
    return current.parents[1]


REPO_ROOT = _discover_workspace_root()


@dataclass(frozen=True)
class Settings:
    aws_region: str
    aws_profile: str | None
    artifacts_bucket: str
    jobs_table_name: str
    feedback_table_name: str
    scan_queue_url: str
    hardened_scan_queue_url: str
    blacklist_lookup_table_name: str | None
    uploads_prefix: str
    jobs_prefix: str
    email_jobs_prefix: str
    job_ttl_seconds: int
    email_job_ttl_seconds: int
    presign_expiration_seconds: int
    max_upload_bytes: int
    visual_analyzer_mode: str
    visual_analyzer_api_url: str | None
    visual_analyzer_lambda_name: str | None
    email_analyzer_mode: str
    email_analyzer_api_url: str | None
    email_analyzer_lambda_name: str | None
    browser_timeout_seconds: int
    browser_headless: bool
    scorer_enabled: bool
    scorer_assets_bucket: str | None
    scorer_assets_prefix: str
    scorer_model_path: Path
    scorer_word2vec_tree_path: Path
    scorer_word2vec_domain_path: Path
    scorer_tags_path: Path
    scorer_attrs_path: Path
    scorer_threshold: float
    scorer_with_domain: bool
    scorer_device: str
    workspace_root: Path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    workspace_root = Path(os.getenv("SCAN_PLATFORM_WORKSPACE_ROOT", str(REPO_ROOT))).resolve()
    runtime_assets_root = Path(os.getenv("SCAN_PLATFORM_RUNTIME_ASSETS_ROOT", str(workspace_root / ".runtime-assets"))).resolve()
    default_model_path = runtime_assets_root / "scorer" / "epoch=4-step=6525.ckpt"
    default_word2vec_tree = runtime_assets_root / "data" / "Word2Vec_model" / "word2vec_dom_tree.model"
    default_word2vec_domain = runtime_assets_root / "data" / "Word2Vec_model" / "word2vec_domain_name.model"
    default_tags_path = runtime_assets_root / "data" / "utility" / "tags_html.pickle"
    default_attrs_path = runtime_assets_root / "data" / "utility" / "attributes_html.pickle"
    return Settings(
        aws_region=os.getenv("AWS_REGION", "us-west-2").strip() or "us-west-2",
        aws_profile=(os.getenv("AWS_PROFILE", "").strip() or None),
        artifacts_bucket=os.getenv("SCAN_PLATFORM_ARTIFACTS_BUCKET", "").strip(),
        jobs_table_name=os.getenv("SCAN_PLATFORM_JOBS_TABLE", "").strip(),
        feedback_table_name=os.getenv("SCAN_PLATFORM_FEEDBACK_TABLE", "").strip(),
        scan_queue_url=os.getenv("SCAN_PLATFORM_SCAN_QUEUE_URL", "").strip(),
        hardened_scan_queue_url=os.getenv("SCAN_PLATFORM_HARDENED_SCAN_QUEUE_URL", "").strip(),
        blacklist_lookup_table_name=(os.getenv("SCAN_PLATFORM_BLACKLIST_LOOKUP_TABLE", "").strip() or None),
        uploads_prefix=os.getenv("SCAN_PLATFORM_UPLOADS_PREFIX", "uploads"),
        jobs_prefix=os.getenv("SCAN_PLATFORM_JOBS_PREFIX", "jobs"),
        email_jobs_prefix=os.getenv("SCAN_PLATFORM_EMAIL_JOBS_PREFIX", "jobs-email"),
        job_ttl_seconds=_as_int("SCAN_PLATFORM_JOB_TTL_SECONDS", 7 * 24 * 3600),
        email_job_ttl_seconds=_as_int("SCAN_PLATFORM_EMAIL_JOB_TTL_SECONDS", 24 * 3600),
        presign_expiration_seconds=_as_int("SCAN_PLATFORM_PRESIGN_EXPIRATION_SECONDS", 900),
        max_upload_bytes=_as_int("SCAN_PLATFORM_MAX_UPLOAD_BYTES", 5 * 1024 * 1024),
        visual_analyzer_mode=os.getenv("SCAN_PLATFORM_VISUAL_ANALYZER_MODE", "http").strip().lower(),
        visual_analyzer_api_url=(os.getenv("SCAN_PLATFORM_VISUAL_ANALYZER_API_URL", "").strip() or None),
        visual_analyzer_lambda_name=(os.getenv("SCAN_PLATFORM_VISUAL_ANALYZER_LAMBDA", "").strip() or None),
        email_analyzer_mode=os.getenv(
            "SCAN_PLATFORM_EMAIL_ANALYZER_MODE",
            os.getenv("SCAN_PLATFORM_VISUAL_ANALYZER_MODE", "http"),
        ).strip().lower(),
        email_analyzer_api_url=(
            os.getenv("SCAN_PLATFORM_EMAIL_ANALYZER_API_URL", "").strip()
            or os.getenv("SCAN_PLATFORM_VISUAL_ANALYZER_API_URL", "").strip()
            or None
        ),
        email_analyzer_lambda_name=(
            os.getenv("SCAN_PLATFORM_EMAIL_ANALYZER_LAMBDA", "").strip()
            or os.getenv("SCAN_PLATFORM_VISUAL_ANALYZER_LAMBDA", "").strip()
            or None
        ),
        browser_timeout_seconds=_as_int("SCAN_PLATFORM_BROWSER_TIMEOUT_SECONDS", 30),
        browser_headless=_as_bool("SCAN_PLATFORM_BROWSER_HEADLESS", True),
        scorer_enabled=_as_bool("SCAN_PLATFORM_SCORER_ENABLED", True),
        scorer_assets_bucket=(os.getenv("SCAN_PLATFORM_SCORER_ASSETS_BUCKET", "").strip() or None),
        scorer_assets_prefix=os.getenv("SCAN_PLATFORM_SCORER_ASSETS_PREFIX", "runtime-assets").strip() or "runtime-assets",
        scorer_model_path=Path(os.getenv("SCAN_PLATFORM_SCORER_MODEL_PATH", str(default_model_path))).resolve(),
        scorer_word2vec_tree_path=Path(
            os.getenv("SCAN_PLATFORM_SCORER_WORD2VEC_TREE_PATH", str(default_word2vec_tree))
        ).resolve(),
        scorer_word2vec_domain_path=Path(
            os.getenv("SCAN_PLATFORM_SCORER_WORD2VEC_DOMAIN_PATH", str(default_word2vec_domain))
        ).resolve(),
        scorer_tags_path=Path(os.getenv("SCAN_PLATFORM_SCORER_TAGS_PATH", str(default_tags_path))).resolve(),
        scorer_attrs_path=Path(os.getenv("SCAN_PLATFORM_SCORER_ATTRS_PATH", str(default_attrs_path))).resolve(),
        scorer_threshold=_as_float("SCAN_PLATFORM_SCORER_THRESHOLD", 0.64023596),
        scorer_with_domain=not _as_bool("SCAN_PLATFORM_SCORER_NO_DOMAIN", False),
        scorer_device=os.getenv("SCAN_PLATFORM_SCORER_DEVICE", "cpu").strip() or "cpu",
        workspace_root=workspace_root,
    )
