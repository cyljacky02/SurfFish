# Runtime Closure Inventory

## Missing or Implicit Runtime Dependencies
- `packages/legacy-dom-scorer/legacy_dom_scorer/preprocessor.py` expects DOM preprocessing assets to exist either in explicit runtime paths or in `packages/specularnet-assets/`.
- Historical training code from the old SpecularNet and Scamscanner trees now lives outside the monorepo, so any future archaeology work depends on off-repo attic storage instead of in-repo paths.

## Packaging Decisions in This Implementation
- The new `scan_platform` package treats DOM scoring as a pluggable adapter and lazy-loads the extracted `legacy_dom_scorer` runtime only when used.
- Browser-first collection is implemented with Playwright directly, so the new worker does not depend on the full historical SpecularNet runtime tree.
- Request HTML, manifests, screenshots, traces, and network logs are stored in S3-backed artifact paths instead of local disk.

## Required Follow-up Before Production Deploy
- Publish the missing model checkpoints and DOM resources into a reproducible artifact source, either:
  - baked into the ECS images, or
  - downloaded from versioned S3 object keys during container startup.
- Decide whether `packages/specularnet-assets` remains part of the repo or should itself move to versioned artifact storage.
- Replace any remaining path-based resource discovery with explicit env vars or versioned artifact manifests.
