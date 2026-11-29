"""Momentum x Low Vol — dark FXR Studio dashboard.

The drawdown-stop rule and backtest live in ``momentum_lowvol.py``. This page
only builds the visual payload, KPI cards, tables and controls. The default
scenario is the 70/30 MTUM/USMV pair with a 10% stop and a 5% re-risk level.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

import momentum_lowvol as ml
from chart_components import factor_chart
import factor_model as fm

BASELINE = {
    "mtum_weight": 70,
    "derisk": 10,
    "rerisk": 5,
    "lookback": 6,
    "cost": 5.0,
    "lag": 1,
    "capital": 100_000.0,
    "candle": "MTUM",
    "show_all_legs": False,
}
TICKERS = ["MTUM", "USMV"]

st.set_page_config(
    page_title="Momentum × Low Vol | FXR Studio",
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
@st.cache_data(ttl=3600, show_spinner="Downloading factor ETFs…")
def load_inputs() -> dict:
    return ml.download_factor_data()


@st.cache_data(ttl=86400, show_spinner="Downloading Fama-French factors…")
def load_factors() -> pd.DataFrame:
    return fm.download_french_factors()


@st.cache_data(show_spinner=False)
def run_scenario(
    mtum_weight: int,
    derisk: int,
    rerisk: int,
    lookback: int,
    cost: float,
    lag: int,
    capital: float,
) -> dict:
    prices = load_inputs()
    return ml.run_factor_scenario(
        prices["close"],
        mtum_weight=mtum_weight / 100.0,
        lookback_months=int(lookback),
        drawdown_stop=derisk / 100.0,
        recovery=rerisk / 100.0,
        cost_bps=float(cost),
        lag=int(lag),
        initial_cash=float(capital),
    )


@st.cache_data(show_spinner=False)
def sensitivity(
    mtum_weight: int,
    derisk: int,
    rerisk: int,
    lookback: int,
    cost: float,
    lag: int,
    capital: float,
) -> dict:
    prices = load_inputs()

    def one(cost_bps: float, lookback_months: int, stop: float, recovery: float) -> dict:
        result = ml.run_factor_scenario(
            prices["close"],
            mtum_weight=mtum_weight / 100.0,
            lookback_months=int(lookback_months),
            drawdown_stop=float(stop) / 100.0,
            recovery=float(recovery) / 100.0,
            cost_bps=float(cost_bps),
            lag=int(lag),
            initial_cash=float(capital),
        )
        metrics = ml.performance_metrics(
            result["strategy"]["equity"], result["spy"], result["rf_daily"]
        )
        return {
            "cagr": metrics["CAGR"],
            "sharpe": metrics["Sharpe"],
            "maxdd": metrics["MaxDrawdown"],
        }

    return {
        "cost": [
            {"label": value, **one(value, lookback, derisk, rerisk)}
            for value in [0, 5, 10, 20, 30]
        ],
        "lookback": [
            {"label": value, **one(cost, value, derisk, rerisk)}
            for value in [3, 6, 9, 12]
        ],
        "stop": [
            {"label": value, **one(cost, lookback, value, value / 2.0)}
            for value in [5, 8, 10, 12, 15, 20]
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


def calendar_returns(equity: pd.Series, static: pd.Series, spy: pd.Series) -> pd.DataFrame:
    frame = pd.DataFrame({"Strategy": equity, "Static mix": static, "SPY": spy})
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


def build_payload(result: dict, prices: dict, params: dict, baseline: bool) -> dict:
    strategy = result["strategy"]["equity"]["Equity"]
    static = result["static"]["equity"]["Equity"]
    spy = result["spy"]
    rf = result["rf_daily"]

    metrics = ml.performance_metrics(strategy, spy, rf)
    rolling = ml.rolling_outcomes(strategy, spy)
    rolling_static = ml.rolling_outcomes(static, spy)
    rolling_spy = ml.rolling_outcomes(spy, spy)

    growth_s = strategy / strategy.iloc[0]
    growth_f = static / static.iloc[0]
    growth_b = spy / spy.iloc[0]
    dd_s = growth_s / growth_s.cummax() - 1.0
    dd_f = growth_f / growth_f.cummax() - 1.0
    dd_b = growth_b / growth_b.cummax() - 1.0

    weights = result["strategy"]["weights"].reindex(strategy.index).fillna(0.0)
    weight_payload = {
        "mtum": line(weights["MTUM"]),
        "usmv": line(weights["USMV"]),
        "current": {
            "mtum": float(weights["MTUM"].iloc[-1]),
            "usmv": float(weights["USMV"].iloc[-1]),
        },
        "target": {
            "mtum": float(result["targets"]["MTUM"].iloc[-1]),
            "usmv": float(result["targets"]["USMV"].iloc[-1]),
        },
    }

    start = strategy.index[0]
    state = result["state"].loc[start:]
    drawdown = result["drawdown"].loc[start:]
    mapped = map_to_trading(strategy.index, drawdown.index)
    signal_series = pd.Series(drawdown.to_numpy(), index=mapped).groupby(level=0).last()
    state_series = pd.Series(state.to_numpy(), index=mapped).groupby(level=0).last()

    markers = []
    previous = None
    for date, value in state_series.items():
        if value != previous:
            markers.append(
                {
                    "time": date.strftime("%Y-%m-%d"),
                    "state": "Risk-on" if int(value) == 1 else "Risk-off",
                    "drawdown": round(float(signal_series.loc[date]), 6),
                }
            )
            previous = value

    current_dd = float(signal_series.iloc[-1])
    current_mtum = float(prices["close"]["MTUM"].loc[strategy.index[-1]])
    current_high = current_mtum / (1.0 + current_dd) if current_dd > -1 else np.nan
    signal_payload = {
        "drawdown": line(signal_series),
        "regime": [
            {
                "time": d.strftime("%Y-%m-%d"),
                "state": "Risk-on" if int(v) == 1 else "Risk-off",
            }
            for d, v in state_series.items()
        ],
        "markers": markers,
        "thresholds": {
            "stop": -float(params["derisk"]) / 100.0,
            "recovery": -float(params["rerisk"]) / 100.0,
        },
        "current": {
            "drawdown": current_dd,
            "state": "Risk-on" if int(state_series.iloc[-1]) == 1 else "Risk-off",
            "mtum": current_mtum,
            "high": float(current_high) if np.isfinite(current_high) else 0.0,
        },
    }

    ticker = params["candle"]
    targets = result["targets"]
    switch_dates = targets.index[
        (targets.diff().abs().sum(axis=1).fillna(1.0) > 1e-9)
    ]
    ticker_trades = result["strategy"]["trades"]
    ticker_trades = ticker_trades.loc[ticker_trades["Ticker"] == ticker].copy()
    if not params.get("show_all_legs", False):
        ticker_trades = ticker_trades.loc[
            ticker_trades["SignalDate"].isin(switch_dates)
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
    calendar = calendar_returns(strategy, static, spy)

    return {
        "meta": {
            "group": "FXR Studio",
            "strategy": "Momentum × Low Vol",
            "sample": f"{ml.FACTOR_START} to {ml.FACTOR_LAST_CLOSE}",
            "sampleShort": f"{ml.FACTOR_START[:4]}–{ml.FACTOR_LAST_CLOSE[:4]}",
            "source": "Yahoo Finance",
            "baseline": baseline,
        },
        "params": {
            "mtum_weight": int(params["mtum_weight"]),
            "derisk": int(params["derisk"]),
            "rerisk": int(params["rerisk"]),
            "lookback": int(params["lookback"]),
            "cost": float(params["cost"]),
            "lag": int(params["lag"]),
            "capital": float(params["capital"]),
            "candle": ticker,
        },
        "growth": {
            "strategy": line(growth_s),
            "static": line(growth_f),
            "spy": line(growth_b),
            "final": {
                "strategy": float(growth_s.iloc[-1]),
                "static": float(growth_f.iloc[-1]),
                "spy": float(growth_b.iloc[-1]),
            },
        },
        "drawdown": {
            "strategy": line(dd_s),
            "static": line(dd_f),
            "spy": line(dd_b),
            "max": {
                "strategy": float(dd_s.min()),
                "static": float(dd_f.min()),
                "spy": float(dd_b.min()),
            },
        },
        "weights": weight_payload,
        "signal": signal_payload,
        "prices": {
            "ticker": ticker,
            "mode": "all monthly rebalance legs"
            if params.get("show_all_legs", False)
            else "regime-change legs only",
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
            "static": line(rolling_static["strategy"]),
            "spy": line(rolling["benchmark"]),
            "summary": {
                "windows": int(rolling["summary"].loc["Windows", "Strategy"]),
                "strategy": {
                    key: float(rolling["summary"].loc[key, "Strategy"])
                    for key in ["Worst", "Median", "Best", "% Positive"]
                },
                "static": {
                    key: float(rolling_static["summary"].loc[key, "Strategy"])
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
                "strategy": float(row["Strategy"]),
                "static": float(row["Static mix"]),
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
    st.caption("Defaults are the Momentum × Low Vol baseline, 2014–2026.")
    mtum_weight = st.slider(
        "MTUM weight when risk-on (%)",
        50,
        90,
        step=5,
        key="mtum_weight",
        help="Risk-off uses 100% minus this. The baseline is 70% MTUM / 30% USMV.",
    )
    derisk = st.slider(
        "Drawdown stop (%)",
        5,
        25,
        step=1,
        key="derisk",
        help="Cut momentum when its month-end close is this far below its trailing high.",
    )
    rerisk = st.slider(
        "Re-risk after recovery (%)",
        1,
        20,
        step=1,
        key="rerisk",
        help="Restore momentum after it recovers this far from the high. It must be below the stop.",
    )
    lookback = st.slider(
        "High lookback (months)",
        3,
        12,
        step=1,
        key="lookback",
        help="The trailing high used to measure the drawdown. The baseline is 6 months.",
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
        help="Month-end signal; trade at the close of the lag-th session after month-end.",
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
        help="Off: show only legs when the drawdown state changes. On: show every monthly rebalance.",
    )
    st.button("Reset to baseline", width="stretch", on_click=reset_defaults)
    st.markdown(
        "<div class='side-note' style='margin-top:10px'>"
        "<b style='color:#c8d0dc'>Baseline</b><br>"
        "70% MTUM / 30% USMV when risk-on · 10% stop · 5% re-risk · "
        "6-month high · 5 bps cost · t+1 close.<br><br>"
        "Risk-off is 30% MTUM / 70% USMV. The static mix holds 70/30 every month."
        "</div>",
        unsafe_allow_html=True,
    )

# --------------------------------------------------------------------------- #
# Run
# --------------------------------------------------------------------------- #
if int(rerisk) >= int(derisk):
    st.error("The re-risk threshold must be below the drawdown stop. Lower it or raise the stop.")
    st.stop()

try:
    prices_data = load_inputs()
    result = run_scenario(
        int(mtum_weight),
        int(derisk),
        int(rerisk),
        int(lookback),
        float(cost),
        int(lag),
        float(capital),
    )
except Exception as exc:
    st.error(f"Could not run the backtest: {exc}")
    st.stop()

baseline = (
    int(mtum_weight) == BASELINE["mtum_weight"]
    and int(derisk) == BASELINE["derisk"]
    and int(rerisk) == BASELINE["rerisk"]
    and int(lookback) == BASELINE["lookback"]
    and abs(float(cost) - BASELINE["cost"]) < 1e-9
    and int(lag) == BASELINE["lag"]
    and int(capital) == int(BASELINE["capital"])
)

params = {
    "mtum_weight": int(mtum_weight),
    "derisk": int(derisk),
    "rerisk": int(rerisk),
    "lookback": int(lookback),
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
      <div><b>FXR STUDIO</b> · STRATEGY LAB · <b>MOMENTUM × LOW VOL</b></div>
      <div><span class="badge {'base' if baseline else 'custom'}">
        {'BASELINE' if baseline else 'CUSTOM SCENARIO'}
      </span></div>
    </div>
    """,
    unsafe_allow_html=True,
)

