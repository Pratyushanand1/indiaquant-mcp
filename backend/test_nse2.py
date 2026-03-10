"""
Test NSE API using curl_cffi — bypasses Akamai TLS fingerprint detection.
"""
import time

try:
    from curl_cffi import requests as cffi_requests
    print("curl_cffi imported successfully")
except ImportError:
    print("ERROR: curl_cffi not installed. Run: pip install curl_cffi")
    exit(1)

session = cffi_requests.Session(impersonate="chrome120")

warmup_urls = [
    "https://www.nseindia.com/option-chain",
    "https://www.nseindia.com/market-data/live-equity-market",
]

print("=== Warmup ===")
for url in warmup_urls:
    try:
        r = session.get(url, timeout=10)
        print(f"{r.status_code} — {url}")
        time.sleep(1.5)
    except Exception as e:
        print(f"FAILED — {url}: {e}")

print("\n=== NSE API — NIFTY options ===")
try:
    r = session.get(
        "https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY",
        timeout=15,
    )
    print("Status:", r.status_code)
    print("Length:", len(r.text))
    print("First 500 chars:", r.text[:500])
except Exception as e:
    print("FAILED:", e)

print("\n=== NSE API — BANKNIFTY options ===")
try:
    r = session.get(
        "https://www.nseindia.com/api/option-chain-indices?symbol=BANKNIFTY",
        timeout=15,
    )
    print("Status:", r.status_code)
    print("Length:", len(r.text))
    print("First 300 chars:", r.text[:300])
except Exception as e:
    print("FAILED:", e)

print("\n=== NSE API — RELIANCE equity options ===")
try:
    r = session.get(
        "https://www.nseindia.com/api/option-chain-equities?symbol=RELIANCE",
        timeout=15,
    )
    print("Status:", r.status_code)
    print("Length:", len(r.text))
    print("First 300 chars:", r.text[:300])
except Exception as e:
    print("FAILED:", e)
