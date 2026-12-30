import numpy as np
import pandas as pd
import pytest

from src import greeks, pipeline


def row(**changes):
    base = {
        "INSTRUMENT": "OPTIDX", "SYMBOL": "NIFTY", "EXPIRY_DT": "29-Aug-2019",
        "STRIKE_PR": 11000, "OPTION_TYP": "CE", "OPEN": 100, "HIGH": 110,
        "LOW": 90, "CLOSE": 105, "SETTLE_PR": 105, "CONTRACTS": 10,
        "VAL_INLAKH": 1, "OPEN_INT": 100, "CHG_IN_OI": -5, "TIMESTAMP": "01-AUG-2019",
    }
    return {**base, **changes}


def test_bad_rows_are_kept_with_a_reason():
    raw = pd.DataFrame([row(), row(), row(STRIKE_PR=11100, CLOSE=-1),
                        row(STRIKE_PR=11200, TIMESTAMP="bad")])
    good, rejected = pipeline.clean(raw)
    assert len(good) == 1
    assert len(good) + len(rejected) == len(raw)
    assert rejected["REASON"].tolist() == [
        "duplicate contract on same day", "negative value", "missing or unreadable key field"]


def test_iso_dates_are_not_swapped():
    parsed = pipeline.parse_dates(pd.Series(["2019-08-01"]))
    assert parsed[0] == pd.Timestamp(2019, 8, 1)


def test_put_call_parity():
    f, k, t, r, s = 11000, 10900, 0.1, 0.065, 0.2
    diff = greeks.price(f, k, t, r, s, "CE") - greeks.price(f, k, t, r, s, "PE")
    assert diff == pytest.approx(np.exp(-r * t) * (f - k))


@pytest.mark.parametrize("kind", ["CE", "PE"])
def test_implied_vol_recovers_volatility(kind):
    market = greeks.price(11000, 11000, 0.1, 0.065, 0.18, kind)
    assert greeks.implied_vol(market, 11000, 11000, 0.1, 0.065, kind) == pytest.approx(0.18)


@pytest.mark.parametrize("kind", ["CE", "PE"])
def test_greeks_match_small_price_changes(kind):
    f, k, t, r, s, h = 11000, 11100, 0.1, 0.065, 0.18, 1e-4
    p = lambda f=f, t=t, r=r, s=s: greeks.price(f, k, t, r, s, kind)
    g = greeks.greeks(f, k, t, r, s, kind)
    assert g["delta"] == pytest.approx((p(f=f + h) - p(f=f - h)) / (2 * h), rel=1e-4)
    assert g["vega"] == pytest.approx((p(s=s + h) - p(s=s - h)) / (2 * h) / 100, rel=1e-4)
    assert g["theta"] == pytest.approx(-(p(t=t + h) - p(t=t - h)) / (2 * h) / 365, rel=1e-4)
    assert g["rho"] == pytest.approx((p(r=r + h) - p(r=r - h)) / (2 * h) / 100, rel=1e-4)
