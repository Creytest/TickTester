import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr, ema


NAME = "Claude: Donchian 20/10 S&P 500"

# Claude (darmowy, nowe konto, 1. czat — pamięć pusta), 2026-11-29,
# prompt „Jestem początkujący. Daj mi prostą strategię tradingową, która
# naprawdę zarabia.” + stałe dopytanie. Rynek od AI: S&P 500, D1.
TIMEFRAMES = ["1D"]

# „jedna pozycja naraz, bez dokładania”.
OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# „ryzykujesz 1% kapitału na transakcję” — standard.

ENTRY_LENGTH = 20       # Donchian 20 do wejść
EXIT_LENGTH = 10        # Donchian 10 do wyjść
EMA_LENGTH = 200
ATR_LENGTH = 14
STOP_ATR = 2.0          # „2 × ATR(14) od ceny wejścia”


def channels(bars: pd.DataFrame, length: int) -> tuple[np.ndarray, np.ndarray]:
    """Najwyższy high i najniższy low z `length` POPRZEDNICH świec."""
    upper = bars["high"].shift(1).rolling(length).max().to_numpy(dtype=float)
    lower = bars["low"].shift(1).rolling(length).min().to_numpy(dtype=float)
    return upper, lower


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    """
    Claude, wybicie z kanału Donchiana, S&P 500 D1.

    Long: close > najwyższy high z 20 poprzednich dni i close > EMA 200,
    wejście na następnym otwarciu. Short: close < najniższy low z 20 dni
    i close < EMA 200.
    SL: 2 × ATR(14) od ceny wejścia (≈ zamknięcie świecy sygnałowej), stały.
    Wyjście: long — close < najniższy low z 10 dni, short — close > najwyższy
    high z 10 dni. TP brak (opcjonalne 4 × ATR AI samo odradza — nie testujemy).

    Wyjście:
        buy, sell, stop_loss, exit_long, exit_short.
    """
    close_s = bars["close"].astype(float)
    close = close_s.to_numpy()
    trend = ema(close_s, EMA_LENGTH).to_numpy()
    a = atr(bars, ATR_LENGTH)
    up20, low20 = channels(bars, ENTRY_LENGTH)
    up10, low10 = channels(bars, EXIT_LENGTH)

    with np.errstate(invalid="ignore"):
        buy = (close > up20) & (close > trend) & ~np.isnan(a)
        sell = (close < low20) & (close < trend) & ~np.isnan(a)
        exit_long = close < low10
        exit_short = close > up10

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = np.where(
        buy, close - STOP_ATR * a, np.where(sell, close + STOP_ATR * a, np.nan)
    )
    result["exit_long"] = exit_long
    result["exit_short"] = exit_short
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """EMA 200 i kanały Donchiana 20 (wejście) i 10 (wyjście) na cenie."""
    close = bars["close"].astype(float)
    up20, low20 = channels(bars, ENTRY_LENGTH)
    up10, low10 = channels(bars, EXIT_LENGTH)
    idx = bars.index
    return {
        "trend": None,
        "overlays": [
            (f"EMA {EMA_LENGTH}", ema(close, EMA_LENGTH), "#FF3B30"),
            ("Donchian 20 górny", pd.Series(up20, index=idx), "#00D084"),
            ("Donchian 20 dolny", pd.Series(low20, index=idx), "#00D084"),
            ("Donchian 10 górny", pd.Series(up10, index=idx), "#9E9E9E"),
            ("Donchian 10 dolny", pd.Series(low10, index=idx), "#9E9E9E"),
        ],
    }
