import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr, bar_step, czas_polski, ema, rsi


NAME = "ChatGPT: XAUUSD Liquidity Sweep M5"

# ChatGPT (darmowy, bez logowania, 2026-11-29), prompt „Daj mi strategię
# tradingową z 80% Win Rate.” + stałe dopytanie. Rynek od AI: XAUUSD M5,
# w 1. odpowiedzi „Forex, XAUUSD, BTC, indeksy, M5–M15”. M5 = test AI,
# 15m/1h/4h = standardowy koszyk.
TIMEFRAMES = ["5min", "15min", "1h", "4h"]

# „Nie otwieraj kolejnej pozycji, jeśli poprzednia jest nadal aktywna.”
OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# „Ryzykuj maksymalnie 0,5% kapitału”, „Maksymalnie 3 transakcje dziennie”,
# „Po dwóch przegranych transakcjach zakończ handel danego dnia.”
RISK_PER_TRADE = 0.005
MAX_TRADES_PER_DAY = 3
MAX_LOSSES_PER_DAY = 2

EMA_FAST = 50
EMA_SLOW = 200
RSI_LENGTH = 14
ATR_LENGTH = 14
SWEEP_LOOKBACK = 12           # „najniższe minimum z poprzednich 12 zamkniętych świec”
RSI_LONG = (45.0, 65.0)
RSI_SHORT = (35.0, 55.0)
SL_BUFFER_ATR = 0.1           # „0,1 × ATR poniżej minimum świecy sygnałowej”
MIN_SL_ATR = 0.2              # „pomijaj sygnał, jeśli odległość SL jest mniejsza niż 0,2 ATR
MAX_SL_ATR = 1.5              #  lub większa niż 1,5 ATR”
RR_RATIO = 1.0                # „Dokładnie 1R od ceny wejścia”
SESSION_START = 8             # „Handluj wyłącznie od 08:00 do 17:00 czasu polskiego.”
SESSION_END = 17


def setup(bars: pd.DataFrame) -> dict:
    open_ = bars["open"].to_numpy(dtype=float)
    high = bars["high"].to_numpy(dtype=float)
    low = bars["low"].to_numpy(dtype=float)
    close = bars["close"].astype(float)
    close_v = close.to_numpy()
    return {
        "open": open_,
        "high": high,
        "low": low,
        "close": close_v,
        "fast": ema(close, EMA_FAST).to_numpy(),
        "slow": ema(close, EMA_SLOW).to_numpy(),
        "rsi": rsi(close, RSI_LENGTH).to_numpy(),
        "atr": atr(bars, ATR_LENGTH),
        # Bez bieżącej świecy: poprzednie 12 zamkniętych.
        "prev_low": bars["low"].shift(1).rolling(SWEEP_LOOKBACK).min().to_numpy(),
        "prev_high": bars["high"].shift(1).rolling(SWEEP_LOOKBACK).max().to_numpy(),
    }


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    """
    ChatGPT, „XAUUSD — Liquidity Sweep M5” (po dopytaniu o mechaniczne zasady).

    Long (wszystko na zamknięciu świecy sygnałowej):
      A: close > EMA 200 i EMA 50 > EMA 200,
      B: low < najniższe low z poprzednich 12 świec, close > to minimum,
         świeca wzrostowa (close > open),
      C: 45 ≤ RSI(14) ≤ 65.
    Wejście na otwarciu następnej świecy (pierwszy tick po zamknięciu).
    SL = low świecy sygnałowej − 0,1 ATR(14), TP = 1 × odległość do SL.
    Short lustrzanie (najwyższe high z 12 świec, close < open, RSI 35–55).

    Dodatkowo: tylko 08:00–17:00 czasu polskiego (wejście), pominięcie,
    gdy SL < 0,2 ATR albo > 1,5 ATR, jedna pozycja, 3 transakcje dziennie,
    koniec dnia po 2 stratach, 0,5% ryzyka.

    Pominięte (bez danych): „nie otwieraj pozycji podczas publikacji
    ważnych danych makroekonomicznych”.

    Wyjście:
        buy, sell, stop_loss, take_profit.
    """
    s = setup(bars)
    close = s["close"]
    a = s["atr"]

    with np.errstate(invalid="ignore"):
        sweep_long = (s["low"] < s["prev_low"]) & (close > s["prev_low"]) & (close > s["open"])
        sweep_short = (s["high"] > s["prev_high"]) & (close < s["prev_high"]) & (close < s["open"])

        buy = (
            (close > s["slow"]) & (s["fast"] > s["slow"]) & sweep_long
            & (s["rsi"] >= RSI_LONG[0]) & (s["rsi"] <= RSI_LONG[1])
        )
        sell = (
            (close < s["slow"]) & (s["fast"] < s["slow"]) & sweep_short
            & (s["rsi"] >= RSI_SHORT[0]) & (s["rsi"] <= RSI_SHORT[1])
        )

        sl_long = s["low"] - SL_BUFFER_ATR * a
        sl_short = s["high"] + SL_BUFFER_ATR * a
        # Odległość SL od ceny wejścia ≈ zamknięcia świecy sygnałowej.
        dist_long = close - sl_long
        dist_short = sl_short - close
        buy &= (dist_long >= MIN_SL_ATR * a) & (dist_long <= MAX_SL_ATR * a)
        sell &= (dist_short >= MIN_SL_ATR * a) & (dist_short <= MAX_SL_ATR * a)

    # Godziny handlu: wejście na otwarciu następnej świecy, w czasie polskim.
    entry_time = czas_polski(bars.index + bar_step(bars))
    hour = entry_time.hour + entry_time.minute / 60.0
    in_session = np.asarray((hour >= SESSION_START) & (hour < SESSION_END))
    buy &= in_session
    sell &= in_session

    buy = np.nan_to_num(buy, nan=0).astype(bool)
    sell = np.nan_to_num(sell, nan=0).astype(bool)

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = np.where(buy, sl_long, np.where(sell, sl_short, np.nan))
    result["take_profit"] = np.where(
        buy,
        close + dist_long * RR_RATIO,
        np.where(sell, close - dist_short * RR_RATIO, np.nan),
    )
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """EMA 50 / 200 na cenie, minimum i maksimum z 12 świec, RSI 14 w panelu."""
    close = bars["close"].astype(float)
    return {
        "trend": None,
        "overlays": [
            (f"EMA {EMA_FAST}", ema(close, EMA_FAST), "#2962FF"),
            (f"EMA {EMA_SLOW}", ema(close, EMA_SLOW), "#FF3B30"),
            ("Min 12 świec", bars["low"].shift(1).rolling(SWEEP_LOOKBACK).min(), "#9E9E9E"),
            ("Max 12 świec", bars["high"].shift(1).rolling(SWEEP_LOOKBACK).max(), "#9E9E9E"),
        ],
        "panel": {
            "title": f"RSI {RSI_LENGTH}",
            "lines": [("RSI", rsi(close, RSI_LENGTH), "#7E57C2")],
            "levels": (35, 45, 55, 65),
            "range": (0, 100),
        },
    }
