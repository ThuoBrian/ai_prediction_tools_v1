#!/bin/bash

# Football Prediction Agent - API Server Startup Script
# Usage: ./start_api.sh [port]
#
# Examples:
#   ./start_api.sh        # Starts on port 8000
#   ./start_api.sh 3000   # Starts on port 3000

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

# Port from argument or default
PORT=${1:-8000}

# Print banner
echo -e "${CYAN}"
echo "╔═══════════════════════════════════════════════════════╗"
echo "║       Football Prediction Agent - REST API             ║"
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

# Check Ollama
echo -e "${CYAN}Checking Ollama connection...${NC}"
if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo -e "${GREEN}✓ Ollama is running${NC}"
else
    echo -e "${YELLOW}⚠ Ollama not detected. API will return errors for predictions.${NC}"
    echo -e "${YELLOW}Start Ollama: ollama serve${NC}"
fi

# Start the server
echo ""
echo -e "${GREEN}Starting API server on port ${PORT}...${NC}"
echo -e "${CYAN}API Documentation: ${NC}http://localhost:${PORT}/docs"
echo -e "${CYAN}Root Endpoint:     ${NC}http://localhost:${PORT}/"
echo ""
echo -e "${YELLOW}Press Ctrl+C to stop${NC}"
echo ""

python main.py serve --port $PORT

# Deactivate virtual environment
deactivate 2>/dev/null || true