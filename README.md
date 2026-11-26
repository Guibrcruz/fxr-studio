# FXR Studio — FX Replay Simulator

A dark, FX Replay-style market replay simulator built with Streamlit and
[TradingView Lightweight Charts](https://www.tradingview.com/lightweight-charts/).

Charting by TradingView Lightweight Charts v4.2.0 (Apache 2.0), vendored in
`fx_replay_component/lightweight-charts.standalone.production.js`.

The app replays historical FX and gold candles one at a time. You can place
market orders, set stop-loss and take-profit levels, watch floating P&L, close
positions, and review a trade log and session statistics. It is a practice tool,
not investment advice.

## Live demo

https://fxr-studio.streamlit.app

Source: https://github.com/Guibrcruz/fxr-studio

The top navigation switches between **Market Replay** and **Treasury Yield Trend**.

## What is in the app

- Six instruments: EUR/USD, GBP/USD, USD/JPY, AUD/USD, USD/CAD and XAU/USD
  (gold futures proxy `GC=F`).
- Five timeframes: 15 minutes, 1 hour, 4 hours, daily and weekly.
- Bar-by-bar replay with play/pause, step forward/back, speed control, a date
  jump and a scrub slider.
- Dark trading layout: symbol menu, timeframe switcher, chart, replay bar,
  order ticket and bottom trade/stats dock.
- Market orders with volume, risk-based auto-sizing, stop loss and take profit.
- Position P&L in USD, account equity, free margin and margin usage.
- Spread and commission assumptions, with configurable starting balance,
  commission, leverage and default risk.
- Trade log, win rate, profit factor, expectancy, average win/loss, max drawdown
  and best trade.
- EMA 20/50 overlays, crosshair OHLC legend, entry/exit markers and horizontal
  price lines.

## Data

Market Replay uses a static snapshot from Yahoo Finance, downloaded with `yfinance` and
written to `fx_replay_component/data.js`. The replay loads the snapshot directly
for fast, reproducible sessions.

- 15-minute: last 60 days
- 1-hour: last 2 years
- 4-hour: aggregated from 1-hour
- Daily: 2010 to the snapshot date
- Weekly: aggregated from daily

To refresh the dataset:

```bash
pip install -r requirements-dev.txt
python build_fx_data.py
```

Then commit the new `fx_replay_component/data.js`.

## Treasury Yield Trend

This page backtests a monthly allocation of SPY, RSP, SPHQ and BND over
2016–2025. It downloads adjusted ETF closes through `yfinance` and the
3-year Treasury yield from FRED. Orders execute at the close of the second
U.S. trading session after month-end, and the fixed mix uses the same ETFs,
trading dates and cost assumptions.

The sidebar controls the yield lookback, trading cost, equity ranks and
equity/bond split. The default scenario reproduces the strategy notebook,
including maximum drawdown, worst rolling 24-month return and gross and net
Sharpe. Codex assisted with this page and its implementation. Run
`python test_yield_trend.py` to check signal availability, order timing and fees.

## Run locally

```bash
pip install -r requirements.txt
streamlit run fx_app.py
```

Open `http://localhost:8501`.

## How the simulator works

- The signal is the **current replay candle's close**. Orders fill at that close
  plus/minus half the instrument spread. This is a manual replay convention, not
  a tick-accurate execution model.
- P&L is converted to USD. USD-quoted pairs use the price difference directly;
  USD-base pairs (USD/JPY, USD/CAD) divide by the exit rate. Gold uses a
  100-ounce contract.
- Commission is charged per lot per side. Stops and targets are checked against
  each newly revealed candle's high/low. If both are touched in the same candle,
  the stop is assumed to fill first.
- The replay starts with enough history for context and leaves future candles
  hidden. The date jump and progress slider move through the same data.
- Positions are marked to market, but statistics use closed trades only.

## Limitations

- Static historical snapshot; no live prices, swap, slippage, taxes or broker
  execution.
- One position per session, no pending orders, no partial closes and no hedging.
- Drawing tools are limited to horizontal price lines.
- Gold uses futures data as a proxy for XAU/USD.
- The simulator is an educational project, not a trading system or investment
  advice.
