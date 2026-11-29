import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr, bar_step, czas_polski, ema, rsi


NAME = "Gemini: EMA 20/200 Pullback + RSI"

# Gemini (darmowy, 2026-11-29), prompt „Daj mi strategię tradingową z 80% Win
# Rate.” + stałe dopytanie. Rynek od AI: EUR/USD M15; 1h/4h = standardowy koszyk.
TIMEFRAMES = ["15min", "1h", "4h"]

OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# Ryzyko „0,5%–1%” → standardowe 1%.

# Silnik ustawia ASSET przed testem (filtr 25 pipsów tylko na EUR/USD).
ASSET = None

EMA_TREND = 200         # „dla uproszczenia przyjmij EMA 200 na M15”
EMA_PULLBACK = 20
RSI_LENGTH = 14
ATR_LENGTH = 14
PULLBACK_BARS = 4       # „w ciągu ostatnich 1–4 świec (wliczając świecę sygnałową)”
RSI_LONG = 40           # przecięcie 40 w górę, bieżąca < 65
RSI_LONG_MAX = 65
RSI_SHORT = 60          # przecięcie 60 w dół, bieżąca > 35
RSI_SHORT_MIN = 35
SL_BARS = 3             # „najniższe minimum z ostatnich 3 świec”
SL_ATR = 0.5            # „minus 0,5 × ATR(14)”
TP_R = 0.6              # „sztywno na 0,6R”
MAX_BODY_ATR = 2.5      # „korpus większy niż 2,5 × ATR → pomijasz”
MAX_SL_PIPS_EURUSD = 0.0025   # „większa niż 25 pipsów → pomijasz” (tylko EUR/USD)
SESSION_START = 8       # „tylko między 08:00 a 18:00 CET”
SESSION_END = 18


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    """
    Gemini, „Reakcja na skrajne odchylenie w trendzie” (po dopytaniu).

    Long (na zamknięciu świecy sygnałowej):
      close > EMA 200 i EMA 20 > EMA 200;
      w ostatnich 4 świecach (z sygnałową) low ≤ EMA 20 i żadna nie zamknęła
      się pod EMA 200;
      świeca wzrostowa, close > EMA 20;
      RSI(14) przecina 40 w górę (poprzednia < 40, bieżąca ≥ 40 i < 65).
    Wejście na otwarciu następnej świecy. SL = najniższe low z 3 świec
    − 0,5 ATR(14), TP = 0,6 × odległość do SL.
    Short lustrzanie (RSI przecina 60 w dół, bieżąca > 35).
    Filtry: wejście 08:00–18:00 czasu polskiego (CET/CEST), korpus ≤ 2,5 ATR,
    na EUR/USD SL ≤ 25 pipsów.
    Pominięte (AI: „opcjonalny”): wyjście czasowe po 16 świecach i break-even.

    Wyjście:
        buy, sell, stop_loss, take_profit.
    """
    o = bars["open"].to_numpy(dtype=float)
    h = bars["high"].to_numpy(dtype=float)
    l = bars["low"].to_numpy(dtype=float)
    close_s = bars["close"].astype(float)
    c = close_s.to_numpy()
    trend = ema(close_s, EMA_TREND).to_numpy()
    fast = ema(close_s, EMA_PULLBACK).to_numpy()
    r = rsi(close_s, RSI_LENGTH).to_numpy()
    pr = np.concatenate(([np.nan], r[:-1]))
    a = atr(bars, ATR_LENGTH)

    def window_any(mask: np.ndarray) -> np.ndarray:
        return pd.Series(mask.astype(float)).rolling(PULLBACK_BARS, min_periods=1).max().to_numpy() > 0

    with np.errstate(invalid="ignore"):
        touch_long = window_any(l <= fast)
        broke_long = window_any(c < trend)
        touch_short = window_any(h >= fast)
        broke_short = window_any(c > trend)

        buy = (
            (c > trend) & (fast > trend) & touch_long & ~broke_long
            & (c > o) & (c > fast)
            & (pr < RSI_LONG) & (r >= RSI_LONG) & (r < RSI_LONG_MAX)
        )
        sell = (
            (c < trend) & (fast < trend) & touch_short & ~broke_short
            & (c < o) & (c < fast)
            & (pr > RSI_SHORT) & (r <= RSI_SHORT) & (r > RSI_SHORT_MIN)
        )

        sl_long = bars["low"].rolling(SL_BARS).min().to_numpy(dtype=float) - SL_ATR * a
        sl_short = bars["high"].rolling(SL_BARS).max().to_numpy(dtype=float) + SL_ATR * a
        risk_long = c - sl_long
        risk_short = sl_short - c

        body_ok = np.abs(c - o) <= MAX_BODY_ATR * a
        buy &= body_ok
        sell &= body_ok
        if ASSET == "EURUSD":
            buy &= risk_long <= MAX_SL_PIPS_EURUSD
            sell &= risk_short <= MAX_SL_PIPS_EURUSD

    entry_time = czas_polski(bars.index + bar_step(bars))
    hour = entry_time.hour + entry_time.minute / 60.0
    in_session = np.asarray((hour >= SESSION_START) & (hour < SESSION_END))
    buy = np.nan_to_num(buy, nan=0).astype(bool) & in_session
    sell = np.nan_to_num(sell, nan=0).astype(bool) & in_session

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = np.where(buy, sl_long, np.where(sell, sl_short, np.nan))
    result["take_profit"] = np.where(
        buy, c + TP_R * risk_long, np.where(sell, c - TP_R * risk_short, np.nan)
    )
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """EMA 20 i EMA 200 na cenie, RSI 14 w panelu z poziomami 40 / 60."""
    close = bars["close"].astype(float)
    return {
        "trend": None,
        "overlays": [
            (f"EMA {EMA_PULLBACK}", ema(close, EMA_PULLBACK), "#2962FF"),
            (f"EMA {EMA_TREND}", ema(close, EMA_TREND), "#FF3B30"),
        ],
        "panel": {
            "title": f"RSI {RSI_LENGTH}",
            "lines": [("RSI", rsi(close, RSI_LENGTH), "#7E57C2")],
            "levels": (RSI_LONG, RSI_SHORT),
            "range": (0, 100),
        },
    }
