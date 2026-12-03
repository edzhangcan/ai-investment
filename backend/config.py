"""
Configuration & Settings Management
Loads environment variables natively via pydantic-settings (zero python-dotenv dependency).
"""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = "AI-Assisted Investment & Multi-Agent Debate Platform"
    ENV: str = "development"
    DEBUG: bool = True
    SQL_ECHO: bool = False

    # API Keys & Third-Party Services
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    FRED_API_KEY: str = ""

    # Defaults & Cache Settings
    DEFAULT_CACHE_TTL_SECONDS: int = 300  # 5 minutes
    DEFAULT_WACC: float = 0.08  # 8% Discount rate for DCF
    DEFAULT_TERMINAL_GROWTH: float = 0.03  # 3% Terminal growth

    # Security & CORS Whitelist
    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


settings = Settings()
