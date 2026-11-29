"""Wariant Claude_RSI2_Connors z shortami („opcjonalnie, odradzam”)."""
import pandas as pd

from strategies.ai import Claude_RSI2_Connors as base


NAME = "Claude: RSI(2) Connors S&P 500 (long + short)"
TIMEFRAMES = base.TIMEFRAMES
OPPOSITE_SIGNAL = base.OPPOSITE_SIGNAL
SAME_SIGNAL = base.SAME_SIGNAL


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    return base.generate_signals(bars, shorts=True)


indicators = base.indicators
