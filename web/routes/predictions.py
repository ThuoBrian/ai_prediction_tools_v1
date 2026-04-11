"""Prediction API routes."""

from typing import List, Optional, Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from agent import FootballPredictionAgent
from config import LEAGUES, MARKETS, MARKET_TYPES
from config.settings import get_settings
from collectors import get_collector
from utils.display import format_prediction_output

router = APIRouter()

# Initialize agents (lazy loaded per provider)
_agents = {}


def get_agent(provider: str = None, model: str = None) -> FootballPredictionAgent:
    """Get or create prediction agent for the specified provider."""
    key = f"{provider or 'default'}_{model or 'default'}"
    if key not in _agents:
        try:
            settings = get_settings()
            collector = get_collector(settings)
            _agents[key] = FootballPredictionAgent(provider=provider, model=model, collector=collector)
        except ValueError as e:
            raise HTTPException(status_code=500, detail=str(e))
    return _agents[key]


class PredictRequest(BaseModel):
    """Request model for prediction."""

    home_team: str = Field(..., description="Home team name")
    away_team: str = Field(..., description="Away team name")
    league: str = Field(..., description="League code (e.g., EPL, LA_LIGA)")
    markets: Optional[List[str]] = Field(
        default=None,
        description="Additional markets to predict (btts, over_under)",
    )
    provider: Optional[Literal["ollama", "anthropic"]] = Field(
        default=None,
        description="LLM provider: ollama (local, free) or anthropic (cloud)",
    )
    model: Optional[str] = Field(
        default=None,
        description="Model name (e.g., llama3.2, claude-sonnet-4-6)",
    )


class PredictResponse(BaseModel):
    """Response model for prediction."""

    home_team: str
    away_team: str
    league: str
    match_result: dict
    markets: dict
    overall_confidence: float
    overall_confidence_level: str
    reasoning: str
    key_factors: List[str]
    risks: List[str]
    data_quality_score: float
    data_warnings: List[str]
    prediction_timestamp: str


class LeagueInfo(BaseModel):
    """League information model."""

    code: str
    name: str
    country: str


class MarketInfo(BaseModel):
    """Market information model."""

    code: str
    name: str
    description: str
    options: List[str]


@router.post("/predict", response_model=PredictResponse)
async def predict_match(request: PredictRequest):
    """Generate prediction for a match.

    Args:
        request: Prediction request with teams and league

    Returns:
        Prediction with confidence scores and reasoning
    """
    # Validate league
    if request.league.upper() not in LEAGUES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid league code. Supported: {', '.join(LEAGUES.keys())}",
        )

    try:
        agent = get_agent(provider=request.provider, model=request.model)

        # Convert markets
        markets = None
        if request.markets:
            markets = [MARKET_TYPES.get(m, m) for m in request.markets]

        # Get prediction
        prediction = agent.predict(
            home_team=request.home_team,
            away_team=request.away_team,
            league=request.league,
            markets=markets,
        )

        return format_prediction_output(prediction)

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")


@router.post("/predict/batch")
async def predict_batch(requests: List[PredictRequest]):
    """Generate predictions for multiple matches."""
    results = []

    for request in requests:
        try:
            agent = get_agent(provider=request.provider, model=request.model)

            if request.league.upper() not in LEAGUES:
                results.append({"error": f"Invalid league: {request.league}"})
                continue

            markets = None
            if request.markets:
                markets = [MARKET_TYPES.get(m, m) for m in request.markets]

            prediction = agent.predict(
                home_team=request.home_team,
                away_team=request.away_team,
                league=request.league,
                markets=markets,
            )

            results.append(format_prediction_output(prediction))

        except Exception as e:
            results.append({"error": str(e)})

    return results


@router.get("/leagues")
async def get_leagues():
    """Get list of supported leagues."""
    return {
        "leagues": [
            LeagueInfo(code=code, name=info["name"], country=info["country"])
            for code, info in LEAGUES.items()
        ]
    }


@router.get("/markets")
async def get_markets():
    """Get list of available betting markets."""
    return {
        "markets": [
            MarketInfo(
                code=code,
                name=info["name"],
                description=info["description"],
                options=info["options"],
            )
            for code, info in MARKETS.items()
        ]
    }


@router.get("/providers")
async def get_providers():
    """Get available LLM providers and their status."""
    from config import get_settings

    settings = get_settings()
    providers = []

    # Check Ollama
    try:
        agent = FootballPredictionAgent(provider="ollama")
        ollama_available = agent.check_ollama_connection()
        ollama_models = agent.list_ollama_models() if ollama_available else []
        providers.append({
            "provider": "ollama",
            "model": settings.ollama_model,
            "available": ollama_available,
            "message": f"Ollama running. Available models: {ollama_models}" if ollama_available
                       else "Ollama not running. Start with: ollama serve",
        })
    except Exception as e:
        providers.append({
            "provider": "ollama",
            "model": settings.ollama_model,
            "available": False,
            "message": f"Ollama error: {str(e)}",
        })

    # Check Anthropic
    anthropic_available = bool(settings.anthropic_api_key)
    providers.append({
        "provider": "anthropic",
        "model": settings.claude_model,
        "available": anthropic_available,
        "message": "API key configured" if anthropic_available
                   else "Set ANTHROPIC_API_KEY to enable",
    })

    return {"providers": providers}


@router.get("/teams/{team}/form")
async def get_team_form(team: str, league: str):
    """Get recent form for a team."""
    try:
        agent = get_agent()
        form = agent.get_team_form(team, league)

        if form:
            return {
                "team": form.team,
                "last_5_results": form.last_5_results,
                "wins": form.wins,
                "draws": form.draws,
                "losses": form.losses,
                "goals_scored": form.goals_scored,
                "goals_conceded": form.goals_conceded,
                "clean_sheets": form.clean_sheets,
                "form_points": form.form_points,
                "form_percentage": form.form_percentage,
            }
        else:
            raise HTTPException(status_code=404, detail=f"No form data found for {team}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))