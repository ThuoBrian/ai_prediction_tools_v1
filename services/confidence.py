"""Confidence scoring service for predictions."""

from typing import Dict, List, Optional
from pydantic import BaseModel
from models.match import MatchContext
from models.prediction import ConfidenceLevel


class ConfidenceScore(BaseModel):
    """Detailed confidence score breakdown."""

    overall: float
    level: ConfidenceLevel
    factors: Dict[str, float]
    warnings: List[str]


class ConfidenceScorer:
    """Multi-factor confidence scoring system.

    Factors:
    - Data completeness (25%): How complete is the available data
    - Form consistency (20%): How consistent is recent team form
    - H2H sample size (15%): How much head-to-head history exists
    - Market consensus (15%): Alignment with betting market odds
    - Injury clarity (10%): Clarity of injury/availability news
    - Match importance (15%): Match importance level
    """

    WEIGHTS = {
        "data_completeness": 0.25,
        "form_consistency": 0.20,
        "h2h_sample": 0.15,
        "market_consensus": 0.15,
        "injury_clarity": 0.10,
        "match_importance": 0.15,
    }

    def calculate(self, context: MatchContext) -> ConfidenceScore:
        """Calculate overall confidence score.

        Args:
            context: Match context with all relevant data

        Returns:
            ConfidenceScore with breakdown
        """
        factors = {
            "data_completeness": self._score_data_quality(context),
            "form_consistency": self._score_form_consistency(context),
            "h2h_sample": self._score_h2h_reliability(context),
            "market_consensus": self._score_market_alignment(context),
            "injury_clarity": self._score_injury_clarity(context),
            "match_importance": self._score_match_importance(context),
        }

        warnings = self._generate_warnings(context, factors)

        overall = sum(
            factors[factor] * self.WEIGHTS[factor] for factor in factors
        )

        return ConfidenceScore(
            overall=overall,
            level=ConfidenceLevel.from_score(overall),
            factors=factors,
            warnings=warnings,
        )

    def _score_data_quality(self, context: MatchContext) -> float:
        """Score based on data completeness."""
        factors = [
            context.home_form is not None,
            context.away_form is not None,
            context.head_to_head is not None
            and context.head_to_head.total_matches >= 3,
            context.home_position is not None,
            context.away_position is not None,
            context.odds is not None,
        ]
        return sum(factors) / len(factors)

    def _score_form_consistency(self, context: MatchContext) -> float:
        """Score based on how consistent recent form is."""
        if not context.home_form or not context.away_form:
            return 0.5

        home_form_pct = context.home_form.form_percentage
        away_form_pct = context.away_form.form_percentage

        home_clarity = self._calculate_form_clarity(home_form_pct)
        away_clarity = self._calculate_form_clarity(away_form_pct)

        return (home_clarity + away_clarity) / 2

    def _calculate_form_clarity(self, form_percentage: float) -> float:
        """Calculate form clarity from percentage."""
        distance_from_middle = abs(form_percentage - 50)
        return 0.5 + (distance_from_middle / 100)

    def _score_h2h_reliability(self, context: MatchContext) -> float:
        """Score based on H2H sample size."""
        if not context.head_to_head:
            return 0.3

        h2h_count = context.head_to_head.total_matches

        if h2h_count >= 10:
            return 1.0
        elif h2h_count >= 5:
            return 0.75
        elif h2h_count >= 3:
            return 0.5
        else:
            return 0.3

    def _score_market_alignment(self, context: MatchContext) -> float:
        """Score based on odds clarity and market consensus."""
        if not context.odds:
            return 0.5

        try:
            home_odds = context.odds.home_win or 2.0
            draw_odds = context.odds.draw or 3.0
            away_odds = context.odds.away_win or 2.0

            home_prob = 1 / home_odds
            draw_prob = 1 / draw_odds
            away_prob = 1 / away_odds

            margin = home_prob + draw_prob + away_prob

            if margin <= 1.10:
                return 1.0
            elif margin <= 1.15:
                return 0.85
            elif margin <= 1.20:
                return 0.70
            else:
                return 0.5

        except (TypeError, ZeroDivisionError):
            return 0.5

    def _score_injury_clarity(self, context: MatchContext) -> float:
        """Score based on injury news availability."""
        if context.injury_news is None:
            return 0.5
        return 0.9 if context.injury_news else 0.75

    def _score_match_importance(self, context: MatchContext) -> float:
        """Score based on match importance."""
        importance_factors = {
            "league": 1.0,
            "cup": 0.9,
            "friendly": 0.5,
            "derby": 1.0,
            "continental": 0.85,
            "international": 0.85,
        }
        return importance_factors.get(context.match_importance.lower(), 0.7)

    def _generate_warnings(
        self, context: MatchContext, factors: Dict[str, float]
    ) -> List[str]:
        """Generate warnings based on confidence factors."""
        warnings = []

        if factors["data_completeness"] < 0.5:
            warnings.append("Limited data available for prediction")

        if not context.home_form or len(context.home_form.matches) < 3:
            warnings.append(f"Limited form data for {context.match.home_team}")

        if not context.away_form or len(context.away_form.matches) < 3:
            warnings.append(f"Limited form data for {context.match.away_team}")

        if not context.head_to_head or context.head_to_head.total_matches < 3:
            warnings.append("Limited head-to-head history")

        if factors["injury_clarity"] < 0.6:
            warnings.append("Injury/availability status unclear")

        if context.match_importance.lower() == "friendly":
            warnings.append("Friendly match - results may be unpredictable")

        return warnings