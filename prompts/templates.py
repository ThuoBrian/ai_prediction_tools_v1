"""Prompt templates for match analysis."""

from typing import Optional
from models.match import MatchContext


def format_team_form(form_data: dict) -> str:
    """Format team form data for prompt.

    Args:
        form_data: Team form dictionary

    Returns:
        Formatted string
    """
    if not form_data:
        return "No form data available"

    team = form_data.get("team", "Unknown")
    last_5 = form_data.get("last_5_results", [])
    wins = form_data.get("wins", 0)
    draws = form_data.get("draws", 0)
    losses = form_data.get("losses", 0)
    goals_for = form_data.get("goals_scored", 0)
    goals_against = form_data.get("goals_conceded", 0)

    form_string = "".join(last_5) if last_5 else "N/A"

    return f"""Team: {team}
Last 5 Results: {form_string}
Record: {wins}W - {draws}D - {losses}L
Goals: {goals_for} scored, {goals_against} conceded"""


def format_h2h(h2h_data: dict) -> str:
    """Format head-to-head data for prompt.

    Args:
        h2h_data: H2H dictionary

    Returns:
        Formatted string
    """
    if not h2h_data or h2h_data.get("total_matches", 0) == 0:
        return "No head-to-head data available"

    total = h2h_data.get("total_matches", 0)
    home_wins = h2h_data.get("home_wins", 0)
    draws = h2h_data.get("draws", 0)
    away_wins = h2h_data.get("away_wins", 0)

    return f"""Total Meetings: {total}
Record: {home_wins} home wins, {draws} draws, {away_wins} away wins"""


def format_odds(odds_data: dict) -> str:
    """Format odds data for prompt.

    Args:
        odds_data: Odds dictionary

    Returns:
        Formatted string
    """
    if not odds_data:
        return "No odds data available"

    home = odds_data.get("home_win", "N/A")
    draw = odds_data.get("draw", "N/A")
    away = odds_data.get("away_win", "N/A")

    return f"""Home Win: {home}
Draw: {draw}
Away Win: {away}"""


def format_match_context(context: MatchContext) -> str:
    """Format match context for LLM prompt.

    Args:
        context: MatchContext object

    Returns:
        Formatted prompt string
    """
    # Match basic info
    match_info = f"""**Match:** {context.match.home_team} vs {context.match.away_team}
**League:** {context.match.league}
**Date:** {context.match.match_date or 'TBD'}
**Venue:** {context.match.venue or 'Unknown'}"""

    # Home team form
    home_form_str = "No form data available"
    if context.home_form:
        home_form_str = format_team_form({
            "team": context.home_form.team,
            "last_5_results": context.home_form.last_5_results,
            "wins": context.home_form.wins,
            "draws": context.home_form.draws,
            "losses": context.home_form.losses,
            "goals_scored": context.home_form.goals_scored,
            "goals_conceded": context.home_form.goals_conceded,
        })

    # Away team form
    away_form_str = "No form data available"
    if context.away_form:
        away_form_str = format_team_form({
            "team": context.away_form.team,
            "last_5_results": context.away_form.last_5_results,
            "wins": context.away_form.wins,
            "draws": context.away_form.draws,
            "losses": context.away_form.losses,
            "goals_scored": context.away_form.goals_scored,
            "goals_conceded": context.away_form.goals_conceded,
        })

    # Head-to-head
    h2h_str = "No head-to-head data available"
    if context.head_to_head:
        h2h_str = format_h2h({
            "total_matches": context.head_to_head.total_matches,
            "home_wins": context.head_to_head.home_wins,
            "draws": context.head_to_head.draws,
            "away_wins": context.head_to_head.away_wins,
        })

    # Standings
    standings_str = "No standings data available"
    if context.home_position and context.away_position:
        standings_str = f"""{context.match.home_team}: Position {context.home_position} ({context.home_points or 0} pts)
{context.match.away_team}: Position {context.away_position} ({context.away_points or 0} pts)"""

    # Odds
    odds_str = "No odds data available"
    if context.odds:
        odds_str = format_odds({
            "home_win": context.odds.home_win,
            "draw": context.odds.draw,
            "away_win": context.odds.away_win,
        })

    # Injury news
    injury_str = context.injury_news or "No injury news available"

    return f"""{match_info}

**{context.match.home_team} Recent Form:**
{home_form_str}

**{context.match.away_team} Recent Form:**
{away_form_str}

**Head-to-Head Record:**
{h2h_str}

**League Standings:**
{standings_str}

**Betting Odds:**
{odds_str}

**Injury/Availability News:**
{injury_str}

**Match Importance:** {context.match_importance}

**Data Quality Score:** {context.data_completeness:.0%}
"""