"""
AI Trade Signal Generator
RSI + MACD + Bollinger Bands + SMA Trend → BUY/SELL/HOLD with confidence score.
Sentiment analysis via NewsAPI.
"""
import logging
import os
from typing import Dict, List, Tuple

import pandas as pd
import requests

from backend.market_data import get_historical_data

logger = logging.getLogger(__name__)

NEWS_API_KEY = os.getenv("NEWS_API_KEY", "")

# ---------------------------------------------------------------------------
# Timeframe mapping
# ---------------------------------------------------------------------------

TIMEFRAME_MAP = {
    "1d":  ("5d",  "1h"),
    "1w":  ("1mo", "1d"),
    "1mo": ("6mo", "1d"),
    "3mo": ("1y",  "1d"),
    "1y":  ("2y",  "1wk"),
}


# ---------------------------------------------------------------------------
# Technical indicators (pure pandas — no TA-Lib dependency)
# ---------------------------------------------------------------------------

def calculate_rsi(closes: pd.Series, period: int = 14) -> pd.Series:
    """Wilder's RSI."""
    delta = closes.diff()
    gain  = delta.clip(lower=0).ewm(com=period - 1, adjust=False).mean()
    loss  = (-delta.clip(upper=0)).ewm(com=period - 1, adjust=False).mean()
    rs    = gain / loss
    return 100.0 - (100.0 / (1.0 + rs))


