"""Base collector interface for data collection."""

from abc import ABC, abstractmethod
from typing import List, Optional
from models.match import Match, MatchContext, HeadToHead, Odds
from models.team import Team, TeamForm


class BaseCollector(ABC):
    """Abstract base class for data collectors.

    All data collectors must implement this interface to provide
    consistent data fetching capabilities.
    """

    @abstractmethod
    def get_team_form(self, team_name: str, league: str, num_matches: int = 5) -> Optional[TeamForm]:
        """Get recent form for a team.

        Args:
            team_name: Name of the team
            league: League identifier
            num_matches: Number of recent matches to include

        Returns:
            TeamForm object or None if not found
        """
        pass

    @abstractmethod
    def get_head_to_head(
        self, team1: str, team2: str, num_matches: int = 10
    ) -> Optional[HeadToHead]:
        """Get head-to-head record between two teams.

        Args:
            team1: First team name
            team2: Second team name
            num_matches: Maximum number of matches to include

        Returns:
            HeadToHead object or None if not found
        """
        pass

    @abstractmethod
    def get_standings(self, league: str) -> Optional[List[Team]]:
        """Get league standings.

        Args:
            league: League identifier

        Returns:
            List of Team objects in standings order
        """
        pass

    @abstractmethod
    def get_odds(
        self, home_team: str, away_team: str, league: str
    ) -> Optional[Odds]:
        """Get betting odds for a match.

        Args:
            home_team: Home team name
            away_team: Away team name
            league: League identifier

        Returns:
            Odds object or None if not found
        """
        pass

    @abstractmethod
    def get_upcoming_matches(self, league: str, days: int = 7) -> List[Match]:
        """Get upcoming matches for a league.

        Args:
            league: League identifier
            days: Number of days to look ahead

        Returns:
            List of upcoming Match objects
        """
        pass

    def collect_match_context(
        self,
        home_team: str,
        away_team: str,
        league: str,
    ) -> MatchContext:
        """Collect all relevant context for a match prediction.

        Args:
            home_team: Home team name
            away_team: Away team name
            league: League identifier

        Returns:
            MatchContext with all available data
        """
        # Collect all data
        home_form = self.get_team_form(home_team, league)
        away_form = self.get_team_form(away_team, league)
        h2h = self.get_head_to_head(home_team, away_team)
        standings = self.get_standings(league)
        odds = self.get_odds(home_team, away_team, league)

        # Extract positions from standings
        home_position = None
        away_position = None
        home_points = None
        away_points = None

        if standings:
            for i, team in enumerate(standings, 1):
                if team.name.lower() == home_team.lower():
                    home_position = i
                    home_points = team.points
                elif team.name.lower() == away_team.lower():
                    away_position = i
                    away_points = team.points

        return MatchContext(
            match=Match(home_team=home_team, away_team=away_team, league=league),
            home_form=home_form,
            away_form=away_form,
            head_to_head=h2h,
            home_position=home_position,
            away_position=away_position,
            home_points=home_points,
            away_points=away_points,
            odds=odds,
        )