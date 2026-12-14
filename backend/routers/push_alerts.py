"""
Push Alerts REST API Router (PL-738 3-Channel Action Architecture).
Manages Discord Webhook config (with per-channel switches and 15:50 EST EOD Kanban preferences),
and provides instant SSRF-guarded preview tests and manual dispatch endpoints.
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from pydantic import BaseModel
from typing import Optional
import ipaddress
import urllib.parse

from backend.config import settings
from backend.database import get_session
from backend.models.db_models import PushAlertConfigDB, get_utc_now
from backend.engines.push_notifier import PushNotifier, _serialize_config_payload

router = APIRouter(prefix="/api/push-alerts", tags=["Push Alert Config & Webhooks"])


def validate_webhook_url(url: str) -> str:
    """
    Validates outbound webhook URLs against SSRF (Server-Side Request Forgery).
    Rejects private, loopback, link-local, and cloud metadata IP addresses.
    """
    if not url or not isinstance(url, str):
        raise HTTPException(status_code=400, detail="Invalid webhook URL")

    cleaned_url = url.strip()
    parsed = urllib.parse.urlparse(cleaned_url)
    if parsed.scheme not in ("https", "http"):
        raise HTTPException(status_code=400, detail="Webhook URL must use HTTP or HTTPS scheme.")

    if parsed.scheme != "https" and not settings.DEBUG:
        raise HTTPException(status_code=400, detail="Webhook URL must use HTTPS.")

    hostname = (parsed.hostname or "").strip().lower()
    if not hostname:
        raise HTTPException(status_code=400, detail="Webhook URL missing valid hostname.")

    if hostname in ("localhost", "0.0.0.0", "::1", "127.0.0.1"):
        raise HTTPException(status_code=400, detail="Invalid webhook URL: Loopback addresses are not permitted.")

    if hostname.startswith("169.254."):
        raise HTTPException(status_code=400, detail="Invalid webhook URL: Cloud metadata IP addresses are not permitted.")

    try:
        ip = ipaddress.ip_address(hostname)
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
            raise HTTPException(status_code=400, detail="Invalid webhook URL: Private or reserved IP addresses are not permitted.")
    except ValueError:
        pass

    return cleaned_url


class PushAlertConfigRequest(BaseModel):
    discord_webhook_url: Optional[str] = None
    is_discord_enabled: bool = False
    enable_buy_alerts: Optional[bool] = None
    enable_exit_alerts: Optional[bool] = None
    enable_eod_kanban_alerts: Optional[bool] = None
    eod_kanban_mode: Optional[str] = None
    eod_kanban_market: Optional[str] = None
    enable_premarket_alerts: Optional[bool] = None
    premarket_mode: Optional[str] = None
    premarket_market: Optional[str] = None
    active_strategy_profile: Optional[str] = None


class PushAlertTestRequest(BaseModel):
    discord_webhook_url: str
    lang: str = "en"
    market: str = "US"
    strategy_profile: Optional[str] = None


class StrategyProfileUpdateRequest(BaseModel):
    strategy_profile: str


class PushAlertDispatchRequest(BaseModel):
    discord_webhook_url: Optional[str] = None
    alert_type: str
    lang: str = "en"
    market: str = "US"
    strategy_profile: Optional[str] = None
    is_test: bool = False


@router.get("/config")
def get_push_alert_config(session: Session = Depends(get_session)):
    """Fetches user's current push notification configuration."""
    config = session.exec(select(PushAlertConfigDB)).first()
    if not config:
        config = PushAlertConfigDB()
        session.add(config)
        session.commit()
        session.refresh(config)

    return _serialize_config_payload(config)