factor_chart(payload=payload, key="factor_chart")

st.caption(
    "Chart: **Growth** for cumulative performance · **Price & trades** for the selected ETF's "
    "candles and its material buy/sell legs · **Weights** for the MTUM/USMV split · "
    "**Drawdown stop** for the signal · **Drawdown** and **Rolling 24m** for risk. "
    "Assumptions are in the sidebar."
)

# --------------------------------------------------------------------------- #
# KPI cards
# --------------------------------------------------------------------------- #
m = result["strategy"]["equity"]["Equity"]
pm = result["static"]["equity"]["Equity"]
metrics = ml.performance_metrics(m, result["spy"], result["rf_daily"])
static_metrics = ml.performance_metrics(pm, result["spy"], result["rf_daily"])
with np.errstate(invalid="ignore", divide="ignore"):
    spy_metrics = ml.performance_metrics(result["spy"], result["spy"], result["rf_daily"])
rolling = ml.rolling_outcomes(m, result["spy"])["summary"]
rolling_static = ml.rolling_outcomes(pm, result["spy"])["summary"]
tr = payload["tradeSummary"]

# Alpha is the FF5 + momentum intercept. The Ken French files lag the price
# sample by a month or two, so the regression sample is reported explicitly.
factor_error = None
try:
    factors = load_factors()
