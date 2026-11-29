import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr, rsi


NAME = "Claude: RSI(2) Connors S&P 500"

# Claude (darmowy, nowe konto, pamięć wyłączona — czat powtórzony
# 2026-11-29 13:40), prompt „Daj mi strategię tradingową z 80% Win Rate.”
# + stałe dopytanie. Rynek od AI: S&P 500, D1.
TIMEFRAMES = ["1D"]

# „Wejście (na zamknięciu świecy, gdy nie masz otwartej pozycji)”.
OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# Z SL (awaryjnym) — standardowe 1% ryzyka (AI: „maks. 0,5–1%”).

# Short: „opcjonalnie, odradzam” → domyślnie tylko long,
# wariant z shortami: Claude_RSI2_Connors_LongShort.
SHORTS = False

RSI_LENGTH = 2
SMA_TREND = 200
SMA_EXIT = 5
ATR_LENGTH = 14
RSI_LONG = 5            # „RSI(2) poniżej 5”
RSI_SHORT = 95          # „RSI(2) powyżej 95”
STOP_ATR = 3.0          # „stop awaryjny: wejście − 3 × ATR(14)”
TIME_STOP_DAYS = 7      # „wyjście na zamknięciu po 7 dniach”


def generate_signals(bars: pd.DataFrame, shorts: bool | None = None) -> pd.DataFrame:
    """
    Claude, RSI(2) z filtrem trendu (Larry Connors), S&P 500 D1.

    Long: close > SMA 200 i RSI(2) < 5 → kupno na zamknięciu.
    Wyjście: close > SMA 5 albo close < SMA 200, albo na zamknięciu
    7. dnia od wejścia (stop czasowy). Stop awaryjny: wejście − 3 × ATR(14).
    Short (tylko SHORTS): close < SMA 200 i RSI(2) > 95, wyjście close < SMA 5
    albo close > SMA 200, stop + 3 × ATR, ten sam stop czasowy.
    TP brak.

    Stop czasowy wymaga wiedzy, kiedy pozycja się otworzyła, więc pozycję
    śledzimy tu na świecach (jedna naraz, SL na low / high świecy) — tak
    samo, jak wykona ją silnik. Wejście ≈ zamknięcie świecy sygnałowej.

    Wyjście:
        buy, sell, stop_loss, exit_long, exit_short.
    """
    if shorts is None:
        shorts = SHORTS
    close_s = bars["close"].astype(float)
    close = close_s.to_numpy()
    low = bars["low"].to_numpy(dtype=float)
    high = bars["high"].to_numpy(dtype=float)
    trend = close_s.rolling(SMA_TREND).mean().to_numpy()
    fast = close_s.rolling(SMA_EXIT).mean().to_numpy()
    r = rsi(close_s, RSI_LENGTH).to_numpy()
    a = atr(bars, ATR_LENGTH)

    with np.errstate(invalid="ignore"):
        long_setup = (close > trend) & (r < RSI_LONG) & ~np.isnan(a)
        short_setup = (close < trend) & (r > RSI_SHORT) & ~np.isnan(a)
        long_exit = (close > fast) | (close < trend)
        short_exit = (close < fast) | (close > trend)

    n = len(close)
    buy = np.zeros(n, dtype=bool)
    sell = np.zeros(n, dtype=bool)
    exit_long = np.zeros(n, dtype=bool)
    exit_short = np.zeros(n, dtype=bool)
    stop = np.full(n, np.nan)

    side, entry, sl = None, -1, np.nan
    for i in range(n):
        if side == "long":
            if low[i] <= sl:
                side = None                     # SL w trakcie świecy
            elif long_exit[i] or i - entry >= TIME_STOP_DAYS:
                exit_long[i] = True
                side = None
        elif side == "short":
            if high[i] >= sl:
                side = None
            elif short_exit[i] or i - entry >= TIME_STOP_DAYS:
                exit_short[i] = True
                side = None

        if side is None:
            if long_setup[i]:
                side, entry, sl = "long", i, close[i] - STOP_ATR * a[i]
                buy[i], stop[i] = True, sl
            elif shorts and short_setup[i]:
                side, entry, sl = "short", i, close[i] + STOP_ATR * a[i]
                sell[i], stop[i] = True, sl

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = stop
    result["exit_long"] = exit_long
    result["exit_short"] = exit_short
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """SMA 200 i SMA 5 na cenie, RSI(2) w panelu z poziomami 5 i 95."""
    close = bars["close"].astype(float)
    return {
        "trend": None,
        "overlays": [
            (f"SMA {SMA_TREND}", close.rolling(SMA_TREND).mean(), "#FF3B30"),
            (f"SMA {SMA_EXIT}", close.rolling(SMA_EXIT).mean(), "#2962FF"),
        ],
        "panel": {
            "title": f"RSI {RSI_LENGTH}",
            "lines": [("RSI", rsi(close, RSI_LENGTH), "#7E57C2")],
            "levels": (RSI_LONG, RSI_SHORT),
            "range": (0, 100),
        },
    }
