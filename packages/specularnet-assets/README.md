# SpecularNet Assets

This directory contains the minimal in-repo asset set still needed by active tooling:

- `attributes_html.pickle`
- `tags_html.pickle`
- `word2vec_domain_name.model`
- `word2vec_dom_tree.model`

These files are used by:

- `services/scan-platform/scripts/export_extension_preprocess_assets.py`
- `services/scan-platform/tests/test_extension_preprocess_parity.py`
- the fallback asset resolver in `packages/legacy-dom-scorer`

The full historical SpecularNet research tree now lives outside the monorepo in `../kiro_hackathon_2026_attic/research-specularnet-full`.
