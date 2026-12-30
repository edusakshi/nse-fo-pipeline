# NSE F&O Data Pipeline and Greeks Calculator

Converts daily NSE futures and options data from CSV to Parquet, checks data
quality, and calculates implied volatility and option greeks.

## Data
Kaggle: "NSE Future and Options Dataset 3M". Download the CSV into `data/`.
The data is not included in this repository.

## Run
    pip install -r requirements.txt
    python run.py                         # uses the CSV in data/
    python run.py --symbol BANKNIFTY      # another symbol
    python -m pytest -q                   # tests

Without the real data: `python make_sample.py`, then
`python run.py --input data/sample.csv --output output/sample` (fake data).

## Output (`output/`)
- `parquet/`: clean data, partitioned by month
- `quality_report.txt`, `daily_summary.csv`, `missing_dates.csv`
- `rejected_rows.csv`: bad rows with the reason (nothing is dropped silently)
- `greeks.csv` and three charts

## Method and limits
- Black-76 model, using the future with the same date and expiry as the option.
- Interest rate is assumed to be 6.5% (change with `--rate`).
- Options without a matching future (for example weekly expiries) are skipped.
- Missing weekdays may be market holidays; they are not checked automatically.
- Daily data only, not tick data.
