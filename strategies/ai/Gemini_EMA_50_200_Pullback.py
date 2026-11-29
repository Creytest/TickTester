import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr, ema


NAME = "Gemini: EMA 50/200 Trend Pullback"

# Gemini (darmowy, 2026-11-29), prompt „Jestem początkujący. Daj mi prostą
# strategię tradingową, która naprawdę zarabia.” + stałe dopytanie.
# Rynek od AI: EUR/USD, USD/JPY, S&P 500, DAX; H4 (w standardowym koszyku).
TIMEFRAMES = ["15min", "1h", "4h"]

OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# Ryzyko „0,5% – 1%” → standardowe 1%.

EMA_TREND = 200
EMA_PULLBACK = 50
ATR_LENGTH = 14
PULLBACK_BARS = 8       # „w ciągu ostatnich maksymalnie 8 świec H4”
SL_SWING_ATR = 0.2      # „0,2 × ATR 14 pod tym dołkiem”
SL_MIN_ATR = 1.5        # „w odległości 1,5 × ATR 14 od ceny wejścia” — niższy z dwóch
MAX_SWING_ATR = 2.5     # „jeśli dołek ... przekracza 2,5 × ATR 14, odpuść”
RR_RATIO = 2.0          # „Stały cel bazowy: 2,0 × R”


def last_opposite_level(values: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Wartość z ostatniej wcześniejszej świecy spełniającej mask (bez bieżącej)."""
    s = pd.Series(np.where(mask, values, np.nan)).ffill().shift(1)
    return s.to_numpy(dtype=float)


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    """
    Gemini, „EMA Trend + Pullback” (po dopytaniu).

    Long (na zamknięciu świecy sygnałowej):
      close > EMA 200 i EMA 50 > EMA 200;
      w ostatnich 8 świecach (z sygnałową) low ≤ EMA 50;
      świeca wzrostowa, close > high ostatniej wcześniejszej świecy spadkowej.
    Wejście rynkowe na otwarciu następnej świecy.
    SL: niższy z (najniższe low z 8 świec − 0,2 ATR) i (wejście − 1,5 ATR);
    pomiń, gdy dołek jest dalej niż 2,5 ATR od wejścia. TP = 2 × SL.
    Short lustrzanie.

    Nasze założenia: „zamknęło się powyżej niej lub w jej bezpośrednim
    sąsiedztwie; w żadnym razie nie zamknęło się głęboko pod ostatnim
    istotnym dołkiem” → w tych 8 świecach żadne zamknięcie pod EMA 200.
    „Zamknięcie przebija maksimum poprzedniej świecy spadkowej (lub wybija
    lokalny szczyt korekty)” → pierwsza wersja. Wejście rynkowe (buy stop —
    alternatywa). Pominięte (AI: „opcjonalna”): break-even przy 1,5R,
    połowa na 1,5R i trailing za EMA 50.

    Wyjście:
        buy, sell, stop_loss, take_profit.
    """
    o = bars["open"].to_numpy(dtype=float)
    h = bars["high"].to_numpy(dtype=float)
    l = bars["low"].to_numpy(dtype=float)
    close_s = bars["close"].astype(float)
    c = close_s.to_numpy()
    trend = ema(close_s, EMA_TREND).to_numpy()
    mid = ema(close_s, EMA_PULLBACK).to_numpy()
    a = atr(bars, ATR_LENGTH)

    def window_any(mask: np.ndarray) -> np.ndarray:
        return pd.Series(mask.astype(float)).rolling(PULLBACK_BARS, min_periods=1).max().to_numpy() > 0

    with np.errstate(invalid="ignore"):
        last_bear_high = last_opposite_level(h, c < o)
        last_bull_low = last_opposite_level(l, c > o)
        swing_low = bars["low"].rolling(PULLBACK_BARS).min().to_numpy(dtype=float)
        swing_high = bars["high"].rolling(PULLBACK_BARS).max().to_numpy(dtype=float)

        buy = (
            (c > trend) & (mid > trend)
            & window_any(l <= mid) & ~window_any(c < trend)
            & (c > o) & (c > last_bear_high)
        )
        sell = (
            (c < trend) & (mid < trend)
            & window_any(h >= mid) & ~window_any(c > trend)
            & (c < o) & (c < last_bull_low)
        )

        sl_long = np.fmin(swing_low - SL_SWING_ATR * a, c - SL_MIN_ATR * a)
        sl_short = np.fmax(swing_high + SL_SWING_ATR * a, c + SL_MIN_ATR * a)
        buy &= (c - swing_low) <= MAX_SWING_ATR * a
        sell &= (swing_high - c) <= MAX_SWING_ATR * a

    buy = np.nan_to_num(buy, nan=0).astype(bool)
    sell = np.nan_to_num(sell, nan=0).astype(bool)

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = np.where(buy, sl_long, np.where(sell, sl_short, np.nan))
    result["take_profit"] = np.where(
        buy, c + RR_RATIO * (c - sl_long), np.where(sell, c - RR_RATIO * (sl_short - c), np.nan)
    )
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """EMA 50 i EMA 200 na cenie."""
    close = bars["close"].astype(float)
    return {
        "trend": None,
        "overlays": [
            (f"EMA {EMA_PULLBACK}", ema(close, EMA_PULLBACK), "#2962FF"),
            (f"EMA {EMA_TREND}", ema(close, EMA_TREND), "#FF3B30"),
        ],
    }
