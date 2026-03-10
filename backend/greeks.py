"""
Options Greeks Calculator – Black-Scholes implementation from scratch.

Uses only Python's built-in `math` module (no scipy / external libs).
"""
import math
from typing import Dict


# ---------------------------------------------------------------------------
# Standard normal distribution helpers (pure Python)
# ---------------------------------------------------------------------------

def _norm_cdf(x: float) -> float:
    """Cumulative distribution function for the standard normal distribution."""
    return (1.0 + math.erf(x / math.sqrt(2.0))) / 2.0


def _norm_pdf(x: float) -> float:
    """Probability density function for the standard normal distribution."""
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


# ---------------------------------------------------------------------------
# Black-Scholes pricing and Greeks
# ---------------------------------------------------------------------------

def calculate_greeks(
    S: float,       # Current stock / underlying price (₹)
    K: float,       # Option strike price (₹)
    T: float,       # Time to expiry in years  (e.g. 30 days → 30/365)
    r: float,       # Annual risk-free rate     (e.g. 0.065 for 6.5%)
    sigma: float,   # Annualised implied volatility (e.g. 0.20 for 20%)
    option_type: str = "call",  # "call" or "put"
) -> Dict:
    """
    Compute Black-Scholes option price and all four primary Greeks:
      Delta  – sensitivity to ±₹1 move in the underlying
      Gamma  – rate of change of Delta
      Theta  – time decay per calendar day (₹)
      Vega   – sensitivity to 1% change in implied volatility (₹)

    All math is pure Python; no external numerical library is used.
    """
    option_type = option_type.strip().lower()
    if option_type not in ("call", "put"):
        raise ValueError("option_type must be 'call' or 'put'.")
    if S <= 0 or K <= 0:
        raise ValueError("Stock price (S) and strike price (K) must be positive.")
    if sigma <= 0:
        raise ValueError("Volatility (sigma) must be positive.")

    # Expired option → return intrinsic value only
    if T <= 0:
        intrinsic = max(S - K, 0.0) if option_type == "call" else max(K - S, 0.0)
        return {
            "option_type": option_type,
            "inputs": {"S": S, "K": K, "T": T, "r": r, "sigma": sigma},
            "price": round(intrinsic, 4),
            "greeks": {"delta": 0.0, "gamma": 0.0, "theta": 0.0, "vega": 0.0},
            "d1": None, "d2": None,
            "note": "Option expired – returning intrinsic value only.",
        }

    sqrt_T = math.sqrt(T)
    d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * sqrt_T)
    d2 = d1 - sigma * sqrt_T
    discount = math.exp(-r * T)

    if option_type == "call":
        price = S * _norm_cdf(d1) - K * discount * _norm_cdf(d2)
        delta = _norm_cdf(d1)
        # Theta: daily decay (divide annualised theta by 365)
        theta = (
            -(S * _norm_pdf(d1) * sigma) / (2.0 * sqrt_T)
            - r * K * discount * _norm_cdf(d2)
        ) / 365.0
    else:  # put
        price = K * discount * _norm_cdf(-d2) - S * _norm_cdf(-d1)
        delta = _norm_cdf(d1) - 1.0
        theta = (
            -(S * _norm_pdf(d1) * sigma) / (2.0 * sqrt_T)
            + r * K * discount * _norm_cdf(-d2)
        ) / 365.0

    gamma = _norm_pdf(d1) / (S * sigma * sqrt_T)
    # Vega: ₹ change per 1% rise in volatility
    vega = S * _norm_pdf(d1) * sqrt_T / 100.0

    return {
        "option_type": option_type,
        "inputs": {
            "stock_price": S,
            "strike_price": K,
            "time_to_expiry_years": round(T, 6),
            "risk_free_rate": r,
            "volatility": sigma,
        },
        "price": round(price, 4),
        "greeks": {
            "delta": round(delta, 6),
            "gamma": round(gamma, 6),
            "theta": round(theta, 6),  # daily
            "vega": round(vega, 6),    # per 1% vol
        },
        "d1": round(d1, 6),
        "d2": round(d2, 6),
    }
