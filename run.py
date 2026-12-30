import argparse
from pathlib import Path

from src import charts, greeks, pipeline


def find_csv():
    files = [p for p in Path("data").glob("*.csv") if p.name != "sample.csv"]
    if len(files) != 1:
        raise SystemExit("Put exactly one CSV in data/ or pass --input path/to/file.csv")
    return files[0]


def main():
    parser = argparse.ArgumentParser(description="NSE F&O pipeline and greeks")
    parser.add_argument("--input", help="path to the raw CSV")
    parser.add_argument("--output", default="output")
    parser.add_argument("--symbol", default="NIFTY")
    parser.add_argument("--rate", type=float, default=0.065, help="assumed interest rate")
    args = parser.parse_args()

    csv_path = args.input or find_csv()
    clean = pipeline.run(csv_path, args.output)
    table = greeks.add_greeks(clean, args.symbol.upper(), args.rate)
    if table.empty:
        raise SystemExit(f"No usable options for {args.symbol}")
    table.to_csv(Path(args.output) / "greeks.csv", index=False)
    charts.make_charts(table, args.output, args.symbol.upper())
    print(f"Done. Results are in {args.output}/")


if __name__ == "__main__":
    main()
