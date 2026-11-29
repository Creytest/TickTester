"""Wspólne funkcje strategii z odcinka „Zapytałem AI o strategię”."""
import numpy as np
import pandas as pd

from strategies.tiktok.CloudMA_EMA30_74 import ema
from strategies.tiktok.RSI6_80_20 import rsi
from strategies.tiktok.SR_Retest import atr

__all__ = ["ema", "rsi", "atr", "czas_polski"]


def czas_polski(index: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """
    Czas danych (GMT+2 z US DST = czas Nowego Jorku + 7 h przez cały rok)
    → czas polski (Europe/Warsaw), bez strefy w wyniku.
    """
    ny = (index - pd.Timedelta(hours=7)).tz_localize(
        "America/New_York", ambiguous="NaT", nonexistent="shift_forward"
    )
    return ny.tz_convert("Europe/Warsaw").tz_localize(None)


def bar_step(bars: pd.DataFrame) -> pd.Timedelta:
    step = bars.index.to_series().diff().median()
    return pd.Timedelta("5min") if pd.isna(step) else step


def nan_to_false(values) -> np.ndarray:
    return np.nan_to_num(np.asarray(values, dtype=float), nan=0.0).astype(bool)
