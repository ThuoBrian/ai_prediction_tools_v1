# Football Prediction Agent — Implementation Roadmap

## Overview

This roadmap outlines prioritized improvements to the AI prediction tools project. The most critical gap is that **data collection returns placeholder/empty data**, meaning predictions are currently based solely on LLM parametric knowledge rather than real match data. Fixing this is the single highest-impact change.

---

## Phase 1: Real Data Collection (P0)

> Without real data, nothing else matters. All predictions are LLM hallucinations dressed up as data-driven analysis.

### 1.1 — Replace WebCollector with API-Football Collector

**File:** `collectors/api_football.py` (new)

- Sign up for [API-Football on RapidAPI](https://rapidapi.com/api-sports/api/api-football) (free tier: 100 requests/day)
- Add `FOOTBALL_API_KEY` and `COLLECTOR_TYPE` to `config/settings.py`
- Implement `ApiFootballCollector(BaseCollector)` with these endpoints:

| Method | API Endpoint | Maps To |
|--------|-------------|---------|
| `get_team_form()` | `GET /teams/statistics` | `TeamForm` with full stats |
| `get_head_to_head()` | `GET /fixtures/headtohead` | `HeadToHead` with recent meetings |
| `get_standings()` | `GET /league/standings` | `List[Team]` with positions and points |
| `get_odds()` | `GET /odds` | `Odds` from multiple bookmakers |
| `get_injuries()` | `GET /injuries` | `injury_news` field on `MatchContext` |
| `get_lineups()` | `GET /fixtures/lineups` | Expected lineups (new field) |

- Use `httpx` or `requests` with rate limiting (100 req/day on free tier)
- Parse API-Football JSON responses into existing Pydantic models
- Handle pagination and API error codes (429 rate limit, 403 auth)

### 1.2 — Make Collector Configurable via Factory

**File:** `collectors/factory.py` (new), `config/settings.py` (edit)

```python
# .env
COLLECTOR_TYPE=api_football        # api_football | web | flashscore
FOOTBALL_API_KEY=your_key_here
```

```python
# collectors/factory.py
def get_collector(settings) -> BaseCollector:
    if settings.collector_type == "api_football":
        return ApiFootballCollector(api_key=settings.football_api_key)
    elif settings.collector_type == "flashscore":
        return FlashScoreCollector()
    else:
        return WebCollector()
```

- Update `agent.py` to use factory instead of hardcoding `WebCollector()`
- Update `web/routes/predictions.py` agent initialization to use factory

### 1.3 — Validate & Normalize LLM Output Probabilities

**File:** `agent.py` — `_parse_llm_response()`

- Add probability normalization after parsing:

```python
home_win = result_data.get("home_win_probability", 0.33)
draw = result_data.get("draw_probability", 0.33)
away_win = result_data.get("away_win_probability", 0.33)

total = home_win + draw + away_win
if abs(total - 1.0) > 0.05:
    # Normalize to sum to 1.0
    home_win /= total
    draw /= total
    away_win /= total
```

- Add JSON parse fallback: if regex extraction fails, try the full response string
- Add logging for malformed LLM responses

### 1.4 — Add Free Fallback Collector (TheSportsDB)

**File:** `collectors/thesportsdb.py` (new)

- TheSportsDB offers a free tier (with Patreon supporter key for full access)
- Use as fallback when API-Football rate limit is hit
- Provides: match results, standings, event data
- Less detailed than API-Football but no daily request cap

### 1.5 — Implement Fallback Collector Chain

**File:** `collectors/fallback.py` (new)

```python
class FallbackCollector(BaseCollector):
    """Tries multiple collectors in order, returns first non-empty result."""

    def __init__(self, collectors: list[BaseCollector]):
        self.collectors = collectors

    def get_team_form(self, team_name, league, num_matches=5):
        for collector in self.collectors:
            result = collector.get_team_form(team_name, league, num_matches)
            if result and result.matches:  # non-empty real data
                return result
        return None
```

- Wire into factory as default: `FallbackCollector([ApiFootballCollector(...), TheSportsDBCollector(...), WebCollector()])`

---

## Phase 2: Prediction Quality (P1)

### 2.1 — Enrich LLM Prompt with Detailed Stats

**Files:** `prompts/templates.py`, `models/team.py`, `models/match.py`

Add to `TeamForm` model:
- `avg_goals_scored: Optional[float]` — goals per match average
- `avg_goals_conceded: Optional[float]` — goals conceded per match
- `win_streak: int = 0` — current consecutive wins
- `loss_streak: int = 0` — current consecutive losses
- `xg_for: Optional[float]` — expected goals (if API provides it)
- `xg_against: Optional[float]` — expected goals against

Add to `MatchContext` model:
- `home_venue_advantage: Optional[float]` — computed from home vs away win rates
- `injury_impact: Optional[str]` — summary of key absences

Update `format_match_context()` to include:
- Home/away split records (already in `TeamForm` but never passed to prompt)
- Per-match goal averages
- Current streaks (W3, L2, etc.)
- Form weighted by recency (most recent match counts more)
- xG data when available

### 2.2 — Collect Injury & Lineup Data

**File:** `collectors/api_football.py` (extend), `models/match.py` (extend)

- Add `injury_news` population in `collect_match_context()` via API-Football `/injuries` endpoint
- Add `expected_lineup` field to `MatchContext` (new model `Lineup` with player names and positions)
- Add `key_absences: List[str]` — list of important missing players
- Include in prompt: "Key Absences: [Player1 (position), Player2 (position)]"

### 2.3 — Fix Confidence Scoring Bugs

**File:** `services/confidence.py`

**Bug 1 — Form clarity heuristic is inverted:**
Current: teams with extreme form (100% or 0%) get highest "clarity" score.
This doesn't measure predictability — a team on a 5-game winning streak isn't necessarily easier to predict.

Fix — Replace with form stability:
```python
def _score_form_consistency(self, context: MatchContext) -> float:
    """Score based on how stable/predictable recent form is."""
    if not context.home_form or not context.away_form:
        return 0.5

    # More matches = more reliable form reading
    home_reliability = min(len(context.home_form.matches) / 5, 1.0)
    away_reliability = min(len(context.away_form.matches) / 5, 1.0)

    # Consistent results (all W or all L) = higher predictability
    home_consistency = self._result_consistency(context.home_form)
    away_consistency = self._result_consistency(context.away_form)

    return (home_reliability * home_consistency + away_reliability * away_consistency) / 2

def _result_consistency(self, form: TeamForm) -> float:
    """How consistent are results (all same = 1.0, mixed = lower)."""
    if not form.last_5_results:
        return 0.3
    from collections import Counter
    counts = Counter(form.last_5_results)
    dominant = counts.most_common(1)[0][1]
    return dominant / len(form.last_5_results)
```

**Bug 2 — Odds margin scoring logic:**
Current: tight bookmaker margin (close to 1.0) = higher confidence.
Reality: tight margin means an efficient market with less room for edge.

Fix — Invert the relationship or remove this factor:
```python
def _score_market_alignment(self, context: MatchContext) -> float:
    """Score based on odds availability and market clarity."""
    if not context.odds or not context.odds.home_win:
        return 0.3  # No odds = very low confidence in market signal

    # Having odds data at all is valuable
    score = 0.7

    # Clear favorite (odds differential > 0.5) adds confidence
    home_prob = 1 / (context.odds.home_win or 2.0)
    away_prob = 1 / (context.odds.away_win or 2.0)
    if abs(home_prob - away_prob) > 0.2:
        score += 0.15  # Clear favorite = more predictable

    return min(score, 1.0)
```

### 2.4 — Add Data Freshness to Confidence Scoring

**File:** `services/cache.py`, `services/confidence.py`

- Add `cached_at: Optional[datetime]` to cached items
- In confidence scorer, factor in data age:
  - Data < 1 hour old: full weight
  - Data 1-6 hours old: slight discount (0.9x)
  - Data 6-24 hours old: moderate discount (0.7x)
  - Data > 24 hours old: significant discount (0.4x)
- Add freshness warnings: "Data is X hours old — predictions may be less reliable"

---

## Phase 3: Statistical Models (P2)

### 3.1 — Poisson Goal Model

**File:** `models/statistical.py` (new)

- Calculate each team's attack strength and defense strength relative to league average
- Model goals as Poisson distributions: `P(goals=k) = (lambda^k * e^-lambda) / k!`
- Generate scoreline probability matrix (0-0 through 5-5)
- Derive 1X2 probabilities, BTTS, Over/Under from the matrix
- Use as a baseline that the LLM prediction is compared against

```python
class PoissonModel:
    def predict(self, home_attack: float, home_defense: float,
                away_attack: float, away_defense: float,
                league_avg_goals: float) -> MatchProbabilities:
        home_expected = home_attack * away_defense * league_avg_goals
        away_expected = away_attack * home_defense * league_avg_goals
        # Build scoreline matrix, derive probabilities
```

### 3.2 — Elo Rating System

**File:** `models/elo.py` (new)

- Initialize teams with 1500 Elo
- Update after each match result (W=1, D=0.5, L=0)
- K-factor of 20 for standard matches, 40 for early-season
- Use Elo difference to generate prior probabilities before LLM analysis
- Persist ratings in `cache/elo_ratings.json`

```python
class EloRatingSystem:
    def expected_score(self, rating_a: float, rating_b: float) -> float:
        return 1 / (1 + 10 ** ((rating_b - rating_a) / 400))

    def update_ratings(self, home_elo, away_elo, result, k=20):
        # Standard Elo update formula
```

### 3.3 — Statistical Baseline Integration

**File:** `agent.py` (extend)

- Run statistical models alongside LLM
- Compare LLM output to statistical baseline
- If LLM diverges significantly (>15% probability difference), flag in prediction:
  ```json
  {
    "statistical_baseline": {"home_win": 0.45, "draw": 0.28, "away_win": 0.27},
    "divergence_flag": "LLM predicts away_win (0.52) vs baseline (0.27) — significant divergence"
  }
  ```
- Add `statistical_baseline` field to `Prediction` model

### 3.4 — Chain-of-Thought Prompting

**File:** `prompts/system.py` (edit)

Replace the current direct-JSON prompt with a two-phase approach:

**Phase 1 — Analysis:**
```
First, provide your step-by-step analysis:
1. Assess home team form and key trends
2. Assess away team form and key trends
3. Evaluate head-to-head record
4. Consider home advantage and standings context
5. Factor in injuries and availability
6. Weigh betting odds as market signals
```

**Phase 2 — JSON Output:**
```
Based on your analysis above, provide your prediction in JSON format...
```

This can be done in a single prompt or two sequential LLM calls.

---

## Phase 4: Architecture & Reliability (P2)

### 4.1 — Add Request Rate Limiting & Circuit Breaker

**File:** `services/rate_limiter.py` (new), `services/circuit_breaker.py` (new)

- Token bucket rate limiter per API source
- Circuit breaker: if 3 consecutive failures, stop trying for 5 minutes
- Exponential backoff on 429 (rate limit) responses
- Track request counts against daily API limits

```python
class RateLimiter:
    def __init__(self, requests_per_day: int, requests_per_minute: int):
        self.daily_budget = requests_per_day
        self.daily_used = 0
        self.minute_bucket = TokenBucket(requests_per_minute)
```

### 4.2 — Async Data Fetching

**File:** All collectors (refactor)

- Replace `requests` with `httpx.AsyncClient` in all collectors
- Make collector methods `async def`
- Run all 5 data fetches (form, form, h2h, standings, odds) concurrently with `asyncio.gather()`
- Update FastAPI routes to `await` collector calls
- Dramatically reduces latency for batch predictions

### 4.3 — Pre-warm Cache on Startup

**File:** `web/app.py` (edit)

- On API server start, fetch standings for all configured leagues
- Cache them (24h TTL) so predictions don't wait for standings fetch
- Add startup event:

```python
@app.on_event("startup")
async def warm_cache():
    collector = get_collector(get_settings())
    for league_code in LEAGUES:
        try:
            collector.get_standings(league_code)
        except Exception:
            pass  # Non-blocking warmup
```

### 4.4 — Add Logging & Observability

**File:** `services/logging.py` (new)

- Structured logging for all API calls (source, endpoint, latency, status)
- Log prediction inputs and outputs for later analysis
- Track cache hit/miss rates
- Log LLM response parsing failures
- Use Python `logging` module with JSON formatter

---

## Phase 5: Model & Feature Enhancements (P3)

### 5.1 — Extend Data Models for Richer Analysis

**File:** `models/team.py` (edit)

Add fields to `TeamForm`:
```python
xg_for: Optional[float] = None          # Expected goals scored
xg_against: Optional[float] = None      # Expected goals conceded
avg_goals_scored: Optional[float] = None # Per-match average
avg_goals_conceded: Optional[float] = None
win_streak: int = 0                     # Current consecutive wins
loss_streak: int = 0                    # Current consecutive losses
form_weighted: Optional[float] = None    # Recency-weighted form score
```

**File:** `models/match.py` (edit)

Add to `Odds`:
```python
source: Optional[str] = None            # Which bookmaker
over_1_5: Optional[float] = None       # Additional over/under lines
over_3_5: Optional[float] = None
asian_handicap: Optional[float] = None
```

Add to `MatchContext`:
```python
home_venue_advantage: Optional[float] = None
injury_impact: Optional[str] = None
expected_lineup: Optional[str] = None
key_absences: List[str] = []
```

Add to `Prediction`:
```python
statistical_baseline: Optional[dict] = None  # Poisson/Elo baseline
divergence_flags: List[str] = []
```

### 5.2 — Match Importance Detection

**File:** `services/match_context.py` (new)

- Maintain a dictionary of known derby matchups per league
- Detect title clashes (both teams in top 3 after matchday 20+)
- Detect relegation battles (both teams in bottom 4 after matchday 20+)
- Detect cup finals/semi-finals from competition type
- Populate `match_importance` in `MatchContext` automatically

```python
DERBY_MATCHUPS = {
    "EPL": [
        ("Arsenal", "Tottenham"), ("Liverpool", "Everton"),
        ("Manchester United", "Manchester City"),
    ],
    "LA_LIGA": [
        ("Real Madrid", "Barcelona"), ("Atletico Madrid", "Real Madrid"),
    ],
    # ... more leagues
}
```

### 5.3 — Frontend Improvements

**File:** `web/static/index.html` (edit)

- Show data quality indicators per prediction (which data sources were available)
- Display confidence breakdown (form, H2H, odds, etc.) as a radar chart or bar chart
- Show statistical baseline alongside LLM prediction for comparison
- Add "prediction history" to track accuracy over time
- Add date picker for upcoming matches instead of free-text team names
- Show key absences / injury impact when available
- Add a "data freshness" indicator (last updated: X minutes ago)

---

## Implementation Order Summary

| Order | Task | Files | Est. Complexity |
|-------|------|-------|----------------|
| 1 | API-Football collector | `collectors/api_football.py` (new) | High |
| 2 | Collector factory + config | `collectors/factory.py`, `config/settings.py` | Medium |
| 3 | Normalize LLM probabilities | `agent.py` | Low |
| 4 | Free fallback collector | `collectors/thesportsdb.py` (new) | Medium |
| 5 | Fallback collector chain | `collectors/fallback.py` (new) | Low |
| 6 | Enrich prompt with detailed stats | `prompts/templates.py`, `models/team.py` | Medium |
| 7 | Injury & lineup collection | `collectors/api_football.py`, `models/match.py` | Medium |
| 8 | Fix confidence scoring bugs | `services/confidence.py` | Medium |
| 9 | Data freshness in confidence | `services/cache.py`, `services/confidence.py` | Medium |
| 10 | Poisson goal model | `models/statistical.py` (new) | High |
| 11 | Elo rating system | `models/elo.py` (new) | Medium |
| 12 | Statistical baseline integration | `agent.py`, `models/prediction.py` | Medium |
| 13 | Chain-of-thought prompting | `prompts/system.py` | Low |
| 14 | Rate limiting & circuit breaker | `services/rate_limiter.py`, `services/circuit_breaker.py` (new) | Medium |
| 15 | Async data fetching | All collectors (refactor) | High |
| 16 | Cache pre-warming | `web/app.py` | Low |
| 17 | Logging & observability | `services/logging.py` (new) | Medium |
| 18 | Extended data models | `models/team.py`, `models/match.py`, `models/prediction.py` | Medium |
| 19 | Match importance detection | `services/match_context.py` (new) | Medium |
| 20 | Frontend improvements | `web/static/index.html` | Medium |

---

## Key Dependencies to Add

```
# requirements.txt additions
httpx>=0.27.0          # Async HTTP client (replaces requests for async)
python-dateutil>=2.8   # Better date handling
numpy>=1.26            # For Poisson model and statistical calculations
scipy>=1.12            # For statistical distributions
```

---

## Configuration Changes

Add to `.env`:
```env
# Data Collection
COLLECTOR_TYPE=api_football
FOOTBALL_API_KEY=your_rapidapi_key_here
FOOTBALL_API_BASE_URL=https://api-football-v1.p.rapidapi.com/v3

# Fallback
THESPORTSDB_API_KEY=optional_patreon_key

# Rate Limiting
API_DAILY_LIMIT=100
API_REQUESTS_PER_MINUTE=30
```

Add to `config/settings.py`:
```python
collector_type: str = "api_football"
football_api_key: Optional[str] = None
football_api_base_url: str = "https://api-football-v1.p.rapidapi.com/v3"
thesportsdb_api_key: Optional[str] = None
api_daily_limit: int = 100
api_requests_per_minute: int = 30
```