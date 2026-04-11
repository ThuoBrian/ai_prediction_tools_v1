"""Team data models."""

from typing import List, Optional
from pydantic import BaseModel, Field


class Team(BaseModel):
    """Represents a football team."""

    name: str = Field(..., description="Team name")
    country: Optional[str] = Field(None, description="Country")
    league: Optional[str] = Field(None, description="Current league")

    # League position
    position: Optional[int] = Field(None, description="Current league position")
    points: Optional[int] = Field(None, description="Current points")
    games_played: Optional[int] = Field(None, description="Games played")
    wins: Optional[int] = Field(None, description="Wins")
    draws: Optional[int] = Field(None, description="Draws")
    losses: Optional[int] = Field(None, description="Losses")

    # Goals
    goals_for: Optional[int] = Field(None, description="Goals scored")
    goals_against: Optional[int] = Field(None, description="Goals conceded")
    goal_difference: Optional[int] = Field(None, description="Goal difference")

    class Config:
        json_schema_extra = {
            "example": {
                "name": "Arsenal",
                "country": "England",
                "league": "EPL",
                "position": 1,
                "points": 78,
                "games_played": 32,
                "wins": 24,
                "draws": 6,
                "losses": 2,
                "goals_for": 75,
                "goals_against": 24,
                "goal_difference": 51,
            }
        }


class MatchResult(BaseModel):
    """Result of a single match in team's form."""

    opponent: str = Field(..., description="Opponent team")
    result: str = Field(..., description="Result: W, D, L")
    goals_for: int = Field(default=0, description="Goals scored")
    goals_against: int = Field(default=0, description="Goals conceded")
    home: bool = Field(True, description="Whether the match was at home")


class TeamForm(BaseModel):
    """Recent form of a team."""

    team: str = Field(..., description="Team name")
    matches: List[MatchResult] = Field(default_factory=list, description="Recent match results")

    # Form summary
    last_5_results: List[str] = Field(default_factory=list, description="Last 5 results as W/D/L")
    wins: int = Field(default=0, description="Wins in recent matches")
    draws: int = Field(default=0, description="Draws in recent matches")
    losses: int = Field(default=0, description="Losses in recent matches")

    # Goals
    goals_scored: int = Field(default=0, description="Goals scored in recent matches")
    goals_conceded: int = Field(default=0, description="Goals conceded in recent matches")
    clean_sheets: int = Field(default=0, description="Clean sheets in recent matches")

    # Home/Away splits
    home_wins: int = Field(default=0, description="Home wins")
    home_draws: int = Field(default=0, description="Home draws")
    home_losses: int = Field(default=0, description="Home losses")
    away_wins: int = Field(default=0, description="Away wins")
    away_draws: int = Field(default=0, description="Away draws")
    away_losses: int = Field(default=0, description="Away losses")

    @property
    def form_points(self) -> int:
        """Calculate form points (W=3, D=1, L=0)."""
        return (self.wins * 3) + self.draws

    @property
    def form_percentage(self) -> float:
        """Calculate form as percentage of possible points."""
        if not self.matches:
            return 0.0
        max_points = len(self.matches) * 3
        return (self.form_points / max_points) * 100 if max_points > 0 else 0.0

    class Config:
        json_schema_extra = {
            "example": {
                "team": "Arsenal",
                "last_5_results": ["W", "W", "D", "W", "L"],
                "wins": 3,
                "draws": 1,
                "losses": 1,
                "goals_scored": 12,
                "goals_conceded": 3,
                "clean_sheets": 2,
            }
        }