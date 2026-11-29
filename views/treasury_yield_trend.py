"""Treasury Yield Trend — dark FXR Studio dashboard.

The allocation rule and backtest live in ``treasury_yield.py``. This page only
builds the visual payload, KPI cards, tables and controls. The default scenario
reproduces the strategy's 2016–2025 baseline.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

import treasury_yield as ty
from chart_components import treasury_chart

BASELINE = {
    "falling_equity": 30,
    "second_falling": "SPHQ",
    "first_rising": "SPHQ",
    "lookback": 1,
    "confirmation": 0.0,
    "cost": 5.0,
    "lag": 2,
    "capital": 100_000.0,
    "candle": "SPHQ",
    "show_all_legs": False,
}
TICKERS = ["SPY", "RSP", "SPHQ", "BND"]

st.set_page_config(
    page_title="Treasury Yield Trend | FXR Studio",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .stApp {background: #0b0e11; color: #e7ebf2;}
    [data-testid="stHeader"] {background: #0b0e11;}
    [data-testid="stToolbar"] {display: none;}
    #MainMenu, footer {visibility: hidden;}
    .block-container {padding: .45rem 1.25rem 2.2rem; max-width: 1500px;}
    h1, h2, h3 {color: #e7ebf2; letter-spacing: -.3px;}
    p, li, .stMarkdown {color: #aeb8c6;}
    [data-testid="stSidebar"] {background: #0f1318; border-right: 1px solid #232b38;}
    [data-testid="stSidebar"] .block-container {padding: 1.1rem .9rem;}
    [data-testid="stSidebar"] h3 {font-size: 13px; letter-spacing: 1.2px; color: #00c2a8;}
    [data-testid="stMetric"] {
        background: #131820; border: 1px solid #232b38; border-radius: 8px;
        padding: 9px 11px; min-height: 74px;
    }
    [data-testid="stMetricValue"] {color: #e7ebf2; font-size: 1.45rem; letter-spacing: -.4px;}
    [data-testid="stMetricLabel"] {color: #8b96a8; font-size: .72rem; text-transform: uppercase; letter-spacing: .5px;}
    [data-testid="stMetricDelta"] {font-size: .7rem;}
    .stTabs [data-baseweb="tab-list"] {gap: 4px; border-bottom: 1px solid #232b38;}
    .stTabs [data-baseweb="tab"] {color: #8b96a8; font-size: 11px; font-weight: 600; padding: 8px 10px;}
    .stTabs [aria-selected="true"] {color: #00c2a8;}
    [data-testid="stDataFrame"] {border: 1px solid #232b38; border-radius: 8px;}
    [data-testid="stExpander"] {background: #131820; border: 1px solid #232b38; border-radius: 8px;}
    .stButton button {
        background: #131820; color: #c8d0dc; border: 1px solid #2b3544;
        border-radius: 5px; font-size: 11px;
    }
    .stButton button:hover {border-color: #00c2a8; color: #00c2a8;}
    .topline {
        display: flex; align-items: center; justify-content: space-between;
        color: #6f7b8d; font-size: 10px; letter-spacing: .7px; text-transform: uppercase;
        padding: 2px 2px 8px;
    }
    .topline b {color: #c8d0dc; font-weight: 600;}
    .badge {
        display: inline-block; padding: 3px 7px; border-radius: 4px; font-size: 9px;
        font-weight: 700; letter-spacing: .5px;
    }
    .badge.base {color: #00c2a8; background: rgba(0,194,168,.12); border: 1px solid rgba(0,194,168,.28);}
    .badge.custom {color: #f0b90b; background: rgba(240,185,11,.1); border: 1px solid rgba(240,185,11,.28);}
    .side-note {color: #6f7b8d; font-size: 9px; line-height: 1.45;}
    .side-title {color: #00c2a8; font-size: 11px; font-weight: 700; letter-spacing: 1.1px; margin-bottom: 2px;}
    div[data-testid="stAlert"] {border-radius: 7px; font-size: 11px;}
    </style>
    """,
    unsafe_allow_html=True,
)


# --------------------------------------------------------------------------- #
# Data and scenario
# --------------------------------------------------------------------------- #
@st.cache_data(ttl=3600, show_spinner="Downloading ETF prices and Treasury yields…")
def load_inputs() -> tuple[dict, pd.Series]:
    return ty.download_yield_trend_data()


@st.cache_data(show_spinner=False)
def run_scenario(
    falling_equity: int,
    second_falling: str,
    first_rising: str,
    lookback: int,
    confirmation: float,
    cost: float,
    lag: int,
    capital: float,
) -> dict:
    prices, monthly_yield = load_inputs()
    return ty.run_yield_trend_scenario(
        prices["close"],
        monthly_yield,
        equity_if_falling=falling_equity / 100.0,
        second_if_falling=second_falling,
        first_if_rising=first_rising,
        lookback_months=int(lookback),
        confirmation_bps=float(confirmation),
        cost_bps=float(cost),
        lag=int(lag),
        initial_cash=float(capital),
    )


