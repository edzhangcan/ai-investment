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

    # Scale-Out Phase 2: Cache & Event Bus Backend (PL-745.2)
    CACHE_BACKEND: str = "memory"  # "memory" | "redis"
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_KEY_PREFIX: str = "prismloop:"

    # Scale-Out Phase 2: Market-Hours Background Pre-Warmer (PL-745.1)
    ENABLE_MARKET_PREWARMER: bool = True
    PREWARMER_ACTIVE_INTERVAL_SEC: int = 45
    PREWARMER_OFFHOURS_INTERVAL_SEC: int = 300
    PREWARMER_MARKETS: list[str] = ["US"]

    # Scale-Out Phase 2: PostgreSQL Connection Pooling (PL-745.3)
    DB_POOL_SIZE: int = 10
    DB_MAX_OVERFLOW: int = 20
    DB_POOL_RECYCLE_SEC: int = 1800

    # Security & CORS Whitelist
    ALLOWED_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]


settings = Settings()
