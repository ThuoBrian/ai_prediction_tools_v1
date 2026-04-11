"""CLI display utilities for prediction output."""

from typing import Dict
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

from models.prediction import Prediction, ConfidenceLevel


console = Console()


def format_confidence_bar(confidence: float, width: int = 20) -> str:
    """Format confidence as a visual bar.

    Args:
        confidence: Confidence score (0-1)
        width: Bar width in characters

    Returns:
        Formatted bar string
    """
    filled = int(confidence * width)
    empty = width - filled
    return "█" * filled + "░" * empty


def format_confidence_color(level: ConfidenceLevel) -> str:
    """Get color for confidence level.

    Args:
        level: Confidence level

    Returns:
        Color name for rich
    """
    colors = {
        ConfidenceLevel.HIGH: "green",
        ConfidenceLevel.MEDIUM: "yellow",
        ConfidenceLevel.LOW: "orange",
        ConfidenceLevel.VERY_LOW: "red",
    }
    return colors.get(level, "white")


def print_prediction(prediction: Prediction) -> None:
    """Print prediction to console with rich formatting.

    Args:
        prediction: Prediction object to display
    """
    # Match header
    console.print()
    console.print(
        Panel(
            f"[bold]{prediction.home_team}[/] vs [bold]{prediction.away_team}[/]",
            subtitle=f"[dim]{prediction.league}[/]",
            title="⚽ Match Prediction",
        )
    )

    # Main prediction table
    table = Table(title="Match Result", show_header=True, header_style="bold")
    table.add_column("Outcome", style="cyan")
    table.add_column("Prediction", style="bold green")
    table.add_column("Confidence", justify="center")
    table.add_column("Probability", justify="right")

    mr = prediction.match_result
    color = format_confidence_color(mr.confidence_level)

    table.add_row(
        "Match Result",
        mr.result.replace("_", " ").title(),
        f"[{color}]{format_confidence_bar(mr.confidence)}[/{color}] {mr.confidence:.0%}",
        f"Home: {mr.home_win_probability:.0%} | Draw: {mr.draw_probability:.0%} | Away: {mr.away_win_probability:.0%}",
    )

    console.print(table)

    # Market predictions
    if prediction.markets:
        markets_table = Table(title="Additional Markets", show_header=True, header_style="bold")
        markets_table.add_column("Market", style="cyan")
        markets_table.add_column("Prediction", style="bold")
        markets_table.add_column("Confidence", justify="center")

        for market_name, market_pred in prediction.markets.items():
            color = format_confidence_color(market_pred.confidence_level)
            markets_table.add_row(
                market_name.replace("_", " ").title(),
                market_pred.prediction.title(),
                f"[{color}]{format_confidence_bar(market_pred.confidence)}[/{color}] {market_pred.confidence:.0%}",
            )

        console.print(markets_table)

    # Overall confidence
    console.print()
    overall_color = format_confidence_color(prediction.overall_confidence_level)
    console.print(
        f"Overall Confidence: [{overall_color}]{prediction.overall_confidence:.0%}[/{overall_color}] "
        f"({prediction.overall_confidence_level.value.upper()})"
    )

    # Key factors
    if prediction.key_factors:
        console.print()
        console.print("[bold]Key Factors:[/]")
        for factor in prediction.key_factors:
            console.print(f"  • {factor}")

    # Risks
    if prediction.risks:
        console.print()
        console.print("[bold yellow]Risk Factors:[/]")
        for risk in prediction.risks:
            console.print(f"  ⚠ {risk}")

    # Data warnings
    if prediction.data_warnings:
        console.print()
        console.print("[bold orange]Data Quality Notes:[/]")
        for warning in prediction.data_warnings:
            console.print(f"  • {warning}")

    # Reasoning
    console.print()
    console.print(Panel(prediction.reasoning, title="Analysis", border_style="blue"))

    console.print()


def format_prediction_output(prediction: Prediction) -> Dict:
    """Format prediction as dictionary for API output.

    Args:
        prediction: Prediction object

    Returns:
        Dictionary representation
    """
    return {
        "home_team": prediction.home_team,
        "away_team": prediction.away_team,
        "league": prediction.league,
        "match_result": {
            "result": prediction.match_result.result,
            "confidence": prediction.match_result.confidence,
            "confidence_level": prediction.match_result.confidence_level.value,
            "probabilities": {
                "home_win": prediction.match_result.home_win_probability,
                "draw": prediction.match_result.draw_probability,
                "away_win": prediction.match_result.away_win_probability,
            },
        },
        "markets": {
            name: {
                "prediction": m.prediction,
                "confidence": m.confidence,
                "confidence_level": m.confidence_level.value,
                "reasoning": m.reasoning,
            }
            for name, m in prediction.markets.items()
        },
        "overall_confidence": prediction.overall_confidence,
        "overall_confidence_level": prediction.overall_confidence_level.value,
        "reasoning": prediction.reasoning,
        "key_factors": prediction.key_factors,
        "risks": prediction.risks,
        "data_quality_score": prediction.data_quality_score,
        "data_warnings": prediction.data_warnings,
        "prediction_timestamp": prediction.prediction_timestamp,
    }