@st.cache_data(show_spinner=False)
def sensitivity(
    falling_equity: int,
    second_falling: str,
    first_rising: str,
    lookback: int,
    confirmation: float,
    cost: float,
    lag: int,
    capital: float,
) -> dict:
    prices, monthly_yield = load_inputs()

    def one(cost_bps: float, lookback_months: int, confirmation_bps: float) -> dict:
        result = ty.run_yield_trend_scenario(
            prices["close"],
            monthly_yield,
            equity_if_falling=falling_equity / 100.0,
            second_if_falling=second_falling,
            first_if_rising=first_rising,
            lookback_months=int(lookback_months),
            confirmation_bps=float(confirmation_bps),
            cost_bps=float(cost_bps),
            lag=int(lag),
            initial_cash=float(capital),
        )
        metrics = ty.performance_metrics(result["strategy"]["equity"], result["spy"], result["rf_daily"])
        return {"cagr": metrics["CAGR"], "sharpe": metrics["Sharpe"], "maxdd": metrics["MaxDrawdown"]}

    return {
        "cost": [
            {"label": value, **one(value, lookback, confirmation)}
            for value in [0, 5, 10, 20, 30]
        ],
        "lookback": [
            {"label": value, **one(cost, value, confirmation)}
            for value in [1, 3, 6, 12]
        ],
        "confirmation": [
            {"label": value, **one(cost, lookback, value)}
            for value in [0, 5, 10, 20, 30]
        ],
    }


# --------------------------------------------------------------------------- #
# Formatting helpers
# --------------------------------------------------------------------------- #
def line(series: pd.Series, digits: int = 6) -> list[dict]:
    return [
        {"time": d.strftime("%Y-%m-%d"), "value": round(float(v), digits)}
        for d, v in series.items()
        if pd.notna(v)
    ]


def candles(
    open_: pd.Series, high: pd.Series, low: pd.Series, close: pd.Series
) -> list[dict]:
    rows = []
    for d in close.index:
        o, h, l, c = open_.get(d), high.get(d), low.get(d), close.get(d)
        if any(pd.isna(x) for x in (o, h, l, c)):
            continue
        rows.append(
            {
                "time": d.strftime("%Y-%m-%d"),
                "open": round(float(o), 4),
                "high": round(float(h), 4),
                "low": round(float(l), 4),
                "close": round(float(c), 4),
            }
        )
    return rows


def clean_metrics(metrics: dict) -> dict:
    out = {}
    for key, value in metrics.items():
        if isinstance(value, pd.Timestamp):
            out[key] = value.strftime("%Y-%m-%d")
        elif isinstance(value, (float, np.floating)):
            numeric = float(value)
            out[key] = numeric if np.isfinite(numeric) else None
        elif isinstance(value, (int, np.integer)):
            out[key] = int(value)
        else:
            out[key] = value
    return out


def calendar_returns(equity: pd.Series, policy: pd.Series, spy: pd.Series) -> pd.DataFrame:
    frame = pd.DataFrame({"Yield trend": equity, "Fixed mix": policy, "SPY": spy})
    yearly = frame.resample("YE").last()
    returns = yearly.pct_change().dropna()
    returns.index = returns.index.year
    return returns


def trade_summary(trades: pd.DataFrame, equity: pd.Series) -> dict:
    if trades.empty:
        return {
            "Trades": 0,
            "Rebalances": 0,
            "TotalFees": 0.0,
            "CostDrag": 0.0,
            "Turnover": 0.0,
            "AverageTrade": 0.0,
        }
    years = len(equity) / 252
    return {
        "Trades": int(len(trades)),
        "Rebalances": int(trades["ExecDate"].nunique()),
        "TotalFees": float(trades["Fee"].sum()),
        "CostDrag": float(trades["Fee"].sum() / equity.mean()),
        "Turnover": float(trades["Notional"].sum() / equity.mean() / years) if years else 0.0,
        "AverageTrade": float(trades["Notional"].mean()),
    }


def map_to_trading(index: pd.DatetimeIndex, dates: pd.DatetimeIndex) -> pd.DatetimeIndex:
    positions = index.searchsorted(dates, side="right") - 1
    positions = np.clip(positions, 0, len(index) - 1)
    return index[positions]


def regime_states(result: dict) -> pd.Series:
    """Recover the monthly Falling/Rising state from the target BND weight."""
    falling_bnd = float(result["state_weights"].loc["Falling", "BND"])
    rising_bnd = float(result["state_weights"].loc["Rising", "BND"])
    target_bnd = result["targets"]["BND"]
    return pd.Series(
        np.where(
            (target_bnd - falling_bnd).abs() <= (target_bnd - rising_bnd).abs(),
            "Falling",
            "Rising",
        ),
        index=result["targets"].index,
    )


