"""Portfolio Risk Manager – SQLite virtual trading portfolio."""
import logging
import math
import os
import sqlite3
from datetime import datetime, timezone
from typing import Dict, List, Optional

from backend.market_data import get_historical_data, get_live_price
logger = logging.getLogger(__name__)

DB_PATH = os.path.join(os.path.dirname(__file__), "portfolio.db")


# ---------------------------------------------------------------------------
# DB init
# ---------------------------------------------------------------------------

def init_db() -> None:
    """Create SQLite tables if they don't exist."""
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS positions (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol      TEXT    NOT NULL,
            quantity    INTEGER NOT NULL,
            entry_price REAL    NOT NULL,
            side        TEXT    NOT NULL CHECK(side IN ('BUY','SELL')),
            stop_loss   REAL,
            target      REAL,
            status      TEXT    NOT NULL DEFAULT 'OPEN',
            timestamp   TEXT    NOT NULL
        )
    """)
    c.execute("""
        CREATE TABLE IF NOT EXISTS trade_log (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            symbol      TEXT    NOT NULL,
            quantity    INTEGER NOT NULL,
            entry_price REAL    NOT NULL,
            side        TEXT    NOT NULL,
            timestamp   TEXT    NOT NULL
        )
    """)
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# Risk scoring
# ---------------------------------------------------------------------------

def _calculate_risk_score(symbol: str, entry_price: float, current_price: float) -> Dict:
    """
    Calculate risk score (1–10) based on 20-day historical volatility.

    Score interpretation:
      1–3  : Low risk   (HV < 15%)
      4–6  : Medium risk (HV 15–30%)
      7–10 : High risk  (HV > 30%)
    """
    try:
        hist = get_historical_data(symbol, period="3mo", interval="1d")
        closes = hist["Close"].pct_change().dropna()
        hv = float(closes.tail(20).std() * math.sqrt(252) * 100)   # annualised %
    except Exception:
        hv = 20.0   # fallback to moderate vol

    if hv < 15:
        risk_score = max(1, int(hv / 5))
        risk_level = "LOW"
    elif hv < 30:
        risk_score = int(4 + (hv - 15) / 5)
        risk_level = "MEDIUM"
    else:
        risk_score = min(10, int(7 + (hv - 30) / 10))
        risk_level = "HIGH"

    return {
        "risk_score":    risk_score,
        "risk_level":    risk_level,
        "historical_vol": round(hv, 2),
    }


def _auto_stop_loss_target(entry_price: float, side: str, hv_pct: float):
    """
    Auto stop-loss and target based on volatility.
    Stop-loss = 1× daily vol move. Target = 2× daily vol move (2:1 R/R).
    """
    daily_move = entry_price * (hv_pct / 100) / math.sqrt(252)

    if side == "BUY":
        stop_loss = round(entry_price - 1.5 * daily_move, 2)
        target    = round(entry_price + 3.0 * daily_move, 2)
    else:
        stop_loss = round(entry_price + 1.5 * daily_move, 2)
        target    = round(entry_price - 3.0 * daily_move, 2)

    return stop_loss, target


# ---------------------------------------------------------------------------
# Place virtual trade
# ---------------------------------------------------------------------------

def place_virtual_trade(
    symbol: str,
    qty: int,
    side: str,
    price: Optional[float] = None,
) -> Dict:
    """
    Place a virtual trade. Fetches live price if `price` is not supplied.

    - BUY  : Opens a new long position.
    - SELL : Closes existing open BUY positions (FIFO). If no open position,
             opens a new short position.

    Returns trade confirmation with auto stop-loss and target.
    """
    init_db()   # ← Fix: ensure DB exists before any operation

    side = side.upper()
    if side not in ("BUY", "SELL"):
        raise ValueError("'side' must be 'BUY' or 'SELL'.")
    if qty <= 0:
        raise ValueError("'qty' must be a positive integer.")

    if price is None:
        live  = get_live_price(symbol)
        price = live["current_price"]

    symbol = symbol.upper().replace(".NS", "").replace(".BO", "")
    now    = datetime.now(timezone.utc).isoformat()

    # Risk + auto stops
    try:
        hist      = get_historical_data(symbol, period="3mo", interval="1d")
        closes    = hist["Close"].pct_change().dropna()
        hv_pct    = float(closes.tail(20).std() * math.sqrt(252) * 100)
    except Exception:
        hv_pct = 20.0

    stop_loss, target = _auto_stop_loss_target(price, side, hv_pct)

    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()

    # If SELL — try to close existing open BUY positions first (FIFO)
    closed_positions = []
    remaining_qty    = qty

    if side == "SELL":
        c.execute(
            "SELECT id, quantity FROM positions WHERE symbol=? AND side='BUY' AND status='OPEN' ORDER BY id ASC",
            (symbol,)
        )
        open_buys = c.fetchall()

        for pos_id, pos_qty in open_buys:
            if remaining_qty <= 0:
                break
            close_qty = min(pos_qty, remaining_qty)
            if close_qty == pos_qty:
                c.execute("UPDATE positions SET status='CLOSED' WHERE id=?", (pos_id,))
            else:
                c.execute("UPDATE positions SET quantity=? WHERE id=?",
                          (pos_qty - close_qty, pos_id))
            closed_positions.append({"position_id": pos_id, "qty_closed": close_qty})
            remaining_qty -= close_qty

    # Insert remaining qty as new position (or full BUY)
    trade_id = None
    if remaining_qty > 0 or side == "BUY":
        insert_qty = qty if side == "BUY" else remaining_qty
        if insert_qty > 0:
            c.execute(
                "INSERT INTO positions (symbol,quantity,entry_price,side,stop_loss,target,status,timestamp) "
                "VALUES (?,?,?,?,?,?,'OPEN',?)",
                (symbol, insert_qty, price, side, stop_loss, target, now),
            )
            trade_id = c.lastrowid

    # Always log the trade
    c.execute(
        "INSERT INTO trade_log (symbol,quantity,entry_price,side,timestamp) VALUES (?,?,?,?,?)",
        (symbol, qty, price, side, now),
    )
    if trade_id is None:
        trade_id = c.lastrowid

    conn.commit()
    conn.close()

    return {
        "trade_id":         trade_id,
        "symbol":           symbol,
        "quantity":         qty,
        "entry_price":      price,
        "side":             side,
        "stop_loss":        stop_loss,
        "target":           target,
        "closed_positions": closed_positions,
        "timestamp":        now,
        "message":          f"Virtual {side} order placed: {qty} × {symbol} @ ₹{price:,.2f} | SL: ₹{stop_loss:,.2f} | Target: ₹{target:,.2f}",
    }


# ---------------------------------------------------------------------------
# Portfolio P&L
# ---------------------------------------------------------------------------

def get_portfolio_pnl() -> Dict:
    """
    Calculate real-time P&L for all open positions using live prices.
    Includes risk score per position based on historical volatility.
    Also checks stop-loss / target breaches.
    """
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()
    c.execute(
        "SELECT id, symbol, quantity, entry_price, side, stop_loss, target, timestamp "
        "FROM positions WHERE status='OPEN'"
    )
    rows = conn.fetchall() if False else c.fetchall()
    conn.close()

    positions: List[Dict] = []
    total_invested      = 0.0
    total_current_value = 0.0
    total_pnl           = 0.0

    for row_id, symbol, qty, entry_price, side, stop_loss, target, ts in rows:
        try:
            live          = get_live_price(symbol)
            current_price = live["current_price"]
            pct_day       = live["pct_change"]
        except Exception as exc:
            logger.warning("Live price unavailable for %s: %s", symbol, exc)
            current_price = entry_price
            pct_day       = 0.0

        invested    = qty * entry_price
        current_val = qty * current_price
        pnl         = (current_val - invested) if side == "BUY" else (invested - current_val)
        pnl_pct     = (pnl / invested * 100) if invested > 0 else 0.0

        # Risk score
        risk = _calculate_risk_score(symbol, entry_price, current_price)

        # Stop-loss / target breach alerts
        alerts = []
        if stop_loss:
            if side == "BUY"  and current_price <= stop_loss:
                alerts.append(f"⚠️ STOP-LOSS BREACHED at ₹{current_price} (SL: ₹{stop_loss})")
            if side == "SELL" and current_price >= stop_loss:
                alerts.append(f"⚠️ STOP-LOSS BREACHED at ₹{current_price} (SL: ₹{stop_loss})")
        if target:
            if side == "BUY"  and current_price >= target:
                alerts.append(f"🎯 TARGET REACHED at ₹{current_price} (Target: ₹{target})")
            if side == "SELL" and current_price <= target:
                alerts.append(f"🎯 TARGET REACHED at ₹{current_price} (Target: ₹{target})")

        positions.append({
            "id":             row_id,
            "symbol":         symbol,
            "quantity":       qty,
            "entry_price":    round(entry_price, 2),
            "current_price":  round(current_price, 2),
            "side":           side,
            "invested":       round(invested, 2),
            "current_value":  round(current_val, 2),
            "pnl":            round(pnl, 2),
            "pnl_pct":        round(pnl_pct, 2),
            "day_change_pct": round(pct_day, 2),
            "stop_loss":      stop_loss,
            "target":         target,
            "risk_score":     risk["risk_score"],
            "risk_level":     risk["risk_level"],
            "historical_vol": risk["historical_vol"],
            "alerts":         alerts,
            "timestamp":      ts,
        })

        total_invested      += invested
        total_current_value += current_val
        total_pnl           += pnl

    total_pnl_pct = (total_pnl / total_invested * 100) if total_invested > 0 else 0.0

    # Portfolio-level risk
    avg_risk = (
        sum(p["risk_score"] for p in positions) / len(positions)
        if positions else 0
    )

    return {
        "positions": positions,
        "summary": {
            "total_positions":    len(positions),
            "total_invested":     round(total_invested, 2),
            "total_current_value":round(total_current_value, 2),
            "total_pnl":          round(total_pnl, 2),
            "total_pnl_pct":      round(total_pnl_pct, 2),
            "portfolio_risk_score": round(avg_risk, 1),
        },
    }


# ---------------------------------------------------------------------------
# Trade history
# ---------------------------------------------------------------------------

def get_all_trades() -> List[Dict]:
    """Return full trade history from the log."""
    init_db()
    conn = sqlite3.connect(DB_PATH)
    c    = conn.cursor()
    c.execute(
        "SELECT id, symbol, quantity, entry_price, side, timestamp "
        "FROM trade_log ORDER BY id DESC"
    )
    rows = c.fetchall()
    conn.close()
    return [
        {
            "trade_id":    r[0],
            "symbol":      r[1],
            "quantity":    r[2],
            "entry_price": r[3],
            "side":        r[4],
            "timestamp":   r[5],
        }
        for r in rows
    ]
