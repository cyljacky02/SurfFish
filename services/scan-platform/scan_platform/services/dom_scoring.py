from __future__ import annotations

import sys
import threading

import numpy as np

from ..config import Settings
from .runtime_assets import RuntimeAssetResolver, RuntimeAssetsUnavailable
from ..types import DomScanVerdict


class DomScoringUnavailable(RuntimeError):
    """Raised when the DOM scoring runtime is unavailable."""


class DisabledDomScorer:
    def __init__(self, message: str):
        self.message = message

    def score_html(self, *, html: str, source_url: str) -> dict:
        raise DomScoringUnavailable(self.message)

    def score_features(
        self,
        *,
        node_feature: list[list[float]] | np.ndarray,
        edge_index: list[list[int]] | np.ndarray,
        domain: list[list[float]] | np.ndarray,
        len_domain: int,
    ) -> dict:
        raise DomScoringUnavailable(self.message)


class LegacyScamScannerDomScorer:
    def __init__(self, *, settings: Settings, runtime_assets: RuntimeAssetResolver):
        self.settings = settings
        self.runtime_assets = runtime_assets
        self._lock = threading.Lock()
        self._preprocessor = None
        self._detector = None
        self._init_error: Exception | None = None

    def _ensure_runtime_import_paths(self) -> None:
        legacy_package_root = self.settings.workspace_root / "packages" / "legacy-dom-scorer"
        for candidate in (self.settings.workspace_root, legacy_package_root):
            candidate_str = str(candidate)
            if candidate_str not in sys.path:
                sys.path.insert(0, candidate_str)

    def _ensure_detector_loaded(self) -> None:
        if self._detector is not None:
            return
        if self._init_error is not None:
            raise DomScoringUnavailable(str(self._init_error)) from self._init_error

        with self._lock:
            if self._detector is not None:
                return
            if self._init_error is not None:
                raise DomScoringUnavailable(str(self._init_error)) from self._init_error

            self._ensure_runtime_import_paths()

            try:
                from legacy_dom_scorer.detector import PhishingDetector

                model_path = self.runtime_assets.resolve_model_path()
                self._detector = PhishingDetector(
                    model_path=str(model_path),
                    threshold=self.settings.scorer_threshold,
                    with_domain=self.settings.scorer_with_domain,
                    device=self.settings.scorer_device,
                )
            except RuntimeAssetsUnavailable as exc:
                self._init_error = exc
                raise DomScoringUnavailable(str(exc)) from exc
            except Exception as exc:  # noqa: BLE001
                self._init_error = exc
                raise DomScoringUnavailable(str(exc)) from exc

    def _ensure_preprocessor_loaded(self) -> None:
        self._ensure_detector_loaded()
        if self._preprocessor is not None:
            return
        if self._init_error is not None:
            raise DomScoringUnavailable(str(self._init_error)) from self._init_error

        with self._lock:
            if self._preprocessor is not None:
                return
            if self._init_error is not None:
                raise DomScoringUnavailable(str(self._init_error)) from self._init_error

            self._ensure_runtime_import_paths()

            try:
                from legacy_dom_scorer.preprocessor import URLPreprocessor

                asset_paths = self.runtime_assets.resolve_preprocessor_assets()
                self._preprocessor = URLPreprocessor(
                    word2vec_tree_path=str(asset_paths.word2vec_tree_path),
                    word2vec_domain_path=str(asset_paths.word2vec_domain_path),
                    tags_path=str(asset_paths.tags_path),
                    attrs_path=str(asset_paths.attrs_path),
                    save_raw_html=False,
                    raw_html_dir=str(self.settings.workspace_root / "tmp" / "scan_platform_html"),
                )
            except RuntimeAssetsUnavailable as exc:
                self._init_error = exc
                raise DomScoringUnavailable(str(exc)) from exc
            except Exception as exc:  # noqa: BLE001
                self._init_error = exc
                raise DomScoringUnavailable(str(exc)) from exc

    @staticmethod
    def _coerce_graph_data(
        *,
        node_feature: list[list[float]] | np.ndarray,
        edge_index: list[list[int]] | np.ndarray,
        domain: list[list[float]] | np.ndarray,
        len_domain: int,
    ) -> dict:
        node_feature_array = np.asarray(node_feature, dtype=np.float32)
        edge_index_array = np.asarray(edge_index, dtype=np.int64)
        domain_array = np.asarray(domain, dtype=np.float32)

        if node_feature_array.ndim != 2 or node_feature_array.shape[0] <= 0:
            raise ValueError("node_feature must be a non-empty 2D array.")
        if node_feature_array.shape[1] < 3:
            raise ValueError("node_feature rows must include index/category plus embedding values.")
        if edge_index_array.ndim != 2 or edge_index_array.shape[0] != 2 or edge_index_array.shape[1] <= 0:
            raise ValueError("edge_index must have shape [2, edge_count].")
        if domain_array.ndim != 2 or domain_array.shape[0] <= 0:
            raise ValueError("domain must be a non-empty 2D array.")

        resolved_len_domain = int(len_domain)
        if resolved_len_domain != int(domain_array.shape[0]):
            raise ValueError("len_domain must equal the number of encoded domain tokens.")

        return {
            "node_feature": node_feature_array,
            "edge_index": edge_index_array,
            "domain": domain_array,
            "len_domain": resolved_len_domain,
            "debug": {
                "input_origin": "client_features",
                "node_count_with_dummy": int(node_feature_array.shape[0]),
                "edge_count": int(edge_index_array.shape[1]),
                "domain_token_count": resolved_len_domain,
            },
        }

    def _predict_graph_data(self, graph_data: dict) -> dict:
        self._ensure_detector_loaded()
        assert self._detector is not None
        result = self._detector.predict(graph_data, beta=1.0, debug=True)
        verdict = DomScanVerdict(
            prediction=result["prediction"],
            risk_level=result["risk_level"],
            phishing_score=float(result["phishing_score"]),
            reconstruction_error=float(result["reconstruction_error"]),
            threshold=float(result["threshold"]),
            threshold_benign_score=float(result["threshold_benign_score"]),
            classifier_benign_score=float(result["classifier_benign_score"]),
            fused_benign_score=float(result["fused_benign_score"]),
            error_only_prediction=result["error_only_prediction"],
            is_phishing=bool(result["is_phishing"]),
            model_debug=dict(result.get("model_debug") or {}),
            preprocess_debug=dict(graph_data.get("debug") or {}),
        )
        return {
            "prediction": verdict.prediction,
            "risk_level": verdict.risk_level,
            "phishing_score": verdict.phishing_score,
            "reconstruction_error": verdict.reconstruction_error,
            "threshold": verdict.threshold,
            "threshold_benign_score": verdict.threshold_benign_score,
            "classifier_benign_score": verdict.classifier_benign_score,
            "fused_benign_score": verdict.fused_benign_score,
            "error_only_prediction": verdict.error_only_prediction,
            "is_phishing": verdict.is_phishing,
            "model_debug": verdict.model_debug,
            "preprocess_debug": verdict.preprocess_debug,
        }

    def score_html(self, *, html: str, source_url: str) -> dict:
        self._ensure_preprocessor_loaded()
        assert self._preprocessor is not None

        graph_data = self._preprocessor.process_html(
            html_content=html,
            source_url=source_url,
            with_domain=self.settings.scorer_with_domain,
            debug=True,
        )
        return self._predict_graph_data(graph_data)

    def score_features(
        self,
        *,
        node_feature: list[list[float]] | np.ndarray,
        edge_index: list[list[int]] | np.ndarray,
        domain: list[list[float]] | np.ndarray,
        len_domain: int,
    ) -> dict:
        graph_data = self._coerce_graph_data(
            node_feature=node_feature,
            edge_index=edge_index,
            domain=domain,
            len_domain=len_domain,
        )
        return self._predict_graph_data(graph_data)
