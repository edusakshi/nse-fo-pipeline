"""Charts for one trading day and one expiry."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def make_charts(table, out_dir, symbol):
    day = table["date"].max()
    on_day = table[table["date"] == day]
    expiry = on_day["expiry"].min()
    view = on_day[on_day["expiry"] == expiry].sort_values("strike")

    for column, label, filename in [
        ("delta", "Delta", "delta_vs_strike.png"),
        ("iv", "Implied volatility", "iv_smile.png"),
        ("open_interest", "Open interest", "open_interest.png"),
    ]:
        fig, ax = plt.subplots(figsize=(9, 5))
        for kind, name in [("CE", "Call"), ("PE", "Put")]:
            part = view[view["type"] == kind]
            ax.plot(part["strike"], part[column], marker="o", markersize=3, label=name)
        ax.set_title(f"{symbol} {label} | date {day:%d-%b-%Y} | expiry {expiry:%d-%b-%Y}")
        ax.set_xlabel("Strike price")
        ax.set_ylabel(label)
        ax.legend()
        fig.tight_layout()
        fig.savefig(Path(out_dir) / filename, dpi=120)
        plt.close(fig)
