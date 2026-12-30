"""Black-76 model: European options priced from the futures price."""
import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm


def _d1_d2(f, k, t, sigma):
    d1 = (np.log(f / k) + 0.5 * sigma**2 * t) / (sigma * np.sqrt(t))
    return d1, d1 - sigma * np.sqrt(t)


def price(f, k, t, r, sigma, kind):
    """kind is 'CE' (call) or 'PE' (put). t is in years."""
    d1, d2 = _d1_d2(f, k, t, sigma)
    disc = np.exp(-r * t)
    if kind == "CE":
        return disc * (f * norm.cdf(d1) - k * norm.cdf(d2))
    return disc * (k * norm.cdf(-d2) - f * norm.cdf(-d1))


def implied_vol(market, f, k, t, r, kind):
    """Volatility that makes the model price equal the market price (or NaN)."""
    if min(market, f, k, t) <= 0:
        return np.nan
    try:
        return brentq(lambda s: price(f, k, t, r, s, kind) - market, 1e-4, 5.0)
    except ValueError:  # market price is outside what the model can produce
        return np.nan


def greeks(f, k, t, r, sigma, kind):
    """theta is per calendar day; vega and rho are per 1 percentage point."""
    d1, _ = _d1_d2(f, k, t, sigma)
    disc = np.exp(-r * t)
    value = price(f, k, t, r, sigma, kind)
    delta = disc * (norm.cdf(d1) if kind == "CE" else -norm.cdf(-d1))
    gamma = disc * norm.pdf(d1) / (f * sigma * np.sqrt(t))
    vega = f * disc * norm.pdf(d1) * np.sqrt(t) / 100
    theta = (-f * disc * norm.pdf(d1) * sigma / (2 * np.sqrt(t)) + r * value) / 365
    rho = -t * value / 100
    return {"delta": delta, "gamma": gamma, "theta": theta, "vega": vega, "rho": rho}


def add_greeks(df, symbol="NIFTY", rate=0.065):
    """Match each traded option with the future of the same date and expiry."""
    data = df[(df["SYMBOL"] == symbol) & (df["CLOSE"] > 0) & (df["CONTRACTS"] > 0)]
    options = data[data["OPTION_TYP"].isin(["CE", "PE"])]
    futures = data[data["INSTRUMENT"].str.startswith("FUT")]
    futures = futures[["TIMESTAMP", "EXPIRY_DT", "CLOSE"]].rename(columns={"CLOSE": "FUT_PRICE"})

    merged = options.merge(futures, on=["TIMESTAMP", "EXPIRY_DT"], how="inner")
    merged["T"] = (merged["EXPIRY_DT"] - merged["TIMESTAMP"]).dt.days / 365
    merged = merged[merged["T"] > 0]
    print(f"{symbol}: {len(options)} traded options, {len(merged)} usable "
          "(rest are expiry-day rows or have no matching future)")

    rows = []
    for row in merged.itertuples():
        args = (row.FUT_PRICE, row.STRIKE_PR, row.T, rate)
        iv = implied_vol(row.CLOSE, *args, row.OPTION_TYP)
        if np.isnan(iv):
            continue
        rows.append({
            "date": row.TIMESTAMP, "expiry": row.EXPIRY_DT, "strike": row.STRIKE_PR,
            "type": row.OPTION_TYP, "close": row.CLOSE, "future": row.FUT_PRICE,
            "open_interest": row.OPEN_INT, "iv": iv, **greeks(*args, iv, row.OPTION_TYP),
        })
    print(f"Implied volatility solved for {len(rows)} rows")
    return pd.DataFrame(rows)
