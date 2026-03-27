from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("SCAN_PLATFORM_API_KEY", "test-scan-platform-key")


REPO_ROOT = Path(__file__).resolve().parents[3]
SERVICE_ROOT = REPO_ROOT / "services" / "scan-platform"
LEGACY_SCORER_ROOT = REPO_ROOT / "packages" / "legacy-dom-scorer"

for candidate in (REPO_ROOT, LEGACY_SCORER_ROOT, SERVICE_ROOT):
    candidate_str = str(candidate)
    if candidate_str not in sys.path:
        sys.path.insert(0, candidate_str)
