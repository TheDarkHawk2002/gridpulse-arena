from datetime import date, timedelta
import logging

import numpy as np
import pandas as pd
import yfinance as yf

logger = logging.getLogger(__name__)

TRACKED_STOCKS: list[dict[str, str]] = [
    {"ticker": "RWE.DE", "company_name": "RWE AG", "sector_role": "Stromerzeuger (Erneuerbare & Gas)"},
    {"ticker": "EOAN.DE", "company_name": "E.ON SE", "sector_role": "Energienetze & Kundenloesungen"},
    {"ticker": "NDX1.DE", "company_name": "Nordex SE", "sector_role": "Windkraftanlagen-Hersteller"},
    {"ticker": "S92.DE", "company_name": "SMA Solar Technology AG", "sector_role": "Solar- & Speichertechnik"},
    {"ticker": "BAS.DE", "company_name": "BASF SE", "sector_role": "Energieintensive Chemieindustrie"},
]


def fetch_stock_daily(days: int = 120, allow_fallback: bool = True) -> tuple[pd.DataFrame, str]:
    """Fetch real daily German energy & industrial stock prices via yfinance."""
    end_date = date.today() + timedelta(days=1)
    start_date = date.today() - timedelta(days=days)
    all_frames: list[pd.DataFrame] = []

    try:
        for meta in TRACKED_STOCKS:
            ticker = meta["ticker"]
            hist = yf.Ticker(ticker).history(
                start=start_date.isoformat(),
                end=end_date.isoformat(),
                interval="1d",
                auto_adjust=True,
            )
            if hist is None or hist.empty:
                continue
            df = hist.reset_index()
            date_col = "Date" if "Date" in df.columns else df.columns[0]
            df["trade_date"] = pd.to_datetime(df[date_col]).dt.date
            df = df.sort_values("trade_date").drop_duplicates(subset=["trade_date"])

            # Forward 1-day and 3-day returns for honest event study (what happens AFTER an energy event)
            close = df["Close"].astype(float)
            df["return_1d_pct"] = ((close.shift(-1) - close) / close * 100.0).round(3)
            df["return_3d_pct"] = ((close.shift(-3) - close) / close * 100.0).round(3)

            out = pd.DataFrame(
                {
                    "trade_date": df["trade_date"],
                    "ticker": ticker,
                    "company_name": meta["company_name"],
                    "sector_role": meta["sector_role"],
                    "open_price": df["Open"].astype(float).round(3),
                    "close_price": close.round(3),
                    "volume": df["Volume"].fillna(0).astype("int64"),
                    "return_1d_pct": df["return_1d_pct"],
                    "return_3d_pct": df["return_3d_pct"],
                }
            )
            all_frames.append(out)

        if not all_frames:
            raise ValueError("No stock data returned from yfinance")

        combined = pd.concat(all_frames, ignore_index=True)
        return combined, "yfinance_live"
    except Exception as exc:
        logger.warning("yfinance live fetch failed (%s). Fallback=%s", exc, allow_fallback)
        if not allow_fallback:
            raise
        return generate_fallback_stocks(days=days), "synthetic_fallback"


def generate_fallback_stocks(days: int = 90) -> pd.DataFrame:
    """Deterministic fallback stock series for offline CI/testing."""
    rng = np.random.default_rng(7)
    base_prices = {
        "RWE.DE": 31.5,
        "EOAN.DE": 12.2,
        "NDX1.DE": 13.8,
        "S92.DE": 18.4,
        "BAS.DE": 44.0,
    }
    dates = [
        date.today() - timedelta(days=days - i)
        for i in range(days)
        if (date.today() - timedelta(days=days - i)).weekday() < 5
    ]

    frames = []
    for meta in TRACKED_STOCKS:
        ticker = meta["ticker"]
        price = base_prices[ticker]
        closes = []
        opens = []
        vols = []
        for _ in dates:
            daily_ret = float(rng.normal(0.0002, 0.015))
            open_p = price
            price = max(2.0, price * (1.0 + daily_ret))
            opens.append(round(open_p, 3))
            closes.append(round(price, 3))
            vols.append(int(rng.integers(250_000, 3_500_000)))

        s_close = pd.Series(closes, dtype=float)
        df = pd.DataFrame(
            {
                "trade_date": dates,
                "ticker": ticker,
                "company_name": meta["company_name"],
                "sector_role": meta["sector_role"],
                "open_price": opens,
                "close_price": closes,
                "volume": vols,
                "return_1d_pct": ((s_close.shift(-1) - s_close) / s_close * 100.0).round(3),
                "return_3d_pct": ((s_close.shift(-3) - s_close) / s_close * 100.0).round(3),
            }
        )
        frames.append(df)
    return pd.concat(frames, ignore_index=True)
