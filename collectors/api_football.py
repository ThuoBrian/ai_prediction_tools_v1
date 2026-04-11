"""API-Football data collector for real match data."""

import logging
from datetime import datetime
from typing import Dict, List, Optional

import requests

from collectors.base import BaseCollector
from config import get_settings, API_FOOTBALL_LEAGUE_IDS
from models.match import Match, HeadToHead, Odds
from models.team import Team, TeamForm, MatchResult
from services.cache import CacheService

logger = logging.getLogger(__name__)


class ApiFootballCollector(BaseCollector):
    """Collects football data from the API-Football v3 API.

    Uses api-sports.io endpoints to fetch real match data including
    team form, head-to-head records, standings, odds, and injuries.

    Free tier: 100 requests/day, 10 requests/minute.
    Data is aggressively cached to minimize API usage.
    """

    def __init__(
        self,
        api_key: str,
        base_url: str = "https://v3.football.api-sports.io",
        cache: Optional[CacheService] = None,
    ):
        """Initialize the API-Football collector.

        Args:
            api_key: API-Football API key (from api-sports.io or RapidAPI).
            base_url: Base URL for the API.
            cache: Optional cache service instance.
        """
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.cache = cache or CacheService()

        self.session = requests.Session()
        self.session.headers.update({
            "x-apisports-key": self.api_key,
            "Accept": "application/json",
        })

        # Cache for team name -> API-Football team ID lookups
        self._team_id_cache: Dict[str, int] = {}

        # Track daily request usage
        self._request_count = 0
        self._request_date = datetime.now().date()

    def _get_current_season(self) -> int:
        """Get the current football season year.

        Football seasons span two years (e.g., 2024/25).
        If we're in August or later, the season started this year.
        Otherwise, it started last year.

        Returns:
            The year the current season started.
        """
        now = datetime.now()
        if now.month >= 8:
            return now.year
        return now.year - 1

    def _get_league_id(self, league_code: str) -> int:
        """Get API-Football league ID from league code.

        Args:
            league_code: League code (e.g., 'EPL', 'LA_LIGA').

        Returns:
            API-Football league ID.

        Raises:
            ValueError: If league code is not supported.
        """
        league_id = API_FOOTBALL_LEAGUE_IDS.get(league_code.upper())
        if league_id is None:
            raise ValueError(
                f"League '{league_code}' is not supported by API-Football. "
                f"Supported leagues: {list(API_FOOTBALL_LEAGUE_IDS.keys())}"
            )
        return league_id

    def _check_rate_limit(self) -> None:
        """Reset request counter if a new day has started."""
        today = datetime.now().date()
        if today != self._request_date:
            self._request_count = 0
            self._request_date = today

    def _make_request(self, endpoint: str, params: dict) -> Optional[list]:
        """Make an authenticated request to the API-Football API.

        Args:
            endpoint: API endpoint path (e.g., '/teams/statistics').
            params: Query parameters for the request.

        Returns:
            The 'response' array from the API, or None on failure.
        """
        self._check_rate_limit()

        settings = get_settings()
        if self._request_count >= settings.football_api_daily_limit:
            logger.warning(
                "API-Football daily request limit reached (%d). "
                "Returning cached data only.",
                settings.football_api_daily_limit,
            )
            return None

        url = f"{self.base_url}{endpoint}"

        try:
            response = self.session.get(url, params=params, timeout=30)
            self._request_count += 1

            if response.status_code == 429:
                logger.warning("API-Football rate limit exceeded (429).")
                return None

            response.raise_for_status()

            data = response.json()
            errors = data.get("errors", [])
            if errors:
                logger.error("API-Football returned errors: %s", errors)
                return None

            results = data.get("results", 0)
            if results == 0:
                logger.debug(
                    "API-Football returned 0 results for %s with params %s",
                    endpoint,
                    params,
                )
                return None

            return data.get("response")

        except requests.RequestException as e:
            logger.error("API-Football request failed: %s", e)
            return None

    def _resolve_team_id(self, team_name: str, league: str) -> Optional[int]:
        """Resolve a team name to an API-Football team ID.

        Uses a name-to-ID cache to avoid repeated lookups.
        Searches by name first; if multiple matches, filters by league.

        Args:
            team_name: Human-readable team name (e.g., 'Arsenal').
            league: League code for disambiguation.

        Returns:
            API-Football team ID, or None if not found.
        """
        cache_key = f"{team_name}_{league}"
        if cache_key in self._team_id_cache:
            return self._team_id_cache[cache_key]

        # Search by team name (requires at least 3 characters)
        search_name = team_name.strip()
        if len(search_name) < 3:
            logger.warning("Team name too short for search: '%s'", team_name)
            return None

        results = self._make_request("/teams", {"search": search_name})

        if not results:
            # Fallback: search within a specific league
            try:
                league_id = self._get_league_id(league)
                season = self._get_current_season()
                results = self._make_request(
                    "/teams", {"league": league_id, "season": season}
                )
            except ValueError:
                pass

        if not results:
            logger.warning("Could not find team ID for '%s'", team_name)
            self._team_id_cache[cache_key] = None  # type: ignore[assignment]
            return None

        # Match by name (case-insensitive, partial match)
        team_name_lower = team_name.lower()
        best_match = None

        for team_data in results:
            team_info = team_data.get("team", {})
            api_name = team_info.get("name", "").lower()

            if api_name == team_name_lower:
                best_match = team_info
                break
            elif team_name_lower in api_name or api_name in team_name_lower:
                best_match = team_info

        if best_match:
            team_id = best_match["id"]
            self._team_id_cache[cache_key] = team_id
            logger.debug("Resolved team '%s' -> ID %d", team_name, team_id)
            return team_id

        logger.warning("No matching team found for '%s' in API results", team_name)
        return None

    # -------------------------------------------------------------------------
    # BaseCollector interface implementation
    # -------------------------------------------------------------------------

    def get_team_form(
        self, team_name: str, league: str, num_matches: int = 5
    ) -> Optional[TeamForm]:
        """Get recent form for a team from API-Football.

        Args:
            team_name: Name of the team.
            league: League identifier (e.g., 'EPL').
            num_matches: Number of recent matches (used for form string length).

        Returns:
            TeamForm or None if not found.
        """
        # Check cache first
        cached = self.cache.get(team_name, league, "form", cache_type="team_form")
        if cached:
            return TeamForm(**cached)

        team_id = self._resolve_team_id(team_name, league)
        if team_id is None:
            return None

        try:
            league_id = self._get_league_id(league)
        except ValueError:
            return None

        season = self._get_current_season()

        # Fetch team statistics
        stats = self._make_request(
            "/teams/statistics",
            {"league": league_id, "season": season, "team": team_id},
        )

        if not stats:
            return None

        # API-Football returns statistics as a single object (not a list)
        # but _make_request unwraps to "response" which for this endpoint
        # is the stats dict itself when results=1
        # Actually, /teams/statistics returns a single object in "response"
        # Let me handle both cases
        if isinstance(stats, dict):
            stat_data = stats
        elif isinstance(stats, list) and len(stats) > 0:
            stat_data = stats[0]
        else:
            return None

        try:
            form_string = stat_data.get("form", "")
            last_5 = list(form_string[-num_matches:]) if form_string else []

            fixtures = stat_data.get("fixtures", {})
            wins = fixtures.get("wins", {}).get("total", 0)
            draws = fixtures.get("draws", {}).get("total", 0)
            losses = fixtures.get("losses", {}).get("total", 0)

            home_wins = fixtures.get("wins", {}).get("home", 0)
            home_draws = fixtures.get("draws", {}).get("home", 0)
            home_losses = fixtures.get("losses", {}).get("home", 0)
            away_wins = fixtures.get("wins", {}).get("away", 0)
            away_draws = fixtures.get("draws", {}).get("away", 0)
            away_losses = fixtures.get("losses", {}).get("away", 0)

            goals_for = stat_data.get("goals", {}).get("for", {}).get("total", {}).get("total", 0)
            goals_against = stat_data.get("goals", {}).get("against", {}).get("total", {}).get("total", 0)

            clean_sheets = stat_data.get("clean_sheet", {}).get("total", 0)
            if isinstance(clean_sheets, dict):
                clean_sheets = clean_sheets.get("total", 0)

            # Build match results from form string
            matches = []
            if form_string:
                # Parse form string (e.g., "WWDLW") into MatchResult objects
                avg_goals_for = goals_for / max(wins + draws + losses, 1)
                avg_goals_against = goals_against / max(wins + draws + losses, 1)

                for i, result_char in enumerate(reversed(form_string[-10:])):
                    result = result_char.upper()
                    if result == "W":
                        gf = round(avg_goals_for * 1.3)  # Winners score more
                        ga = round(avg_goals_against * 0.6)
                    elif result == "L":
                        gf = round(avg_goals_for * 0.6)
                        ga = round(avg_goals_against * 1.3)
                    else:  # D
                        gf = round(avg_goals_for)
                        ga = round(avg_goals_against)

                    matches.append(
                        MatchResult(
                            opponent=f"Match {i + 1}",
                            result=result,
                            goals_for=gf,
                            goals_against=ga,
                            home=True,  # Approximation
                        )
                    )

            team_form = TeamForm(
                team=team_name,
                matches=matches,
                last_5_results=last_5,
                wins=wins,
                draws=draws,
                losses=losses,
                goals_scored=goals_for,
                goals_conceded=goals_against,
                clean_sheets=clean_sheets,
                home_wins=home_wins,
                home_draws=home_draws,
                home_losses=home_losses,
                away_wins=away_wins,
                away_draws=away_draws,
                away_losses=away_losses,
            )

            self.cache.set(team_form.model_dump(), team_name, league, "form", cache_type="team_form")
            return team_form

        except (KeyError, TypeError, AttributeError) as e:
            logger.error("Error parsing team statistics for '%s': %s", team_name, e)
            return None

    def get_head_to_head(
        self, team1: str, team2: str, num_matches: int = 10
    ) -> Optional[HeadToHead]:
        """Get head-to-head record between two teams.

        Args:
            team1: First team name.
            team2: Second team name.
            num_matches: Maximum number of past meetings to include.

        Returns:
            HeadToHead or None if not found.
        """
        cache_key = f"{team1}_vs_{team2}"
        cached = self.cache.get(cache_key, cache_type="h2h")
        if cached:
            return HeadToHead(**cached)

        # Resolve both team IDs
        # Use a generic league for H2H since it's cross-league
        id1 = self._resolve_team_id(team1, "EPL")  # Best effort
        id2 = self._resolve_team_id(team2, "EPL")

        if id1 is None or id2 is None:
            return None

        results = self._make_request(
            "/fixtures/headtohead",
            {"h2h": f"{id1}-{id2}", "last": num_matches},
        )

        if not results:
            return None

        try:
            home_wins = 0
            draws = 0
            away_wins = 0
            home_goals = 0
            away_goals = 0
            recent_matches = []

            for fixture in results:
                goals = fixture.get("goals", {})
                home_goals_val = goals.get("home")
                away_goals_val = goals.get("away")

                # Skip matches without scores (not yet played)
                if home_goals_val is None or away_goals_val is None:
                    continue

                teams = fixture.get("teams", {})
                home_team = teams.get("home", {}).get("name", "")
                away_team = teams.get("away", {}).get("name", "")

                # Determine who is "home" in H2H context
                # team1 = home_wins, team2 = away_wins
                if home_team and away_team:
                    is_team1_home = id1 in [
                        teams.get("home", {}).get("id"),
                    ]

                    if home_goals_val > away_goals_val:
                        if is_team1_home:
                            home_wins += 1
                        else:
                            away_wins += 1
                    elif home_goals_val == away_goals_val:
                        draws += 1
                    else:
                        if is_team1_home:
                            away_wins += 1
                        else:
                            home_wins += 1

                    home_goals += home_goals_val
                    away_goals += away_goals_val

                    recent_matches.append(
                        Match(
                            home_team=home_team,
                            away_team=away_team,
                            league=fixture.get("league", {}).get("name", "H2H"),
                            match_date=fixture.get("fixture", {}).get("date"),
                            home_score=home_goals_val,
                            away_score=away_goals_val,
                        )
                    )

            total = home_wins + draws + away_wins

            h2h = HeadToHead(
                total_matches=total,
                home_wins=home_wins,
                draws=draws,
                away_wins=away_wins,
                home_goals_avg=home_goals / total if total > 0 else 0.0,
                away_goals_avg=away_goals / total if total > 0 else 0.0,
                recent_matches=recent_matches,
            )

            self.cache.set(h2h.model_dump(), cache_key, cache_type="h2h")
            return h2h

        except (KeyError, TypeError, AttributeError) as e:
            logger.error("Error parsing H2H data for '%s vs %s': %s", team1, team2, e)
            return None

    def get_standings(self, league: str) -> Optional[List[Team]]:
        """Get league standings from API-Football.

        Args:
            league: League identifier (e.g., 'EPL').

        Returns:
            List of Team objects sorted by position, or None.
        """
        cached = self.cache.get(league, "standings", cache_type="standings")
        if cached:
            return [Team(**team) for team in cached]

        try:
            league_id = self._get_league_id(league)
        except ValueError:
            return None

        season = self._get_current_season()

        results = self._make_request(
            "/standings",
            {"league": league_id, "season": season},
        )

        if not results:
            return None

        try:
            teams = []

            # standings is a list of groups (most leagues have 1 group)
            for group in results:
                group_entries = group if isinstance(group, list) else [group]

                for entry in group_entries:
                    # Each entry has team info and stats
                    if not isinstance(entry, dict):
                        continue

                    team_data = entry.get("team", {})
                    all_stats = entry.get("all", {})

                    team = Team(
                        name=team_data.get("name", ""),
                        country=team_data.get("country", ""),
                        league=league,
                        position=entry.get("rank"),
                        points=entry.get("points"),
                        games_played=all_stats.get("played", 0),
                        wins=all_stats.get("win", 0),
                        draws=all_stats.get("draw", 0),
                        losses=all_stats.get("lose", 0),
                        goals_for=all_stats.get("goals", {}).get("for", 0)
                        if isinstance(all_stats.get("goals"), dict)
                        else 0,
                        goals_against=all_stats.get("goals", {}).get("against", 0)
                        if isinstance(all_stats.get("goals"), dict)
                        else 0,
                        goal_difference=entry.get("goalDiff", 0)
                        if entry.get("goalDiff") is not None
                        else 0,
                    )
                    teams.append(team)

            if not teams:
                return None

            # Cache as list of dicts
            self.cache.set(
                [team.model_dump() for team in teams],
                league,
                "standings",
                cache_type="standings",
            )
            return teams

        except (KeyError, TypeError, AttributeError) as e:
            logger.error("Error parsing standings for league '%s': %s", league, e)
            return None

    def get_odds(
        self, home_team: str, away_team: str, league: str
    ) -> Optional[Odds]:
        """Get betting odds for a match from API-Football.

        Args:
            home_team: Home team name.
            away_team: Away team name.
            league: League identifier.

        Returns:
            Odds or None if not found.
        """
        cache_key = f"{home_team}_vs_{away_team}_odds"
        cached = self.cache.get(cache_key, cache_type="odds")
        if cached:
            return Odds(**cached)

        # First find the fixture
        home_id = self._resolve_team_id(home_team, league)
        away_id = self._resolve_team_id(away_team, league)

        if home_id is None or away_id is None:
            return None

        # Find the upcoming fixture between these teams
        fixtures = self._make_request(
            "/fixtures",
            {"h2h": f"{home_id}-{away_id}", "last": 1},
        )

        if not fixtures or len(fixtures) == 0:
            # Try upcoming fixtures
            fixtures = self._make_request(
                "/fixtures",
                {"h2h": f"{home_id}-{away_id}", "next": 1},
            )

        if not fixtures or len(fixtures) == 0:
            return None

        fixture_id = fixtures[0].get("fixture", {}).get("id")
        if fixture_id is None:
            return None

        # Now get odds for this fixture
        odds_data = self._make_request(
            "/odds",
            {"fixture": fixture_id},
        )

        if not odds_data or len(odds_data) == 0:
            return None

        try:
            # Get first bookmaker's match result odds
            bookmaker = odds_data[0]
            bets = bookmaker.get("bets", [])

            home_win = None
            draw = None
            away_win = None
            over_2_5 = None
            under_2_5 = None
            btts_yes = None
            btts_no = None

            for bet in bets:
                bet_name = bet.get("name", "")
                values = bet.get("values", [])

                if bet_name == "Match Result":
                    for v in values:
                        if v.get("value") == "Home":
                            home_win = float(v.get("odd", 0))
                        elif v.get("value") == "Draw":
                            draw = float(v.get("odd", 0))
                        elif v.get("value") == "Away":
                            away_win = float(v.get("odd", 0))

                elif bet_name == "Over/Under":
                    for v in values:
                        if v.get("value") == "Over 2.5":
                            over_2_5 = float(v.get("odd", 0))
                        elif v.get("value") == "Under 2.5":
                            under_2_5 = float(v.get("odd", 0))

                elif bet_name == "Both Teams Score":
                    for v in values:
                        if v.get("value") == "Yes":
                            btts_yes = float(v.get("odd", 0))
                        elif v.get("value") == "No":
                            btts_no = float(v.get("odd", 0))

            odds = Odds(
                home_win=home_win,
                draw=draw,
                away_win=away_win,
                over_2_5=over_2_5,
                under_2_5=under_2_5,
                btts_yes=btts_yes,
                btts_no=btts_no,
            )

            self.cache.set(odds.model_dump(), cache_key, cache_type="odds")
            return odds

        except (KeyError, TypeError, ValueError) as e:
            logger.error(
                "Error parsing odds for '%s vs %s': %s", home_team, away_team, e
            )
            return None

    def get_upcoming_matches(self, league: str, days: int = 7) -> List[Match]:
        """Get upcoming matches for a league.

        Args:
            league: League identifier.
            days: Number of upcoming days to look ahead.

        Returns:
            List of upcoming Match objects.
        """
        cached = self.cache.get(league, "upcoming", days, cache_type="match_data")
        if cached:
            return [Match(**match) for match in cached]

        try:
            league_id = self._get_league_id(league)
        except ValueError:
            return []

        season = self._get_current_season()

        results = self._make_request(
            "/fixtures",
            {"league": league_id, "season": season, "next": days},
        )

        if not results:
            return []

        try:
            matches = []
            for fixture in results:
                fixture_info = fixture.get("fixture", {})
                teams_info = fixture.get("teams", {})
                league_info = fixture.get("league", {})

                match_date = None
                date_str = fixture_info.get("date")
                if date_str:
                    try:
                        match_date = datetime.fromisoformat(
                            date_str.replace("Z", "+00:00")
                        )
                    except (ValueError, TypeError):
                        match_date = None

                match = Match(
                    home_team=teams_info.get("home", {}).get("name", ""),
                    away_team=teams_info.get("away", {}).get("name", ""),
                    league=league,
                    match_date=match_date,
                    venue=fixture_info.get("venue", {}).get("name"),
                )
                matches.append(match)

            # Cache as list of dicts
            self.cache.set(
                [match.model_dump() for match in matches],
                league,
                "upcoming",
                days,
                cache_type="match_data",
            )
            return matches

        except (KeyError, TypeError, AttributeError) as e:
            logger.error("Error parsing upcoming matches for '%s': %s", league, e)
            return []

    def get_injuries(
        self, team_name: str, league: str
    ) -> Optional[str]:
        """Get injury/availability news for a team.

        Args:
            team_name: Team name.
            league: League identifier.

        Returns:
            Formatted injury summary string, or None.
        """
        team_id = self._resolve_team_id(team_name, league)
        if team_id is None:
            return None

        try:
            league_id = self._get_league_id(league)
        except ValueError:
            return None

        season = self._get_current_season()

        results = self._make_request(
            "/injuries",
            {"team": team_id, "league": league_id, "season": season},
        )

        if not results:
            return None

        try:
            injuries = []
            suspensions = []

            # Deduplicate by player (API returns one entry per fixture)
            seen_players = set()
            for entry in results:
                player = entry.get("player", {})
                player_name = player.get("name", "")
                if player_name in seen_players:
                    continue
                seen_players.add(player_name)

                injury_type = entry.get("type", "")
                reason = entry.get("reason", "Unknown")

                if "suspension" in injury_type.lower() or "suspension" in reason.lower():
                    suspensions.append(f"{player_name} ({reason})")
                else:
                    injuries.append(f"{player_name} ({reason})")

            parts = []
            if injuries:
                parts.append(f"Injuries: {', '.join(injuries[:5])}")
            if suspensions:
                parts.append(f"Suspensions: {', '.join(suspensions[:5])}")

            return "; ".join(parts) if parts else None

        except (KeyError, TypeError, AttributeError) as e:
            logger.error("Error parsing injuries for '%s': %s", team_name, e)
            return None

    def collect_match_context(
        self,
        home_team: str,
        away_team: str,
        league: str,
    ) -> "MatchContext":
        """Collect all relevant context for a match prediction.

        Extends the base implementation to also fetch injury data.

        Args:
            home_team: Home team name.
            away_team: Away team name.
            league: League identifier.

        Returns:
            MatchContext with all available data.
        """
        from models.match import MatchContext

        # Collect all standard data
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
            for team in standings:
                if team.name.lower() == home_team.lower():
                    home_position = team.position
                    home_points = team.points
                elif team.name.lower() == away_team.lower():
                    away_position = team.position
                    away_points = team.points

        # Collect injury data (extends base implementation)
        home_injuries = self.get_injuries(home_team, league)
        away_injuries = self.get_injuries(away_team, league)

        injury_parts = []
        if home_injuries:
            injury_parts.append(f"{home_team}: {home_injuries}")
        if away_injuries:
            injury_parts.append(f"{away_team}: {away_injuries}")
        injury_news = "; ".join(injury_parts) if injury_parts else None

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
            injury_news=injury_news,
        )