except Exception as exc:  # keep the page usable if the factor site is down
    factors = None
    factor_error = str(exc)

factor_stats = {}
if factors is not None:
    try:
        factor_stats = {
            "strategy": fm.ff5_momentum_regression(m.pct_change(), factors),
            "static": fm.ff5_momentum_regression(pm.pct_change(), factors),
        }
    except Exception as exc:
        factors = None
        factor_error = str(exc)
        factor_stats = {}

if factor_stats:
    strategy_alpha = factor_stats["strategy"]
    static_alpha = factor_stats["static"]
    strategy_sig_text = (
        "statistically significant"
        if abs(strategy_alpha["alpha_t"]) >= 1.96
        else "not statistically significant"
    )
    static_sig_text = (
        "statistically significant"
        if abs(static_alpha["alpha_t"]) >= 1.96
        else "not statistically significant"
    )
    alpha_kpi_label = "Alpha, FF5+MOM"
    alpha_kpi_value = f"{strategy_alpha['alpha']:.2%}"
    alpha_kpi_help = (
        f"Annualized FF5 + momentum intercept; t = {strategy_alpha['alpha_t']:.2f}, "
        f"{strategy_sig_text} at the 5% level. "
        f"Factor sample {strategy_alpha['start']} to {strategy_alpha['end']}."
    )
