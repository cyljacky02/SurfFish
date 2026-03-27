"""Legacy DOM scorer runtime extracted from the old Scamscanner backend."""

from .detector import PhishingDetector
from .preprocessor import URLPreprocessor

__all__ = [
    "PhishingDetector",
    "URLPreprocessor",
]
