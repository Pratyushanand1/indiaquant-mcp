import requests
import time

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

session = requests.Session()
session.headers.update(headers)

# Warmup sequence — skip homepage (403), use pages that return 200
warmup_urls = [
    "https://www.nseindia.com/option-chain",
    "https://www.nseindia.com/market-data/live-equity-market",
    "https://www.nseindia.com/get-quotes/equity?symbol=NIFTY",
]

print("=== Warmup ===")
for url in warmup_urls:
    try:
        r = session.get(url, timeout=10)
        print(f"{r.status_code} — {url}")
        print(f"  Cookies so far: {dict(session.cookies)}")
        time.sleep(1.5)
    except Exception as e:
        print(f"FAILED — {url}: {e}")

print("\n=== NSE API Call ===")
# Update headers for API call
session.headers.update({
    "Accept": "application/json, text/plain, */*",
    "Referer": "https://www.nseindia.com/option-chain",
    "X-Requested-With": "XMLHttpRequest",
})

r = session.get(
    "https://www.nseindia.com/api/option-chain-indices?symbol=NIFTY",
    timeout=15
)
print("Status:", r.status_code)
print("Length:", len(r.text))
print("First 500 chars:", r.text[:500])