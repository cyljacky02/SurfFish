from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from botocore.exceptions import ClientError

from ..config import Settings


@dataclass(frozen=True)
class RuntimeAssetPaths:
    model_path: Path
    word2vec_tree_path: Path
    word2vec_domain_path: Path
    tags_path: Path
    attrs_path: Path


@dataclass(frozen=True)
class RuntimePreprocessorAssetPaths:
    word2vec_tree_path: Path
    word2vec_domain_path: Path
    tags_path: Path
    attrs_path: Path


class RuntimeAssetsUnavailable(RuntimeError):
    """Raised when required scorer assets are unavailable."""


class RuntimeAssetResolver:
    def __init__(self, *, session, settings: Settings):
        self.settings = settings
        self.s3 = session.client("s3")

    def resolve(self) -> RuntimeAssetPaths:
        preprocessor_paths = self.resolve_preprocessor_assets()
        return RuntimeAssetPaths(
            model_path=self.resolve_model_path(),
            word2vec_tree_path=preprocessor_paths.word2vec_tree_path,
            word2vec_domain_path=preprocessor_paths.word2vec_domain_path,
            tags_path=preprocessor_paths.tags_path,
            attrs_path=preprocessor_paths.attrs_path,
        )

    def resolve_model_path(self) -> Path:
        model_path = self.settings.scorer_model_path
        self._ensure_paths(
            {
                model_path: f"{self.settings.scorer_assets_prefix}/scorer/epoch=4-step=6525.ckpt",
            }
        )
        return model_path

    def resolve_preprocessor_assets(self) -> RuntimePreprocessorAssetPaths:
        paths = RuntimePreprocessorAssetPaths(
            word2vec_tree_path=self.settings.scorer_word2vec_tree_path,
            word2vec_domain_path=self.settings.scorer_word2vec_domain_path,
            tags_path=self.settings.scorer_tags_path,
            attrs_path=self.settings.scorer_attrs_path,
        )
        self._ensure_paths(
            {
                paths.word2vec_tree_path: f"{self.settings.scorer_assets_prefix}/data/Word2Vec_model/word2vec_dom_tree.model",
                paths.word2vec_domain_path: f"{self.settings.scorer_assets_prefix}/data/Word2Vec_model/word2vec_domain_name.model",
                paths.tags_path: f"{self.settings.scorer_assets_prefix}/data/utility/tags_html.pickle",
                paths.attrs_path: f"{self.settings.scorer_assets_prefix}/data/utility/attributes_html.pickle",
            }
        )
        return paths

    @staticmethod
    def _path_ready(path: Path) -> bool:
        return path.exists() and path.is_file()

    def _ensure_paths(self, download_map: dict[Path, str]) -> None:
        if all(self._path_ready(path) for path in download_map):
            return

        if not self.settings.scorer_assets_bucket:
            missing = [str(path) for path in download_map if not self._path_ready(path)]
            raise RuntimeAssetsUnavailable(
                "Missing scorer assets and SCAN_PLATFORM_SCORER_ASSETS_BUCKET is not configured: "
                + ", ".join(missing)
            )

        for local_path, s3_key in download_map.items():
            if self._path_ready(local_path):
                continue
            self._download_file(local_path, s3_key)

        missing_after_download = [str(path) for path in download_map if not self._path_ready(path)]
        if missing_after_download:
            raise RuntimeAssetsUnavailable(
                "Scorer assets are still missing after S3 download: " + ", ".join(missing_after_download)
            )

    def _download_file(self, destination: Path, s3_key: str) -> None:
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.s3.download_file(self.settings.scorer_assets_bucket, s3_key, str(destination))
        except ClientError as exc:
            raise RuntimeAssetsUnavailable(
                f"Unable to download scorer asset s3://{self.settings.scorer_assets_bucket}/{s3_key}"
            ) from exc
