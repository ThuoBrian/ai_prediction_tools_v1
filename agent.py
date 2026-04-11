"""Football Prediction Agent - Core prediction engine.

Supports both:
- Ollama (local, free) - default
- Anthropic Claude API (cloud, requires API key)
"""

import json
import re
from datetime import datetime
from typing import Dict, List, Optional

from config import get_settings, LEAGUES, MARKETS
from models.match import MatchContext
from models.prediction import Prediction, MarketPrediction, MatchResultPrediction, ConfidenceLevel
from models.team import TeamForm
from collectors.base import BaseCollector
from collectors import get_collector
from services.cache import CacheService
from services.confidence import ConfidenceScorer
from prompts import get_system_prompt, get_match_analysis_prompt, format_match_context


class FootballPredictionAgent:
    """LLM-powered football match prediction agent.

    Supports multiple LLM providers:
    - Ollama (local, default): Free, runs on your machine
    - Anthropic Claude (cloud): Requires API key

    Analyzes matches using:
    - Team form and statistics
    - Head-to-head records
    - League standings
    - Match context (home/away, importance)
    """

    def __init__(
        self,
        provider: Optional[str] = None,
        model: Optional[str] = None,
        api_key: Optional[str] = None,
        ollama_url: Optional[str] = None,
        collector: Optional[BaseCollector] = None,
    ):
        """Initialize the prediction agent.

        Args:
            provider: "ollama" or "anthropic" (defaults to settings)
            model: Model name to use
            api_key: Anthropic API key (only needed for Claude)
            ollama_url: Ollama server URL (default: http://localhost:11434)
            collector: Data collector to use
        """
        settings = get_settings()

        # Determine provider
        self.provider = provider or settings.llm_provider
        self.settings = settings

        # Initialize based on provider
        if self.provider == "ollama":
            self.ollama_url = ollama_url or settings.ollama_base_url
            self.model = model or settings.ollama_model
            self._init_ollama()
        else:
            # Anthropic
            self.api_key = api_key or settings.anthropic_api_key
            if not self.api_key:
                raise ValueError(
                    "ANTHROPIC_API_KEY required for Claude. "
                    "Set it in .env or use --provider ollama for local inference."
                )
            self.model = model or settings.claude_model
            self._init_anthropic()

        # Common components
        self.collector = collector or get_collector(self.settings)
        self.cache = CacheService()
        self.confidence_scorer = ConfidenceScorer()

    def _init_ollama(self) -> None:
        """Initialize Ollama client (OpenAI-compatible API)."""
        try:
            from openai import OpenAI
            # Use API key from settings (for Ollama Cloud) or default
            api_key = self.settings.ollama_api_key or "ollama"
            self.llm_client = OpenAI(
                base_url=f"{self.ollama_url}/v1",
                api_key=api_key,
            )
            self._use_ollama = True
        except ImportError:
            raise ImportError("Install openai: pip install openai")

    def _init_anthropic(self) -> None:
        """Initialize Anthropic client."""
        try:
            from anthropic import Anthropic
            self.llm_client = Anthropic(api_key=self.api_key)
            self._use_ollama = False
        except ImportError:
            raise ImportError("Install anthropic: pip install anthropic")

    def predict(
        self,
        home_team: str,
        away_team: str,
        league: str,
        markets: Optional[List[str]] = None,
    ) -> Prediction:
        """Generate comprehensive match prediction.

        Args:
            home_team: Home team name
            away_team: Away team name
            league: League identifier
            markets: Additional markets to predict (btts, over_under, etc.)

        Returns:
            Prediction object with all predictions and confidence scores
        """
        # Collect match context
        context = self.collector.collect_match_context(home_team, away_team, league)

        # Calculate confidence score
        confidence = self.confidence_scorer.calculate(context)
        context.data_completeness = confidence.factors.get("data_completeness", 0.5)

        # Generate LLM prediction
        llm_response = self._get_llm_prediction(context)

        # Parse LLM response
        prediction = self._parse_llm_response(llm_response, context, markets)

        # Add confidence and warnings
        prediction.overall_confidence = confidence.overall
        prediction.overall_confidence_level = confidence.level
        prediction.data_quality_score = confidence.factors.get("data_completeness", 0.0)
        prediction.data_warnings = confidence.warnings
        prediction.prediction_timestamp = datetime.now().isoformat()

        return prediction

    def _get_llm_prediction(self, context: MatchContext) -> str:
        """Get prediction from LLM.

        Args:
            context: Match context with all relevant data

        Returns:
            Raw LLM response string
        """
        # Format match context for prompt
        match_prompt = format_match_context(context)
        system_prompt = get_system_prompt()
        analysis_prompt = get_match_analysis_prompt(match_prompt)

        try:
            if self._use_ollama:
                return self._call_ollama(system_prompt, analysis_prompt)
            else:
                return self._call_anthropic(system_prompt, analysis_prompt)

        except Exception as e:
            raise RuntimeError(f"LLM prediction failed: {e}")

    def _call_ollama(self, system_prompt: str, user_prompt: str) -> str:
        """Call Ollama API (OpenAI-compatible).

        Args:
            system_prompt: System instructions
            user_prompt: User message

        Returns:
            Model response text
        """
        response = self.llm_client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.7,
            max_tokens=2048,
        )
        return response.choices[0].message.content

    def _call_anthropic(self, system_prompt: str, user_prompt: str) -> str:
        """Call Anthropic Claude API.

        Args:
            system_prompt: System instructions
            user_prompt: User message

        Returns:
            Model response text
        """
        response = self.llm_client.messages.create(
            model=self.model,
            max_tokens=2048,
            system=system_prompt,
            messages=[
                {"role": "user", "content": user_prompt}
            ],
        )
        return response.content[0].text

    def _parse_llm_response(
        self,
        response: str,
        context: MatchContext,
        markets: Optional[List[str]] = None,
    ) -> Prediction:
        """Parse LLM JSON response into Prediction object.

        Args:
            response: Raw LLM response
            context: Match context
            markets: Requested markets

        Returns:
            Prediction object
        """
        # Extract JSON from response — try full parse first, then regex fallback
        data = {}
        try:
            # Try parsing the entire response as JSON first
            data = json.loads(response.strip())
        except json.JSONDecodeError:
            # Fall back to extracting JSON from within the response
            json_match = re.search(r"\{[\s\S]*\}", response)
            if json_match:
                try:
                    data = json.loads(json_match.group())
                except json.JSONDecodeError:
                    data = {}

        # Parse match result
        result_data = data.get("match_result", {})

        # Extract and normalize probabilities so they always sum to ~1.0
        home_win_prob = result_data.get("home_win_probability", 0.33)
        draw_prob = result_data.get("draw_probability", 0.33)
        away_win_prob = result_data.get("away_win_probability", 0.33)

        prob_total = home_win_prob + draw_prob + away_win_prob
        if prob_total > 0 and abs(prob_total - 1.0) > 0.05:
            # Normalize to sum to 1.0
            home_win_prob = round(home_win_prob / prob_total, 4)
            draw_prob = round(draw_prob / prob_total, 4)
            away_win_prob = round(away_win_prob / prob_total, 4)

        match_result = MatchResultPrediction(
            result=result_data.get("result", "draw"),
            confidence=result_data.get("confidence", 0.5),
            confidence_level=ConfidenceLevel.from_score(
                result_data.get("confidence", 0.5)
            ),
            home_win_probability=home_win_prob,
            draw_probability=draw_prob,
            away_win_probability=away_win_prob,
        )

        # Parse additional markets
        market_predictions: Dict[str, MarketPrediction] = {}
        markets_data = data.get("markets", {})

        for market, market_data in markets_data.items():
            market_predictions[market] = MarketPrediction(
                prediction=market_data.get("prediction", ""),
                confidence=market_data.get("confidence", 0.5),
                confidence_level=ConfidenceLevel.from_score(
                    market_data.get("confidence", 0.5)
                ),
                reasoning=market_data.get("reasoning"),
            )

        # Create prediction object
        prediction = Prediction(
            home_team=context.match.home_team,
            away_team=context.match.away_team,
            league=context.match.league,
            match_result=match_result,
            markets=market_predictions,
            overall_confidence=0.5,  # Will be updated by confidence scorer
            overall_confidence_level=ConfidenceLevel.MEDIUM,
            reasoning=data.get("reasoning", "No reasoning provided"),
            key_factors=data.get("key_factors", []),
            risks=data.get("risks", []),
        )

        return prediction

    def get_team_form(self, team_name: str, league: str) -> Optional[TeamForm]:
        """Get recent form for a team.

        Args:
            team_name: Team name
            league: League identifier

        Returns:
            TeamForm or None
        """
        return self.collector.get_team_form(team_name, league)

    def get_supported_leagues(self) -> Dict[str, Dict[str, str]]:
        """Get list of supported leagues.

        Returns:
            Dictionary of league codes and names
        """
        return LEAGUES

    def get_available_markets(self) -> Dict[str, Dict[str, str]]:
        """Get list of available betting markets.

        Returns:
            Dictionary of market types and descriptions
        """
        return MARKETS

    def clear_cache(self) -> None:
        """Clear all cached data."""
        self.cache.clear()

    def check_ollama_connection(self) -> bool:
        """Check if Ollama server is running.

        Returns:
            True if Ollama is accessible
        """
        import requests
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def list_ollama_models(self) -> List[str]:
        """List available Ollama models.

        Returns:
            List of model names
        """
        import requests
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            if response.status_code == 200:
                data = response.json()
                return [m["name"] for m in data.get("models", [])]
        except:
            pass
        return []