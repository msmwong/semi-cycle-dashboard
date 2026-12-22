#!/usr/bin/env python3
"""Refresh data/data.json for the semi cycle dashboard. Standard library only.

Sources
  1. Yahoo Finance chart API: weekly closes for SOX and ten chip stocks
  2. History of Market (CC BY 4.0 `forwardOwn` series): SOX forward P/E
  3. msmwong/memory-price-dashboard: DRAM spot, contract and TrendForce forecasts

Each source fails on its own. If one is down, the last good values stay in
place and the failure is listed on the page. Nothing is estimated or filled in.
"""
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36"
YAHOO = "https://query1.finance.yahoo.com/v8/finance/chart/{}?range=2y&interval=1wk"
HOM = "https://historyofmarket.com/api/sectors/forward-pe.json"
MEMORY = "https://raw.githubusercontent.com/msmwong/memory-price-dashboard/HEAD/data/data.json"
KEEP_WEEKS = 80
DDR5 = "DDR5 16Gb (2Gx8) 4800/5600 chip"
MONTHS = {m: i for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(), 1)}


def fetch_json(url, retries=2):
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            if attempt == retries:
                raise
            time.sleep(4 * (attempt + 1))


def parse_yahoo(payload):
    """Weekly closes as [[date, close]], dated at the week's Friday or the latest trade."""
    res = payload["chart"]["result"][0]
    offset = timedelta(seconds=res["meta"].get("gmtoffset", 0))

    def local(ts):
        return (datetime.fromtimestamp(ts, tz=timezone.utc) + offset).date()

    latest = local(res["meta"]["regularMarketTime"])
    weeks = {}
    for ts, close in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]):
        if close is None:
            continue
        d = local(ts)
        friday = d - timedelta(days=d.weekday()) + timedelta(days=4)
        weeks[friday] = [min(friday, latest).isoformat(), round(float(close), 3)]
    rows = [weeks[k] for k in sorted(weeks)]
    if len(rows) < 53:
        raise ValueError(f"only {len(rows)} weekly closes")
    return rows[-KEEP_WEEKS:]


def parse_pe(payload):
    """The site's own daily series only. Its licensed history is never copied."""
    sox = next(s for s in payload["sectors"].values() if s.get("ticker") == "SOX")
    rows = [[r["date"], float(r["value"])] for r in sox["forwardOwn"]]
    if not rows:
        raise ValueError("forwardOwn is empty")
    return rows


def parse_period(text):
    m = re.fullmatch(r"(?:(\d{1,2}) )?([A-Z][a-z]{2}) (\d{4})", text)
    if not m or m.group(2) not in MONTHS:
        return None
    return date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1) or 15)).isoformat()


def parse_memory(payload):
    spot, contract, qoq = {}, {}, {}
    for o in payload["observations"]:
        item, kind, period, value, lo, hi = o[1], o[2], o[3], o[4], o[7], o[8]
        if item == DDR5 and kind in ("spot", "contract") and value is not None:
            d = parse_period(period)
            if d:
                (spot if kind == "spot" else contract)[d] = value
        if item == "Conventional DRAM contract" and kind == "forecast_qoq" and None not in (lo, hi):
            if period not in qoq or o[9] == "reported":
                qoq[period] = [lo, hi, o[9]]
    if not spot or not contract:
        raise ValueError("DDR5 spot or contract rows missing")
    order = sorted(qoq, key=lambda q: (q[2:], q[0]))
    return {"signal": payload.get("signal"), "snapshotDate": payload.get("snapshotDate"),
            "spot": sorted(map(list, spot.items())), "contract": sorted(map(list, contract.items())),
            "qoq": [[q, *qoq[q]] for q in order]}


def refresh(data, get=fetch_json):
    errors = []

    def attempt(name, fn):
        try:
            fn()
        except Exception as e:
            errors.append(f"{name}: {type(e).__name__}")
            print(f"::warning::{name} not refreshed: {e}")

    def prices(symbol):
        return parse_yahoo(get(YAHOO.format(urllib.parse.quote(symbol))))

    def merge_pe():
        merged = {d: v for d, v in data["soxPe"]}
        merged.update({d: v for d, v in parse_pe(get(HOM))})
        data["soxPe"] = sorted(map(list, merged.items()))

    attempt("SOX price", lambda: data.update(sox=prices("^SOX")))
    for s in data["stocks"]:
        attempt(f"{s['name']} price", lambda s=s: s.update(weekly=prices(s["symbol"])))
    attempt("SOX forward P/E", merge_pe)
    attempt("Memory prices", lambda: data.update(memory=parse_memory(get(MEMORY))))
    data["errors"] = errors
    return data


def main():
    path = ROOT / "data" / "data.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    total = len(data["stocks"]) + 3
    refresh(data)
    if len(data["errors"]) == total:
        print("Every source failed. data.json left as it was.")
        return 1
    data["generatedAt"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    print(f"SOX {data['sox'][-1]}, forward P/E {data['soxPe'][-1]}, errors: {data['errors'] or 'none'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
