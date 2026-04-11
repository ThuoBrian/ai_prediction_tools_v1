#!/usr/bin/env python3
"""Football Prediction Agent - CLI Entry Point.

Usage:
    # Using Ollama (default, local, free)
    python main.py predict "Arsenal" "Chelsea" --league EPL

    # Using Claude (cloud, requires API key)
    python main.py predict "Arsenal" "Chelsea" --league EPL --provider anthropic

    # Other commands
    python main.py form "Liverpool" --league EPL
    python main.py leagues
    python main.py serve --port 8000
"""

import argparse
import sys
import os
from typing import List, Optional

# Add project root to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from rich.console import Console
from rich.table import Table

from agent import FootballPredictionAgent
from config import LEAGUES, MARKETS, MARKET_TYPES
from config.settings import get_settings
from collectors import get_collector
from utils.display import print_prediction, format_confidence_bar

console = Console()


def get_agent(provider: str = None, model: str = None) -> FootballPredictionAgent:
    """Create prediction agent with specified provider.

    Args:
        provider: "ollama" or "anthropic"
        model: Model name to use

    Returns:
        FootballPredictionAgent instance
    """
    try:
        settings = get_settings()
        collector = get_collector(settings)
        agent = FootballPredictionAgent(provider=provider, model=model, collector=collector)

        # Show provider info
        if provider == "ollama" or (provider is None and get_settings().llm_provider == "ollama"):
            if agent.check_ollama_connection():
                console.print(f"[dim]Using Ollama ({agent.model}) at {agent.ollama_url}[/]")
            else:
                console.print("[yellow]Warning: Ollama server not running at localhost:11434[/]")
                console.print("[dim]Install Ollama: https://ollama.ai[/]")
                console.print("[dim]Then run: ollama pull llama3.2[/]")
                sys.exit(1)
        else:
            console.print(f"[dim]Using Claude ({agent.model})[/]")

        return agent

    except ValueError as e:
        console.print(f"[red]Error: {e}[/]")
        console.print("\n[dim]Use --provider ollama for local inference (free)[/]")
        console.print("[dim]Or set ANTHROPIC_API_KEY for Claude[/]")
        sys.exit(1)


def cmd_predict(args: argparse.Namespace) -> None:
    """Execute predict command."""
    agent = get_agent(provider=args.provider, model=args.model)

    # Parse markets
    markets = None
    if args.markets:
        markets = [MARKET_TYPES.get(m, m) for m in args.markets.split(",")]

    console.print(f"\n[yellow]Analyzing {args.home} vs {args.away} ({args.league})...[/]\n")

    try:
        prediction = agent.predict(
            home_team=args.home,
            away_team=args.away,
            league=args.league,
            markets=markets,
        )
        print_prediction(prediction)

    except Exception as e:
        console.print(f"[red]Prediction failed: {e}[/]")
        sys.exit(1)


def cmd_form(args: argparse.Namespace) -> None:
    """Execute form command."""
    agent = get_agent(provider=args.provider, model=args.model)

    console.print(f"\n[yellow]Fetching form for {args.team} ({args.league})...[/]\n")

    try:
        form = agent.get_team_form(args.team, args.league)

        if form:
            console.print(f"[bold]{form.team}[/] - Recent Form\n")
            console.print(f"Last 5: {''.join(form.last_5_results) if form.last_5_results else 'N/A'}")
            console.print(f"Record: {form.wins}W - {form.draws}D - {form.losses}L")
            console.print(f"Goals: {form.goals_scored} scored, {form.goals_conceded} conceded")
            console.print(f"Clean Sheets: {form.clean_sheets}")
            console.print(f"Form Points: {form.form_points}/{len(form.matches) * 3 if form.matches else 15}")
        else:
            console.print(f"[yellow]No form data found for {args.team}[/]")

    except Exception as e:
        console.print(f"[red]Failed to fetch form: {e}[/]")
        sys.exit(1)


def cmd_leagues(args: argparse.Namespace) -> None:
    """Execute leagues command."""
    console.print("\n[bold]Supported Leagues:[/]\n")

    table = Table(show_header=True, header_style="bold")
    table.add_column("Code", style="cyan")
    table.add_column("League", style="white")
    table.add_column("Country", style="dim")

    for code, info in LEAGUES.items():
        table.add_row(code, info["name"], info["country"])

    console.print(table)
    console.print("\n[dim]Use league code with --league flag[/]\n")


def cmd_markets(args: argparse.Namespace) -> None:
    """Execute markets command."""
    console.print("\n[bold]Available Betting Markets:[/]\n")

    table = Table(show_header=True, header_style="bold")
    table.add_column("Code", style="cyan")
    table.add_column("Market", style="white")
    table.add_column("Description", style="dim")

    for code, info in MARKETS.items():
        table.add_row(code, info["name"], info["description"])

    console.print(table)
    console.print("\n[dim]Use market codes with --markets flag (comma-separated)[/]\n")


def cmd_models(args: argparse.Namespace) -> None:
    """List available models."""
    console.print("\n[bold]Available Models:[/]\n")

    # Ollama models
    console.print("[cyan]Ollama (local, free):[/]")
    console.print("  llama3.2    - Fast, efficient (recommended)")
    console.print("  llama3.1    - Larger, more capable")
    console.print("  mistral     - Good reasoning")
    console.print("  codellama   - Code-focused")
    console.print()
    console.print("[dim]Pull a model: ollama pull llama3.2[/]")
    console.print()

    # Claude models
    console.print("[cyan]Anthropic Claude (cloud, requires API key):[/]")
    console.print("  claude-sonnet-4-6  - Fast, efficient")
    console.print("  claude-opus-4-6    - Most capable")
    console.print()
    console.print("[dim]Set ANTHROPIC_API_KEY in .env to use Claude[/]")


