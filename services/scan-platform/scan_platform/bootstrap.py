from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import boto3

from .config import Settings, get_settings
from .services.artifacts import S3ArtifactStore
from .services.blacklist import BlacklistLookupService
from .services.browser import PlaywrightBrowserCollector
from .services.dom_scoring import DisabledDomScorer, LegacyScamScannerDomScorer
from .services.email_analysis import EmailAnalyzerClient
from .services.feedback import DynamoFeedbackStore
from .services.jobs import DynamoJobStore, SqsQueuePublisher
from .services.runtime_assets import RuntimeAssetResolver
from .services.visual_analysis import VisualAnalyzerClient


def _build_session(settings: Settings) -> boto3.session.Session:
    if settings.aws_profile:
        return boto3.session.Session(profile_name=settings.aws_profile, region_name=settings.aws_region)
    return boto3.session.Session(region_name=settings.aws_region)


@dataclass
class PlatformContainer:
    settings: Settings
    artifact_store: Any
    blacklist_lookup: Any
    dom_scorer: Any
    job_store: Any
    queue_publisher: Any
    feedback_store: Any
    visual_analyzer: Any
    email_analyzer: Any
    browser_collector: Any


@lru_cache(maxsize=1)
def build_default_container() -> PlatformContainer:
    settings = get_settings()
    session = _build_session(settings)
    artifact_store = S3ArtifactStore(session=session, settings=settings)
    job_store = DynamoJobStore(session=session, settings=settings)
    feedback_store = DynamoFeedbackStore(session=session, settings=settings)
    queue_publisher = SqsQueuePublisher(session=session, settings=settings)
    blacklist_lookup = BlacklistLookupService(session=session, settings=settings)
    visual_analyzer = VisualAnalyzerClient(session=session, settings=settings)
    email_analyzer = EmailAnalyzerClient(session=session, settings=settings)
    browser_collector = PlaywrightBrowserCollector(settings=settings)
    runtime_assets = RuntimeAssetResolver(session=session, settings=settings)
    dom_scorer = (
        LegacyScamScannerDomScorer(settings=settings, runtime_assets=runtime_assets)
        if settings.scorer_enabled
        else DisabledDomScorer("SpecularNet scoring is disabled.")
    )
    return PlatformContainer(
        settings=settings,
        artifact_store=artifact_store,
        blacklist_lookup=blacklist_lookup,
        dom_scorer=dom_scorer,
        job_store=job_store,
        queue_publisher=queue_publisher,
        feedback_store=feedback_store,
        visual_analyzer=visual_analyzer,
        email_analyzer=email_analyzer,
        browser_collector=browser_collector,
    )