def build_payload(result: dict, prices: dict, params: dict, baseline: bool) -> dict:
    strategy = result["strategy"]["equity"]["Equity"]
    policy = result["policy"]["equity"]["Equity"]
    spy = result["spy"]
    rf = result["rf_daily"]

    metrics = ty.performance_metrics(strategy, spy, rf)

    rolling = ty.rolling_outcomes(strategy, spy)
    rolling_policy = ty.rolling_outcomes(policy, spy)
    rolling_spy = ty.rolling_outcomes(spy, spy)

    growth_s = strategy / strategy.iloc[0]
    growth_f = policy / policy.iloc[0]
    growth_b = spy / spy.iloc[0]
    dd_s = growth_s / growth_s.cummax() - 1.0
    dd_f = growth_f / growth_f.cummax() - 1.0
    dd_b = growth_b / growth_b.cummax() - 1.0

    weights = result["strategy"]["weights"].reindex(strategy.index).fillna(0.0)
    equity_exposure = weights[["SPY", "RSP", "SPHQ"]].sum(axis=1)
    exposure = {
        "equity": line(equity_exposure),
        "bond": line(weights["BND"]),
        "current": {
            "equity": float(equity_exposure.iloc[-1]),
            "bond": float(weights["BND"].iloc[-1]),
        },
    }

    yield_series = result["monthly_yield"]
    start = strategy.index[0]
    yield_series = yield_series.loc[start:]
    mapped = map_to_trading(strategy.index, yield_series.index)
    signal_series = pd.Series(yield_series.to_numpy(), index=mapped).groupby(level=0).last()

    lookback = int(params["lookback"])
    states = regime_states(result).loc[start:]
    state_dates = map_to_trading(strategy.index, states.index)
    regime = [
        {"time": d.strftime("%Y-%m-%d"), "state": state}
        for d, state in zip(state_dates, states.to_numpy())
    ]

    markers = []
    previous = None
    for date, state in states.items():
        if state != previous:
            mapped_date = strategy.index[strategy.index.searchsorted(date, side="right") - 1]
            markers.append(
                {
                    "time": mapped_date.strftime("%Y-%m-%d"),
                    "state": state,
                    "yield": round(float(yield_series.loc[date]), 6),
                }
            )
            previous = state

    last_state = states.iloc[-1] if len(states) else "—"
    last_change = yield_series.diff(lookback).iloc[-1] if len(yield_series) > lookback else np.nan
    signal_payload = {
        "yield": line(signal_series),
        "regime": regime,
        "markers": markers,
        "current": {
            "yield": float(yield_series.iloc[-1]),
            "state": last_state,
            "change": float(last_change) if pd.notna(last_change) else 0.0,
        },
    }

    ticker = params["candle"]
    targets = result["targets"]
    state_change_dates = targets.index[
        (targets.diff().abs().sum(axis=1).fillna(1.0) > 1e-9)
    ]
    ticker_trades = result["strategy"]["trades"]
    ticker_trades = ticker_trades.loc[ticker_trades["Ticker"] == ticker].copy()
    if not params.get("show_all_legs", False):
        ticker_trades = ticker_trades.loc[
            ticker_trades["SignalDate"].isin(state_change_dates)
        ]
    price_rows = []
    if not ticker_trades.empty:
        for _, row in ticker_trades.iterrows():
            price_rows.append(
                {
                    "signalDate": pd.Timestamp(row["SignalDate"]).strftime("%Y-%m-%d"),
                    "execDate": pd.Timestamp(row["ExecDate"]).strftime("%Y-%m-%d"),
                    "action": row["Action"],
                    "price": round(float(row["Price"]), 4),
                    "notional": round(float(row["Notional"]), 2),
                    "fee": round(float(row["Fee"]), 2),
                }
            )

    trades = result["strategy"]["trades"]
    summary = trade_summary(trades, strategy)
    calendar = calendar_returns(strategy, policy, spy)

    return {
        "meta": {
            "group": "FXR Studio",
            "strategy": "Treasury Yield Trend",
            "sample": f"{ty.YIELD_START} to {ty.YIELD_END}",
            "sampleShort": f"{ty.YIELD_START[:4]}–{ty.YIELD_END[:4]}",
            "source": "Yahoo Finance + FRED",
            "baseline": baseline,
        },
        "params": {
            "falling_equity": int(params["falling_equity"]),
            "second_falling": params["second_falling"],
            "first_rising": params["first_rising"],
            "lookback": int(params["lookback"]),
            "confirmation": float(params["confirmation"]),
            "cost": float(params["cost"]),
            "lag": int(params["lag"]),
            "capital": float(params["capital"]),
            "candle": ticker,
        },
        "growth": {
            "strategy": line(growth_s),
            "fixed": line(growth_f),
            "spy": line(growth_b),
            "final": {
                "strategy": float(growth_s.iloc[-1]),
                "fixed": float(growth_f.iloc[-1]),
                "spy": float(growth_b.iloc[-1]),
            },
        },
        "drawdown": {
            "strategy": line(dd_s),
            "fixed": line(dd_f),
            "spy": line(dd_b),
            "max": {
                "strategy": float(dd_s.min()),
                "fixed": float(dd_f.min()),
                "spy": float(dd_b.min()),
            },
        },
        "exposure": exposure,
        "signal": signal_payload,
        "prices": {
            "ticker": ticker,
            "mode": "all monthly rebalance legs" if params.get("show_all_legs", False) else "regime-change legs only",
            "candles": candles(
                prices["open"][ticker].reindex(strategy.index),
                prices["high"][ticker].reindex(strategy.index),
                prices["low"][ticker].reindex(strategy.index),
                prices["close"][ticker].reindex(strategy.index),
            ),
            "trades": price_rows,
        },
        "rolling": {
            "strategy": line(rolling["strategy"]),
            "fixed": line(rolling_policy["strategy"]),
            "spy": line(rolling["benchmark"]),
            "summary": {
                "windows": int(rolling["summary"].loc["Windows", "Strategy"]),
                "strategy": {
                    key: float(rolling["summary"].loc[key, "Strategy"])
                    for key in ["Worst", "Median", "Best", "% Positive"]
                },
                "fixed": {
                    key: float(rolling_policy["summary"].loc[key, "Strategy"])
                    for key in ["Worst", "Median", "Best", "% Positive"]
                },
                "spy": {
                    key: float(rolling_spy["summary"].loc[key, "Strategy"])
                    for key in ["Worst", "Median", "Best", "% Positive"]
                },
            },
        },
        "metrics": clean_metrics(metrics),
        "tradeSummary": summary,
        "calendar": [
            {
                "year": int(year),
                "strategy": float(row["Yield trend"]),
                "fixed": float(row["Fixed mix"]),
                "spy": float(row["SPY"]),
            }
            for year, row in calendar.iterrows()
        ],
        "metaNote": "Historical simulation, not investment advice.",
    }


