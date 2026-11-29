"""Calculations shared with the Treasury Yield Trend notebook."""

from __future__ import annotations
from typing import Iterable, Mapping
from urllib.parse import urlencode
from urllib.request import urlopen
import numpy as np
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
import yfinance as yf
TRADING_DAYS = 252
DEFAULT_TICKER = "SPHQ"
DEFAULT_BENCHMARK = "SPY"
DEFAULT_RF = "^IRX"
YIELD_EQUITIES = ("SPY", "RSP", "SPHQ")
YIELD_BOND = "BND"
YIELD_RANK_WEIGHTS = (50, 25, 15)
YIELD_START = "2016-01-01"
YIELD_END = "2025-12-31"
YIELD_WARMUP_START = "2014-12-01"
YIELD_TREND_BASELINE = {
    "equity_if_falling": 0.30,
    "second_if_falling": "SPHQ",
    "first_if_rising": "SPHQ",
    "lookback_months": 1,
    "confirmation_bps": 0.0,
    "cost_bps": 5.0,
}


def download_prices(
    tickers: Iterable[str] = (DEFAULT_TICKER,),
    start: str = "2008-01-01",
    end: str = "2026-01-01",
    benchmark: str = DEFAULT_BENCHMARK,
    rf_ticker: str = DEFAULT_RF,
) -> dict[str, pd.DataFrame | pd.DatetimeIndex | None]:
    """Download adjusted OHLC data through Yahoo Finance.

    Returns a dictionary with ``open``, ``close``, ``volume`` and ``calendar``.
    The calendar is the benchmark's trading calendar.
    """
    tickers = list(dict.fromkeys(list(tickers)))
    all_tickers = list(dict.fromkeys(tickers + [benchmark, rf_ticker]))

    raw = yf.download(
        all_tickers,
        start=start,
        end=end,
        auto_adjust=True,
        progress=False,
        threads=True,
        group_by="column",
    )
    if raw is None or raw.empty:
        raise ValueError("Yahoo Finance returned no data. Check the tickers and dates.")

    if isinstance(raw.columns, pd.MultiIndex):
        first_level = list(raw.columns.get_level_values(0))
        if "Close" in first_level:
            close = raw["Close"].copy()
            open_ = raw["Open"].copy()
            high = raw["High"].copy()
            low = raw["Low"].copy()
            volume = raw["Volume"].copy() if "Volume" in first_level else None
        else:
            close = raw.xs("Close", axis=1, level=1).copy()
            open_ = raw.xs("Open", axis=1, level=1).copy()
            high = raw.xs("High", axis=1, level=1).copy()
            low = raw.xs("Low", axis=1, level=1).copy()
            volume = (
                raw.xs("Volume", axis=1, level=1).copy()
                if "Volume" in raw.columns.get_level_values(1)
                else None
            )
    else:
        if "Close" not in raw.columns:
            raise ValueError("Could not find a Close column in the downloaded data.")
        close = raw[["Close"]].copy()
        open_ = raw[["Open"]].copy()
        high = raw[["High"]].copy()
        low = raw[["Low"]].copy()
        volume = raw[["Volume"]].copy() if "Volume" in raw.columns else None
        close.columns = [tickers[0]]
        open_.columns = [tickers[0]]
        high.columns = [tickers[0]]
        low.columns = [tickers[0]]
        if volume is not None:
            volume.columns = [tickers[0]]

    close = close.reindex(columns=all_tickers)
    open_ = open_.reindex(columns=all_tickers)
    high = high.reindex(columns=all_tickers)
    low = low.reindex(columns=all_tickers)
    if volume is not None:
        volume = volume.reindex(columns=all_tickers)

    if benchmark not in close.columns or close[benchmark].dropna().empty:
        raise ValueError(f"No usable data for benchmark {benchmark}.")

    calendar = close[benchmark].dropna().index
    calendar = calendar.tz_localize(None) if calendar.tz is not None else calendar
    close = close.reindex(calendar)
    open_ = open_.reindex(calendar)
    high = high.reindex(calendar)
    low = low.reindex(calendar)
    if volume is not None:
        volume = volume.reindex(calendar)

    return {
        "open": open_,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
        "calendar": calendar,
    }


