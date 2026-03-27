# Kiro Hackathon 2026 Monorepo

This repository is organized as a single monorepo with clear boundaries between user-facing apps, backend services, shared runtime packages, infrastructure, and the minimal shared assets that active workflows still need.

## Project status

SurfFish is still in development.

This repository is currently our integration-focused monorepo and cloud-deploy target, not a claim that every component has already been fully unified, finalized, or deployed from this repo. Some flows are already wired into the shared platform shape, while other pieces are still being merged, cleaned up, or standardized.

If you want the standalone upstream codebases that informed this integration work, you can also refer to:

- [cyljacky02/serverless-blacklist-ingestion](https://github.com/cyljacky02/serverless-blacklist-ingestion)
- [yuhsiangkao09/Scamscanner](https://github.com/yuhsiangkao09/Scamscanner)
- [len4059/RealFaker](https://github.com/len4059/RealFaker)

This repo also references ideas from the SpecularNet paper:

- [Phishing the Phishers with SpecularNet: Hierarchical Graph Autoencoding for Reference-Free Web Phishing Detection](https://arxiv.org/pdf/2603.01874)

## Contributors

- [@yuhsiangkao09](https://github.com/yuhsiangkao09)
- [@len4059](https://github.com/len4059)
- [@haotien91](https://github.com/haotien91)

In short:

- this repo is the place to look for the in-progress unified SurfFish platform and deployment shape
- the upstream repos above are the right place to inspect the original standalone implementations we integrated or adapted from

## Layout

- `apps/`
  - `firefox-extension`: active SurfFish browser extension
  - `realfaker-web`: SurfFish frontend app
- `services/`
  - `scan-platform`: primary API and worker service
  - `realfake-api`: SAM-based SurfFish analysis API
  - `blacklist-ingestion`: SAM-based blacklist ingestion pipeline
- `packages/`
  - `legacy-dom-scorer`: extracted legacy DOM scorer runtime used by `scan-platform`
  - `specularnet-assets`: minimal DOM preprocessing assets kept in-repo for export/parity workflows
- `infra/`
  - `platform-cdk`: CDK stack for deployed platform infrastructure
- `docs/`
  - migration notes and design decisions
- `ci/`
  - container build specifications
- `scripts/`
  - common validation and helper scripts

Legacy archives and the full historical research snapshot now live outside the repo in the sibling attic directory `../kiro_hackathon_2026_attic/`.

## Submission setup

For public sharing or hackathon submission, keep runtime configuration out of the repo:

- use [`services/scan-platform/.env.example`](services/scan-platform/.env.example) as the backend env template
- use [`apps/realfaker-web/.env.example`](apps/realfaker-web/.env.example) as the frontend env template
- set the same shared API key in both `SCAN_PLATFORM_API_KEY` and `VITE_API_KEY`
- keep secrets and deploy-time values in your actual environment, never in committed files

## Quick validation

```powershell
.\scripts\validate-monorepo.ps1
```

That script runs the key repo checks for `scan-platform`, `realfake-api`, the Firefox extension, and the CDK stack.

## Workspace tooling

Use the root workspace commands when you want a single entrypoint for common monorepo tasks:

```powershell
npm run bootstrap
npm run validate:no-sam
npm run dev:realfaker-web
npm run typecheck:infra
```

- `npm run bootstrap`
  - installs the shared Python dependencies from `requirements-workspace.txt`
  - installs Node dependencies for `apps/realfaker-web` and `infra/platform-cdk`
- `npm run bootstrap:playwright`
  - also installs the Chromium runtime used by Playwright-based checks
- `npm run validate`
  - runs the root validation flow and attempts `sam build` when the environment supports it
- `npm run validate:no-sam`
  - skips the SAM build step for machines without `python3.12` or Docker