@router.post("/config")
def save_push_alert_config(req: PushAlertConfigRequest, session: Session = Depends(get_session)):
    """Saves or updates Discord Webhook & 3-Channel push notification preferences."""
    config = session.exec(select(PushAlertConfigDB)).first()
    if not config:
        config = PushAlertConfigDB()
        session.add(config)

    webhook_url = req.discord_webhook_url.strip() if req.discord_webhook_url else None
    if webhook_url:
        webhook_url = validate_webhook_url(webhook_url)

    config.discord_webhook_url = webhook_url
    config.is_discord_enabled = req.is_discord_enabled

    if req.enable_buy_alerts is not None:
        config.enable_buy_alerts = req.enable_buy_alerts
    if req.enable_exit_alerts is not None:
        config.enable_exit_alerts = req.enable_exit_alerts
    if req.enable_eod_kanban_alerts is not None:
        config.enable_eod_kanban_alerts = req.enable_eod_kanban_alerts
    if req.eod_kanban_mode is not None:
        mode = req.eod_kanban_mode.strip().upper()
        config.eod_kanban_mode = mode if mode in ("DAILY_1550", "CHANGE_ONLY") else "DAILY_1550"
    if req.eod_kanban_market is not None:
        mkt = req.eod_kanban_market.strip().upper()
        config.eod_kanban_market = mkt if mkt in ("US", "CA", "BOTH") else "US"
    if req.enable_premarket_alerts is not None:
        config.enable_premarket_alerts = req.enable_premarket_alerts
    if req.premarket_mode is not None:
        pm_mode = req.premarket_mode.strip().upper()
        config.premarket_mode = pm_mode if pm_mode in ("DAILY_0920", "HIGH_RISK_ONLY") else "DAILY_0920"
    if req.premarket_market is not None:
        pm_mkt = req.premarket_market.strip().upper()
        config.premarket_market = pm_mkt if pm_mkt in ("US", "CA", "BOTH") else "US"
    if req.active_strategy_profile is not None:
        prof = req.active_strategy_profile.strip().upper()
        config.active_strategy_profile = (
            prof if prof in ("PRISM_SHIELD_2X", "TOO_BUSY_3X_GROWTH", "CORE_1X_DEFENSIVE") else "PRISM_SHIELD_2X"
        )

    config.updated_at = get_utc_now()

    session.commit()
    session.refresh(config)

    return {
        "success": True,
        "message": "Push alert configuration saved successfully",
        "config": _serialize_config_payload(config),
    }


@router.patch("/strategy")
def update_push_alert_strategy_profile(
    req: StrategyProfileUpdateRequest,
    session: Session = Depends(get_session),
):
    """Synchronizes active strategy profile to DB so 09:20/15:50 ET alerts stay coherent."""
    prof = (req.strategy_profile or "").strip().upper()
    valid = ("PRISM_SHIELD_2X", "TOO_BUSY_3X_GROWTH", "CORE_1X_DEFENSIVE")
    if prof not in valid:
        raise HTTPException(status_code=422, detail=f"Invalid strategy_profile. Must be one of {valid}.")

    config = session.exec(select(PushAlertConfigDB)).first()
    if not config:
        config = PushAlertConfigDB()
        session.add(config)
    config.active_strategy_profile = prof
    config.updated_at = get_utc_now()
    session.commit()
    session.refresh(config)
    return {
        "success": True,
        "active_strategy_profile": config.active_strategy_profile,
        "config": _serialize_config_payload(config),
    }


@router.post("/test")
def test_push_alert_channel(req: PushAlertTestRequest):
    """Dispatches an instant connection test embed verifying Discord Webhook connectivity."""
    url = validate_webhook_url(req.discord_webhook_url)

    res = PushNotifier.test_discord_connection(url, lang=req.lang)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "Discord test failed"))

    return {
        "status": "ok",
        "success": True,
        "message": "Instant test notification sent to Discord server channel!",
        "details": res,
    }


@router.post("/test/bundled-buy")
def test_bundled_buy_alert(req: PushAlertTestRequest):
    """Channel 1 Test: Watchlist Right-Side Buy-In Preview Embed."""
    url = validate_webhook_url(req.discord_webhook_url)

    res = PushNotifier.send_bundled_buy_alert(url, lang=req.lang, is_test=True)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "Bundled buy alert dispatch failed"))

    return {"status": "ok", "success": True, "message": "Watchlist Right-Side Buy preview sent to Discord!", "details": res}


