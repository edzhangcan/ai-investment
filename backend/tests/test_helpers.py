"""
Pure-Stdlib Test Helpers (Zero pandas / numpy dependencies — PL-743.2)
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional


def generate_business_dates(end_date: str, periods: int) -> List[str]:
    """Return `periods` ascending YYYY-MM-DD weekday (Mon-Fri) dates ending on or before `end_date`."""
    cur = date.fromisoformat(end_date)
    while cur.weekday() >= 5:
        cur -= timedelta(days=1)
    out: List[str] = []
    while len(out) < periods:
        if cur.weekday() < 5:
            out.append(cur.strftime("%Y-%m-%d"))
        cur -= timedelta(days=1)
    out.reverse()
    return out


class _MiniSeries:
    def __init__(self, values: List[object]) -> None:
        self._values = values

    def dropna(self) -> "_MiniSeries":
        return _MiniSeries([v for v in self._values if v is not None])

    def tolist(self) -> List[object]:
        return list(self._values)


class MiniDataFrame:
    """Lightweight duck-typed DataFrame stand-in for PriceAlertEngine.compute_trend_temperature."""

    def __init__(self, data: Dict[str, List[object]]) -> None:
        self._data = data
        self.columns = list(data.keys())
        first_len = len(next(iter(data.values()), []))
        self.empty = first_len == 0

    def __getitem__(self, key: str) -> _MiniSeries:
        return _MiniSeries(self._data[key])


def series_from_columns(
    closes: Iterable[float],
    volumes: Optional[Iterable[float]] = None,
    dates: Optional[Iterable[str]] = None,
    highs: Optional[Iterable[float]] = None,
    lows: Optional[Iterable[float]] = None,
) -> List[Dict[str, object]]:
    """Build list[dict] OHLCV series directly from column iterables."""
    c_list = list(closes)
    v_list = list(volumes) if volumes is not None else [1_000_000.0] * len(c_list)
    d_list = list(dates) if dates is not None else [f"2026-01-{(i % 28) + 1:02d}" for i in range(len(c_list))]
    h_list = list(highs) if highs is not None else [None] * len(c_list)
    l_list = list(lows) if lows is not None else [None] * len(c_list)
    out: List[Dict[str, object]] = []
    for d, c, v, h, l in zip(d_list, c_list, v_list, h_list, l_list):
        row: Dict[str, object] = {"date": d, "close": float(c), "volume": float(v)}
        if h is not None:
            row["high"] = float(h)
        if l is not None:
            row["low"] = float(l)
        out.append(row)
    return out