# --------------------------------------------------------------------------- #
# Sidebar
# --------------------------------------------------------------------------- #
for key, value in BASELINE.items():
    if key not in st.session_state:
        st.session_state[key] = value


def reset_defaults() -> None:
    for key, value in BASELINE.items():
        st.session_state[key] = value


with st.sidebar:
    st.markdown("<div class='side-title'>ASSUMPTIONS</div>", unsafe_allow_html=True)
    st.caption("Defaults reproduce the strategy's 2016–2025 baseline.")
    falling_equity = st.selectbox(
        "Equity share when yields fall",
        [30, 70],
        key="falling_equity",
        format_func=lambda value: f"{value}% / {100 - value}%",
        help="When yields rise, the split reverses. The remaining sleeve is BND.",
    )
    second_falling = st.selectbox(
        "Second-ranked ETF when yields fall",
        ["SPHQ", "RSP"],
        key="second_falling",
        help="SPY ranks first when yields fall.",
    )
    first_rising = st.selectbox(
        "First-ranked ETF when yields rise",
        ["SPHQ", "RSP"],
        key="first_rising",
        help="SPY ranks third when yields rise.",
    )
    lookback = st.slider(
        "Yield-change lookback (months)",
        1,
        12,
        step=1,
        key="lookback",
        help="The signal compares the month-end 3-year yield with this many months earlier.",
    )
    confirmation = st.slider(
        "Switch confirmation band (bps)",
        0,
        30,
        step=1,
        key="confirmation",
        help=(
            "Hold the current regime unless the yield change clears this band. "
            "0 = switch on any nonzero move; 5 bps = only switch when the move is at least 0.05 pp."
        ),
    )
    cost = st.slider(
        "Transaction cost (bps per side)",
        0,
        30,
        step=1,
        key="cost",
        help="Commission, spread and slippage. The baseline is 5 bps.",
    )
    lag = st.slider(
        "Execution lag (trading sessions)",
        1,
        3,
        step=1,
        key="lag",
        help=(
            "Delays execution only; the month-end signal is fixed and is not re-checked. "
            "A later yield reversal does not cancel the trade. Use the confirmation band "
            "to require a persistent move."
        ),
    )
    capital = st.number_input(
        "Initial capital (USD)",
        10_000,
        1_000_000,
        step=10_000,
        key="capital",
    )
    candle = st.selectbox(
        "ETF for the candle view",
        TICKERS,
        key="candle",
        help="The Price & trades view shows this ETF's candles and its own buy/sell legs.",
    )
    show_all_legs = st.checkbox(
        "Show all monthly rebalance legs",
        key="show_all_legs",
        help="Off: show only legs when the yield regime changes. On: show every monthly rebalance.",
    )
    st.button("Reset to baseline", width="stretch", on_click=reset_defaults)
    st.markdown(
        "<div class='side-note' style='margin-top:10px'>"
        "<b style='color:#c8d0dc'>Baseline</b><br>"
        "30/70 when yields fall · SPHQ first/second · 1-month lookback · "
        "0 bps band · 5 bps cost · t+2 close.<br><br>"
        "The fixed mix averages the two target-weight states and trades on the same dates."
        "</div>",
        unsafe_allow_html=True,
    )

