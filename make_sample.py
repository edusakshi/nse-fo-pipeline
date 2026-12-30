"""Create a small FAKE dataset, only to check that the code runs."""
import pandas as pd

from src.greeks import price

rows = []
expiry = pd.Timestamp("2019-08-29")
for i, day in enumerate(pd.bdate_range("2019-08-01", "2019-08-09")):
    future = 11000 + 20 * i
    t = (expiry - day).days / 365
    contracts = [("FUTIDX", 0, "XX", future)]
    for strike in range(10500, 11600, 100):
        for kind in ["CE", "PE"]:
            contracts.append(("OPTIDX", strike, kind, round(price(future, strike, t, 0.065, 0.15, kind), 2)))
    for instrument, strike, kind, close in contracts:
        rows.append({
            "INSTRUMENT": instrument, "SYMBOL": "NIFTY",
            "EXPIRY_DT": expiry.strftime("%d-%b-%Y"), "STRIKE_PR": strike,
            "OPTION_TYP": kind, "OPEN": close, "HIGH": close, "LOW": close,
            "CLOSE": close, "SETTLE_PR": close, "CONTRACTS": 100,
            "VAL_INLAKH": 10, "OPEN_INT": 5000, "CHG_IN_OI": 0,
            "TIMESTAMP": day.strftime("%d-%b-%Y").upper(),
        })

rows.append(rows[0].copy())  # one duplicate, so the checks have something to catch
pd.DataFrame(rows).to_csv("data/sample.csv", index=False)
print(f"Wrote data/sample.csv with {len(rows)} rows of fake data")
