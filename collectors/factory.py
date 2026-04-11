"""Factory for creating data collectors based on configuration."""

import logging
from typing import Optional

from config import get_settings, Settings
from config.settings import Settings
from collectors.base import BaseCollector
from collectors.web_collector import WebCollector

logger = logging.getLogger(__name__)


def get_collector(settings: Optional[Settings] = None) -> BaseCollector:
    """Create a data collector based on configuration.

    Uses the COLLECTOR_TYPE setting to determine which collector to use.
    Falls back to WebCollector for any unknown type.

    For 'api_football', wraps the primary collector in a FallbackCollector
    with WebCollector as a last-resort fallback.

    Args:
        settings: Optional settings instance. If None, loads from env.

    Returns:
        A BaseCollector instance.

    Raises:
        ValueError: If COLLECTOR_TYPE is 'api_football' but no API key is provided.
    """
    if settings is None:
        settings = get_settings()

    if settings.collector_type == "api_football":
        if not settings.football_api_key:
            raise ValueError(
                "FOOTBALL_API_KEY is required when COLLECTOR_TYPE=api_football. "
                "Set it in .env or use COLLECTOR_TYPE=web for placeholder data."
            )

        from collectors.api_football import ApiFootballCollector
        from collectors.fallback import FallbackCollector

        primary = ApiFootballCollector(
            api_key=settings.football_api_key,
            base_url=settings.football_api_base_url,
        )

        fallback = WebCollector()

        logger.info("Using API-Football collector with WebCollector fallback")
        return FallbackCollector([primary, fallback])

    else:
        logger.info("Using WebCollector (placeholder data)")
        return WebCollector()