def cmd_serve(args: argparse.Namespace) -> None:
    """Start API server."""
    import uvicorn
    from web.app import app

    console.print(f"\n[green]Starting API server on port {args.port}...[/]\n")
    console.print(f"API docs: [cyan]http://localhost:{args.port}/docs[/]\n")

    uvicorn.run(app, host=args.host, port=args.port)


def cmd_interactive(args: argparse.Namespace) -> None:
    """Start interactive mode."""
    console.print("\n[bold]Football Prediction Agent - Interactive Mode[/]")
    console.print("Type 'help' for commands, 'exit' to quit.\n")

    agent = get_agent(provider=args.provider)

    while True:
        try:
            user_input = console.input("[bold cyan]football>[/] ").strip()

            if not user_input:
                continue

            if user_input.lower() == "exit":
                console.print("\n[yellow]Goodbye![/]\n")
                break

            if user_input.lower() == "help":
                console.print("""
[bold]Available Commands:[/]
  predict <home> <away> --league <code>  Make a prediction
  form <team> --league <code>            Get team form
  leagues                                List supported leagues
  markets                                List betting markets
  exit                                   Exit interactive mode
""")
                continue

            # Parse and execute command
            parts = user_input.split()
            cmd = parts[0].lower()

            if cmd == "predict" and len(parts) >= 5:
                home = parts[1]
                away = parts[2]
                league_idx = parts.index("--league") if "--league" in parts else -1
                if league_idx > 0 and league_idx + 1 < len(parts):
                    league = parts[league_idx + 1]
                    prediction = agent.predict(home, away, league)
                    print_prediction(prediction)
                else:
                    console.print("[red]Usage: predict <home> <away> --league <code>[/]")
            elif cmd == "form" and len(parts) >= 4:
                team = parts[1]
                league_idx = parts.index("--league") if "--league" in parts else -1
                if league_idx > 0 and league_idx + 1 < len(parts):
                    league = parts[league_idx + 1]
                    form = agent.get_team_form(team, league)
                    if form:
                        console.print(f"[bold]{form.team}[/] - Last 5: {''.join(form.last_5_results)}")
                    else:
                        console.print(f"[yellow]No form data found[/]")
            elif cmd == "leagues":
                cmd_leagues(args)
            elif cmd == "markets":
                cmd_markets(args)
            else:
                console.print("[red]Unknown command. Type 'help' for available commands.[/]")

        except KeyboardInterrupt:
            console.print("\n[yellow]Goodbye![/]\n")
            break
        except Exception as e:
            console.print(f"[red]Error: {e}[/]")


def main() -> None:
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Football Prediction Agent - AI-powered match predictions",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Predict using Ollama (default)
  python main.py predict "Arsenal" "Chelsea" --league EPL

  # Predict using Claude
  python main.py predict "Arsenal" "Chelsea" --league EPL --provider anthropic

  # Start API server
  python main.py serve --port 8000
        """,
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Predict command
    predict_parser = subparsers.add_parser("predict", help="Predict match outcome")
    predict_parser.add_argument("home", help="Home team name")
    predict_parser.add_argument("away", help="Away team name")
    predict_parser.add_argument(
        "--league", "-l", required=True, help="League code (e.g., EPL, LA_LIGA)"
    )
    predict_parser.add_argument(
        "--markets", "-m", help="Additional markets (comma-separated: btts,over_under)"
    )
    predict_parser.add_argument(
        "--provider", "-p", choices=["ollama", "anthropic"],
        help="LLM provider (default: ollama)"
    )
    predict_parser.add_argument(
        "--model", help="Model name (e.g., llama3.2, claude-sonnet-4-6)"
    )

    # Form command
    form_parser = subparsers.add_parser("form", help="Get team form")
    form_parser.add_argument("team", help="Team name")
    form_parser.add_argument("--league", "-l", required=True, help="League code")
    form_parser.add_argument("--last", type=int, default=5, help="Number of recent matches")
    form_parser.add_argument("--provider", "-p", choices=["ollama", "anthropic"])
    form_parser.add_argument("--model", help="Model name")

    # Leagues command
    subparsers.add_parser("leagues", help="List supported leagues")

    # Markets command
    subparsers.add_parser("markets", help="List betting markets")

    # Models command
    subparsers.add_parser("models", help="List available LLM models")

    # Serve command
    serve_parser = subparsers.add_parser("serve", help="Start API server")
    serve_parser.add_argument("--port", "-p", type=int, default=8000, help="Server port")
    serve_parser.add_argument("--host", default="0.0.0.0", help="Server host")

    # Interactive command
    interactive_parser = subparsers.add_parser("interactive", help="Start interactive mode")
    interactive_parser.add_argument("--provider", "-p", choices=["ollama", "anthropic"])
    interactive_parser.add_argument("--model", help="Model name")

    args = parser.parse_args()

    # Route to command handler
    commands = {
        "predict": cmd_predict,
        "form": cmd_form,
        "leagues": cmd_leagues,
        "markets": cmd_markets,
        "models": cmd_models,
        "serve": cmd_serve,
        "interactive": cmd_interactive,
    }

    if args.command is None:
        parser.print_help()
        sys.exit(0)

    handler = commands.get(args.command)
    if handler:
        handler(args)
    else:
        console.print(f"[red]Unknown command: {args.command}[/]")
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()