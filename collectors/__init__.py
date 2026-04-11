"""Data collectors module."""

from collectors.base import BaseCollector
from collectors.web_collector import WebCollector
from collectors.api_football import ApiFootballCollector
from collectors.fallback import FallbackCollector
from collectors.factory import get_collector

__all__ = [
    "BaseCollector",
    "WebCollector",
    "ApiFootballCollector",
    "FallbackCollector",
    "get_collector",
]