else:
    strategy_alpha = None
    static_alpha = None
    alpha_kpi_label = "Alpha vs SPY (CAPM)"
    alpha_kpi_value = f"{metrics['Alpha']:.2%}"
    alpha_kpi_help = (
        f"Annualized CAPM intercept; t = {metrics['AlphaT']:.2f}. "
        "The Fama-French factors were unavailable."
    )

if factor_error:
    st.warning(
        f"Fama-French factors could not be loaded ({factor_error}). "
        "Alpha falls back to CAPM vs SPY."
    )

if factor_stats:
    alpha_model_text = (
        "**Alpha model:** alpha is the annualized intercept from a daily regression of excess "
        "returns on the six Fama-French factors: market (Mkt-RF), size (SMB), value (HML), "
        "profitability (RMW), investment (CMA) and momentum (Mom). The regression uses the "
        "Fama-French daily risk-free rate. The factor files end "
        f"{strategy_alpha['end']}, so the regression sample is {strategy_alpha['start']} to "
        f"{strategy_alpha['end']} ({strategy_alpha['n']:,} daily observations), slightly "
        "shorter than the price sample. This is not a CAPM alpha."
    )
    alpha_reading_text = (
        f"**What the alpha says:** the FF5 + momentum alpha is {strategy_alpha['alpha']:.2%} "
        f"(t {strategy_alpha['alpha_t']:.2f}) for the strategy and {static_alpha['alpha']:.2%} "
        f"(t {static_alpha['alpha_t']:.2f}) for the static mix. The strategy alpha is "
        f"{strategy_sig_text} and the static alpha is {static_sig_text} at the 5% level. "
        "The pair's return is explained by its loadings, especially momentum "
        f"({strategy_alpha['betas']['Mom']:+.2f}, t {strategy_alpha['t_stats']['Mom']:+.1f}), "
        "not by an intercept. The drawdown overlay changes the path and the risk, not the "
        "factor-adjusted alpha."
    )
