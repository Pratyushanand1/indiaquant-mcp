"""
Test NSE with NON-headless Chrome + longer wait.
Akamai detects headless — visible Chrome bypasses it.
"""
import json
import time

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager


def fetch_nse_options(symbol: str):
    symbol = symbol.upper()
    is_index = symbol in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY", "NIFTYNXT50")

    if is_index:
        api_url = f"https://www.nseindia.com/api/option-chain-indices?symbol={symbol}"
    else:
        api_url = f"https://www.nseindia.com/api/option-chain-equities?symbol={symbol}"

    options = Options()
    # NOT headless — visible browser bypasses Akamai fingerprinting
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--disable-dev-shm-usage")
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

    try:
        print(f"[{symbol}] Opening NSE option-chain page (visible browser)...")
        driver.get("https://www.nseindia.com/option-chain")
        time.sleep(6)  # longer wait for JS challenge

        cookies = {c["name"]: c["value"] for c in driver.get_cookies()}
        nsit = cookies.get("nsit", "MISSING")
        nseappid = cookies.get("nseappid", "MISSING")
        print(f"[{symbol}] nsit     : {nsit[:30] if nsit != 'MISSING' else 'MISSING'}")
        print(f"[{symbol}] nseappid : {nseappid[:30] if nseappid != 'MISSING' else 'MISSING'}")

        print(f"[{symbol}] Fetching API via browser JS...")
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
        driver.set_script_timeout(20)
        result = driver.execute_async_script(js)

        print(f"[{symbol}] Response length: {len(result) if result else 0}")
        print(f"[{symbol}] First 400 chars: {str(result)[:400]}")

        if result and len(result) > 10 and not str(result).startswith("ERROR:"):
            data = json.loads(result)
            expiry_dates = data.get("records", {}).get("expiryDates", [])
            records = data.get("records", {}).get("data", [])
            print(f"\n✅ SUCCESS for {symbol}!")
            print(f"   Expiry dates : {expiry_dates[:3]}")
            print(f"   Total records: {len(records)}")
            return data
        else:
            print(f"\n❌ Still empty for {symbol}")
            return None

    except Exception as e:
        print(f"[{symbol}] ERROR: {e}")
        return None
    finally:
        time.sleep(1)
        driver.quit()


if __name__ == "__main__":
    # Test only NIFTY first to save time
    fetch_nse_options("NIFTY")