def calculate_macd(
    closes: pd.Series,
    fast: int = 12,
    slow: int = 26,
    signal: int = 9,
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Returns (macd_line, signal_line, histogram)."""
    ema_fast    = closes.ewm(span=fast,   adjust=False).mean()
    ema_slow    = closes.ewm(span=slow,   adjust=False).mean()
    macd        = ema_fast - ema_slow
    signal_line = macd.ewm(span=signal,   adjust=False).mean()
    return macd, signal_line, macd - signal_line


def calculate_bollinger_bands(
    closes: pd.Series,
    period: int = 20,
    std_dev: float = 2.0,
) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Returns (upper, middle, lower)."""
    sma = closes.rolling(window=period).mean()
    std = closes.rolling(window=period).std()
    return sma + std_dev * std, sma, sma - std_dev * std


def calculate_sma(closes: pd.Series, period: int = 50) -> pd.Series:
    return closes.rolling(window=period).mean()


# ---------------------------------------------------------------------------
# Sentiment via NewsAPI
# ---------------------------------------------------------------------------

def analyze_sentiment(symbol: str) -> Dict:
    """
    Fetch recent news headlines for *symbol* and compute a sentiment score.

    Scoring:
      - Each bullish keyword  → +1
      - Each bearish keyword  → -1
      - Normalised to 0–100 scale (50 = neutral)

    Returns structured dict with score, signal, and top headlines.
    """
    display = symbol.upper().replace(".NS", "").replace(".BO", "")

    if not NEWS_API_KEY:
        return {
        "symbol": display,
        "score": 50,
        "sentiment": "NEUTRAL",
        "signal": "NEUTRAL",
        "headlines": [],
        "article_count": 0,
        "message": "NEWS_API_KEY not configured"
    }

    bullish_words = {"surge", "rally", "gain", "rise", "jump", "beat", "record",
                     "strong", "growth", "upgrade", "buy", "profit", "high", "boost"}
    bearish_words = {"fall", "drop", "crash", "loss", "miss", "weak", "cut",
                     "downgrade", "sell", "low", "risk", "concern", "decline", "warn"}

    query = f"{display} stock India"
    url   = "https://newsapi.org/v2/everything"
    params = {
        "q":        query,
        "language": "en",
        "sortBy":   "publishedAt",
        "pageSize": 10,
        "apiKey":   NEWS_API_KEY,
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        resp.raise_for_status()
        articles = resp.json().get("articles", [])
    except Exception as exc:
        logger.warning("NewsAPI error for %s: %s", symbol, exc)
        return {
            "symbol": display,
            "score": 50,
            "sentiment": "NEUTRAL",
            "signal": "NEUTRAL",
            "headlines": [],
            "article_count": 0,
            "message": f"NewsAPI request failed: {exc}"
        }

    raw_score  = 0
    headlines: List[Dict] = []

    for article in articles[:10]:
        title = (article.get("title") or "").lower()
        desc  = (article.get("description") or "").lower()
        text  = title + " " + desc

        art_score = 0
        for w in bullish_words:
            if w in text:
                art_score += 1
        for w in bearish_words:
            if w in text:
                art_score -= 1

        raw_score += art_score
        headlines.append({
            "title":      article.get("title"),
            "source":     article.get("source", {}).get("name"),
            "published":  article.get("publishedAt"),
            "url":        article.get("url"),
            "sentiment":  "bullish" if art_score > 0 else ("bearish" if art_score < 0 else "neutral"),
        })

    # Normalise to 0–100 (clamp raw_score to ±10)
    clamped = max(-10, min(10, raw_score))
    score   = int(50 + clamped * 5)

    if score >= 60:
        signal = "BULLISH"
    elif score <= 40:
        signal = "BEARISH"
    else:
        signal = "NEUTRAL"

    return {
    "symbol": display,
    "score": score,
    "sentiment": signal,
    "signal": signal,
    "headlines": headlines,
    "article_count": len(headlines),
}


# ---------------------------------------------------------------------------
# Signal generator
# ---------------------------------------------------------------------------

def generate_signal(symbol: str, timeframe: str = "1mo") -> Dict:
    """
    Combine RSI, MACD, Bollinger Bands, SMA trend + sentiment into a
    BUY/SELL/HOLD signal with confidence score (0–100).

    Args:
        symbol    : NSE symbol e.g. "NIFTY", "RELIANCE", "TCS"
        timeframe : "1d" | "1w" | "1mo" | "3mo" | "1y"  (default "1mo")
    """
    period, interval = TIMEFRAME_MAP.get(timeframe, ("6mo", "1d"))

    df     = get_historical_data(symbol, period=period, interval=interval)
    closes = df["Close"]

    # ── RSI ──────────────────────────────────────────────────────────────────
    rsi_series = calculate_rsi(closes)
    rsi        = float(rsi_series.iloc[-1])

    # ── MACD ─────────────────────────────────────────────────────────────────
    macd_s, sig_s, hist_s = calculate_macd(closes)
    macd_val      = float(macd_s.iloc[-1])
    signal_val    = float(sig_s.iloc[-1])
    histogram_val = float(hist_s.iloc[-1])

    # ── Bollinger Bands ───────────────────────────────────────────────────────
    upper, middle, lower = calculate_bollinger_bands(closes)
    current_price = float(closes.iloc[-1])
    upper_val     = float(upper.iloc[-1])
    middle_val    = float(middle.iloc[-1])
    lower_val     = float(lower.iloc[-1])
    bb_pct        = (
        (current_price - lower_val) / (upper_val - lower_val) * 100
        if upper_val != lower_val else 50.0
    )

    # ── SMA Trend ─────────────────────────────────────────────────────────────
    sma50  = calculate_sma(closes, 50)
    sma200 = calculate_sma(closes, 200)
    sma50_val  = float(sma50.iloc[-1])  if not sma50.isna().iloc[-1]  else None
    sma200_val = float(sma200.iloc[-1]) if not sma200.isna().iloc[-1] else None

    # ── Scoring ───────────────────────────────────────────────────────────────
    score   = 0
    reasons = []

    # RSI (weight: 2)
    if rsi < 30:
        score += 2
        reasons.append(f"RSI {rsi:.1f} — oversold, strong buy signal")
    elif rsi < 45:
        score += 1
        reasons.append(f"RSI {rsi:.1f} — mildly oversold, lean bullish")
    elif rsi > 70:
        score -= 2
        reasons.append(f"RSI {rsi:.1f} — overbought, strong sell signal")
    elif rsi > 55:
        score -= 1
        reasons.append(f"RSI {rsi:.1f} — mildly overbought, lean bearish")
    else:
        reasons.append(f"RSI {rsi:.1f} — neutral zone")

    # MACD (weight: 2)
    if macd_val > signal_val and histogram_val > 0:
        score += 2
        reasons.append("MACD above signal with positive histogram — bullish momentum")
    elif macd_val > signal_val:
        score += 1
        reasons.append("MACD above signal — mild bullish crossover")
    elif macd_val < signal_val and histogram_val < 0:
        score -= 2
        reasons.append("MACD below signal with negative histogram — bearish momentum")
    elif macd_val < signal_val:
        score -= 1
        reasons.append("MACD below signal — mild bearish crossover")
    else:
        reasons.append("MACD at signal line — neutral")

    # Bollinger Bands (weight: 1)
    if current_price < lower_val:
        score += 1
        reasons.append("Price below lower Bollinger Band — oversold bounce expected")
    elif current_price > upper_val:
        score -= 1
        reasons.append("Price above upper Bollinger Band — overbought pullback risk")
    else:
        reasons.append(f"Price within BB at {bb_pct:.1f}% of range — neutral")

    # SMA Trend (weight: 1)
    if sma50_val and sma200_val:
        if current_price > sma50_val > sma200_val:
            score += 1
            reasons.append("Price > SMA50 > SMA200 — strong uptrend (Golden Cross zone)")
        elif current_price < sma50_val < sma200_val:
            score -= 1
            reasons.append("Price < SMA50 < SMA200 — strong downtrend (Death Cross zone)")
        elif current_price > sma50_val:
            reasons.append("Price above SMA50 — short-term bullish")
        else:
            reasons.append("Price below SMA50 — short-term bearish")

    # ── Sentiment boost (±1) ─────────────────────────────────────────────────
    sentiment = analyze_sentiment(symbol)
    sent_score = sentiment.get("score", 50)
    if sent_score >= 65:
        score += 1
        reasons.append(f"News sentiment bullish (score {sent_score}/100)")
    elif sent_score <= 35:
        score -= 1
        reasons.append(f"News sentiment bearish (score {sent_score}/100)")
    else:
        reasons.append(f"News sentiment neutral (score {sent_score}/100)")

    # ── Signal + Confidence ───────────────────────────────────────────────────
    max_score = 7   # 2+2+1+1+1

    if score >= 3:
        signal     = "BUY"
        confidence = min(95, 50 + int(score / max_score * 50))
    elif score <= -3:
        signal     = "SELL"
        confidence = min(95, 50 + int(abs(score) / max_score * 50))
    elif score > 0:
        signal     = "BUY"
        confidence = 35 + score * 5
    elif score < 0:
        signal     = "SELL"
        confidence = 35 + abs(score) * 5
    else:
        signal     = "HOLD"
        confidence = 50

    display = symbol.upper().replace(".NS", "").replace(".BO", "")

    return {
        "symbol":     display,
        "timeframe":  timeframe,
        "signal":     signal,
        "confidence": confidence,
        "score":      score,
        "indicators": {
            "rsi":                round(rsi, 2),
            "macd":               round(macd_val, 4),
            "macd_signal":        round(signal_val, 4),
            "macd_histogram":     round(histogram_val, 4),
            "bollinger_upper":    round(upper_val, 2),
            "bollinger_middle":   round(middle_val, 2),
            "bollinger_lower":    round(lower_val, 2),
            "bollinger_pct":      round(bb_pct, 2),
            "sma_50":             round(sma50_val, 2)  if sma50_val  else None,
            "sma_200":            round(sma200_val, 2) if sma200_val else None,
            "current_price":      round(current_price, 2),
        },
        "sentiment":  sentiment,
        "reasons":    reasons,
    }