else:
    alpha_model_text = (
        "**Alpha model:** the Fama-French files could not be loaded, so the alpha shown is the "
        "single-factor CAPM intercept vs SPY. Reload the page to retry the FF5 + momentum model."
    )
    alpha_reading_text = ""

c1, c2, c3, c4 = st.columns(4)
c1.metric("CAGR, net", f"{metrics['CAGR']:.2%}", help="Compound annual growth rate after transaction costs.")
c2.metric("Volatility", f"{metrics['Volatility']:.2%}", help="Annualized standard deviation of daily returns.")
c3.metric("Sharpe ratio", f"{metrics['Sharpe']:.2f}", help="Excess return per unit of total risk, annualized.")
c4.metric("Beta vs SPY", f"{metrics['Beta']:.2f}", help="Daily regression slope. Beta is NOT annualized.")

c5, c6, c7, c8 = st.columns(4)
c5.metric(alpha_kpi_label, alpha_kpi_value, help=alpha_kpi_help)
c6.metric("IR vs SPY", f"{metrics['InformationRatio']:.2f}", help="Active return per unit of tracking error vs SPY.")
c7.metric(
    "Max drawdown",
    f"{metrics['MaxDrawdown']:.2%}",
    help=f"{metrics['MaxDrawdownPeak'].date()} to {metrics['MaxDrawdownTrough'].date()}.",
)
c8.metric("Worst 24 months", f"{rolling.loc['Worst', 'Strategy']:.2%}", help="Worst overlapping 24-month return in the sample.")

