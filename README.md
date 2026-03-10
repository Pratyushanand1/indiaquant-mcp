# IndiaQuant MCP

**Real-Time Indian Stock Market AI Assistant (MCP Server)**

## Overview

IndiaQuant MCP is a backend system that provides **real-time Indian stock market intelligence** to AI assistants using the **Model Context Protocol (MCP)**.

Without an MCP layer, AI models cannot access **live market prices, portfolio data, or options analytics**. This project exposes a set of **structured tools** that allow AI agents such as Claude to interact with financial market data in real time.

The system integrates:

* Live stock prices
* Technical indicators
* News sentiment analysis
* Options chain analytics
* Black-Scholes option Greeks
* Virtual portfolio management
* Market scanning tools

All functionality is implemented using **100% free APIs** as required by the assignment.

---

## Live Demo

The API can be explored using Swagger UI.

http://localhost:8001/api/docs

All endpoints return **live market data from free APIs**.

---

# Features

## Live Market Data

Fetch real-time NSE/BSE prices using Yahoo Finance.

Returned data includes:

* Current price
* Day high / low
* Volume
* Percentage change

---

## AI Trade Signal Generator

Generates trading signals using technical indicators and sentiment analysis.

Indicators used:

* RSI (Relative Strength Index)
* MACD
* Bollinger Bands
* Moving Averages
* News sentiment

Output:

```
BUY / SELL / HOLD
confidence score
indicator explanation
```

---

## Options Chain Analyzer

Provides options analytics including:

* Call and Put chains
* Strike prices
* Open Interest
* Volume
* Put-Call Ratio

For environments where direct NSE options data is unavailable, the system generates option pricing using **Black-Scholes based calculations** using live underlying prices and historical volatility.

---

## Black-Scholes Greeks

Custom mathematical implementation of option pricing and Greeks:

* Delta
* Gamma
* Theta
* Vega

This implementation follows the Black-Scholes model and does **not rely on external pricing libraries**.

---

## Virtual Portfolio Manager

Simulates trading activity and portfolio tracking.

Capabilities include:

* Place virtual trades
* Track positions
* Real-time P&L
* Risk scoring
* Stop-loss and target levels

Data is stored in **SQLite**.

---

## Market Scanner

Scans Nifty-50 stocks to identify opportunities such as:

* Oversold stocks
* Bullish technical signals
* Breakout candidates

---

## Sector Heatmap

Aggregates stocks into sectors and calculates average performance.

Example sectors:

* IT
* Banking
* Auto
* FMCG
* Energy
* Pharma
* Metals
* Financial
* Infrastructure
* Consumer

---

# System Architecture

The project follows a **modular backend architecture**.

```
IndiaQuant MCP
│
├── server.py          FastAPI API server
├── market_data.py     Live market data engine
├── signals.py         Technical analysis engine
├── options.py         Options chain + unusual activity
├── greeks.py          Black-Scholes implementation
├── portfolio.py       Virtual trading engine
├── tools.py           MCP tool definitions
│
├── database
│   └── portfolio.db   SQLite portfolio database
│
└── requirements.txt
```

Each module is responsible for a specific market intelligence function.

---

# MCP Tools Implemented

The system exposes **10 MCP tools** required by the assignment.

| Tool                    | Description                    |
| ----------------------- | ------------------------------ |
| get_live_price          | Fetch live NSE/BSE stock price |
| get_options_chain       | Retrieve options chain         |
| analyze_sentiment       | News sentiment analysis        |
| generate_signal         | Technical trade signals        |
| get_portfolio_pnl       | Portfolio performance          |
| place_virtual_trade     | Execute simulated trade        |
| calculate_greeks        | Black-Scholes option Greeks    |
| detect_unusual_activity | Detect options anomalies       |
| scan_market             | Scan market for opportunities  |
| get_sector_heatmap      | Sector performance overview    |

All tools return **structured JSON responses** suitable for AI agents.

---
# Free APIs Used

| API | Purpose |
|-----|--------|
| yfinance | live market data |
| NewsAPI | news sentiment |
| Alpha Vantage | macro indicators |
---

# API Documentation

Swagger documentation is available at:

```
http://localhost:8000/api/docs
```

Example endpoints:

### Live Price

```
GET /api/live-price/{symbol}
```

Example:

```
/api/live-price/TCS
```

---

### Trade Signal

```
GET /api/signal/{symbol}
```

Returns:

* BUY / SELL / HOLD
* confidence score
* technical indicators
* sentiment analysis

---

### Options Chain

```
GET /api/options-chain/{symbol}
```

Returns:

* call options
* put options
* open interest
* volume
* implied volatility

---

### Portfolio PnL

```
GET /api/portfolio/pnl
```

Returns portfolio summary and position breakdown.

---

### Place Virtual Trade

```
POST /api/portfolio/trade
```

Example request:

```
{
 "symbol": "TCS",
 "qty": 5,
 "side": "BUY"
}
```

---

### Calculate Greeks

```
POST /api/greeks
```

Returns option price and Greeks.

---

# Installation

## Clone Repository

```
git clone https://github.com/<your-username>/indiaquant-mcp.git
cd indiaquant-mcp
```

---

## Install Dependencies

```
pip install -r requirements.txt
```

---

## Environment Variables

Create a `.env` file:

```
NEWS_API_KEY=your_newsapi_key
```

---

## Run Server

```
uvicorn backend.server:app --reload
```

---

## Open API Documentation

```
http://localhost:8001/api/docs
```

---
# Testing

Run the automated test suite:

pytest

The tests validate:

- API endpoints
- signals
- portfolio engine
- options chain
- Greeks calculation
- sentiment analysis

---

# Design Decisions

### Free API Strategy

To comply with assignment rules, only free APIs were used:

* Yahoo Finance (yfinance)
* NewsAPI

---

### Modular System Design

Each module handles a specific responsibility, improving maintainability and scalability.

---

### Real-Time Data Processing

Market data is fetched dynamically from live APIs and processed in real time.

---

# Trade-Offs

### Yahoo Finance Limitations

Yahoo Finance does not provide full options data for all NSE securities. When unavailable, the system estimates option values using Black-Scholes calculations.

### Free API Rate Limits

NewsAPI free tier has request limits. Production deployments would benefit from caching or multiple news sources.

---

# Future Improvements

Possible enhancements include:

* Redis caching
* WebSocket real-time streaming
* cloud deployment
* automated backtesting engine
* improved options anomaly detection

---

# Author

Pratyush Anand
Software Developer

---

# Submission

This repository contains the complete implementation for the **IndiaQuant MCP Software Developer Assignment**, including:

* backend source code
* API endpoints
* MCP tools
* architecture documentation
* setup instructions
