"""Market Data Engine – live NSE/BSE prices via yfinance."""
import logging
from typing import Dict, List, Optional

import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Index symbol map — must be resolved BEFORE normalize_symbol()
# ---------------------------------------------------------------------------
INDEX_MAP: Dict[str, str] = {
    "NIFTY":       "^NSEI",
    "BANKNIFTY":   "^NSEBANK",
    "FINNIFTY":    "NIFTY_FIN_SERVICE.NS",
    "MIDCPNIFTY":  "^CNXMIDCAP",
    "NIFTYNXT50":  "^NSMIDCP100",
    "SENSEX":      "^BSESN",
}

# Nifty 50 constituent tickers (without exchange suffix)
NIFTY50_TICKERS: List[str] = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK",
    "HINDUNILVR", "ITC", "SBIN", "BHARTIARTL", "KOTAKBANK",
    "BAJFINANCE", "LT", "AXISBANK", "ASIANPAINT", "MARUTI",
    "WIPRO", "ULTRACEMCO", "HCLTECH", "TITAN", "SUNPHARMA",
    "POWERGRID", "NTPC", "TECHM", "ONGC", "JSWSTEEL",
    "INDUSINDBK", "TATACONSUM", "ADANIENT", "ADANIPORTS", "BAJAJFINSV",
    "BRITANNIA", "CIPLA", "COALINDIA", "DIVISLAB", "DRREDDY",
    "EICHERMOT", "GRASIM", "HDFCLIFE", "HEROMOTOCO", "HINDALCO",
    "M&M", "NESTLEIND", "SBILIFE", "SHRIRAMFIN",
    "TATAMOTORS", "TATASTEEL", "UPL", "VEDL",
]

# Sector classification
SECTOR_MAP: Dict[str, List[str]] = {
    "IT":        ["TCS", "INFY", "WIPRO", "HCLTECH", "TECHM"],
    "Banking":   ["HDFCBANK", "ICICIBANK", "SBIN", "AXISBANK", "KOTAKBANK", "INDUSINDBK"],
    "Auto":      ["MARUTI", "TATAMOTORS", "HEROMOTOCO", "M&M", "EICHERMOT"],
    "FMCG":      ["HINDUNILVR", "ITC", "NESTLEIND", "BRITANNIA", "TATACONSUM"],
    "Pharma":    ["SUNPHARMA", "CIPLA", "DIVISLAB", "DRREDDY"],
    "Energy":    ["RELIANCE", "ONGC", "POWERGRID", "NTPC", "COALINDIA"],
    "Metals":    ["TATASTEEL", "JSWSTEEL", "HINDALCO", "VEDL"],
    "Financial": ["BAJFINANCE", "BAJAJFINSV", "HDFCLIFE", "SBILIFE", "SHRIRAMFIN"],
    "Infra":     ["LT", "ADANIPORTS", "ADANIENT", "ULTRACEMCO"],
    "Consumer":  ["ASIANPAINT", "TITAN"],
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def resolve_ticker(symbol: str) -> str:
    """
    Convert a user-supplied symbol to the correct yfinance ticker.

    Priority:
      1. INDEX_MAP  — handles NIFTY → ^NSEI, BANKNIFTY → ^NSEBANK, etc.
      2. Already-suffixed tickers (.NS / .BO) are returned as-is.
      3. Everything else gets .NS appended (NSE equity default).
    """
    upper = symbol.upper().strip()
    if upper in INDEX_MAP:
        return INDEX_MAP[upper]
    if upper.endswith(".NS") or upper.endswith(".BO"):
        return upper
    if upper.startswith("^"):
        return upper
    return f"{upper}.NS"


def normalize_symbol(symbol: str) -> str:
    """Legacy alias — kept for backward compatibility with other modules."""
    return resolve_ticker(symbol)


def clean_display_symbol(ticker: str) -> str:
    """Strip exchange suffixes for clean display (RELIANCE.NS → RELIANCE)."""
    return ticker.replace(".NS", "").replace(".BO", "").upper()


# ---------------------------------------------------------------------------
# Core functions
# ---------------------------------------------------------------------------

def get_live_price(symbol: str) -> Dict:
    """
    Fetch current price, change, pct_change and volume for a stock or index.

    Works for:
      - NSE equities : RELIANCE, TCS, HDFCBANK …
      - NSE indices  : NIFTY, BANKNIFTY, FINNIFTY, SENSEX …
      - Direct tickers: RELIANCE.NS, ^NSEI …

    Returns structured dict with INR pricing.
    """
    ticker_sym = resolve_ticker(symbol)
    ticker = yf.Ticker(ticker_sym)

    hist = ticker.history(period="5d", interval="1d")

    if hist.empty:
        raise ValueError(
            f"No market data available for '{ticker_sym}'. "
            "Check symbol or market hours."
        )

    current_price = float(hist["Close"].iloc[-1])
    prev_close    = float(hist["Close"].iloc[-2]) if len(hist) >= 2 else current_price

    change     = current_price - prev_close
    pct_change = (change / prev_close * 100) if prev_close else 0.0
    volume     = int(hist["Volume"].iloc[-1]) if "Volume" in hist.columns else 0

    day_high = float(hist["High"].iloc[-1]) if "High" in hist.columns else current_price
    day_low  = float(hist["Low"].iloc[-1])  if "Low"  in hist.columns else current_price

    return {
        "symbol":        clean_display_symbol(ticker_sym),
        "ticker":        ticker_sym,
        "current_price": round(current_price, 2),
        "prev_close":    round(prev_close, 2),
        "change":        round(change, 2),
        "pct_change":    round(pct_change, 2),
        "day_high":      round(day_high, 2),
        "day_low":       round(day_low, 2),
        "volume":        volume,
        "currency":      "INR",
    }


def get_historical_data(
    symbol: str,
    period: str = "6mo",
    interval: str = "1d",
) -> pd.DataFrame:
    """
    Fetch OHLCV DataFrame for technical analysis.

    Args:
        symbol   : NSE symbol or index name (e.g. "RELIANCE", "NIFTY")
        period   : yfinance period string  (e.g. "1mo", "6mo", "1y", "2y")
        interval : yfinance interval string (e.g. "1d", "1h", "15m")

    Returns:
        pandas DataFrame with columns: Open, High, Low, Close, Volume
    """
    ticker_sym = resolve_ticker(symbol)
    hist = yf.Ticker(ticker_sym).history(period=period, interval=interval)
    if hist.empty:
        raise ValueError(f"No historical data for '{ticker_sym}'.")
    return hist


def get_nifty50_prices() -> List[Dict]:
    """Batch fetch live prices for all Nifty 50 stocks."""
    results: List[Dict] = []
    for sym in NIFTY50_TICKERS:
        try:
            results.append(get_live_price(sym))
        except Exception as exc:
            logger.warning("Skipping %s: %s", sym, exc)
    return results