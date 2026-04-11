# Football Prediction Agent

AI-powered football match predictions using LLMs and real match data.

## Quick Start

```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Set up your .env file
cp .env.example .env
# Edit .env — at minimum, set FOOTBALL_API_KEY

# 3. Get a free API-Football key (100 requests/day)
#    Sign up at: https://www.api-football.com/ or https://rapidapi.com/api-sports/api/api-football

# 4. For local LLM: install Ollama and pull a model
ollama pull llama3.2

# 5. Predict a match
python main.py predict "Arsenal" "Chelsea" --league EPL
```

## Configuration

All settings go in `.env`:

```env
# LLM provider: "ollama" (local, free) or "anthropic" (cloud)
LLM_PROVIDER=ollama
OLLAMA_MODEL=llama3.2

# Data source: "api_football" (real data) or "web" (placeholder)
COLLECTOR_TYPE=api_football

# Get your free key at https://www.api-football.com/
FOOTBALL_API_KEY=your_key_here

# Or use Anthropic Claude instead of Ollama:
# LLM_PROVIDER=anthropic
# ANTHROPIC_API_KEY=your_anthropic_key_here
```

## CLI Usage

```bash
# Predict a match
python main.py predict "Arsenal" "Chelsea" --league EPL

# Predict with betting markets
python main.py predict "Arsenal" "Chelsea" --league EPL --markets btts,over_under

# Predict using Claude
python main.py predict "Arsenal" "Chelsea" --league EPL --provider anthropic

# Get team form
python main.py form "Liverpool" --league EPL

# List supported leagues
python main.py leagues

# Start web API
python main.py serve --port 8000

# Interactive mode
python main.py interactive
```

## REST API

```bash
# Start the server
python main.py serve --port 8000

# Predict a match
curl -X POST http://localhost:8000/api/predict \
  -H "Content-Type: application/json" \
  -d '{"home_team": "Arsenal", "away_team": "Chelsea", "league": "EPL"}'

# API docs available at http://localhost:8000/docs
```

**Endpoints:**

| Method | Path | Description |
|--------|------|-------------|
| POST | `/api/predict` | Single match prediction |
| POST | `/api/predict/batch` | Multiple predictions |
| GET | `/api/leagues` | Supported leagues |
| GET | `/api/markets` | Betting markets |
| GET | `/api/providers` | LLM provider status |
| GET | `/api/teams/{team}/form` | Team form data |

## Supported Leagues

| Code | League |
|------|--------|
| `EPL` | English Premier League |
| `LA_LIGA` | La Liga |
| `BUNDESLIGA` | Bundesliga |
| `SERIE_A` | Serie A |
| `LIGUE_1` | Ligue 1 |
| `CHAMPIONS_LEAGUE` | Champions League |
| `EUROPA_LEAGUE` | Europa League |
| `MLS` | Major League Soccer |

## How It Works

1. **Collect data** — API-Football fetches real team form, head-to-head records, standings, odds, and injuries
2. **Score confidence** — Multi-factor model evaluates data quality, form consistency, H2H sample size, odds alignment
3. **LLM analysis** — Match context is sent to the LLM (Ollama or Claude) for reasoned prediction
4. **Output** — Structured prediction with probabilities, confidence scores, reasoning, and risk factors

## Project Structure

```
├── agent.py                 # Core prediction agent
├── main.py                  # CLI entry point
├── config/
│   ├── settings.py          # App settings (LLM, API keys, collector type)
│   └── constants.py         # League codes, market types, API IDs
├── collectors/
│   ├── api_football.py      # API-Football v3 collector (real data)
│   ├── fallback.py          # Tries multiple collectors in order
│   ├── factory.py           # Creates collector from config
│   ├── web_collector.py     # Web scraper (placeholder/fallback)
│   └── base.py              # Base collector interface
├── models/                  # Pydantic data models
├── services/
│   ├── cache.py             # Two-tier cache (memory + file)
│   └── confidence.py        # Confidence scoring engine
├── prompts/                 # LLM system prompts and templates
└── web/                     # FastAPI REST API
```

## License

MIT