# --------------------------------------------------------------------------- #
# Run
# --------------------------------------------------------------------------- #
try:
    prices_data, monthly_yield = load_inputs()
    result = run_scenario(
        int(falling_equity),
        second_falling,
        first_rising,
        int(lookback),
        float(confirmation),
        float(cost),
        int(lag),
        float(capital),
    )
except Exception as exc:
    st.error(f"Could not run the backtest: {exc}")
    st.stop()

baseline = (
    int(falling_equity) == BASELINE["falling_equity"]
    and second_falling == BASELINE["second_falling"]
    and first_rising == BASELINE["first_rising"]
    and int(lookback) == BASELINE["lookback"]
    and abs(float(confirmation) - BASELINE["confirmation"]) < 1e-9
    and abs(float(cost) - BASELINE["cost"]) < 1e-9
    and int(lag) == BASELINE["lag"]
    and int(capital) == int(BASELINE["capital"])
)

params = {
    "falling_equity": int(falling_equity),
    "second_falling": second_falling,
    "first_rising": first_rising,
    "lookback": int(lookback),
    "confirmation": float(confirmation),
    "cost": float(cost),
    "lag": int(lag),
    "capital": float(capital),
    "candle": candle,
    "show_all_legs": bool(show_all_legs),
}
payload = build_payload(result, prices_data, params, baseline)

# --------------------------------------------------------------------------- #
# Header and chart
# --------------------------------------------------------------------------- #
st.markdown(
    f"""
    <div class="topline">
      <div><b>FXR STUDIO</b> · STRATEGY LAB · <b>TREASURY YIELD TREND</b></div>
      <div><span class="badge {'base' if baseline else 'custom'}">
        {'BASELINE' if baseline else 'CUSTOM SCENARIO'}
      </span></div>
    </div>
    """,
    unsafe_allow_html=True,
)

treasury_chart(payload=payload, key="treasury_chart")

st.caption(
    "Chart: **Growth** for cumulative performance · **Price & trades** for the selected ETF's "
    "candles and its material buy/sell legs · **Exposure** for the equity/BND split · "
    "**Yield signal** for the 3-year Treasury yield · **Drawdown** and **Rolling 24m** for risk. "
    "Assumptions are in the sidebar."
)

# --------------------------------------------------------------------------- #
# KPI cards
# --------------------------------------------------------------------------- #
m = result["strategy"]["equity"]["Equity"]
pm = result["policy"]["equity"]["Equity"]
metrics = ty.performance_metrics(m, result["spy"], result["rf_daily"])
policy_metrics = ty.performance_metrics(pm, result["spy"], result["rf_daily"])
with np.errstate(invalid="ignore", divide="ignore"):
    spy_metrics = ty.performance_metrics(result["spy"], result["spy"], result["rf_daily"])
rolling = ty.rolling_outcomes(m, result["spy"])["summary"]
rolling_policy = ty.rolling_outcomes(pm, result["spy"])["summary"]
tr = payload["tradeSummary"]

c1, c2, c3, c4 = st.columns(4)
c1.metric("CAGR, net", f"{metrics['CAGR']:.2%}", help="Compound annual growth rate after transaction costs.")
c2.metric("Volatility", f"{metrics['Volatility']:.2%}", help="Annualized standard deviation of daily returns.")
c3.metric("Sharpe ratio", f"{metrics['Sharpe']:.2f}", help="Excess return per unit of total risk, annualized.")
c4.metric("Beta vs SPY", f"{metrics['Beta']:.2f}", help="Daily regression slope. Beta is NOT annualized.")

c5, c6, c7, c8 = st.columns(4)
c5.metric("Alpha vs SPY", f"{metrics['Alpha']:.2%}", help=f"Annualized regression intercept; t = {metrics['AlphaT']:.2f}.")
c6.metric("IR vs SPY", f"{metrics['InformationRatio']:.2f}", help="Active return per unit of tracking error vs SPY.")
c7.metric(
    "Max drawdown",
    f"{metrics['MaxDrawdown']:.2%}",
    help=f"{metrics['MaxDrawdownPeak'].date()} to {metrics['MaxDrawdownTrough'].date()}.",
)
c8.metric("Worst 24 months", f"{rolling.loc['Worst', 'Strategy']:.2%}", help="Worst overlapping 24-month return in the sample.")

final_s = float(capital) * payload["growth"]["final"]["strategy"]
final_f = float(capital) * payload["growth"]["final"]["fixed"]
final_b = float(capital) * payload["growth"]["final"]["spy"]
st.caption(
    f"Final value of \\${capital:,.0f}: **\\${final_s:,.0f}** · fixed mix: **\\${final_f:,.0f}** · "
    f"SPY: **\\${final_b:,.0f}** · trades: {tr['Trades']} · rebalances: {tr['Rebalances']} · "
    f"costs: \\${tr['TotalFees']:,.0f}"
)

# --------------------------------------------------------------------------- #
# Tabs
# --------------------------------------------------------------------------- #
tab_perf, tab_risk, tab_trades, tab_method = st.tabs(
    ["Performance", "Risk", "Trades & costs", "Method & disclosure"]
)