final_s = float(capital) * payload["growth"]["final"]["strategy"]
final_f = float(capital) * payload["growth"]["final"]["static"]
final_b = float(capital) * payload["growth"]["final"]["spy"]
st.caption(
    f"Final value of \\${capital:,.0f}: **\\${final_s:,.0f}** · static mix: **\\${final_f:,.0f}** · "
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
    static_label = f"Static {int(mtum_weight)}/{100 - int(mtum_weight)}"
    if factor_stats:
        strategy_alpha_text = (
            f"{factor_stats['strategy']['alpha']:.2%} "
            f"(t {factor_stats['strategy']['alpha_t']:.2f})"
        )
        static_alpha_text = (
            f"{factor_stats['static']['alpha']:.2%} "
            f"(t {factor_stats['static']['alpha_t']:.2f})"
        )
        alpha_row_label = "Alpha, FF5 + momentum (annualized)"
    else:
        strategy_alpha_text = f"{metrics['Alpha']:.2%} (t {metrics['AlphaT']:.2f})"
        static_alpha_text = (
            f"{static_metrics['Alpha']:.2%} (t {static_metrics['AlphaT']:.2f})"
        )
        alpha_row_label = "Alpha vs SPY (CAPM fallback)"
    perf = pd.DataFrame(
        {
            "Strategy": [
                f"{metrics['CAGR']:.2%}",
                f"{metrics['ArithmeticReturn']:.2%}",
                f"{metrics['Volatility']:.2%}",
                f"{metrics['Sharpe']:.2f}",
                f"{metrics['Beta']:.2f}",
                strategy_alpha_text,
                f"{metrics['InformationRatio']:.2f}",
                f"{metrics['TrackingError']:.2%}",
                f"{metrics['MaxDrawdown']:.2%}",
                f"{rolling.loc['Worst', 'Strategy']:.2%}",
            ],
            static_label: [
                f"{static_metrics['CAGR']:.2%}",
                f"{static_metrics['ArithmeticReturn']:.2%}",
                f"{static_metrics['Volatility']:.2%}",
                f"{static_metrics['Sharpe']:.2f}",
                f"{static_metrics['Beta']:.2f}",
                static_alpha_text,
                f"{static_metrics['InformationRatio']:.2f}",
                f"{static_metrics['TrackingError']:.2%}",
                f"{static_metrics['MaxDrawdown']:.2%}",
                f"{rolling_static.loc['Worst', 'Strategy']:.2%}",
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
            alpha_row_label,
            "Information ratio vs SPY",
            "Tracking error vs SPY",
            "Maximum drawdown",
            "Worst 24-month return",
        ],
    )
    st.dataframe(perf, width="stretch")

    if factor_stats:
        st.subheader("Factor exposures")
        loadings = {}
        for key in fm.FACTOR_COLUMNS:
            loadings[fm.FACTOR_LABELS[key]] = [
                f"{factor_stats['strategy']['betas'][key]:+.2f} "
                f"(t {factor_stats['strategy']['t_stats'][key]:+.1f})",
                f"{factor_stats['static']['betas'][key]:+.2f} "
                f"(t {factor_stats['static']['t_stats'][key]:+.1f})",
            ]
        loadings["Alpha, annualized"] = [strategy_alpha_text, static_alpha_text]
        loadings["R²"] = [
            f"{factor_stats['strategy']['r2']:.3f}",
            f"{factor_stats['static']['r2']:.3f}",
        ]
        loadings["Observations"] = [
            f"{factor_stats['strategy']['n']:,}",
            f"{factor_stats['static']['n']:,}",
        ]
        exposure = pd.DataFrame(loadings, index=["Strategy", "Static mix"]).T
        st.dataframe(exposure, width="stretch")
        st.caption(
            "Daily excess returns regressed on the Fama-French five factors plus momentum. "
            "Alpha is the annualized intercept; t-statistics are in parentheses. Betas are "
            f"not annualized. The factor files end {factor_stats['strategy']['end']}, so the "
            f"regression sample is {factor_stats['strategy']['start']} to "
            f"{factor_stats['strategy']['end']}, shorter than the price sample. An alpha near "
            "zero means the return is explained by factor exposure, not by the intercept. "
            f"The strategy alpha is {strategy_sig_text} at the 5% level."
        )

    st.subheader("Calendar-year returns")
    cal = pd.DataFrame(payload["calendar"]).set_index("year").rename(
        columns={"strategy": "Strategy", "static": "Static mix", "spy": "SPY"}
    )
    st.dataframe(
        cal.style.format({"Strategy": "{:.2%}", "Static mix": "{:.2%}", "SPY": "{:.2%}"}),
        width="stretch",
    )
    st.caption("2026 is year-to-date through 27 November; earlier years are full calendar years.")

    st.subheader("Current allocation and rule state")
    current = result["strategy"]["weights"].iloc[-1]
    target = result["targets"].iloc[-1]
    allocation = pd.DataFrame({"Target": target, "Current (drifted)": current})
    st.dataframe(allocation.style.format("{:.2%}"), width="stretch")
    st.caption(
        "Target is the current regime's weights; Current is the end-of-sample mix after drift. "
        f"The static mix is {int(mtum_weight)}/{100 - int(mtum_weight)} every month."
    )

    st.subheader("Strategy vs static mix")
    strategy_returns = m.pct_change().dropna()
    static_returns = pm.pct_change().dropna()
    active_returns = strategy_returns - static_returns
    correlation = strategy_returns.corr(static_returns)
    tracking_error = active_returns.std(ddof=1) * np.sqrt(252)
    ir_static = (
        active_returns.mean() / active_returns.std(ddof=1) * np.sqrt(252)
        if active_returns.std(ddof=1) > 0
        else np.nan
    )
    state = result["state"]
    switches = int((state != state.shift()).sum() - 1)
    average_run = len(state) / max(switches, 1)
    counts = state.value_counts()
    average_weight_gap = float(
        (result["strategy"]["weights"] - result["static"]["weights"]).abs().sum(axis=1).mean()
    )

    compare = pd.DataFrame(
        {
            "Strategy": [
                f"{metrics['CAGR']:.2%}",
                f"{metrics['Volatility']:.2%}",
                f"{metrics['Sharpe']:.2f}",
                f"{metrics['MaxDrawdown']:.2%}",
            ],
            "Static mix": [
                f"{static_metrics['CAGR']:.2%}",
                f"{static_metrics['Volatility']:.2%}",
                f"{static_metrics['Sharpe']:.2f}",
                f"{static_metrics['MaxDrawdown']:.2%}",
            ],
            "Difference": [
                f"{metrics['CAGR'] - static_metrics['CAGR']:+.2%}",
                f"{metrics['Volatility'] - static_metrics['Volatility']:+.2%}",
                f"{metrics['Sharpe'] - static_metrics['Sharpe']:+.2f}",
                f"{metrics['MaxDrawdown'] - static_metrics['MaxDrawdown']:+.2%}",
            ],
        },
        index=["CAGR, net", "Volatility", "Sharpe", "Maximum drawdown"],
    )
    st.dataframe(compare, width="stretch")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Daily return correlation", f"{correlation:.2f}")
    c2.metric("Tracking error vs static", f"{tracking_error:.2%}")
    c3.metric("Regime switches", switches)
    c4.metric("Average regime", f"{average_run:.1f} months")
    st.caption(
        f"Months risk-on / risk-off: **{int(counts.get(1, 0))} / {int(counts.get(0, 0))}** · "
        f"average absolute weight difference: **{average_weight_gap:.1%}** · "
        f"information ratio vs static mix: **{ir_static:.2f}**."
    )
    st.caption(
        "The static mix holds the same weights every month. The strategy changes the target only "
        "when the drawdown stop or the recovery threshold fires. A high tracking error means the "
        "timing is active; it is not automatically additive."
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
            "Static mix": [
                f"{rolling_static.loc['Worst', 'Strategy']:.2%}",
                f"{rolling_static.loc['Median', 'Strategy']:.2%}",
                f"{rolling_static.loc['Best', 'Strategy']:.2%}",
                f"{rolling_static.loc['% Positive', 'Strategy']:.1%}",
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
        f"The static mix's maximum drawdown was **{static_metrics['MaxDrawdown']:.2%}**, and "
        f"SPY's was **{payload['drawdown']['max']['spy']:.2%}**."
    )

    st.subheader("Drawdown-stop history")
    signal_state = result["state"]
    signal_dd = result["drawdown"]
    risk_on = int((signal_state == 1).sum())
    risk_off = int((signal_state == 0).sum())
    regime_table = pd.DataFrame(
        {
            "Months": [risk_on, risk_off],
            "Share": [risk_on / len(signal_state), risk_off / len(signal_state)],
        },
        index=["Risk-on", "Risk-off"],
    )
    st.dataframe(regime_table.style.format({"Share": "{:.1%}"}), width="stretch")
    st.caption(
        f"The latest MTUM drawdown is **{signal_dd.iloc[-1]:.2%}** from its trailing high; "
        f"the state is **{'Risk-on' if int(signal_state.iloc[-1]) == 1 else 'Risk-off'}**. "
        f"The stop is **{int(derisk)}%**, and the re-risk threshold is **{int(rerisk)}%**."
    )

    changes = signal_state[signal_state != signal_state.shift()]
    switch_rows = [
        {
            "Date": d.date(),
            "State": "Risk-on" if int(value) == 1 else "Risk-off",
            "MTUM drawdown": f"{signal_dd.loc[d]:.2%}",
        }
        for d, value in changes.items()
    ]
    st.dataframe(pd.DataFrame(switch_rows), hide_index=True, width="stretch")
    st.caption(
        "The stop reacts after the month-end close; it is not an intraday stop. The 2020 COVID "
        "crash shows the limitation: the rule de-risked at the end of March, after the drawdown, "
        "and then missed part of the April rebound."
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
        f"The average ticket was **\\${tr['AverageTrade']:,.0f}**; the static mix is charged the same "
        "cost assumption at its monthly rebalance."
    )

    st.subheader("Cost, lookback and stop sensitivity")
    run_sensitivity = st.checkbox("Run sensitivity tables", value=False)
    if run_sensitivity:
        sens = sensitivity(
            int(mtum_weight),
            int(derisk),
            int(rerisk),
            int(lookback),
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
        stop_rows = [
            {
                "Stop (recovery = half)": item["label"],
                "CAGR": f"{item['cagr']:.2%}",
                "Sharpe": f"{item['sharpe']:.2f}",
                "Max DD": f"{item['maxdd']:.2%}",
            }
            for item in sens["stop"]
        ]
        st.dataframe(pd.DataFrame(cost_rows).set_index("Cost (bps/side)"), width="stretch")
        st.dataframe(pd.DataFrame(lookback_rows).set_index("Lookback (months)"), width="stretch")
        st.dataframe(
            pd.DataFrame(stop_rows).set_index("Stop (recovery = half)"),
            width="stretch",
        )
    else:
        st.caption(
            "Tick the box to recompute the cost, lookback and stop grids. "
            "The main scenario is unchanged."
        )

with tab_method:
    st.subheader("The rule")
    st.write(
        "At each month-end, compute MTUM's drawdown from its trailing high. If the strategy is "
        "risk-on and the drawdown is at or below the stop, switch to risk-off. If it is risk-off "
        "and the drawdown recovers to the re-risk threshold or better, switch back to risk-on. "
        "Otherwise hold the current state. The default is 70% MTUM / 30% USMV when risk-on, "
        "30% MTUM / 70% USMV when risk-off, a 10% stop and a 5% recovery. The hysteresis means a "
        "drawdown between -10% and -5% holds the prior state rather than switching every month."
    )
    st.markdown(
        "**Why the stop is on the factor's own price:** it does not forecast a macro regime. It "
        "reacts to the momentum sleeve's own impairment, which is the risk we are trying to "
        "control. The low-vol sleeve is the defensive leg. The trade-off is that the rule is late "
        "at the start of a fast crash and can whipsaw at a V-shaped bottom."
    )
    st.markdown(
        "**Execution:** the signal uses the month-end adjusted close; the order executes at the "
        f"close of the t+{BASELINE['lag']} U.S. trading session. No future price or signal is used. "
        "The static comparator holds the same risk-on weights every month and pays the same costs."
    )
    st.markdown(
        f"""
        **Default:** {BASELINE['mtum_weight']}% MTUM / {100 - BASELINE['mtum_weight']}% USMV when risk-on;
        {100 - BASELINE['mtum_weight']}% MTUM / {BASELINE['mtum_weight']}% USMV when risk-off. Stop
        **{BASELINE['derisk']}%**, re-risk **{BASELINE['rerisk']}%**, high lookback
        **{BASELINE['lookback']} months**, cost **{BASELINE['cost']:.0f} bps** per side, execution
        **t+{BASELINE['lag']}** close.

        **Data:** Yahoo Finance adjusted OHLC for MTUM, USMV and SPY; ^IRX for the risk-free rate.
        Sample 1 January 2014 to {ml.FACTOR_LAST_CLOSE} (last trading day). The final month uses the
        {ml.FACTOR_LAST_CLOSE} close and is marked as year-to-date.

        **Metric definitions:** CAGR is geometric; volatility uses 252 trading days; Sharpe uses
        daily excess returns; beta is a daily regression slope and is **not** annualized; alpha is
        defined below; the information ratio is annualized active return divided by annualized
        tracking error.

        **Limitations:** the 10%/5% thresholds were chosen after inspecting the 2026 episode, so
        they are in-sample. The sample has only about 12 years and seven switches, and it contains
        one fast COVID crash where the stop was too late to reduce the maximum drawdown. Both ETFs
        are long U.S. equity, so the pair still carries market beta and is not market-neutral. No
        taxes, tracking error or borrow costs. The static pair is the robust core; the timing
        overlay should be judged over many regimes, not one turn.
        """
    )
    st.markdown(alpha_model_text)
    if alpha_reading_text:
        st.markdown(alpha_reading_text)
    st.info(
        "This is an educational research dashboard. It is not investment advice, and past "
        "performance does not guarantee future results."
    )
    st.markdown(
        "**Generative AI:** the factor-pair strategy, page and component were implemented with "
        "DeepSeek V4.1 Flash via OpenCode. The calculations remain in `momentum_lowvol.py` and "
        "`treasury_yield.py`; they are not generated by the UI."
    )

st.caption(
    "FXR Studio · Momentum × Low Vol · Data: Yahoo Finance · "
    "Charting: TradingView Lightweight Charts · Historical simulation, not investment advice."
)
