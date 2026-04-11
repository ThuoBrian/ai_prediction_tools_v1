"""Configuration settings for the football prediction agent."""

import os
from typing import Optional, Literal
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # LLM Provider: "ollama" (local/cloud) or "anthropic" (cloud)
    llm_provider: Literal["ollama", "anthropic"] = Field(
        default="ollama", alias="LLM_PROVIDER"
    )

    # Ollama settings (local or cloud)
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    ollama_model: str = Field(default="llama3.2", alias="OLLAMA_MODEL")
    ollama_api_key: Optional[str] = Field(default=None, alias="OLLAMA_API_KEY")  # For Ollama Cloud

    # Anthropic API (optional - for cloud inference)
    anthropic_api_key: Optional[str] = Field(default=None, alias="ANTHROPIC_API_KEY")
    claude_model: str = Field(default="claude-sonnet-4-6", alias="CLAUDE_MODEL")

    # Cache settings
    cache_ttl_hours: int = Field(default=6, alias="CACHE_TTL_HOURS")
    cache_max_size: int = Field(default=1000, alias="CACHE_MAX_SIZE")

    # Web scraping settings
    request_timeout: int = Field(default=30, alias="REQUEST_TIMEOUT")
    max_retries: int = Field(default=3, alias="MAX_RETRIES")

    # Data collector settings
    collector_type: Literal["api_football", "web"] = Field(
        default="api_football", alias="COLLECTOR_TYPE"
    )

    # API-Football settings
    football_api_key: Optional[str] = Field(default=None, alias="FOOTBALL_API_KEY")
    football_api_base_url: str = Field(
        default="https://v3.football.api-sports.io", alias="FOOTBALL_API_BASE_URL"
    )
    football_api_daily_limit: int = Field(default=100, alias="FOOTBALL_API_DAILY_LIMIT")
    football_api_rpm_limit: int = Field(default=10, alias="FOOTBALL_API_RPM_LIMIT")

    # API settings
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance.

    Returns:
        Settings: Application settings
    """
    return Settings()