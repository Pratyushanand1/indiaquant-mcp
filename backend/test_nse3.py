"""
Fetch NSE options by executing fetch() inside the browser JS context.
This keeps the same session/cookies as the page — no separate HTTP call.
"""
import json
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager


def get_driver():
    options = Options()
    options.add_argument("--headless=new")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_experimental_option("excludeSwitches", ["enable-automation"])
    options.add_experimental_option("useAutomationExtension", False)
    options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    driver = webdriver.Chrome(
        service=Service(ChromeDriverManager().install()),
        options=options,
    )
    driver.execute_cdp_cmd("Page.addScriptToEvaluateOnNewDocument", {
        "source": "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
    })
    return driver


def fetch_nse_options(symbol: str):
    symbol = symbol.upper()
    is_index = symbol in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50")

    if is_index:
        api_url = f"https://www.nseindia.com/api/option-chain-indices?symbol={symbol}"
    else:
        api_url = f"https://www.nseindia.com/api/option-chain-equities?symbol={symbol}"

    driver = get_driver()

    try:
        # Step 1: Load option chain page to establish full session
        print(f"[{symbol}] Loading option-chain page...")
        driver.get("https://www.nseindia.com/option-chain")
        time.sleep(4)

        # Step 2: Check nsit cookie
        cookies = {c["name"]: c["value"] for c in driver.get_cookies()}
        nsit = cookies.get("nsit", "MISSING")
        print(f"[{symbol}] nsit cookie: {nsit[:20] if nsit != 'MISSING' else 'MISSING'}")

        # Step 3: Execute fetch() INSIDE the browser — uses same session + cookies
        print(f"[{symbol}] Executing in-browser fetch to: {api_url}")
        js = f"""
        var done = arguments[0];
        fetch('{api_url}', {{
            method: 'GET',
            headers: {{
                'Accept': 'application/json, text/plain, */*',
                'X-Requested-With': 'XMLHttpRequest',
                'Referer': 'https://www.nseindia.com/option-chain',
            }},
            credentials: 'include'
        }})
        .then(r => r.text())
        .then(data => done(data))
        .catch(err => done('ERROR:' + err.toString()));
        """
        result = driver.execute_async_script(js)

        print(f"[{symbol}] Response length: {len(result) if result else 0}")
        print(f"[{symbol}] First 300 chars: {str(result)[:300]}")

        if result and len(result) > 10 and not result.startswith("ERROR:"):
            data = json.loads(result)
            expiry_dates = data.get("records", {}).get("expiryDates", [])
            records      = data.get("records", {}).get("data", [])
            print(f"\n✅ SUCCESS for {symbol}!")
            print(f"   Expiry dates : {expiry_dates[:3]}")
            print(f"   Total records: {len(records)}")
            if records:
                print(f"   Sample record keys: {list(records[0].keys())}")
            return data
        else:
            print(f"\n❌ Empty or error response for {symbol}")
            return None

    except Exception as e:
        print(f"[{symbol}] ERROR: {e}")
        return None
    finally:
        driver.quit()


if __name__ == "__main__":
    for sym in ["NIFTY", "BANKNIFTY", "RELIANCE"]:
        print(f"\n{'='*50}")
        fetch_nse_options(sym)
        time.sleep(2)
