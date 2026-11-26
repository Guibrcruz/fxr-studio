"""Build the static dataset for the FX Replay-style simulator.

Downloads FX and gold data from Yahoo Finance and writes a JavaScript file that
the custom Streamlit component loads directly. No data is fetched at runtime.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parent
OUT_JS = ROOT / "fx_replay_component" / "data.js"
OUT_JSON = ROOT / "fx_replay_component" / "data.json"

PAIRS = [
    dict(id="EURUSD", label="EUR/USD", yf="EURUSD=X", digits=5, pip=0.0001,
         contract=100_000, quote="USD", kind="fx", spread=0.8, leverage=30),
    dict(id="GBPUSD", label="GBP/USD", yf="GBPUSD=X", digits=5, pip=0.0001,
         contract=100_000, quote="USD", kind="fx", spread=0.9, leverage=30),
    dict(id="USDJPY", label="USD/JPY", yf="USDJPY=X", digits=3, pip=0.01,
         contract=100_000, quote="JPY", kind="fx", spread=0.8, leverage=30),
    dict(id="AUDUSD", label="AUD/USD", yf="AUDUSD=X", digits=5, pip=0.0001,
         contract=100_000, quote="USD", kind="fx", spread=1.0, leverage=30),
    dict(id="USDCAD", label="USD/CAD", yf="USDCAD=X", digits=5, pip=0.0001,
         contract=100_000, quote="CAD", kind="fx", spread=1.1, leverage=30),
    dict(id="XAUUSD", label="XAU/USD", yf="GC=F", digits=2, pip=0.1,
         contract=100, quote="USD", kind="metal", spread=3.0, leverage=20,
         note="Gold futures (GC=F) proxy"),
]

START_DAILY = "2010-01-01"


def flatten(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = [c[0] for c in df.columns]
    df = df.rename(columns={c: c.title() for c in df.columns})
    keep = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
    df = df[keep].dropna(subset=["Open", "High", "Low", "Close"])
    df = df[~df.index.duplicated(keep="last")].sort_index()
    return df


def to_utc_seconds(index: pd.Index) -> list[int]:
    idx = pd.DatetimeIndex(index)
    if idx.tz is None:
        idx = idx.tz_localize("UTC")
    else:
        idx = idx.tz_convert("UTC")
    return [int(ts.timestamp()) for ts in idx]


def frame_to_rows(df: pd.DataFrame, digits: int) -> list[list[float]]:
    times = to_utc_seconds(df.index)
    rows = []
    for t, (_, r) in zip(times, df.iterrows()):
        o, h, l, c = (float(r["Open"]), float(r["High"]),
                      float(r["Low"]), float(r["Close"]))
        if not all(math.isfinite(x) and x > 0 for x in (o, h, l, c)):
            continue
        rows.append([t, round(o, digits), round(h, digits),
                     round(l, digits), round(c, digits)])
    return rows


def aggregate(df: pd.DataFrame, rule: str) -> pd.DataFrame:
    out = df.resample(rule, label="left", closed="left").agg(
        {"Open": "first", "High": "max", "Low": "min", "Close": "last"}
    )
    return out.dropna(subset=["Open", "High", "Low", "Close"])


def download(symbol: str, period: str, interval: str) -> pd.DataFrame:
    df = yf.download(symbol, period=period, interval=interval, progress=False,
                     auto_adjust=False, threads=False)
    if df is None or len(df) == 0:
        raise RuntimeError(f"No data for {symbol} {interval}")
    return flatten(df)


def build_pair(cfg: dict) -> dict:
    print(f"Downloading {cfg['id']} ...", flush=True)
    daily = download(cfg["yf"], "max", "1d")
    daily = daily[daily.index >= pd.Timestamp(START_DAILY)]
    one_h = download(cfg["yf"], "730d", "1h")
    fifteen = download(cfg["yf"], "60d", "15m")

    four_h = aggregate(one_h, "4h")
    weekly = aggregate(daily, "W-FRI")

    tf = {
        "15m": frame_to_rows(fifteen, cfg["digits"]),
        "1h": frame_to_rows(one_h, cfg["digits"]),
        "4h": frame_to_rows(four_h, cfg["digits"]),
        "1d": frame_to_rows(daily, cfg["digits"]),
        "1w": frame_to_rows(weekly, cfg["digits"]),
    }

    d = tf["1d"]
    change = 0.0
    if len(d) >= 2 and d[-2][4]:
        change = (d[-1][4] / d[-2][4] - 1) * 100

    meta = {k: v for k, v in cfg.items() if k != "yf"}
    meta["tf"] = tf
    meta["last"] = d[-1][4] if d else None
    meta["changePct"] = round(change, 2)
    meta["rows"] = {k: len(v) for k, v in tf.items()}
    return meta


def main() -> None:
    pairs = []
    for cfg in PAIRS:
        try:
            pairs.append(build_pair(cfg))
        except Exception as exc:  # keep going if one symbol fails
            print(f"FAILED {cfg['id']}: {exc}", flush=True)

    payload = {
        "generated": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "source": "Yahoo Finance via yfinance",
        "pairs": pairs,
    }
    text = json.dumps(payload, separators=(",", ":"), allow_nan=False)
    OUT_JSON.write_text(text, encoding="utf-8")
    OUT_JS.write_text("window.FXR_DATA=" + text + ";\n", encoding="utf-8")
    print(f"Wrote {OUT_JS} ({OUT_JS.stat().st_size / 1e6:.2f} MB)")
    for p in pairs:
        print(p["id"], p["rows"], "last", p["last"])


if __name__ == "__main__":
    main()
