"""
==============================================================================
Dual-Dialect SQLModel Database Layer (SQLite WAL + PostgreSQL Pooling — PL-745.3)
==============================================================================
Supports:
  1. Local SQLite WAL mode (`journal_mode=WAL`, `busy_timeout=60000`, `synchronous=NORMAL`)
     via `check_same_thread=False` (registered strictly on SQLite engines).
  2. Cloud PostgreSQL (`DATABASE_URL=postgresql+psycopg://...`) with QueuePool
     (`pool_pre_ping=True`, `pool_size`, `max_overflow`, `pool_recycle`).
  3. Dialect-agnostic idempotent schema migrations via `sqlalchemy.inspect`.
==============================================================================
"""

from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)
from typing import Any, Dict, Optional
from sqlmodel import SQLModel, create_engine, Session
from sqlalchemy import event, inspect, text
from backend.config import settings
from backend.core.resilience import register_diagnostics_provider

# Step 1: Define SQLite File Path and Database URL
DB_FILE = os.getenv("DB_FILE") or os.path.join(os.path.dirname(__file__), "investment_platform.db")
DATABASE_URL = os.getenv("DATABASE_URL") or f"sqlite:///{DB_FILE}"


def _set_sqlite_pragma(dbapi_connection: Any, connection_record: Any) -> None:
    """Enforce WAL mode, 60s busy timeout, and NORMAL synchronous mode on SQLite connections."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA busy_timeout=60000")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.close()


def build_db_engine(database_url: str, sql_echo: bool = False):
    """
    Create a SQLModel/SQLAlchemy engine tailored to either SQLite or PostgreSQL.
    Never attaches SQLite-only connect_args or PRAGMA listeners to non-SQLite URLs.
    """
    url_lower = (database_url or "").strip().lower()
    if url_lower.startswith("sqlite"):
        eng = create_engine(
            database_url,
            echo=sql_echo,
            connect_args={"check_same_thread": False, "timeout": 30},
        )
        event.listen(eng, "connect", _set_sqlite_pragma)
        return eng

    return create_engine(
        database_url,
        echo=sql_echo,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_recycle=settings.DB_POOL_RECYCLE_SEC,
    )


def _normalize_column_ddl(table_name: str, col_name: str, col_type: str, dialect_name: str) -> str:
    """Translate SQLite-oriented column DDL snippets into dialect-safe DDL."""
    if dialect_name != "postgresql":
        return col_type
    upper = col_type.strip().upper()
    if upper == "REAL":
        return "DOUBLE PRECISION"
    if upper == "TIMESTAMP":
        return "TIMESTAMP WITH TIME ZONE"
    if upper.startswith("INTEGER DEFAULT 1") and (col_name.startswith("enable_") or table_name == "push_alert_configs"):
        return "BOOLEAN DEFAULT TRUE"
    if upper.startswith("INTEGER DEFAULT 0") and (col_name.startswith("enable_") or table_name == "push_alert_configs"):
        return "BOOLEAN DEFAULT FALSE"
    return col_type


engine = build_db_engine(DATABASE_URL, sql_echo=settings.SQL_ECHO)


def ensure_schema_migrations(target_engine: Optional[Any] = None) -> None:
    """
    Dialect-agnostic idempotent schema migration runner.
    Uses `sqlalchemy.inspect` to inspect existing columns and safely appends
    missing columns via ALTER TABLE without destroying data.
    """
    eng = target_engine or engine
    dialect_name = eng.dialect.name
    migrations = [
        ("user_watchlists", "target_sell_price", "REAL"),
        ("user_watchlists", "bucket", "TEXT DEFAULT 'WATCHLIST'"),
        ("user_watchlists", "buy_in_price", "REAL"),
        ("user_watchlists", "buy_in_date", "TEXT"),
        ("user_watchlists", "shares_held", "REAL"),
        ("user_watchlists", "last_sell_price", "REAL"),
        ("user_watchlists", "last_sell_date", "TEXT"),
        ("user_watchlists", "realized_pnl_pct", "REAL"),
        ("user_watchlists", "updated_at", "TIMESTAMP"),
        ("recommendation_snapshots", "country", "TEXT DEFAULT 'US'"),
        ("debate_transcripts", "bull_rebuttal", "TEXT"),
        ("debate_transcripts", "bear_rebuttal", "TEXT"),
        ("debate_transcripts", "falsification_price_level", "REAL"),
        ("debate_transcripts", "falsification_trigger_condition", "TEXT"),
        ("debate_transcripts", "source_mode", "TEXT DEFAULT 'LIVE'"),
        ("push_alert_configs", "enable_buy_alerts", "INTEGER DEFAULT 1"),
        ("push_alert_configs", "enable_exit_alerts", "INTEGER DEFAULT 1"),
        ("push_alert_configs", "enable_eod_kanban_alerts", "INTEGER DEFAULT 1"),
        ("push_alert_configs", "eod_kanban_mode", "TEXT DEFAULT 'DAILY_1550'"),
        ("push_alert_configs", "eod_kanban_market", "TEXT DEFAULT 'US'"),
        ("push_alert_configs", "last_eod_regime_hash", "TEXT"),
        ("push_alert_configs", "enable_premarket_alerts", "INTEGER DEFAULT 1"),
        ("push_alert_configs", "premarket_mode", "TEXT DEFAULT 'DAILY_0920'"),
        ("push_alert_configs", "premarket_market", "TEXT DEFAULT 'US'"),
        ("push_alert_configs", "last_premarket_dispatch_date", "TEXT"),
        ("push_alert_configs", "active_strategy_profile", "TEXT DEFAULT 'PRISM_SHIELD_2X'"),
        ("pre_market_snapshots", "scored_at", "TIMESTAMP"),
        ("trade_execution_logs", "commission_cad", "REAL DEFAULT 0.0"),
        ("trade_execution_logs", "strategy_profile", "TEXT DEFAULT 'PRISM_SHIELD_2X'"),
        ("trade_execution_logs", "followed_model", "INTEGER DEFAULT 1"),
        ("trade_execution_logs", "override_reason", "TEXT"),
        ("stock_pick_snapshots", "ndx_correlation_1y", "REAL"),
        ("stock_pick_snapshots", "diversifier_tag", "TEXT DEFAULT 'MODERATE_CORR'"),
        ("stock_pick_snapshots", "alpha_vs_qqq_30d_pct", "REAL"),
        ("stock_pick_snapshots", "alpha_vs_spy_30d_pct", "REAL"),
        ("stock_pick_snapshots", "alpha_vs_qqq_90d_pct", "REAL"),
        ("stock_pick_snapshots", "alpha_vs_spy_90d_pct", "REAL"),
        ("stock_pick_snapshots", "alpha_vs_qqq_180d_pct", "REAL"),
        ("stock_pick_snapshots", "alpha_vs_spy_180d_pct", "REAL"),
    ]
    with eng.begin() as conn:
        inspector = inspect(conn)
        table_cols_cache: Dict[str, set[str]] = {}
        for table_name, col_name, col_type in migrations:
            try:
                if table_name not in table_cols_cache:
                    if not inspector.has_table(table_name):
                        table_cols_cache[table_name] = set()
                    else:
                        table_cols_cache[table_name] = {c["name"] for c in inspector.get_columns(table_name)}
                existing_cols = table_cols_cache[table_name]
                if existing_cols and col_name not in existing_cols:
                    ddl_type = _normalize_column_ddl(table_name, col_name, col_type, dialect_name)
                    conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {ddl_type}"))
                    existing_cols.add(col_name)
            except Exception as mig_exc:
                logger.warning("Schema migration skipped for %s.%s: %s", table_name, col_name, mig_exc)
        try:
            conn.execute(text("UPDATE user_watchlists SET bucket = 'WATCHLIST' WHERE bucket IS NULL OR bucket = ''"))
            conn.execute(text("UPDATE user_watchlists SET updated_at = created_at WHERE updated_at IS NULL AND created_at IS NOT NULL"))
        except Exception as bf_exc:
            logger.warning("Data backfill skipped in ensure_schema_migrations: %s", bf_exc)


def init_db():
    """Creates database schema and tables if they do not exist, then runs idempotent migrations."""
    from backend.models import db_models  # Import registers SQLModel metadata
    SQLModel.metadata.create_all(engine)
    ensure_schema_migrations(engine)


def get_session():
    """FastAPI dependency yielding a SQLModel Session."""
    with Session(engine) as session:
        yield session


def get_db_diagnostics() -> Dict[str, Any]:
    """Return sanitized database dialect & pool telemetry (never exposes credentials/URLs)."""
    return {
        "dialect": engine.dialect.name,
        "pool_class": engine.pool.__class__.__name__,
        "pool_pre_ping": bool(getattr(engine.pool, "_pre_ping", False)),
    }


register_diagnostics_provider("database", get_db_diagnostics)
