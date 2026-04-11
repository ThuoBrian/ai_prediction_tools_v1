"""Prediction output models."""

from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class ConfidenceLevel(str, Enum):
    """Confidence level categories."""
    HIGH = "high"  # 80-100%
    MEDIUM = "medium"  # 60-79%
    LOW = "low"  # 40-59%
    VERY_LOW = "very_low"  # <40%

    @classmethod
    def from_score(cls, score: float) -> "ConfidenceLevel":
        """Convert numeric score to confidence level."""
        if score >= 0.80:
            return cls.HIGH
        elif score >= 0.60:
            return cls.MEDIUM
        elif score >= 0.40:
            return cls.LOW
        else:
            return cls.VERY_LOW


class MarketPrediction(BaseModel):
    """Prediction for a specific betting market."""

    prediction: str = Field(..., description="The predicted outcome")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score 0-1")
    confidence_level: ConfidenceLevel = Field(..., description="Confidence level category")
    reasoning: Optional[str] = Field(None, description="Brief reasoning for this prediction")

    class Config:
        json_schema_extra = {
            "example": {
                "prediction": "home_win",
                "confidence": 0.72,
                "confidence_level": "medium",
                "reasoning": "Strong home form with 4 wins in last 5",
            }
        }


class MatchResultPrediction(BaseModel):
    """Match result (1X2) prediction."""

    result: str = Field(..., description="home_win, draw, or away_win")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score 0-1")
    confidence_level: ConfidenceLevel = Field(..., description="Confidence level")

    # Probabilities for each outcome
    home_win_probability: Optional[float] = Field(None, description="Probability of home win")
    draw_probability: Optional[float] = Field(None, description="Probability of draw")
    away_win_probability: Optional[float] = Field(None, description="Probability of away win")


class Prediction(BaseModel):
    """Complete match prediction output."""

    # Match info
    home_team: str = Field(..., description="Home team name")
    away_team: str = Field(..., description="Away team name")
    league: str = Field(..., description="League or competition")

    # Main prediction
    match_result: MatchResultPrediction = Field(..., description="Match result prediction")

    # Market predictions
    markets: Dict[str, MarketPrediction] = Field(
        default_factory=dict,
        description="Additional market predictions"
    )

    # Overall analysis
    overall_confidence: float = Field(
        ..., ge=0.0, le=1.0,
        description="Overall prediction confidence"
    )
    overall_confidence_level: ConfidenceLevel = Field(
        ..., description="Overall confidence level"
    )

    # Reasoning
    reasoning: str = Field(..., description="Detailed reasoning for predictions")
    key_factors: List[str] = Field(
        default_factory=list,
        description="Key factors influencing prediction"
    )
    risks: List[str] = Field(
        default_factory=list,
        description="Risk factors and uncertainties"
    )

    # Data quality
    data_quality_score: float = Field(
        default=0.0, ge=0.0, le=1.0,
        description="Quality of data used for prediction"
    )
    data_warnings: List[str] = Field(
        default_factory=list,
        description="Warnings about data quality"
    )

    # Metadata
    prediction_timestamp: Optional[str] = Field(
        None, description="When the prediction was made"
    )
    model_version: str = Field(
        default="v1.0",
        description="Prediction model version"
    )

    class Config:
        json_schema_extra = {
            "example": {
                "home_team": "Arsenal",
                "away_team": "Chelsea",
                "league": "EPL",
                "match_result": {
                    "result": "home_win",
                    "confidence": 0.72,
                    "confidence_level": "medium",
                    "home_win_probability": 0.55,
                    "draw_probability": 0.25,
                    "away_win_probability": 0.20,
                },
                "markets": {
                    "btts": {
                        "prediction": "yes",
                        "confidence": 0.68,
                        "confidence_level": "medium",
                    },
                    "over_under_2_5": {
                        "prediction": "over",
                        "confidence": 0.65,
                        "confidence_level": "medium",
                    },
                },
                "overall_confidence": 0.70,
                "overall_confidence_level": "medium",
                "reasoning": "Arsenal's strong home form combined with Chelsea's recent defensive struggles...",
                "key_factors": [
                    "Arsenal 4 wins in last 5 home games",
                    "Chelsea conceded 8 goals in last 4 away games",
                ],
                "risks": [
                    "Chelsea's new signing could impact team dynamics",
                ],
            }
        }