# IndiaQuant MCP – Product Requirements Document

## Problem Statement
Build a real-time Indian Stock Market AI Assistant backend (Python/FastAPI) using only free APIs. Provide live market data, AI trade signals (RSI + MACD + Bollinger Bands), options analytics, virtual portfolio management (SQLite), and Black-Scholes Greeks — all structured as clean JSON API endpoints.

## Architecture
- **Backend**: FastAPI on port 8001, hot-reload via supervisor
- **Market Data**: yfinance (live NSE/BSE prices, OHLCV history)
- **Indicators**: Pure pandas/numpy (RSI, MACD, Bollinger Bands)
- **Portfolio**: SQLite (`portfolio.db`) — persisted virtual trades
- **Greeks**: Black-Scholes from scratch using Python `math.erf` (no scipy)
- **Sentiment**: NewsAPI keyword-based analysis
- **Database**: MongoDB (env requirement), SQLite (portfolio)

## Modules Implemented
| Module | File | Status |
|--------|------|--------|
| Market Data Engine | market_data.py | Done |
| AI Trade Signal Generator | signals.py | Done |
| Options Chain Analyzer | options.py | Done (limited by yfinance) |
| Portfolio Risk Manager | portfolio.py | Done |
| Options Greeks Calculator | greeks.py | Done |
| Utility Tools | tools.py | Done |
| FastAPI Server | server.py | Done |

## API Endpoints (all under /api prefix)
- GET /api/live-price/{symbol} — live price, change, volume
- GET /api/nifty50 — all 48 Nifty50 live prices
- GET /api/signal/{symbol} — BUY/SELL/HOLD + confidence 0-100
- GET /api/options-chain/{symbol}?expiry= — options chain + max pain + PCR
- GET /api/unusual-activity/{symbol} — unusual volume/OI spikes
- POST /api/portfolio/trade — place virtual trade
- GET /api/portfolio/pnl — real-time P&L for all positions
- GET /api/portfolio/trades — full trade history
- POST /api/greeks — Black-Scholes Delta/Gamma/Theta/Vega
- GET /api/sentiment/{symbol} — NewsAPI keyword sentiment
- GET /api/scan?criteria= — Nifty50 technical scanner
- GET /api/sector-heatmap — sector-wise performance
- GET /api/docs — Swagger UI

## User Choices
- Backend/API only — no frontend dashboard
- Pure technical indicators (RSI, MACD, BB) — no LLM
- No external LLM APIs
- Local development target
- API Keys: NEWS_API_KEY, ALPHA_VANTAGE_KEY provided

## Known Limitations
- yfinance does NOT provide options chain data for Indian NSE equity stocks
- Options chain / unusual-activity endpoints return informative error for NSE stocks
- Market scanner limited to first 20 Nifty50 stocks for performance
- Sector heatmap limited to 3 stocks per sector for performance

## Test Results (2026-03-09)
- 19/19 backend tests pass (100% success rate)
- Live data confirmed: RELIANCE, TCS, INFY, HDFCBANK prices verified
- Greeks: BSM call delta=0.411, gamma=0.0027, theta=-1.106 verified
- Portfolio: SQLite CRUD, real-time PnL working
- Sentiment: NewsAPI returning 15 articles, keyword scoring working

## Backlog / Next Tasks
- P0: Options data via NSE official API (nseindia.com) or Upstox/Zerodha free tier
- P1: Websocket endpoint for real-time price streaming
- P1: Alpha Vantage integration for earnings/fundamental data
- P2: Portfolio risk metrics (VaR, Sharpe ratio)
- P2: Multi-timeframe signal analysis (1d, 1w, 1m)
- P2: Paper trading PnL with historical entry prices
