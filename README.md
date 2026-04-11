# Football Prediction Agent

An AI-powered football (soccer) match prediction agent that uses LLMs to analyze data and provide reasoned predictions with confidence scores.

## Features

- **Match Result Predictions**: Home win, draw, away win with probabilities
- **Additional Markets**: BTTS (Both Teams To Score), Over/Under goals
- **Confidence Scoring**: Multi-factor confidence assessment
- **Web Data Collection**: Team form, head-to-head, standings, odds
- **CLI Interface**: Command-line tool for quick predictions
- **REST API**: FastAPI backend for integration
- **Local LLM Support**: Uses Ollama for free, private inference

## Requirements

- Python 3.10+
- [Ollama](https://ollama.ai) (for local LLM inference)

## Installation

```bash
# Clone the repository
git clone <repository-url>
cd ai_prediction_tools_v1

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install and run Ollama (for local inference)
# Visit https://ollama.ai to install
ollama pull llama3.2  # Download the model
```

## Configuration

Create a `.env` file (or use defaults):

```env
# Use Ollama (local, free) - DEFAULT
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2

# Or use Anthropic Claude (cloud, requires API key)
# LLM_PROVIDER=anthropic
# ANTHROPIC_API_KEY=your_api_key_here
# CLAUDE_MODEL=claude-sonnet-4-6
```

## Quick Start

```bash
# Make sure Ollama is running
ollama serve

# Predict a match (uses Ollama by default)
python main.py predict "Arsenal" "Chelsea" --league EPL

# With additional markets
python main.py predict "Arsenal" "Chelsea" --league EPL --markets btts,over_under

# Start API server
python main.py serve --port 8000
```

## Usage

### CLI Commands

```bash
# Predict match outcome
python main.py predict "Arsenal" "Chelsea" --league EPL

# Predict with Claude instead of Ollama
python main.py predict "Arsenal" "Chelsea" --league EPL --provider anthropic

# Get team form
python main.py form "Liverpool" --league EPL --last 10

# List supported leagues
python main.py leagues

# List betting markets
python main.py markets

# List available models
python main.py models

# Start interactive mode
python main.py interactive

# Start API server
python main.py serve --port 8000
```

### REST API

Start the API server:

```bash
python main.py serve --port 8000
```

API documentation: `http://localhost:8000/docs`

#### Endpoints

**POST /api/predict** - Single match prediction

```json
{
  "home_team": "Arsenal",
  "away_team": "Chelsea",
  "league": "EPL",
  "markets": ["btts", "over_under"]
}
```

**POST /api/predict/batch** - Multiple predictions

**GET /api/leagues** - Supported leagues

**GET /api/markets** - Available betting markets

**GET /api/teams/{team}/form** - Team form data

## Supported Leagues

| Code | League | Country |
|------|--------|---------|
| EPL | English Premier League | England |
| LA_LIGA | La Liga | Spain |
| BUNDESLIGA | Bundesliga | Germany |
| SERIE_A | Serie A | Italy |
| LIGUE_1 | Ligue 1 | France |
| CHAMPIONS_LEAGUE | UEFA Champions League | Europe |
| EUROPA_LEAGUE | UEFA Europa League | Europe |
| MLS | Major League Soccer | USA |

## Project Structure

```
ai_prediction_tools_v1/
├── main.py              # CLI entry point
├── agent.py             # Core prediction agent
├── config/              # Configuration management
│   ├── settings.py      # Settings (Ollama/Claude)
│   └── constants.py     # Leagues, markets
├── models/              # Data models
│   ├── match.py         # Match and context models
│   ├── team.py          # Team and form models
│   └── prediction.py    # Prediction output models
├── collectors/          # Data collection
│   ├── base.py          # Base collector interface
│   └── web_collector.py # Web scraping collector
├── services/            # Business services
│   ├── cache.py         # Caching service
│   └── confidence.py    # Confidence scoring
├── prompts/             # LLM prompts
│   ├── system.py        # System prompt
│   └── templates.py     # Prompt templates
├── web/                 # REST API
│   ├── app.py           # FastAPI app
│   └── routes/          # API routes
└── utils/               # Utilities
    └── display.py       # CLI display utilities
```

## How It Works

1. **Data Collection**: The agent collects data about teams:
   - Recent form (last 5-10 matches)
   - Head-to-head record
   - League standings
   - Betting odds

2. **LLM Analysis**: Data is formatted and sent to the LLM for analysis:
   - Evaluates team form consistency
   - Considers home/away advantage
   - Analyzes H2H history
   - Factors in standings context

3. **Confidence Scoring**: Multi-factor confidence assessment:
   - Data completeness (25%)
   - Form consistency (20%)
   - H2H sample size (15%)
   - Market consensus (15%)
   - Injury clarity (10%)
   - Match importance (15%)

4. **Output**: Structured prediction with:
   - Match result with probabilities
   - Additional market predictions
   - Confidence scores
   - Reasoning and key factors
   - Risk warnings

## Using Ollama vs Claude

### Ollama (Default, Free)

```bash
# Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# Pull a model
ollama pull llama3.2

# Run predictions (uses Ollama by default)
python main.py predict "Arsenal" "Chelsea" --league EPL
```

### Anthropic Claude (Cloud)

```bash
# Set API key
export ANTHROPIC_API_KEY=your_key_here
# Or add to .env file

# Run with Claude
python main.py predict "Arsenal" "Chelsea" --league EPL --provider anthropic
```

## Recommended Models

| Use Case | Ollama | Claude |
|----------|--------|--------|
| Quick predictions | llama3.2 | claude-sonnet-4-6 |
| Best quality | llama3.1:70b | claude-opus-4-6 |
| Fast | llama3.2 | claude-sonnet-4-6 |

## Development

```bash
# Run tests
pytest

# Format code
black .
isort .

# Type checking
mypy .
```

## License

MIT License - see LICENSE file for details.