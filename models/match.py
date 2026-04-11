"""Match data models."""

from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field
from models.team import Team, TeamForm


class Match(BaseModel):
    """Represents a football match."""

    home_team: str = Field(..., description="Home team name")
    away_team: str = Field(..., description="Away team name")
    league: str = Field(..., description="League or competition")
    match_date: Optional[datetime] = Field(None, description="Match date/time")
    venue: Optional[str] = Field(None, description="Stadium/venue name")

    # Match result (for historical matches)
    home_score: Optional[int] = Field(None, description="Home team goals")
    away_score: Optional[int] = Field(None, description="Away team goals")
    result: Optional[str] = Field(None, description="Match result: home_win, draw, away_win")

    class Config:
        json_schema_extra = {
            "example": {
                "home_team": "Arsenal",
                "away_team": "Chelsea",
                "league": "EPL",
                "match_date": "2024-03-15T15:00:00",
                "venue": "Emirates Stadium",
            }
        }


class Odds(BaseModel):
    """Betting odds for a match."""

    home_win: Optional[float] = Field(None, description="Odds for home win")
    draw: Optional[float] = Field(None, description="Odds for draw")
    away_win: Optional[float] = Field(None, description="Odds for away win")

    over_2_5: Optional[float] = Field(None, description="Odds for over 2.5 goals")
    under_2_5: Optional[float] = Field(None, description="Odds for under 2.5 goals")

    btts_yes: Optional[float] = Field(None, description="Odds for both teams to score - yes")
    btts_no: Optional[float] = Field(None, description="Odds for both teams to score - no")


class HeadToHead(BaseModel):
    """Head-to-head record between two teams."""

    total_matches: int = Field(default=0, description="Total matches played")
    home_wins: int = Field(default=0, description="Home team wins in H2H")
    draws: int = Field(default=0, description="Draws in H2H")
    away_wins: int = Field(default=0, description="Away team wins in H2H")

    home_goals_avg: float = Field(default=0.0, description="Average goals by home team")
    away_goals_avg: float = Field(default=0.0, description="Average goals by away team")

    recent_matches: List[Match] = Field(default_factory=list, description="Recent H2H matches")


class MatchContext(BaseModel):
    """Complete context for a match prediction."""

    match: Match = Field(..., description="Match details")
    home_form: Optional[TeamForm] = Field(None, description="Home team recent form")
    away_form: Optional[TeamForm] = Field(None, description="Away team recent form")
    head_to_head: Optional[HeadToHead] = Field(None, description="H2H record")

    # League standings
    home_position: Optional[int] = Field(None, description="Home team league position")
    away_position: Optional[int] = Field(None, description="Away team league position")
    home_points: Optional[int] = Field(None, description="Home team points")
    away_points: Optional[int] = Field(None, description="Away team points")

    # Additional context
    odds: Optional[Odds] = Field(None, description="Betting odds")
    injury_news: Optional[str] = Field(None, description="Injury/availability news")
    match_importance: str = Field(default="league", description="Match importance level")

    # Data quality
    data_completeness: float = Field(default=0.0, ge=0.0, le=1.0, description="Data completeness score")

    class Config:
        json_schema_extra = {
            "example": {
                "match": {
                    "home_team": "Arsenal",
                    "away_team": "Chelsea",
                    "league": "EPL",
                },
                "home_form": {
                    "team": "Arsenal",
                    "last_5_results": ["W", "W", "D", "W", "L"],
                    "goals_scored": 12,
                    "goals_conceded": 3,
                },
                "away_form": {
                    "team": "Chelsea",
                    "last_5_results": ["W", "L", "D", "W", "W"],
                    "goals_scored": 8,
                    "goals_conceded": 5,
                },
            }
        }