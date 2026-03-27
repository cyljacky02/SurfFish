# Repo Migration

This workspace has been reshaped into a single monorepo-oriented layout with active code and minimal shared assets kept in-repo, while legacy and full research snapshots now live in off-repo attic storage.

## Active layout

```text
/
  apps/
    firefox-extension/
    realfaker-web/
  services/
    scan-platform/
    realfake-api/
    blacklist-ingestion/
  packages/
    legacy-dom-scorer/
    specularnet-assets/
  infra/
    platform-cdk/
  docs/
  ci/
  scripts/
```

## What moved where

- `Scamscanner/firefox_extension` -> `apps/firefox-extension`
- `RealFaker` -> `apps/realfaker-web`
- `scan_platform` -> `services/scan-platform`
- `serverless-ai-analyze` -> `services/realfake-api`
- `serverless-blacklist-ingestion` -> `services/blacklist-ingestion`
- `infra` root contents -> `infra/platform-cdk`
- Minimal preprocessing assets from `more_specularnet` -> `packages/specularnet-assets`
- The remaining full `more_specularnet` tree -> `../kiro_hackathon_2026_attic/research-specularnet-full`
- `Scamscanner/backend` and related legacy docs/runtime files -> `../kiro_hackathon_2026_attic/archive/legacy-scamscanner-backend`
- `Scamscanner/RealFake` -> `../kiro_hackathon_2026_attic/archive/legacy-realfake-local`
- `SpecularNet` -> `../kiro_hackathon_2026_attic/archive/specularnet-snapshot`

## Legacy scorer extraction

`scan_platform` no longer imports runtime code from the legacy Scamscanner backend at runtime.

The extracted scorer now lives at:

- `packages/legacy-dom-scorer/legacy_dom_scorer/preprocessor.py`
- `packages/legacy-dom-scorer/legacy_dom_scorer/detector.py`
- `packages/legacy-dom-scorer/legacy_dom_scorer/model.py`

`services/scan-platform/scan_platform/services/dom_scoring.py` imports only from that package.

The in-repo preprocessing assets now live at:

- `packages/specularnet-assets/attributes_html.pickle`
- `packages/specularnet-assets/tags_html.pickle`
- `packages/specularnet-assets/word2vec_domain_name.model`
- `packages/specularnet-assets/word2vec_dom_tree.model`

## Nested git checkpoints

The nested repositories were recorded before removal so their old history can be recovered later if needed:

| Original repo | Recorded HEAD |
| --- | --- |
| `RealFaker` | `c50af65b9f114543573cc7ecfbb518a5095084bd` |
| `Scamscanner` | `5c233dee51e6fdb5628d5f930bb0ae3e0e3a0c6f` |
| `serverless-blacklist-ingestion` | `a0dc73530e1a55cae91d42e2752fad7d8128fdd5` |

The nested `.git` directories have been removed and the workspace root is now initialized as the sole git repository.

## Off-repo attic

To keep the monorepo clean, historical material has been moved to the sibling attic directory:

- `../kiro_hackathon_2026_attic/archive`
- `../kiro_hackathon_2026_attic/research-specularnet-full`

## Generated and local outputs

The root `.gitignore` now treats the monorepo as the source of truth and ignores generated or local-only outputs such as:

- `.assetgen-venv/`
- `.pytest_cache/`
- `.runtime-assets-generated/`
- `.runtime-assets-test/`
- `.deploy-image-context-*`
- `infra/**/node_modules/`
- `infra/**/cdk.out/`
- `services/**/.aws-sam/`
- `services/blacklist-ingestion/build.toml`
- `build-source.zip`
- `SpecularNet.zip`
- `deploy-image-context-*.zip`
- `deploy-image-context-*.tar.gz`
- `codebuild-*.json`