def download_month_end_3y_yield(start: str, end: str) -> pd.Series:
    """Return the latest FRED 3-year yield available at each calendar month-end."""
    query = urlencode({"id": "DGS3", "cosd": start, "coed": end})
    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?{query}"
    with urlopen(url, timeout=20) as response:
        data = pd.read_csv(response, parse_dates=["observation_date"], na_values=["."])
    daily = data.set_index("observation_date").sort_index()["DGS3"].dropna()
    # The H.15 release typically reports the previous Fed business day's yield.
    publication_lag = pd.offsets.CustomBusinessDay(calendar=USFederalHolidayCalendar())
    available = pd.Series(daily.to_numpy(), index=[date + publication_lag for date in daily.index])
    months = pd.period_range(start, end, freq="M")
    monthly = available.groupby(available.index.to_period("M")).last().reindex(months)
    if monthly.isna().any():
        raise ValueError("FRED did not return a usable 3-year Treasury yield for every month.")
    monthly.index = months.to_timestamp(how="end").normalize()
    return monthly.rename("DGS3")


def download_yield_trend_data() -> tuple[dict, pd.Series]:
    """Full OHLC snapshot plus the FRED month-end 3-year yield."""
    end_exclusive = (pd.Timestamp(YIELD_END) + pd.Timedelta(days=1)).date().isoformat()
    prices = download_prices(
        [*YIELD_EQUITIES, YIELD_BOND],
        start=YIELD_WARMUP_START,
        end=end_exclusive,
    )
    return prices, download_month_end_3y_yield(YIELD_WARMUP_START, YIELD_END)


def download_yield_trend_inputs() -> tuple[pd.DataFrame, pd.Series]:
    """Backwards-compatible close-only loader used by the original page/tests."""
    prices, monthly_yield = download_yield_trend_data()
    return prices["close"], monthly_yield


