"""
Utility tools: sentiment analysis (NewsAPI), market scanner, sector heatmap.
"""
import logging
import os
from typing import Dict, List

import requests

from backend.market_data import (
    NIFTY50_TICKERS,
    SECTOR_MAP,
    get_historical_data,
    get_live_price,
)
from backend.signals import calculate_bollinger_bands, calculate_rsi

logger = logging.getLogger(__name__)

NEWS_API_KEY = os.environ.get("NEWS_API_KEY", "")
ALPHA_VANTAGE_KEY = os.environ.get("ALPHA_VANTAGE_KEY", "")

_POSITIVE_WORDS = [
    "rise", "gain", "up", "rally", "surge", "growth", "profit", "beat",
    "strong", "bullish", "buy", "upgrade", "outperform", "record",
    "boost", "positive", "high", "recovery", "expand",
]
_NEGATIVE_WORDS = [
    "fall", "drop", "down", "crash", "decline", "loss", "miss", "weak",
    "bearish", "sell", "downgrade", "underperform", "concern", "risk",
    "cut", "negative", "low", "contraction", "default",
]


# ---------------------------------------------------------------------------
# Sentiment
# ---------------------------------------------------------------------------

def analyze_sentiment(symbol: str) -> Dict:
    """
    Fetch recent news for `symbol` from NewsAPI and return a
    keyword-based sentiment score.
    """
    clean_sym = symbol.upper().replace(".NS", "").replace(".BO", "")

    if not NEWS_API_KEY:
        return {
            "symbol": clean_sym,
            "sentiment": "NEUTRAL",
            "score": 0.0,
            "message": "NEWS_API_KEY not configured in environment.",
        }

    url = "https://newsapi.org/v2/everything"
    params = {
        "q": f"{clean_sym} stock india NSE",
        "apiKey": NEWS_API_KEY,
        "language": "en",
        "sortBy": "publishedAt",
        "pageSize": 15,
    }

    try:
        resp = requests.get(url, params=params, timeout=10)
        data = resp.json()

        if data.get("status") != "ok":
            return {
                "symbol": clean_sym,
                "sentiment": "NEUTRAL",
                "score": 0.0,
                "error": data.get("message", "NewsAPI returned non-OK status."),
                "articles_analyzed": 0,
            }

        articles = data.get("articles", [])
        pos_total = neg_total = 0
        analyzed = []

        for article in articles:
            title = (article.get("title") or "").lower()
            desc = (article.get("description") or "").lower()
            text = f"{title} {desc}"

            pos = sum(1 for w in _POSITIVE_WORDS if w in text)
            neg = sum(1 for w in _NEGATIVE_WORDS if w in text)
            pos_total += pos
            neg_total += neg

            sent = "POSITIVE" if pos > neg else ("NEGATIVE" if neg > pos else "NEUTRAL")
            analyzed.append({
                "title": article.get("title", ""),
                "sentiment": sent,
                "source": article.get("source", {}).get("name", ""),
                "published_at": article.get("publishedAt", ""),
            })

        total_signals = pos_total + neg_total
        score = (pos_total - neg_total) / total_signals if total_signals > 0 else 0.0

        if score > 0.15:
            sentiment = "POSITIVE"
        elif score < -0.15:
            sentiment = "NEGATIVE"
        else:
            sentiment = "NEUTRAL"

        return {
            "symbol": clean_sym,
            "sentiment": sentiment,
            "score": round(score, 4),
            "positive_signals": pos_total,
            "negative_signals": neg_total,
            "articles_analyzed": len(articles),
            "recent_news": analyzed[:5],
        }

    except Exception as exc:
        logger.error("Sentiment error for %s: %s", clean_sym, exc)
        return {
            "symbol": clean_sym,
            "sentiment": "NEUTRAL",
            "score": 0.0,
            "error": str(exc),
        }


# ---------------------------------------------------------------------------
# Market Scanner
# ---------------------------------------------------------------------------

_VALID_CRITERIA = {
    "oversold":  "RSI < 30",
    "overbought": "RSI > 70",
    "bullish":   "RSI < 50 and price below 20-day SMA",
    "bearish":   "RSI > 50 and price above 20-day SMA",
    "breakout":  "Price above upper Bollinger Band",
    "breakdown": "Price below lower Bollinger Band",
}


def scan_market(criteria: str = "bullish") -> Dict:
    """
    Scan the first 20 Nifty50 stocks for the given technical criteria.
    Supported criteria: oversold, overbought, bullish, bearish, breakout, breakdown.
    """
    criteria_lower = criteria.lower()
    results: List[Dict] = []
    scan_list = NIFTY50_TICKERS[:20]

    for sym in scan_list:
        try:
            hist = get_historical_data(sym, period="3mo")
            closes = hist["Close"]

            rsi_series = calculate_rsi(closes)
            rsi = float(rsi_series.dropna().iloc[-1]) if not rsi_series.dropna().empty else 50.0

            upper, middle, lower = calculate_bollinger_bands(closes)
            current_price = float(closes.iloc[-1])
            upper_val = float(upper.iloc[-1])
            lower_val = float(lower.iloc[-1])
            middle_val = float(middle.iloc[-1])

            match = False
            if criteria_lower == "oversold" and rsi < 30:
                match = True
            elif criteria_lower == "overbought" and rsi > 70:
                match = True
            elif criteria_lower == "bullish" and rsi < 50 and current_price < middle_val:
                match = True
            elif criteria_lower == "bearish" and rsi > 50 and current_price > middle_val:
                match = True
            elif criteria_lower == "breakout" and current_price > upper_val:
                match = True
            elif criteria_lower == "breakdown" and current_price < lower_val:
                match = True

            if match:
                live = get_live_price(sym)
                results.append({
                    "symbol": sym,
                    "current_price": live["current_price"],
                    "pct_change": live["pct_change"],
                    "rsi": round(rsi, 2),
                    "volume": live["volume"],
                })

        except Exception as exc:
            logger.debug("scan_market skipped %s: %s", sym, exc)

    return {
        "criteria": criteria_lower,
        "description": _VALID_CRITERIA.get(criteria_lower, "Custom criteria"),
        "matches": results,
        "total_matches": len(results),
        "total_scanned": len(scan_list),
    }


# ---------------------------------------------------------------------------
# Sector Heatmap
# ---------------------------------------------------------------------------

def get_sector_heatmap() -> Dict:
    """
    Fetch live prices for up to 3 stocks per sector and compute average
    intraday performance.
    """
    heatmap: Dict = {}

    for sector, tickers in SECTOR_MAP.items():
        sector_stocks: List[Dict] = []
        total_pct = 0.0
        count = 0

        for sym in tickers[:3]:
            try:
                live = get_live_price(sym)
                sector_stocks.append({
                    "symbol": sym,
                    "price": live["current_price"],
                    "pct_change": live["pct_change"],
                })
                total_pct += live["pct_change"]
                count += 1
            except Exception as exc:
                logger.debug("heatmap skipped %s: %s", sym, exc)

        avg_pct = total_pct / count if count > 0 else 0.0
        heatmap[sector] = {
            "stocks": sector_stocks,
            "avg_change_pct": round(avg_pct, 2),
            "direction": "UP" if avg_pct > 0.05 else ("DOWN" if avg_pct < -0.05 else "FLAT"),
        }

    return {
        "sectors": heatmap,
        "sector_count": len(heatmap),
    }