@router.post("/test/sell-danger")
def test_sell_danger_alert(req: PushAlertTestRequest):
    """Channel 2 Test: Holdings Exit, Stop-Loss & Profit Guard Preview Embed."""
    url = validate_webhook_url(req.discord_webhook_url)

    res = PushNotifier.send_sell_danger_alert(url, lang=req.lang, is_test=True)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "Holdings exit alert dispatch failed"))

    return {"status": "ok", "success": True, "message": "Holdings Exit & Profit Guard preview sent to Discord!", "details": res}


@router.post("/test/eod-kanban")
def test_eod_kanban_alert(req: PushAlertTestRequest, session: Session = Depends(get_session)):
    """Channel 3 Test: EOD Kanban 15:50 EST Signal Preview Embed."""
    url = validate_webhook_url(req.discord_webhook_url)
    config = session.exec(select(PushAlertConfigDB)).first()
    prof = req.strategy_profile or (getattr(config, "active_strategy_profile", None) if config else None) or "PRISM_SHIELD_2X"

    res = PushNotifier.send_eod_kanban_alert(url, market=req.market, lang=req.lang, is_test=True, strategy_profile=prof)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "EOD Kanban dispatch failed"))

    return {"status": "ok", "success": True, "message": "EOD Kanban 15:50 EST preview sent to Discord!", "details": res}


@router.post("/test/premarket")
def test_premarket_briefing_alert(req: PushAlertTestRequest, session: Session = Depends(get_session)):
    """Channel 4 Test: Pre-Market Kanban 09:20 EST Briefing Preview Embed."""
    url = validate_webhook_url(req.discord_webhook_url)
    config = session.exec(select(PushAlertConfigDB)).first()
    prof = req.strategy_profile or (getattr(config, "active_strategy_profile", None) if config else None) or "PRISM_SHIELD_2X"

    res = PushNotifier.send_premarket_briefing_alert(url, market=req.market, lang=req.lang, is_test=True, strategy_profile=prof)
    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "Pre-Market Kanban dispatch failed"))

    return {"status": "ok", "success": True, "message": "Pre-Market Kanban 09:20 EST preview sent to Discord!", "details": res}


@router.post("/dispatch")
def dispatch_push_alert(req: PushAlertDispatchRequest, session: Session = Depends(get_session)):
    """Dispatches a 4-channel Discord action alert (bundled_buy, sell_danger, eod_kanban, premarket_briefing)."""
    url = req.discord_webhook_url.strip() if req.discord_webhook_url else None
    config = session.exec(select(PushAlertConfigDB)).first()
    if not url and config and config.discord_webhook_url:
        url = config.discord_webhook_url.strip()

    if not url:
        raise HTTPException(status_code=400, detail="Invalid or missing Discord Webhook URL")

    url = validate_webhook_url(url)
    alert_type = req.alert_type.strip().lower()

    if alert_type in ("bundled_buy", "watchlist_buy"):
        res = PushNotifier.send_bundled_buy_alert(url, lang=req.lang, is_test=req.is_test)
    elif alert_type in ("sell_danger", "holding_exit"):
        res = PushNotifier.send_sell_danger_alert(url, lang=req.lang, is_test=req.is_test)
    elif alert_type == "eod_kanban":
        mkt = req.market or (config.eod_kanban_market if config else "US")
        prof = req.strategy_profile or (getattr(config, "active_strategy_profile", None) if config else None) or "PRISM_SHIELD_2X"
        res = PushNotifier.send_eod_kanban_alert(url, market=mkt, lang=req.lang, is_test=req.is_test, strategy_profile=prof)
    elif alert_type in ("premarket_briefing", "premarket_kanban"):
        mkt = req.market or (config.premarket_market if config else "US")
        prof = req.strategy_profile or (getattr(config, "active_strategy_profile", None) if config else None) or "PRISM_SHIELD_2X"
        res = PushNotifier.send_premarket_briefing_alert(url, market=mkt, lang=req.lang, is_test=req.is_test, strategy_profile=prof)
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported alert type: {req.alert_type}")

    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "Dispatch alert failed"))

    return {
        "status": "ok",
        "success": True,
        "message": f"Push alert ({alert_type}) processed successfully!",
        "details": res,
    }
