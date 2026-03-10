"""
IndiaQuant MCP Backend API Tests
Tests: health, live-price, signals, greeks, portfolio, sentiment, scan, sector-heatmap, unusual-activity, options-chain, nifty50
"""
import pytest
import requests
import os

BASE_URL = os.environ.get('REACT_APP_BACKEND_URL', 'http://localhost:8001').rstrip('/')
class TestHealth:
    """Health check endpoint"""
    def test_health_check(self):
        response = requests.get(f"{BASE_URL}/api/")
        assert response.status_code == 200
        data = response.json()
        assert data.get("service") == "IndiaQuant MCP"
        assert data.get("status") == "running"
        print(f"Health check passed: {data}")


class TestLivePrice:
    """Live price endpoints"""
    def test_live_price_reliance(self):
        response = requests.get(f"{BASE_URL}/api/live-price/RELIANCE", timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert "current_price" in data
        assert "change" in data
        assert "pct_change" in data
        assert "volume" in data
        assert data.get("currency") == "INR"
        assert isinstance(data["current_price"], (int, float))
        assert data["current_price"] > 0
        print(f"RELIANCE price: {data['current_price']}, change: {data['change']}")

    def test_live_price_tcs(self):
        response = requests.get(f"{BASE_URL}/api/live-price/TCS", timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert "current_price" in data
        assert data["current_price"] > 0
        print(f"TCS price: {data['current_price']}")


class TestSignals:
    """Trading signal endpoints"""
    def test_signal_reliance(self):
        response = requests.get(f"{BASE_URL}/api/signal/RELIANCE", timeout=60)
        assert response.status_code == 200
        data = response.json()
        assert data.get("signal") in ["BUY", "SELL", "HOLD"]
        assert 0 <= data.get("confidence", -1) <= 100
        assert "score" in data
        assert "rsi" in data or "indicators" in data
        print(f"RELIANCE signal: {data.get('signal')}, confidence: {data.get('confidence')}")

    def test_signal_tcs_has_reasons(self):
        response = requests.get(f"{BASE_URL}/api/signal/TCS", timeout=60)
        assert response.status_code == 200
        data = response.json()
        assert data.get("signal") in ["BUY", "SELL", "HOLD"]
        assert "reasons" in data
        assert isinstance(data["reasons"], list)
        print(f"TCS signal: {data.get('signal')}, reasons: {data.get('reasons')}")


class TestGreeks:
    """Options Greeks endpoints"""
    def test_greeks_call(self):
        payload = {
            "stock_price": 2500,
            "strike_price": 2550,
            "time_to_expiry": 0.082,
            "risk_free_rate": 0.065,
            "volatility": 0.20,
            "option_type": "call"
        }
        response = requests.post(f"{BASE_URL}/api/greeks", json=payload, timeout=30)
        assert response.status_code == 200
        data = response.json()
        # Greeks are nested under 'greeks' key
        greeks = data.get("greeks", data)
        assert "delta" in greeks
        assert "gamma" in greeks
        assert "theta" in greeks
        assert "vega" in greeks
        assert 0 <= greeks["delta"] <= 1, "Call delta should be between 0 and 1"
        print(f"Greeks call: delta={greeks['delta']}, gamma={greeks['gamma']}")

    def test_greeks_put_negative_delta(self):
        payload = {
            "stock_price": 2500,
            "strike_price": 2550,
            "time_to_expiry": 0.082,
            "risk_free_rate": 0.065,
            "volatility": 0.20,
            "option_type": "put"
        }
        response = requests.post(f"{BASE_URL}/api/greeks", json=payload, timeout=30)
        assert response.status_code == 200
        data = response.json()
        greeks = data.get("greeks", data)
        assert "delta" in greeks
        assert greeks["delta"] < 0, f"Put delta should be negative, got {greeks['delta']}"
        print(f"Greeks put: delta={greeks['delta']}")


class TestPortfolio:
    """Portfolio and trading endpoints"""
    def test_place_buy_trade(self):
        payload = {"symbol": "INFY", "qty": 5, "side": "BUY"}
        response = requests.post(f"{BASE_URL}/api/portfolio/trade", json=payload, timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert "trade_id" in data
        assert isinstance(data["trade_id"], (str, int))
        print(f"Trade placed: trade_id={data['trade_id']}")

    def test_place_sell_trade(self):
        payload = {"symbol": "SBIN", "qty": 3, "side": "SELL", "price": 800.0}
        response = requests.post(f"{BASE_URL}/api/portfolio/trade", json=payload, timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert "trade_id" in data
        print(f"SELL trade placed: {data}")

    def test_portfolio_pnl(self):
        response = requests.get(f"{BASE_URL}/api/portfolio/pnl", timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert "positions" in data
        assert "summary" in data
        assert isinstance(data["positions"], list)
        print(f"Portfolio PnL: {len(data['positions'])} positions, summary={data['summary']}")

    def test_portfolio_trades(self):
        response = requests.get(f"{BASE_URL}/api/portfolio/trades", timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, (list, dict))
        print(f"Trade history: {data}")


class TestSentiment:
    """Sentiment analysis endpoints"""
    def test_sentiment_reliance(self):
        response = requests.get(f"{BASE_URL}/api/sentiment/RELIANCE", timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert data.get("sentiment") in ["POSITIVE", "NEGATIVE", "NEUTRAL"]
        assert "score" in data
        print(f"RELIANCE sentiment: {data.get('sentiment')}, score={data.get('score')}")


class TestScan:
    """Market scan endpoints"""
    def test_scan_oversold(self):
        response = requests.get(f"{BASE_URL}/api/scan?criteria=oversold", timeout=60)
        assert response.status_code == 200
        data = response.json()
        assert "matches" in data
        assert isinstance(data["matches"], list)
        # Oversold means RSI < 30
        for match in data["matches"]:
            if "rsi" in match:
                assert match["rsi"] < 35, f"Oversold should have low RSI, got {match['rsi']}"
        print(f"Oversold scan: {len(data['matches'])} matches")

    def test_scan_overbought(self):
        response = requests.get(f"{BASE_URL}/api/scan?criteria=overbought", timeout=60)
        assert response.status_code == 200
        data = response.json()
        assert "matches" in data
        print(f"Overbought scan: {len(data['matches'])} matches")

    def test_scan_breakout(self):
        response = requests.get(f"{BASE_URL}/api/scan?criteria=breakout", timeout=60)
        assert response.status_code == 200
        data = response.json()
        assert "matches" in data
        print(f"Breakout scan: {len(data['matches'])} matches")


class TestSectorHeatmap:
    """Sector heatmap endpoint"""
    def test_sector_heatmap(self):
        response = requests.get(f"{BASE_URL}/api/sector-heatmap", timeout=60)
        assert response.status_code == 200
        data = response.json()
        assert "sectors" in data
        sectors = data["sectors"]
        assert isinstance(sectors, dict)
        expected_sectors = ["IT", "Banking", "Auto", "FMCG"]
        for sector in expected_sectors:
            assert sector in sectors, f"Expected sector {sector} not found"
        print(f"Sector heatmap sectors: {list(sectors.keys())}")


class TestUnusualActivity:
    """Unusual activity endpoint"""
    def test_unusual_activity_reliance(self):
        response = requests.get(f"{BASE_URL}/api/unusual-activity/RELIANCE", timeout=30)
        assert response.status_code == 200
        data = response.json()
        assert "unusual_activity" in data
        # total_unusual_found may not be present when no options data
        assert isinstance(data["unusual_activity"], list)
        print(f"Unusual activity: {data}")


class TestOptionsChain:
    """Options chain endpoint"""
    def test_options_chain_reliance(self):
        response = requests.get(f"{BASE_URL}/api/options-chain/RELIANCE", timeout=60)
        # yfinance may not have options data for Indian stocks (NSE), 400 is acceptable
        assert response.status_code in [200, 400]
        data = response.json()
        if response.status_code == 200:
            assert "calls" in data
            assert "puts" in data
            assert "available_expiries" in data
            assert "summary" in data
            summary = data["summary"]
            assert "max_pain" in summary
            assert "put_call_ratio" in summary
            print(f"Options chain: {len(data['calls'])} calls, {len(data['puts'])} puts")
        else:
            print(f"Options chain not available: {data.get('detail', data)}")


class TestNifty50:
    """Nifty50 endpoint"""
    def test_nifty50_returns_stocks(self):
        response = requests.get(f"{BASE_URL}/api/nifty50", timeout=120)
        assert response.status_code == 200
        data = response.json()
        assert "nifty50" in data
        stocks = data["nifty50"]
        assert isinstance(stocks, list)
        assert len(stocks) > 10, f"Expected multiple stocks, got {len(stocks)}"
        print(f"Nifty50: {len(stocks)} stocks returned")
