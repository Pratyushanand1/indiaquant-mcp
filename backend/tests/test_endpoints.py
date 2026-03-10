import requests

BASE_URL = "http://localhost:8001/api"

def test_live_price():
    r = requests.get(f"{BASE_URL}/live-price/TCS")
    assert r.status_code == 200
    data = r.json()
    assert "current_price" in data

def test_signal():
    r = requests.get(f"{BASE_URL}/signal/INFY")
    assert r.status_code == 200
    data = r.json()
    assert "signal" in data

def test_sentiment():
    r = requests.get(f"{BASE_URL}/sentiment/RELIANCE")
    assert r.status_code == 200

def test_options_chain():
    r = requests.get(f"{BASE_URL}/options-chain/NIFTY")
    assert r.status_code == 200

def test_portfolio_pnl():
    r = requests.get(f"{BASE_URL}/portfolio/pnl")
    assert r.status_code == 200