def yield_trend_targets(
    monthly_yield: pd.Series,
    *,
    equity_if_falling: float,
    second_if_falling: str,
    first_if_rising: str,
    lookback_months: int = 1,
    confirmation_bps: float = 0.0,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Create state weights and monthly targets for group-selected ranks.

    ``confirmation_bps`` holds the previous regime until the yield change
    clears the band. Zero preserves the original switch-on-any-move rule.
    The band is expressed in basis points and converted to percentage points.
    """
    tilts = ("RSP", "SPHQ")
    if second_if_falling not in tilts or first_if_rising not in tilts:
        raise ValueError("Choose the requested equity rank from RSP and SPHQ.")
    if equity_if_falling not in (0.3, 0.7) or lookback_months < 1:
        raise ValueError("Use one of the two equity/bond splits and a positive yield lookback.")
    if not np.isfinite(confirmation_bps) or confirmation_bps < 0:
        raise ValueError("The confirmation band must be a non-negative number.")

    rank_weights = np.asarray(YIELD_RANK_WEIGHTS) / sum(YIELD_RANK_WEIGHTS)
    third_if_falling = next(ticker for ticker in tilts if ticker != second_if_falling)
    second_if_rising = next(ticker for ticker in tilts if ticker != first_if_rising)
    rising_equity = 1.0 - equity_if_falling
    falling = dict(zip(("SPY", second_if_falling, third_if_falling), equity_if_falling * rank_weights))
    rising = dict(zip((first_if_rising, second_if_rising, "SPY"), rising_equity * rank_weights))
    falling[YIELD_BOND] = rising_equity
    rising[YIELD_BOND] = equity_if_falling
    state_weights = pd.DataFrame([falling, rising], index=["Falling", "Rising"], columns=[*YIELD_EQUITIES, YIELD_BOND])

    changes = monthly_yield.diff(lookback_months)
    if confirmation_bps:
        threshold = confirmation_bps / 100.0
        directions = []
        current = np.nan
        for change in changes:
            if pd.isna(change):
                directions.append(np.nan)
                continue
            if np.isnan(current):
                if change != 0:
                    current = 1.0 if change > 0 else -1.0
            elif abs(change) >= threshold:
                current = 1.0 if change > 0 else -1.0
            directions.append(current)
        direction = (
            pd.Series(directions, index=changes.index)
            .replace(0, np.nan)
            .ffill()
            .dropna()
        )
    else:
        direction = np.sign(changes).replace(0, np.nan).ffill().dropna()
    states = direction.map({-1.0: "Falling", 1.0: "Rising"})
    targets = state_weights.loc[states].set_axis(states.index)
    return state_weights, targets


def run_monthly_etf_backtest(
    close: pd.DataFrame,
    targets: pd.DataFrame,
    *,
    lag: int = 2,
    cost_bps: float = 5.0,
    initial_cash: float = 100_000.0,
) -> dict:
    """Execute long-only ETF targets on the close of the lag-th session after each signal.

    The caller supplies adjusted closes on the US equity trading calendar,
    starting with a base close on or before the first signal, and one row of
    target weights per signal. A signal can fall on a nontrading date.
    """
    if not isinstance(lag, int) or lag < 1:
        raise ValueError("The lag must be a positive number of trading sessions.")
    if not 0 <= cost_bps <= 100 or not np.isfinite(initial_cash) or initial_cash <= 0:
        raise ValueError("Use positive initial capital and trading costs between 0 and 100 bps per side.")
    if close.index.has_duplicates or not close.index.is_monotonic_increasing:
        raise ValueError("Price dates must be unique and in ascending order.")
    if len(close) < 2 or targets.empty or targets.index.to_period("M").has_duplicates:
        raise ValueError("Provide at least two price dates and at most one target per month.")
    if targets.index.min() < close.index[0] or targets.columns.has_duplicates:
        raise ValueError("Use unique ETF tickers and begin the price calendar on or before the first signal.")

    prices = close.reindex(columns=targets.columns).to_numpy(dtype=float)
    invalid_price = ~np.isfinite(prices) | (prices <= 0)
    if invalid_price.any():
        day, asset = np.argwhere(invalid_price)[0]
        raise ValueError(f"Missing or invalid adjusted close for {targets.columns[asset]} on {close.index[day]:%Y-%m-%d}.")

    weights = targets.to_numpy(dtype=float)
    totals = weights.sum(axis=1)
    if not np.isfinite(weights).all() or (weights < 0).any() or not np.allclose(totals, 1, rtol=0, atol=1e-8):
        raise ValueError("Each row of target weights must be nonnegative and sum to 100%.")
    weights = weights / totals[:, None]

    execution_days = close.index.searchsorted(targets.index, side="right") + lag - 1
    orders = {day: row for row, day in enumerate(execution_days) if day < len(close)}
    if not orders:
        raise ValueError("There are no executable orders within the price sample.")
    if len(orders) != (execution_days < len(close)).sum():
        raise ValueError("Multiple signals resolve to the same execution date.")

    cash = float(initial_cash)
    shares = np.zeros(len(targets.columns))
    cost = cost_bps / 10_000
    equity_rows = []
    trade_rows = []
    weight_rows = []
    for day, price in enumerate(prices):
        marked_holdings = shares * price
        nav = cash + marked_holdings.sum()
        if day in orders:
            row = orders[day]
            target = weights[row]
            after_fee = nav
            # The iteration is a contraction of at most 1% at allowed fee rates.
            # Solve post-fee NAV so both sides are paid and no cash is borrowed.
            for _ in range(8):
                after_fee = nav - cost * np.abs(target * after_fee - marked_holdings).sum()
            allocation = target * after_fee
            for asset, change in enumerate(allocation - marked_holdings):
                if abs(change) > 1e-10:
                    trade_rows.append((
                        targets.index[row], close.index[day], targets.columns[asset],
                        "buy" if change > 0 else "sell", price[asset], abs(change), abs(change) * cost,
                    ))
            shares = allocation / price
            cash = 0.0
            marked_holdings = allocation
        invested = marked_holdings.sum()
        nav = cash + invested
        weight_rows.append(marked_holdings / nav if nav > 0 else np.zeros(len(targets.columns)))
        equity_rows.append((nav, cash, invested))

    equity = pd.DataFrame(equity_rows, index=close.index, columns=["Equity", "Cash", "Invested"])
    trades = pd.DataFrame(trade_rows, columns=["SignalDate", "ExecDate", "Ticker", "Action", "Price", "Notional", "Fee"])
    daily_weights = pd.DataFrame(weight_rows, index=close.index, columns=targets.columns)
    return {"equity": equity, "trades": trades, "weights": daily_weights}


def performance_metrics(
    equity: pd.Series | pd.DataFrame,
    benchmark: pd.Series,
    rf_daily: pd.Series,
    periods: int = TRADING_DAYS,
) -> dict:
    """Required performance measures plus supporting evidence.

    Alpha is the annualized regression intercept of daily excess returns.
    Beta is the daily covariance slope and is *not* annualized.
    The information ratio is benchmark-relative: mean(active) / std(active).
    """
    if isinstance(equity, pd.DataFrame):
        equity = equity["Equity"]
    equity = equity.astype(float)
    benchmark = benchmark.astype(float).reindex(equity.index)

    returns = equity.pct_change(fill_method=None).dropna()
    bench_returns = benchmark.pct_change(fill_method=None).reindex(returns.index).dropna()
    returns = returns.reindex(bench_returns.index)
    rf = rf_daily.reindex(returns.index).ffill()

    excess = returns - rf
    bench_excess = bench_returns - rf
    years = len(returns) / periods

    cagr = (equity.iloc[-1] / equity.iloc[0]) ** (1.0 / years) - 1.0
    bench_cagr = (benchmark.iloc[-1] / benchmark.iloc[0]) ** (1.0 / years) - 1.0
    arithmetic = returns.mean() * periods
    bench_arithmetic = bench_returns.mean() * periods

    vol = returns.std(ddof=1) * np.sqrt(periods)
    bench_vol = bench_returns.std(ddof=1) * np.sqrt(periods)

    sharpe = excess.mean() / excess.std(ddof=1) * np.sqrt(periods)
    bench_sharpe = bench_excess.mean() / bench_excess.std(ddof=1) * np.sqrt(periods)

    beta = np.cov(returns, bench_returns, ddof=1)[0, 1] / np.var(bench_returns, ddof=1)
    alpha_daily = excess.mean() - beta * bench_excess.mean()
    alpha = alpha_daily * periods

    x = np.column_stack([np.ones(len(excess)), bench_excess.to_numpy(float)])
    coef, *_ = np.linalg.lstsq(x, excess.to_numpy(float), rcond=None)
    resid = excess.to_numpy(float) - x @ coef
    dof = len(excess) - 2
    sigma2 = float(resid @ resid) / dof
    se_alpha_daily = np.sqrt(sigma2 * np.linalg.inv(x.T @ x)[0, 0])
    alpha_t = float(coef[0] / se_alpha_daily)

    active = returns - bench_returns
    information_ratio = active.mean() / active.std(ddof=1) * np.sqrt(periods)
    tracking_error = active.std(ddof=1) * np.sqrt(periods)

    cumulative = (1.0 + returns).cumprod()
    drawdown = cumulative / cumulative.cummax() - 1.0
    max_drawdown = float(drawdown.min())
    trough = drawdown.idxmin()
    peak = cumulative.loc[:trough].idxmax()

    return {
        "CAGR": float(cagr),
        "BenchmarkCAGR": float(bench_cagr),
        "ArithmeticReturn": float(arithmetic),
        "BenchmarkArithmeticReturn": float(bench_arithmetic),
        "Volatility": float(vol),
        "BenchmarkVolatility": float(bench_vol),
        "Sharpe": float(sharpe),
        "BenchmarkSharpe": float(bench_sharpe),
        "Beta": float(beta),
        "Alpha": float(alpha),
        "AlphaT": alpha_t,
        "InformationRatio": float(information_ratio),
        "TrackingError": float(tracking_error),
        "MaxDrawdown": max_drawdown,
        "MaxDrawdownPeak": peak,
        "MaxDrawdownTrough": trough,
        "Years": float(years),
        "Observations": int(len(returns)),
    }


def rolling_outcomes(
    equity: pd.Series | pd.DataFrame,
    benchmark: pd.Series,
    window: int = 504,
) -> dict[str, pd.DataFrame | pd.Series]:
    """Overlapping holding-period outcomes, default 24 months (504 days)."""
    if isinstance(equity, pd.DataFrame):
        equity = equity["Equity"]
    equity = equity.astype(float)
    benchmark = benchmark.astype(float).reindex(equity.index)

    strat = (equity.shift(-window) / equity - 1.0).dropna()
    bench = (benchmark.shift(-window) / benchmark - 1.0).dropna().reindex(strat.index)

    summary = pd.DataFrame(
        {
            "Strategy": [
                len(strat), strat.min(), strat.median(), strat.max(), (strat > 0).mean(),
            ],
            "Benchmark": [
                len(bench), bench.min(), bench.median(), bench.max(), (bench > 0).mean(),
            ],
        },
        index=["Windows", "Worst", "Median", "Best", "% Positive"],
    )
    return {"summary": summary, "strategy": strat, "benchmark": bench}


def run_yield_trend_scenario(
    close: pd.DataFrame,
    monthly_yield: pd.Series,
    *,
    equity_if_falling: float = YIELD_TREND_BASELINE["equity_if_falling"],
    second_if_falling: str = YIELD_TREND_BASELINE["second_if_falling"],
    first_if_rising: str = YIELD_TREND_BASELINE["first_if_rising"],
    lookback_months: int = YIELD_TREND_BASELINE["lookback_months"],
    confirmation_bps: float = YIELD_TREND_BASELINE["confirmation_bps"],
    cost_bps: float = YIELD_TREND_BASELINE["cost_bps"],
    lag: int = 2,
    initial_cash: float = 100_000.0,
) -> dict:
    """Run the 2016–2025 yield trend and its fixed-weight comparator."""
    state_weights, targets = yield_trend_targets(
        monthly_yield,
        equity_if_falling=equity_if_falling,
        second_if_falling=second_if_falling,
        first_if_rising=first_if_rising,
        lookback_months=lookback_months,
        confirmation_bps=confirmation_bps,
    )
    base = pd.Timestamp(YIELD_START) - pd.Timedelta(days=1)
    prices = close.loc[base:YIELD_END]
    targets = targets.loc[base:YIELD_END]
    fixed_targets = pd.DataFrame(
        [state_weights.mean().to_dict()] * len(targets),
        index=targets.index,
    )
    strategy = run_monthly_etf_backtest(
        prices, targets, lag=lag, cost_bps=cost_bps, initial_cash=initial_cash
    )
    policy = run_monthly_etf_backtest(
        prices, fixed_targets, lag=lag, cost_bps=cost_bps, initial_cash=initial_cash
    )
    gross_strategy = (
        run_monthly_etf_backtest(prices, targets, lag=lag, cost_bps=0, initial_cash=initial_cash)
        if cost_bps else strategy
    )
    gross_policy = (
        run_monthly_etf_backtest(prices, fixed_targets, lag=lag, cost_bps=0, initial_cash=initial_cash)
        if cost_bps else policy
    )
    spy = prices[DEFAULT_BENCHMARK]
    rf_annual = close[DEFAULT_RF].ffill().shift(1) / 100.0
    rf_daily = ((1.0 + rf_annual) ** (1.0 / TRADING_DAYS) - 1.0).loc[prices.index]
    return {
        "strategy": strategy,
        "policy": policy,
        "gross_strategy": gross_strategy,
        "gross_policy": gross_policy,
        "spy": spy,
        "rf_daily": rf_daily,
        "state_weights": state_weights,
        "targets": targets,
        "monthly_yield": monthly_yield,
    }


def yield_trend_metrics(result: Mapping) -> pd.DataFrame:
    """Report the same performance measures for the notebook and Streamlit."""
    spy = result["spy"]
    rf_daily = result["rf_daily"]
    columns = {}
    for label, key in [("Yield trend", "strategy"), ("Fixed-weight mix", "policy")]:
        equity = result[key]["equity"]
        net = performance_metrics(equity, spy, rf_daily)
        gross = performance_metrics(result[f"gross_{key}"]["equity"], spy, rf_daily)
        rolling = rolling_outcomes(equity, spy)["summary"]
        columns[label] = {
            "Maximum drawdown": net["MaxDrawdown"],
            "Worst rolling 24 months": rolling.loc["Worst", "Strategy"],
            "Net Sharpe": net["Sharpe"],
            "Gross Sharpe": gross["Sharpe"],
            "Annualized average return": net["ArithmeticReturn"],
            "Annualized volatility": net["Volatility"],
            "Annualized alpha vs SPY": net["Alpha"],
            "Beta vs SPY": net["Beta"],
            "Information ratio vs SPY": net["InformationRatio"],
        }
    return pd.DataFrame(columns)
