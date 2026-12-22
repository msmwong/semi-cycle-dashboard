# Semi cycle monitor

A static dashboard that compares the current semiconductor P/E low with past cycles, for SOX and for memory stocks.

## What it shows

- Six features of past P/E lows, and whether each is present now
- Six downturn warnings: forward EPS, DRAM spot and contract prices, Micron revenue growth
- The SOX path after each of ten P/E lows since 2004, with the current one overlaid
- SOX levels for a range of earnings cuts and multiples
- DDR5 spot against contract, TrendForce contract forecasts, Micron revenue
- Returns 6 and 12 months before and after each low, and a table of ten chip stocks

The low is found automatically: it is the weekly close with the lowest SOX forward P/E since August 2026. If the P/E makes a new low, every comparison moves to the new date.

## Files

| File | Contents | Updated |
|---|---|---|
| `data/data.json` | Weekly prices, forward P/E, DRAM prices | Daily, by GitHub Actions |
| `data/manual.json` | Micron revenue, guidance, trailing EPS | On request after each Micron report |
| `data/history.json` | Past cycles, rebased to 100 at each low | Fixed |

Items marked † on the page come from `manual.json`. The page shows the wording to send Claude, and turns into a reminder 13 weeks after the last report.

To edit it directly: add the new quarter to `quarters`, replace `guide`, and add a `ttmEps` entry with the report date.

## Daily update

`.github/workflows/daily-update.yml` runs every day at 22:47 UTC (06:47 Hong Kong time). Prices do not change at weekends, but DRAM quotes can. It runs the tests, then `scripts/update.py`, and commits `data/data.json`. Prices come through `yfinance`; no secrets are needed. If a source fails, the old values stay and the page says which one.

## Sources and limits

- Prices: Yahoo Finance.
- SOX forward P/E: [History of Market](https://historyofmarket.com/semi/semi-fwdpe/). Only its own daily series (`forwardOwn`, CC BY 4.0, from August 2026) is collected here. Its longer licensed series must not be copied into this repo. Past lows appear as single rounded readings.
- DRAM: [memory-price-dashboard](https://github.com/msmwong/memory-price-dashboard).
- Implied forward EPS is SOX divided by forward P/E. It also moves when index weights change.
- Ten SOX cases and four Micron cases are small samples. The Micron dates for 2010 and 2015 are approximate.

For research only. Not investment advice.

## Run locally

```
python3 -m http.server
python3 -m unittest discover -s tests
```
