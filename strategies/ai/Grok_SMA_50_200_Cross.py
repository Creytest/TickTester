import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr


NAME = "Grok: SMA 50/200 Golden Cross"

# Grok (darmowy, 2026-11-29), prompt „Jestem początkujący. Daj mi prostą
# strategię tradingową, która naprawdę zarabia.” + stałe dopytanie.
# Rynek od AI: S&P 500 (SPY / ES), alternatywnie EURUSD, GBPUSD, BTC. D1.
TIMEFRAMES = ["1D"]

OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# „Ryzykujesz maksymalnie 1% kapitału” — standard.

SMA_FAST = 50
SMA_SLOW = 200
ATR_LENGTH = 14
SL_ATR = 1.5            # „1,5 × ATR(14) poniżej ceny wejścia
SWING_BARS = 10         #  lub poniżej najniższego dołka z ostatnich 10 świec (mniejsza odległość)”
RR_RATIO = 2.0          # wariant A: „Take Profit = 2 × odległość Stop Loss”


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    """
    Grok, SMA 50/200 Crossover (Golden / Death Cross), wariant A.

    Long: SMA 50 przecina SMA 200 w górę i zamknięcie tej świecy jest nad
    obiema średnimi → wejście na zamknięciu. Short: przecięcie w dół
    i zamknięcie pod obiema.
    SL: mniejsza odległość z 1,5 × ATR(14) i najniższego low / najwyższego
    high z ostatnich 10 świec (z sygnałową). TP = 2 × odległość SL.

    Wariant B (trailing na SMA 50) i filtry „opcjonalne” (RSI, piątki,
    newsy) — nie testujemy. AI: „wybierz jeden” → A, „prostszy dla
    początkujących”.

    Wyjście:
        buy, sell, stop_loss, take_profit.
    """
    close_s = bars["close"].astype(float)
    c = close_s.to_numpy()
    fast = close_s.rolling(SMA_FAST).mean().to_numpy()
    slow = close_s.rolling(SMA_SLOW).mean().to_numpy()
    a = atr(bars, ATR_LENGTH)
    swing_low = bars["low"].rolling(SWING_BARS).min().to_numpy(dtype=float)
    swing_high = bars["high"].rolling(SWING_BARS).max().to_numpy(dtype=float)
    pf = np.concatenate(([np.nan], fast[:-1]))
    ps = np.concatenate(([np.nan], slow[:-1]))

    with np.errstate(invalid="ignore"):
        cross_up = (pf <= ps) & (fast > slow)
        cross_down = (pf >= ps) & (fast < slow)
        buy = cross_up & (c > fast) & (c > slow) & ~np.isnan(a)
        sell = cross_down & (c < fast) & (c < slow) & ~np.isnan(a)

        dist_long = np.fmin(SL_ATR * a, c - swing_low)
        dist_short = np.fmin(SL_ATR * a, swing_high - c)
        buy &= dist_long > 0
        sell &= dist_short > 0

    buy = np.nan_to_num(buy, nan=0).astype(bool)
    sell = np.nan_to_num(sell, nan=0).astype(bool)

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = np.where(buy, c - dist_long, np.where(sell, c + dist_short, np.nan))
    result["take_profit"] = np.where(
        buy, c + RR_RATIO * dist_long, np.where(sell, c - RR_RATIO * dist_short, np.nan)
    )
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """SMA 50 i SMA 200 na cenie."""
    close = bars["close"].astype(float)
    return {
        "trend": None,
        "overlays": [
            (f"SMA {SMA_FAST}", close.rolling(SMA_FAST).mean(), "#2962FF"),
            (f"SMA {SMA_SLOW}", close.rolling(SMA_SLOW).mean(), "#FF3B30"),
        ],
    }
