"""
IndiaQuant MCP – FastAPI server
Real-time Indian Stock Market AI Assistant
"""
import logging
import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, APIRouter, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel
from starlette.middleware.cors import CORSMiddleware

# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------
ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / ".env")

#mongo_url = os.environ["MONGO_URL"]
#_mongo_client = AsyncIOMotorClient(mongo_url)
#_db = _mongo_client[os.environ["DB_NAME"]]

# ---------------------------------------------------------------------------
# App & router
# ---------------------------------------------------------------------------
app = FastAPI(
    title="IndiaQuant MCP",
    description=(
        "Real-time Indian Stock Market AI Assistant – "
        "live prices, trade signals, options chain, Greeks, portfolio P&L."
    ),
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)

api_router = APIRouter(prefix="/api")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)s  %(levelname)s  %(message)s",
)
logger = logging.getLogger(__name__)

# Bootstrap SQLite portfolio DB
from backend.portfolio import init_db  # noqa: E402
init_db()


# ---------------------------------------------------------------------------
# Request models
# ---------------------------------------------------------------------------
class TradeRequest(BaseModel):
    symbol: str
    qty: int
    side: str
    price: Optional[float] = None


class GreeksRequest(BaseModel):
    stock_price: float
    strike_price: float
    time_to_expiry: float
    risk_free_rate: float = 0.065
    volatility: float
    option_type: str = "call"


# ---------------------------------------------------------------------------
# Health
# ---------------------------------------------------------------------------
@api_router.get("/", tags=["Health"])
async def root():
    return {"service": "IndiaQuant MCP", "status": "running", "docs": "/api/docs"}


# ---------------------------------------------------------------------------
# 1. Market Data
# ---------------------------------------------------------------------------
@api_router.get("/live-price/{symbol}", tags=["Market Data"])
async def live_price(symbol: str):
    """Live NSE/BSE price with change, pct_change and volume."""
    try:
        from backend.market_data import get_live_price
        return get_live_price(symbol)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@api_router.get("/nifty50", tags=["Market Data"])
async def nifty50_prices():
    """Live prices for all Nifty 50 constituents."""
    try:
        from backend.market_data import get_nifty50_prices
        return {"nifty50": get_nifty50_prices()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@api_router.get("/sector-heatmap", tags=["Market Data"])
async def sector_heatmap():
    """Sector-wise intraday performance heatmap."""
    try:
        from backend.tools import get_sector_heatmap
        return get_sector_heatmap()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# 2. Trade Signal + Sentiment
# ---------------------------------------------------------------------------
@api_router.get("/signal/{symbol}", tags=["Signals"])
async def trade_signal(
    symbol: str,
    timeframe: str = Query(
        default="1mo",
        description="Timeframe: 1d | 1w | 1mo | 3mo | 1y"
    ),
):
    """
    BUY / SELL / HOLD signal with confidence score (0–100).
    Uses RSI, MACD, Bollinger Bands, SMA trend + news sentiment.
    """
    try:
        from backend.signals import generate_signal
        return generate_signal(symbol, timeframe)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@api_router.get("/sentiment/{symbol}", tags=["Sentiment"])
async def sentiment(symbol: str):
    """News sentiment analysis using NewsAPI."""
    try:
        from backend.signals import analyze_sentiment          # ← fixed: was tools.py
        return analyze_sentiment(symbol)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# 3. Options
# ---------------------------------------------------------------------------
@api_router.get("/options-chain/{symbol}", tags=["Options"])
async def options_chain(
    symbol: str,
    expiry: Optional[str] = Query(
        default=None,
        description="Expiry date (NSE: DD-Mon-YYYY)"
    ),
):
    """Full options chain with calls, puts, PCR and Greeks."""
    try:
        from backend.options import get_options_chain
        return get_options_chain(symbol, expiry)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@api_router.get("/unusual-activity/{symbol}", tags=["Options"])
async def unusual_activity(symbol: str):
    """Detect strikes with unusually high volume-to-OI ratio."""
    try:
        from backend.options import detect_unusual_activity
        return detect_unusual_activity(symbol)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# 4. Portfolio
# ---------------------------------------------------------------------------
@api_router.post("/portfolio/trade", tags=["Portfolio"])
async def place_trade(trade: TradeRequest):
    """
    Place a virtual trade (BUY / SELL).
    Auto-calculates stop-loss and target based on volatility.
    Fetches live price if not provided.
    """
    try:
        from backend.portfolio import place_virtual_trade
        return place_virtual_trade(trade.symbol, trade.qty, trade.side, trade.price)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@api_router.get("/portfolio/pnl", tags=["Portfolio"])
async def portfolio_pnl():
    """Real-time P&L for all open positions with risk scores and alerts."""
    try:
        from backend.portfolio import get_portfolio_pnl
        return get_portfolio_pnl()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@api_router.get("/portfolio/trades", tags=["Portfolio"])
async def trade_history():
    """Full trade history log."""
    try:
        from backend.portfolio import get_all_trades
        return {"trades": get_all_trades()}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# 5. Greeks
# ---------------------------------------------------------------------------
@api_router.post("/greeks", tags=["Greeks"])
async def calculate_greeks(request: GreeksRequest):
    """
    Black-Scholes Greeks: Delta, Gamma, Theta, Vega.
    Pure Python implementation — no external numerical library.
    """
    try:
        from backend.greeks import calculate_greeks as _greeks
        return _greeks(
            S=request.stock_price,
            K=request.strike_price,
            T=request.time_to_expiry,
            r=request.risk_free_rate,
            sigma=request.volatility,
            option_type=request.option_type,
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# 6. Scanner
# ---------------------------------------------------------------------------
@api_router.get("/scan", tags=["Scanner"])
async def scan(
    criteria: str = Query(
        default="bullish",
        description="oversold | overbought | bullish | bearish | breakout | breakdown",
    )
):
    """Scan Nifty50 stocks matching a technical criteria."""
    try:
        from backend.tools import scan_market
        return scan_market(criteria)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------------------------------------------------------------------------
# Router & middleware
# ---------------------------------------------------------------------------
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get("CORS_ORIGINS", "*").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    _mongo_client.close()