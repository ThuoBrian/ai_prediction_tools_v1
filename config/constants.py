"""Constants for leagues, markets, and other configuration."""

from typing import Dict, List
from enum import Enum


class LeagueType(str, Enum):
    """Supported football leagues."""
    EPL = "EPL"  # English Premier League
    LA_LIGA = "LA_LIGA"  # Spanish La Liga
    BUNDESLIGA = "BUNDESLIGA"  # German Bundesliga
    SERIE_A = "SERIE_A"  # Italian Serie A
    LIGUE_1 = "LIGUE_1"  # French Ligue 1
    CHAMPIONS_LEAGUE = "CHAMPIONS_LEAGUE"  # UEFA Champions League
    EUROPA_LEAGUE = "EUROPA_LEAGUE"  # UEFA Europa League
    WORLD_CUP = "WORLD_CUP"  # FIFA World Cup
    EURO = "EURO"  # UEFA European Championship
    MLS = "MLS"  # Major League Soccer
    OTHER = "OTHER"  # Other leagues


class MarketType(str, Enum):
    """Betting market types."""
    MATCH_RESULT = "match_result"  # 1X2
    OVER_UNDER = "over_under"  # Over/Under goals
    BTTS = "btts"  # Both Teams To Score
    DOUBLE_CHANCE = "double_chance"  # 1X, X2, 12
    CORRECT_SCORE = "correct_score"  # Exact score


# League display names
LEAGUES: Dict[str, Dict[str, str]] = {
    "EPL": {"name": "English Premier League", "country": "England"},
    "LA_LIGA": {"name": "La Liga", "country": "Spain"},
    "BUNDESLIGA": {"name": "Bundesliga", "country": "Germany"},
    "SERIE_A": {"name": "Serie A", "country": "Italy"},
    "LIGUE_1": {"name": "Ligue 1", "country": "France"},
    "CHAMPIONS_LEAGUE": {"name": "UEFA Champions League", "country": "Europe"},
    "EUROPA_LEAGUE": {"name": "UEFA Europa League", "country": "Europe"},
    "WORLD_CUP": {"name": "FIFA World Cup", "country": "International"},
    "EURO": {"name": "UEFA European Championship", "country": "Europe"},
    "MLS": {"name": "Major League Soccer", "country": "USA"},
    "OTHER": {"name": "Other League", "country": "Unknown"},
}

# Betting markets with descriptions
MARKETS: Dict[str, Dict[str, str]] = {
    "match_result": {
        "name": "Match Result (1X2)",
        "description": "Predict home win, draw, or away win",
        "options": ["home_win", "draw", "away_win"],
    },
    "over_under": {
        "name": "Over/Under Goals",
        "description": "Predict total goals over or under a threshold",
        "options": ["over_2.5", "under_2.5", "over_3.5", "under_3.5"],
    },
    "btts": {
        "name": "Both Teams To Score",
        "description": "Predict if both teams will score",
        "options": ["yes", "no"],
    },
    "double_chance": {
        "name": "Double Chance",
        "description": "Two outcomes in one bet",
        "options": ["home_or_draw", "away_or_draw", "home_or_away"],
    },
    "correct_score": {
        "name": "Correct Score",
        "description": "Predict the exact final score",
        "options": ["variable"],
    },
}

# API-Football league IDs (v3)
API_FOOTBALL_LEAGUE_IDS: Dict[str, int] = {
    "EPL": 39,
    "LA_LIGA": 140,
    "BUNDESLIGA": 78,
    "SERIE_A": 135,
    "LIGUE_1": 61,
    "CHAMPIONS_LEAGUE": 2,
    "EUROPA_LEAGUE": 3,
    "MLS": 253,
}

# Market type aliases for user input
MARKET_TYPES: Dict[str, str] = {
    "1x2": "match_result",
    "result": "match_result",
    "ou": "over_under",
    "over": "over_under",
    "btts": "btts",
    "gg": "btts",
    "dc": "double_chance",
    "score": "correct_score",
}