with tab_perf:
    st.subheader("Headline measures")
    perf = pd.DataFrame(
        {
            "Strategy": [
                f"{metrics['CAGR']:.2%}",
                f"{metrics['ArithmeticReturn']:.2%}",
                f"{metrics['Volatility']:.2%}",
                f"{metrics['Sharpe']:.2f}",
                f"{metrics['Beta']:.2f}",
                f"{metrics['Alpha']:.2%} (t {metrics['AlphaT']:.2f})",
                f"{metrics['InformationRatio']:.2f}",
                f"{metrics['TrackingError']:.2%}",
                f"{metrics['MaxDrawdown']:.2%}",
                f"{rolling.loc['Worst', 'Strategy']:.2%}",
            ],
            "Fixed mix": [
                f"{policy_metrics['CAGR']:.2%}",
                f"{policy_metrics['ArithmeticReturn']:.2%}",
                f"{policy_metrics['Volatility']:.2%}",
                f"{policy_metrics['Sharpe']:.2f}",
                f"{policy_metrics['Beta']:.2f}",
                f"{policy_metrics['Alpha']:.2%} (t {policy_metrics['AlphaT']:.2f})",
                f"{policy_metrics['InformationRatio']:.2f}",
                f"{policy_metrics['TrackingError']:.2%}",
                f"{policy_metrics['MaxDrawdown']:.2%}",
                f"{rolling_policy.loc['Worst', 'Strategy']:.2%}",
            ],
            "SPY": [
                f"{spy_metrics['CAGR']:.2%}",
                f"{spy_metrics['ArithmeticReturn']:.2%}",
                f"{spy_metrics['Volatility']:.2%}",
                f"{spy_metrics['Sharpe']:.2f}",
                "1.00",
                "-",
                "-",
                "-",
                f"{spy_metrics['MaxDrawdown']:.2%}",
                f"{rolling.loc['Worst', 'Benchmark']:.2%}",
            ],
        },
        index=[
            "CAGR, net",
            "Average annual return (arithmetic)",
            "Volatility",
            "Sharpe",
            "Beta vs SPY (not annualized)",
            "Alpha vs SPY (annualized)",
            "Information ratio vs SPY",
            "Tracking error vs SPY",
            "Maximum drawdown",
            "Worst 24-month return",
        ],
    )
    st.dataframe(perf, width="stretch")

    st.subheader("Calendar-year returns")
    cal = pd.DataFrame(payload["calendar"]).set_index("year").rename(
        columns={"strategy": "Strategy", "fixed": "Fixed mix", "spy": "SPY"}
    )
    st.dataframe(
        cal.style.format({"Strategy": "{:.2%}", "Fixed mix": "{:.2%}", "SPY": "{:.2%}"}),
        width="stretch",
    )

    st.subheader("Current allocation and rule states")
    allocation = result["strategy"]["weights"].iloc[-1]
    weights_table = result["state_weights"].copy()
    weights_table.loc["Current (drifted)"] = allocation
    st.dataframe(weights_table.style.format("{:.2%}"), width="stretch")
    st.caption(
        "Falling and Rising are the target weights; Current is the actual end-of-sample mix "
        "after drift. The fixed mix is the average of the two states."
    )

    st.subheader("Strategy vs fixed mix")
    strategy_returns = m.pct_change().dropna()
    policy_returns = pm.pct_change().dropna()
    active_returns = strategy_returns - policy_returns
    correlation = strategy_returns.corr(policy_returns)
    tracking_error = active_returns.std(ddof=1) * np.sqrt(252)
    ir_fixed = (
        active_returns.mean() / active_returns.std(ddof=1) * np.sqrt(252)
        if active_returns.std(ddof=1) > 0
        else np.nan
    )
    state = regime_states(result)
    switches = int((state != state.shift()).sum() - 1)
    average_run = len(state) / max(switches, 1)
    counts = state.value_counts()
    average_weight_gap = float(
        (result["strategy"]["weights"] - result["policy"]["weights"]).abs().sum(axis=1).mean()
    )

    compare = pd.DataFrame(
        {
            "Strategy": [
                f"{metrics['CAGR']:.2%}",
                f"{metrics['Volatility']:.2%}",
                f"{metrics['Sharpe']:.2f}",
                f"{metrics['MaxDrawdown']:.2%}",
            ],
            "Fixed mix": [
                f"{policy_metrics['CAGR']:.2%}",
                f"{policy_metrics['Volatility']:.2%}",
                f"{policy_metrics['Sharpe']:.2f}",
                f"{policy_metrics['MaxDrawdown']:.2%}",
            ],
            "Difference": [
                f"{metrics['CAGR'] - policy_metrics['CAGR']:+.2%}",
                f"{metrics['Volatility'] - policy_metrics['Volatility']:+.2%}",
                f"{metrics['Sharpe'] - policy_metrics['Sharpe']:+.2f}",
                f"{metrics['MaxDrawdown'] - policy_metrics['MaxDrawdown']:+.2%}",
            ],
        },
        index=["CAGR, net", "Volatility", "Sharpe", "Maximum drawdown"],
    )
    st.dataframe(compare, width="stretch")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Daily return correlation", f"{correlation:.2f}")
    c2.metric("Tracking error vs fixed", f"{tracking_error:.2%}")
    c3.metric("Regime switches", switches)
    c4.metric("Average regime", f"{average_run:.1f} months")
    st.caption(
        f"Months falling / rising: **{int(counts.get('Falling', 0))} / {int(counts.get('Rising', 0))}** · "
        f"average absolute weight difference: **{average_weight_gap:.1%}** · "
        f"information ratio vs fixed mix: **{ir_fixed:.2f}**."
    )
    st.caption(
        "The fixed mix is the average of the two target states. A fast signal that switches often "
        "and spends roughly equal time in each state will track that average closely. The strategy's "
        "allocations still differ materially, but the timing adds little return. Slower lookbacks "
        "or a confirmation band reduce switches but do not automatically improve results — use the "
        "sensitivity tables in Trades & costs to compare."
    )

