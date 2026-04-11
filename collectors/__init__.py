"""Data collectors module."""

from collectors.base import BaseCollector
from collectors.web_collector import WebCollector

__all__ = ["BaseCollector", "WebCollector"]