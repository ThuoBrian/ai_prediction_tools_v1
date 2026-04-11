"""FlashScore data collector for football data."""

import re
from typing import List, Optional
from datetime import datetime
import requests
from bs4 import BeautifulSoup
from fake_useragent import UserAgent
from tenacity import retry, stop_after_attempt, wait_exponential

from .base import BaseCollector
from ..models.match import Match, HeadToHead, Odds
from ..models.team import Team, TeamForm, MatchResult


class FlashScoreCollector(BaseCollector):
    """FlashScore web scraper for football data.

    Collects:
    - Team form (recent results)
    - Head-to-head records
    - League standings
    - Betting odds
    """

    def __init__(self):
        """Initialize FlashScore collector."""
        self._name = "flashscore"
        self._base_url = "https://www.flashscore.com"
        self.ua = UserAgent()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.ua.random,
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.5",
            }
        )

    @property
    def name(self) -> str:
        """Collector name."""
        return self._name

    @property
    def base_url(self) -> str:
        """Base URL for FlashScore."""
        return self._base_url

    @property
    def headers(self) -> dict:
        """Get request headers."""
        return {
            "User-Agent": self.ua.random,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.5",
        }

    def _make_request(self, url: str) -> Optional[BeautifulSoup]:
        """Make HTTP request and parse HTML.

        Args:
            url: URL to fetch

        Returns:
            BeautifulSoup object or None on failure
        """
        try:
            response = self.session.get(url, headers=self.headers, timeout=30)
            response.raise_for_status()
            return BeautifulSoup(response.content, "html.parser")
        except requests.RequestException as e:
            print(f"Request failed: {e}")
            return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
    )
    def get_team_form(
        self, team_name: str, league: str, last_n: int = 10
    ) -> Optional[TeamForm]:
        """Get recent form for a team from FlashScore.

        Args:
            team_name: Name of the team
            league: League identifier
            last_n: Number of recent matches

        Returns:
            TeamForm object or None if not found
        """
        # Search for team page
        search_url = f"{self._base_url}/team/{self._slugify(team_name)}/results/"
        soup = self._make_request(search_url)

        if not soup:
            return None

        # Parse recent results
        matches = []
        result_elements = soup.select(".match-result")[:last_n]

        for elem in result_elements:
            try:
                opponent = elem.select_one(".opponent").text.strip()
                result = elem.select_one(".result").text.strip()
                score = elem.select_one(".score").text.strip()

                # Parse score
                goals = re.findall(r"\d+", score)
                goals_for = int(goals[0]) if len(goals) > 0 else 0
                goals_against = int(goals[1]) if len(goals) > 1 else 0

                # Determine if home/away
                home = elem.select_one(".home-away").text.strip() == "H"

                # Map result
                result_code = "W" if goals_for > goals_against else (
                    "D" if goals_for == goals_against else "L"
                )

                matches.append(
                    MatchResult(
                        opponent=opponent,
                        result=result_code,
                        goals_for=goals_for,
                        goals_against=goals_against,
                        home=home,
                    )
                )
            except (AttributeError, ValueError):
                continue

        if not matches:
            return None

        # Calculate summary stats
        results = [m.result for m in matches]
        wins = results.count("W")
        draws = results.count("D")
        losses = results.count("L")

        home_matches = [m for m in matches if m.home]
        away_matches = [m for m in matches if not m.home]

        return TeamForm(
            team=team_name,
            matches=matches,
            last_5_results=results[:5],
            wins=wins,
            draws=draws,
            losses=losses,
            goals_scored=sum(m.goals_for for m in matches),
            goals_conceded=sum(m.goals_against for m in matches),
            clean_sheets=sum(1 for m in matches if m.goals_against == 0),
            home_wins=sum(1 for m in home_matches if m.result == "W"),
            home_draws=sum(1 for m in home_matches if m.result == "D"),
            home_losses=sum(1 for m in home_matches if m.result == "L"),
            away_wins=sum(1 for m in away_matches if m.result == "W"),
            away_draws=sum(1 for m in away_matches if m.result == "D"),
            away_losses=sum(1 for m in away_matches if m.result == "L"),
        )

    def get_head_to_head(
        self, team1: str, team2: str, limit: int = 10
    ) -> Optional[HeadToHead]:
        """Get head-to-head record between two teams.

        Args:
            team1: First team name
            team2: Second team name
            limit: Maximum matches to retrieve

        Returns:
            HeadToHead object or None if not found
        """
        # Search for H2H page
        h2h_url = f"{self._base_url}/h2h/{self._slugify(team1)}-{self._slugify(team2)}"
        soup = self._make_request(h2h_url)

        if not soup:
            return None

        # Parse H2H results
        matches = []
        h2h_elements = soup.select(".h2h-match")[:limit]

        home_wins = 0
        draws = 0
        away_wins = 0
        home_goals = 0
        away_goals = 0

        for elem in h2h_elements:
            try:
                # Determine result
                result_text = elem.select_one(".result").text.strip()

                if "1" in result_text:  # Team1 win
                    home_wins += 1
                elif "2" in result_text:  # Team2 win
                    away_wins += 1
                else:
                    draws += 1

                # Parse goals
                score = elem.select_one(".score").text.strip()
                goals = re.findall(r"\d+", score)
                if len(goals) >= 2:
                    home_goals += int(goals[0])
                    away_goals += int(goals[1])

                # Create match object (simplified)
                matches.append(
                    Match(
                        home_team=team1,
                        away_team=team2,
                        league="H2H",
                    )
                )
            except (AttributeError, ValueError):
                continue

        total = home_wins + draws + away_wins

        return HeadToHead(
            total_matches=total,
            home_wins=home_wins,
            draws=draws,
            away_wins=away_wins,
            home_goals_avg=home_goals / total if total > 0 else 0,
            away_goals_avg=away_goals / total if total > 0 else 0,
            recent_matches=matches,
        )

    def get_league_standings(self, league: str) -> Optional[List[Team]]:
        """Get current league standings.

        Args:
            league: League identifier

        Returns:
            List of Team objects sorted by position
        """
        # Map league code to FlashScore league ID
        league_map = {
            "EPL": "england/premier-league",
            "LA_LIGA": "spain/la-liga",
            "BUNDESLIGA": "germany/bundesliga",
            "SERIE_A": "italy/serie-a",
            "LIGUE_1": "france/ligue-1",
            "CHAMPIONS_LEAGUE": "europe/champions-league",
        }

        league_path = league_map.get(league.upper(), league.lower())
        standings_url = f"{self._base_url}/{league_path}/standings/"
        soup = self._make_request(standings_url)

        if not soup:
            return None

        teams = []
        rows = soup.select(".standings-row")

        for row in rows:
            try:
                position = int(row.select_one(".position").text.strip())
                name = row.select_one(".team-name").text.strip()
                points = int(row.select_one(".points").text.strip())
                played = int(row.select_one(".played").text.strip())
                goals_for = int(row.select_one(".goals-for").text.strip())
                goals_against = int(row.select_one(".goals-against").text.strip())

                wins = int(row.select_one(".wins").text.strip())
                draws = int(row.select_one(".draws").text.strip())
                losses = int(row.select_one(".losses").text.strip())

                teams.append(
                    Team(
                        name=name,
                        league=league,
                        position=position,
                        points=points,
                        games_played=played,
                        wins=wins,
                        draws=draws,
                        losses=losses,
                        goals_for=goals_for,
                        goals_against=goals_against,
                        goal_difference=goals_for - goals_against,
                    )
                )
            except (AttributeError, ValueError):
                continue

        return teams if teams else None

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
        # Search for match odds
        match_url = f"{self._base_url}/match/{self._slugify(home_team)}-{self._slugify(away_team)}/odds"
        soup = self._make_request(match_url)

        if not soup:
            return None

        try:
            odds_container = soup.select_one(".odds-container")
            if not odds_container:
                return None

            # Parse odds
            home_odds = float(
                odds_container.select_one(".home-odds").text.strip()
            )
            draw_odds = float(
                odds_container.select_one(".draw-odds").text.strip()
            )
            away_odds = float(
                odds_container.select_one(".away-odds").text.strip()
            )

            return Odds(
                home_win=home_odds,
                draw=draw_odds,
                away_win=away_odds,
            )
        except (AttributeError, ValueError):
            return None

    def get_upcoming_matches(
        self, league: str, days: int = 7
    ) -> Optional[List[Match]]:
        """Get upcoming matches for a league.

        Args:
            league: League identifier
            days: Number of days to look ahead

        Returns:
            List of upcoming Match objects
        """
        # Map league to path
        league_map = {
            "EPL": "england/premier-league",
            "LA_LIGA": "spain/la-liga",
            "BUNDESLIGA": "germany/bundesliga",
            "SERIE_A": "italy/serie-a",
            "LIGUE_1": "france/ligue-1",
        }

        league_path = league_map.get(league.upper(), league.lower())
        fixtures_url = f"{self._base_url}/{league_path}/fixtures/"
        soup = self._make_request(fixtures_url)

        if not soup:
            return None

        matches = []
        match_elements = soup.select(".match-row")

        for elem in match_elements:
            try:
                home = elem.select_one(".home-team").text.strip()
                away = elem.select_one(".away-team").text.strip()
                date_str = elem.select_one(".match-time").get("data-timestamp")

                match_date = None
                if date_str:
                    match_date = datetime.fromtimestamp(int(date_str))

                matches.append(
                    Match(
                        home_team=home,
                        away_team=away,
                        league=league,
                        match_date=match_date,
                    )
                )
            except (AttributeError, ValueError):
                continue

        return matches if matches else None

    def _slugify(self, name: str) -> str:
        """Convert team name to URL slug.

        Args:
            name: Team name

        Returns:
            URL-friendly slug
        """
        # Convert to lowercase and replace spaces with hyphens
        slug = name.lower().strip()
        slug = re.sub(r"[^a-z0-9\s-]", "", slug)
        slug = re.sub(r"[\s_]+", "-", slug)
        return slug