with tab_risk:
    st.subheader("Overlapping 24-month outcomes")
    risk = pd.DataFrame(
        {
            "Strategy": [
                f"{rolling.loc['Worst', 'Strategy']:.2%}",
                f"{rolling.loc['Median', 'Strategy']:.2%}",
                f"{rolling.loc['Best', 'Strategy']:.2%}",
                f"{rolling.loc['% Positive', 'Strategy']:.1%}",
            ],
            "Fixed mix": [
                f"{rolling_policy.loc['Worst', 'Strategy']:.2%}",
                f"{rolling_policy.loc['Median', 'Strategy']:.2%}",
                f"{rolling_policy.loc['Best', 'Strategy']:.2%}",
                f"{rolling_policy.loc['% Positive', 'Strategy']:.1%}",
            ],
            "SPY": [
                f"{rolling.loc['Worst', 'Benchmark']:.2%}",
                f"{rolling.loc['Median', 'Benchmark']:.2%}",
                f"{rolling.loc['Best', 'Benchmark']:.2%}",
                f"{rolling.loc['% Positive', 'Benchmark']:.1%}",
            ],
        },
        index=["Worst", "Median", "Best", "% positive"],
    )
    st.dataframe(risk, width="stretch")
    st.caption(f"{int(rolling.loc['Windows', 'Strategy']):,} overlapping windows; they are not independent observations.")

    st.subheader("Drawdown and recovery")
    dd = m / m.cummax() - 1.0
    trough = dd.idxmin()
    peak = m.loc[:trough].idxmax()
    st.write(
        f"Maximum drawdown **{dd.min():.2%}**, from **{peak.date()}** to **{trough.date()}**. "
        f"SPY's maximum drawdown over the same sample was **{payload['drawdown']['max']['spy']:.2%}**."
    )

    st.subheader("Yield regime")
    monthly_yield = result["monthly_yield"]
    regimes = regime_states(result).loc[m.index[0]:]
    regime_table = pd.DataFrame(
        {
            "Months": regimes.value_counts().reindex(["Falling", "Rising"]).fillna(0).astype(int),
            "Share": regimes.value_counts(normalize=True).reindex(["Falling", "Rising"]).fillna(0.0),
        }
    )
    st.dataframe(regime_table.style.format({"Share": "{:.1%}"}), width="stretch")
    st.caption(
        f"The latest month-end 3-year yield is **{monthly_yield.iloc[-1]:.2f}%**, "
        f"a **{monthly_yield.diff(int(lookback)).iloc[-1]:+.2f} pp** change over the lookback. "
        f"The regime follows the sign of that change, but the **{confirmation:.0f} bps** "
        "confirmation band holds the prior state until the move clears it; flat months also "
        "carry forward."
    )

