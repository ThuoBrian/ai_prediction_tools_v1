"""Fallback collector that tries multiple data sources in order."""

import logging
from typing import List, Optional

from collectors.base import BaseCollector
from models.match import Match, HeadToHead, Odds
from models.team import Team, TeamForm

logger = logging.getLogger(__name__)


class FallbackCollector(BaseCollector):
    """Tries multiple collectors in order, returns first non-empty result.

    This enables a primary/fallback pattern where, for example,
    API-Football is tried first and WebCollector is used as a last resort.
    """

    def __init__(self, collectors: List[BaseCollector]):
        """Initialize with a list of collectors to try in order.

        Args:
            collectors: Ordered list of collectors. Earlier entries
                are tried first.
        """
        self.collectors = collectors

    def get_team_form(
        self, team_name: str, league: str, num_matches: int = 5
    ) -> Optional[TeamForm]:
        """Get team form from the first collector that returns data."""
        for collector in self.collectors:
            try:
                result = collector.get_team_form(team_name, league, num_matches)
                if result and result.matches:
                    return result
            except Exception as e:
                logger.debug(
                    "Collector %s failed for get_team_form(%s): %s",
                    collector.__class__.__name__,
                    team_name,
                    e,
                )
        return None

    def get_head_to_head(
        self, team1: str, team2: str, num_matches: int = 10
    ) -> Optional[HeadToHead]:
        """Get head-to-head from the first collector that returns data."""
        for collector in self.collectors:
            try:
                result = collector.get_head_to_head(team1, team2, num_matches)
                if result and result.total_matches > 0:
                    return result
            except Exception as e:
                logger.debug(
                    "Collector %s failed for get_head_to_head(%s, %s): %s",
                    collector.__class__.__name__,
                    team1,
                    team2,
                    e,
                )
        return None

    def get_standings(self, league: str) -> Optional[List[Team]]:
        """Get standings from the first collector that returns data."""
        for collector in self.collectors:
            try:
                result = collector.get_standings(league)
                if result and len(result) > 0:
                    return result
            except Exception as e:
                logger.debug(
                    "Collector %s failed for get_standings(%s): %s",
                    collector.__class__.__name__,
                    league,
                    e,
                )
        return None

    def get_odds(
        self, home_team: str, away_team: str, league: str
    ) -> Optional[Odds]:
        """Get odds from the first collector that returns data."""
        for collector in self.collectors:
            try:
                result = collector.get_odds(home_team, away_team, league)
                if result and result.home_win is not None:
                    return result
            except Exception as e:
                logger.debug(
                    "Collector %s failed for get_odds(%s, %s): %s",
                    collector.__class__.__name__,
                    home_team,
                    away_team,
                    e,
                )
        return None

    def get_upcoming_matches(self, league: str, days: int = 7) -> List[Match]:
        """Get upcoming matches from the first collector that returns data."""
        for collector in self.collectors:
            try:
                result = collector.get_upcoming_matches(league, days)
                if result and len(result) > 0:
                    return result
            except Exception as e:
                logger.debug(
                    "Collector %s failed for get_upcoming_matches(%s): %s",
                    collector.__class__.__name__,
                    league,
                    e,
                )
        return []