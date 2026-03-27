from __future__ import annotations

from typing import Any


RISK_ORDER = {
    "UNKNOWN": 0,
    "LOW": 1,
    "MEDIUM": 2,
    "HIGH": 3,
}


def higher_risk(left: str, right: str) -> str:
    left_norm = str(left or "UNKNOWN").upper()
    right_norm = str(right or "UNKNOWN").upper()
    return left_norm if RISK_ORDER.get(left_norm, 0) >= RISK_ORDER.get(right_norm, 0) else right_norm


def unavailable_specularnet_result(*, reason: str) -> dict[str, Any]:
    return {
        "prediction": "unknown",
        "risk_level": "UNKNOWN",
        "phishing_score": 0.0,
        "reconstruction_error": 0.0,
        "threshold": 0.0,
        "threshold_benign_score": 0.0,
        "classifier_benign_score": 0.0,
        "fused_benign_score": 0.0,
        "error_only_prediction": "unknown",
        "is_phishing": False,
        "available": False,
        "unavailable_reason": reason,
    }


def aggregate_sync_precheck(specularnet: dict[str, Any], blacklist: dict[str, Any]) -> dict[str, Any]:
    spec_flag = bool(specularnet.get("is_phishing")) if specularnet.get("available", True) else False
    blacklist_flag = bool(blacklist.get("found"))
    phishing_score = float(specularnet.get("phishing_score", 0.0) or 0.0)
    if blacklist_flag:
        phishing_score = max(phishing_score, 0.99)
    is_phishing = spec_flag or blacklist_flag
    risk_level = higher_risk(specularnet.get("risk_level", "UNKNOWN"), "HIGH" if blacklist_flag else "LOW")
    if not is_phishing and risk_level == "HIGH":
        risk_level = specularnet.get("risk_level", "LOW")
    return {
        **specularnet,
        "prediction": "phishing" if is_phishing else specularnet.get("prediction", "benign"),
        "risk_level": risk_level,
        "phishing_score": phishing_score,
        "is_phishing": is_phishing,
        "full_scan_recommended": is_phishing,
        "verdict_sources": {
            "specularnet": spec_flag,
            "blacklist": blacklist_flag,
        },
        "blacklist": blacklist,
    }


def aggregate_full_scan_result(
    *,
    job_type: str,
    requested_url: str,
    final_url: str | None,
    specularnet: dict[str, Any],
    blacklist: dict[str, Any],
    visual_analysis: dict[str, Any] | None,
    collection: dict[str, Any] | None,
    artifacts: dict[str, Any],
) -> dict[str, Any]:
    blacklist_flag = bool(blacklist.get("found"))
    spec_flag = bool(specularnet.get("is_phishing")) if specularnet.get("available", True) else False
    visual_flag = bool((visual_analysis or {}).get("is_phishing"))
    phishing_score = max(
        float(specularnet.get("phishing_score", 0.0) or 0.0),
        0.99 if blacklist_flag else 0.0,
        0.95 if visual_flag else 0.0,
    )
    risk_level = "LOW"
    for candidate in (
        specularnet.get("risk_level", "LOW"),
        "HIGH" if blacklist_flag else "LOW",
        (visual_analysis or {}).get("risk_level", "LOW"),
    ):
        risk_level = higher_risk(risk_level, str(candidate))
    is_phishing = blacklist_flag or spec_flag or visual_flag
    return {
        "job_type": job_type,
        "requested_url": requested_url,
        "final_url": final_url or requested_url,
        "prediction": "phishing" if is_phishing else "benign",
        "risk_level": risk_level,
        "phishing_score": phishing_score,
        "is_phishing": is_phishing,
        "verdict_sources": {
            "specularnet": spec_flag,
            "blacklist": blacklist_flag,
            "visual_analysis": visual_flag,
        },
        "specularnet": specularnet,
        "blacklist": blacklist,
        "visual_analysis": visual_analysis,
        "collection": collection,
        "artifacts": artifacts,
    }


def aggregate_email_check_result(
    *,
    job_type: str,
    requested_url: str,
    provider: str,
    email_analysis: dict[str, Any] | None,
    email_analysis_error: dict[str, Any] | None,
    artifacts: dict[str, Any],
    page_context: dict[str, Any] | None,
) -> dict[str, Any]:
    analysis = email_analysis or {}
    is_phishing = bool(analysis.get("is_phishing")) if email_analysis else False
    risk_level = str(analysis.get("risk_level", "UNKNOWN") if email_analysis else "UNKNOWN").upper()
    confidence = float(analysis.get("confidence", 0.0) or 0.0) if email_analysis else 0.0
    prediction = "unknown"
    if email_analysis:
        prediction = "phishing" if is_phishing else "benign"
    return {
        "job_type": job_type,
        "requested_url": requested_url,
        "provider": provider,
        "prediction": prediction,
        "risk_level": risk_level,
        "is_phishing": is_phishing,
        "confidence": confidence,
        "verdict_sources": {
            "email_analysis": bool(email_analysis),
        },
        "email_analysis": email_analysis,
        "email_analysis_error": email_analysis_error,
        "page_context": page_context,
        "artifacts": artifacts,
    }