with tab_trades:
    st.subheader("Trade log")
    trades = result["strategy"]["trades"].copy()
    if trades.empty:
        st.info("No trades in this scenario.")
    else:
        show = trades.copy()
        show["SignalDate"] = pd.to_datetime(show["SignalDate"]).dt.date
        show["ExecDate"] = pd.to_datetime(show["ExecDate"]).dt.date
        st.dataframe(
            show[["SignalDate", "ExecDate", "Ticker", "Action", "Price", "Notional", "Fee"]]
            .style.format({"Price": "{:.2f}", "Notional": "{:,.2f}", "Fee": "{:,.2f}"}),
            width="stretch",
            hide_index=True,
        )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Trades", tr["Trades"])
    c2.metric("Rebalances", tr["Rebalances"])
    c3.metric("One-way turnover", f"{tr['Turnover']:.2f}x/yr")
    c4.metric("Cost drag, total", f"{tr['CostDrag']:.2%}")
    st.caption(
        f"Total costs were **\\${tr['TotalFees']:,.0f}** on **\\${capital:,.0f}** of initial capital. "
        f"The average ticket was **\\${tr['AverageTrade']:,.0f}**; the fixed mix is charged the same "
        "cost assumption at its monthly rebalance."
    )

    st.subheader("Cost, lookback and confirmation sensitivity")
    run_sensitivity = st.checkbox("Run sensitivity tables", value=False)
    if run_sensitivity:
        sens = sensitivity(
            int(falling_equity),
            second_falling,
            first_rising,
            int(lookback),
            float(confirmation),
            float(cost),
            int(lag),
            float(capital),
        )
        cost_rows = [
            {
                "Cost (bps/side)": item["label"],
                "CAGR": f"{item['cagr']:.2%}",
                "Sharpe": f"{item['sharpe']:.2f}",
                "Max DD": f"{item['maxdd']:.2%}",
            }
            for item in sens["cost"]
        ]
        lookback_rows = [
            {
                "Lookback (months)": item["label"],
                "CAGR": f"{item['cagr']:.2%}",
                "Sharpe": f"{item['sharpe']:.2f}",
                "Max DD": f"{item['maxdd']:.2%}",
            }
            for item in sens["lookback"]
        ]
        confirmation_rows = [
            {
                "Confirmation band (bps)": item["label"],
                "CAGR": f"{item['cagr']:.2%}",
                "Sharpe": f"{item['sharpe']:.2f}",
                "Max DD": f"{item['maxdd']:.2%}",
            }
            for item in sens["confirmation"]
        ]
        st.dataframe(pd.DataFrame(cost_rows).set_index("Cost (bps/side)"), width="stretch")
        st.dataframe(pd.DataFrame(lookback_rows).set_index("Lookback (months)"), width="stretch")
        st.dataframe(
            pd.DataFrame(confirmation_rows).set_index("Confirmation band (bps)"),
            width="stretch",
        )
    else:
        st.caption(
            "Tick the box to recompute the cost, lookback and confirmation grids. "
            "The main scenario is unchanged."
        )

with tab_method:
    st.subheader("The rule")
    st.write(
        "At each month-end, compare the 3-year Treasury yield with its level one lookback month "
        "earlier. If the yield has fallen, hold the defensive mix; if it has risen, hold the "
        "risk-on mix. Within the equity sleeve the ranked ETFs receive 50/25/15. When yields "
        "fall, SPY ranks first, the selected second-ranked ETF ranks second, and the other ranks "
        "third. When yields rise, the selected first-ranked ETF ranks first, the other ranks "
        "second, and SPY ranks third. The bond sleeve is BND. A confirmation band holds the "
        "prior regime until the yield change clears the band. Orders execute at the close of the "
        "second U.S. trading session after the signal."
    )
    st.markdown(
        "**Execution lag:** the lag shifts the trade date only. It does not re-check or cancel "
        "the signal, so a yield reversal after the signal does not prevent the trade. The "
        "baseline t+2 gives the month-end FRED yield time to be published. Higher lags change "
        "results through one-day price timing, not through a different signal."
    )
    st.markdown(
        f"""
        **Default:** {int(BASELINE['falling_equity'])}% equities / {100 - int(BASELINE['falling_equity'])}% BND
        when yields fall; the split reverses when yields rise. Second-ranked ETF **{BASELINE['second_falling']}**,
        first-ranked when rising **{BASELINE['first_rising']}**, lookback **{BASELINE['lookback']} month**,
        confirmation band **{BASELINE['confirmation']:.0f} bps**, cost **{BASELINE['cost']:.0f} bps**
        per side, execution **t+{BASELINE['lag']}** close.

        **Data:** Yahoo Finance adjusted OHLC for SPY, RSP, SPHQ and BND; FRED DGS3 for the
        3-year Treasury yield, with a one-Fed-business-day publication lag. Sample 1 January
        2016 to 31 December 2025.

        **Metric definitions:** CAGR is geometric; volatility uses 252 trading days; Sharpe uses
        daily excess returns; beta is a daily regression slope and is **not** annualized; alpha
        is the annualized regression intercept; the information ratio is annualized active return
        divided by annualized tracking error.

        **Limitations:** in-sample rule selection, ETF survivorship, one country and one yield
        signal, no taxes, no fund tracking error, and a favourable 2016–2025 sample. Alpha's
        t-statistic is only about 0.15, so it is not statistically significant. The strategy
        underperforms SPY over this sample but with lower volatility and drawdown.
        """
    )
    st.info(
        "This is an educational research dashboard. It is not investment advice, and past "
        "performance does not guarantee future results."
    )
    st.markdown(
        "**Generative AI:** the strategy implementation and original page were assisted by Codex; "
        "this dashboard rebuild was implemented with DeepSeek V4.1 Flash via OpenCode. The "
        "calculations remain in `treasury_yield.py` and are not generated by the UI."
    )

st.caption(
    "FXR Studio · Treasury Yield Trend · Data: Yahoo Finance + FRED · "
    "Charting: TradingView Lightweight Charts · Historical simulation, not investment advice."
)
