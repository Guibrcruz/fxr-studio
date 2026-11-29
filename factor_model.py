"""Fama-French five-factor plus momentum data and regression.

The Ken French daily files are small zipped CSVs. They are parsed here so the
dashboard can report a factor-adjusted alpha instead of a single-factor CAPM
alpha. The regression uses the Fama-French daily risk-free rate for internal
consistency with the factor returns.
"""

from __future__ import annotations

import io
import zipfile
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

TRADING_DAYS = 252
FF5_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Research_Data_5_Factors_2x3_daily_CSV.zip"
)
MOM_URL = (
    "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
    "F-F_Momentum_Factor_daily_CSV.zip"
)
FACTOR_COLUMNS = ["Mkt-RF", "SMB", "HML", "RMW", "CMA", "Mom"]
FACTOR_LABELS = {
    "Mkt-RF": "Market (Mkt-RF)",
    "SMB": "Size (SMB)",
    "HML": "Value (HML)",
    "RMW": "Profitability (RMW)",
    "CMA": "Investment (CMA)",
    "Mom": "Momentum (Mom)",
}


def parse_french_csv(text: str, hint: str) -> pd.DataFrame:
    """Parse the daily block of a Ken French CSV export.

    ``hint`` identifies the header row (``Mkt-RF`` for the five factors,
    ``Mom`` for momentum). The daily block ends at the first non-YYYYMMDD
    row, which skips the annual and footer sections.
    """
    lines = text.splitlines()
    start = next(
        (
            i
            for i, line in enumerate(lines)
            if hint in line and line.strip().startswith(",")
        ),
        None,
    )
    if start is None:
        raise ValueError(f"Could not find the {hint} header in the French CSV.")

    rows = ["Date" + lines[start].strip()]
    for line in lines[start + 1 :]:
        parts = line.split(",")
        if not parts or not parts[0].strip().isdigit() or len(parts[0].strip()) != 8:
            break
        rows.append(line)

    frame = pd.read_csv(io.StringIO("\n".join(rows)))
    frame["Date"] = pd.to_datetime(frame["Date"], format="%Y%m%d")
    frame = frame.set_index("Date")
    frame = frame.replace([-99.99, -999, -999.0], np.nan).astype(float) / 100.0
    return frame


def _download_zip_csv(url: str, hint: str) -> pd.DataFrame:
    request = Request(url, headers={"User-Agent": "FXR-Studio/1.0"})
    with urlopen(request, timeout=30) as response:
        raw = response.read()
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        text = archive.read(archive.namelist()[0]).decode("latin-1")
    return parse_french_csv(text, hint)


def download_french_factors() -> pd.DataFrame:
    """Daily FF5 factors plus momentum, expressed as decimal returns."""
    ff5 = _download_zip_csv(FF5_URL, "Mkt-RF")
    momentum = _download_zip_csv(MOM_URL, "Mom")
    factors = ff5.join(momentum, how="inner")
    factors = factors.dropna(subset=[*FACTOR_COLUMNS, "RF"])
    factors.index.name = "Date"
    return factors


def ff5_momentum_regression(returns: pd.Series, factors: pd.DataFrame) -> dict:
    """Regress daily excess returns on the FF5 factors plus momentum.

    The strategy return is reduced by the Fama-French daily ``RF`` column, so
    the alpha is comparable to the factor returns. Alpha is annualized by
    multiplying the daily intercept by 252; the t-statistic is unchanged by
    that scaling.

    ``returns`` may be a Series or a one-column DataFrame, which is what the
    backtest returns for an equity curve.
    """
    if isinstance(returns, pd.DataFrame):
        if "Equity" in returns.columns:
            returns = returns["Equity"]
        elif returns.shape[1] == 1:
            returns = returns.iloc[:, 0]
        else:
            raise ValueError("Pass a single return series, not a multi-column frame.")
    returns = returns.astype(float).dropna().sort_index()
    index = returns.index.intersection(factors.index)
    if len(index) < 30:
        raise ValueError("Not enough overlapping observations for the factor regression.")

    rf = factors.loc[index, "RF"]
    y = returns.reindex(index) - rf
    x = factors.loc[index, FACTOR_COLUMNS]
    mask = np.isfinite(y) & np.isfinite(x).all(axis=1)
    y = y[mask]
    x = x[mask]
    if len(y) < 30:
        raise ValueError("Not enough valid observations for the factor regression.")

    design = np.column_stack([np.ones(len(y)), x.to_numpy(dtype=float)])
    coef, *_ = np.linalg.lstsq(design, y.to_numpy(dtype=float), rcond=None)
    residual = y.to_numpy(dtype=float) - design @ coef
    dof = len(y) - design.shape[1]
    if dof <= 0:
        raise ValueError("Not enough degrees of freedom for the factor regression.")

    sigma2 = float(residual @ residual) / dof
    covariance = sigma2 * np.linalg.inv(design.T @ design)
    stderr = np.sqrt(np.diag(covariance))
    tstats = coef / stderr
    total = float(((y - y.mean()) ** 2).sum())
    r2 = 1.0 - float(residual @ residual) / total if total > 0 else np.nan

    return {
        "alpha": float(coef[0] * TRADING_DAYS),
        "alpha_t": float(tstats[0]),
        "alpha_se": float(stderr[0] * TRADING_DAYS),
        "betas": {
            name: float(value) for name, value in zip(FACTOR_COLUMNS, coef[1:])
        },
        "t_stats": {
            name: float(value) for name, value in zip(FACTOR_COLUMNS, tstats[1:])
        },
        "r2": float(r2),
        "n": int(len(y)),
        "start": y.index.min().strftime("%Y-%m-%d"),
        "end": y.index.max().strftime("%Y-%m-%d"),
    }
