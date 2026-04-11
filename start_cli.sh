#!/bin/bash

# Football Prediction Agent - CLI Startup Script
# Usage: ./start_cli.sh [command] [args]
#
# Examples:
#   ./start_cli.sh predict "Arsenal" "Chelsea" --league EPL
#   ./start_cli.sh leagues
#   ./start_cli.sh serve --port 8000
#   ./start_cli.sh interactive

set -e

# Get the directory where this script is located
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# Print banner
echo -e "${CYAN}"
echo "╔═══════════════════════════════════════════════════════╗"
echo "║       Football Prediction Agent - AI Powered          ║"
echo "║                 Local LLM (Ollama)                    ║"
echo "╚═══════════════════════════════════════════════════════╝"
echo -e "${NC}"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo -e "${YELLOW}Virtual environment not found. Creating one...${NC}"
    python3 -m venv venv
    echo -e "${GREEN}Installing dependencies...${NC}"
    source venv/bin/activate
    pip install -q --upgrade pip
    pip install -q -r requirements.txt
    echo -e "${GREEN}Dependencies installed.${NC}"
else
    source venv/bin/activate
fi

# Check if .env exists
if [ ! -f ".env" ]; then
    echo -e "${YELLOW}No .env file found. Creating from template...${NC}"
    cp .env.example .env
    echo -e "${GREEN}Created .env file. Using Ollama by default.${NC}"
fi

# Check Ollama connection (only for predict commands)
if [[ "$1" == "predict" ]] || [[ "$1" == "interactive" ]] || [[ "$1" == "" ]]; then
    echo -e "${CYAN}Checking Ollama connection...${NC}"
    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo -e "${GREEN}✓ Ollama is running${NC}"
    else
        echo -e "${YELLOW}⚠ Ollama not detected at localhost:11434${NC}"
        echo -e "${YELLOW}Start Ollama in another terminal: ollama serve${NC}"
        echo -e "${YELLOW}Or install from: https://ollama.ai${NC}"
        echo ""
        read -p "Continue anyway? (y/n) " -n 1 -r
        echo
        if [[ ! $REPLY =~ ^[Yy]$ ]]; then
            exit 1
        fi
    fi
fi

# Run the CLI
echo ""
if [ $# -eq 0 ]; then
    # No arguments - show help
    echo -e "${CYAN}No command specified. Showing help:${NC}"
    python main.py --help
    echo ""
    echo -e "${YELLOW}Quick commands:${NC}"
    echo -e "  ${GREEN}./start_cli.sh predict \"Arsenal\" \"Chelsea\" --league EPL${NC}"
    echo -e "  ${GREEN}./start_cli.sh leagues${NC}"
    echo -e "  ${GREEN}./start_cli.sh interactive${NC}"
    echo -e "  ${GREEN}./start_cli.sh serve${NC}"
else
    # Run with provided arguments
    python main.py "$@"
fi

# Deactivate virtual environment
deactivate 2>/dev/null || true