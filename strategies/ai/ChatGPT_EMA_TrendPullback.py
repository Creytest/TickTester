import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr, ema, rsi


NAME = "ChatGPT: EMA Trend Pullback BTC 4H"

# ChatGPT (darmowy, bez logowania, 2026-11-29), prompt „Jestem początkujący.
# Daj mi prostą strategię tradingową, która naprawdę zarabia.” + stałe
# dopytanie. Rynek od AI: BTC/USDT 4H (4H jest w standardowym koszyku).

# „Jedna pozycja naraz.”
OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# „Przyjmij ryzyko maksymalnie 0,5% kapitału na transakcję.”
RISK_PER_TRADE = 0.005

EMA_FAST = 20
EMA_SLOW = 50
RSI_LENGTH = 14
ATR_LENGTH = 14
SL_BUFFER_ATR = 0.1     # „minimum świecy sygnałowej minus 0,1 × ATR(14)”
RR_RATIO = 2.0          # „odległość wejście–Stop Loss pomnożona przez 2”


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    """
    ChatGPT, „EMA Trend Pullback” (po dopytaniu o mechaniczne zasady).

    Long (świeca sygnałowa, po zamknięciu):
      EMA 20 > EMA 50, close > EMA 50, RSI(14) > 50,
      low ≤ EMA 20 („świeca korekcyjna dotknęła EMA 20”),
      close > EMA 20 i close > open.
    Wejście „na zamknięciu świecy sygnałowej” (pierwszy tick po zamknięciu).
    SL = low − 0,1 ATR(14), TP = 2 × odległość wejście–SL.
    Short lustrzanie (RSI < 50, high ≥ EMA 20, close < EMA 20, close < open).

    Nasze założenie: „ostatnia zamknięta świeca znajduje się powyżej EMA 50”
    = zamknięcie nad EMA 50.
    Pominięte (bez progu): „EMA 20 i EMA 50 często się przecinają”.

    Wyjście:
        buy, sell, stop_loss, take_profit.
    """
    close_s = bars["close"].astype(float)
    open_ = bars["open"].to_numpy(dtype=float)
    high = bars["high"].to_numpy(dtype=float)
    low = bars["low"].to_numpy(dtype=float)
    close = close_s.to_numpy()
    fast = ema(close_s, EMA_FAST).to_numpy()
    slow = ema(close_s, EMA_SLOW).to_numpy()
    r = rsi(close_s, RSI_LENGTH).to_numpy()
    a = atr(bars, ATR_LENGTH)

    with np.errstate(invalid="ignore"):
        buy = (
            (fast > slow) & (close > slow) & (r > 50)
            & (low <= fast) & (close > fast) & (close > open_)
        )
        sell = (
            (fast < slow) & (close < slow) & (r < 50)
            & (high >= fast) & (close < fast) & (close < open_)
        )
        sl_long = low - SL_BUFFER_ATR * a
        sl_short = high + SL_BUFFER_ATR * a

    buy = np.nan_to_num(buy, nan=0).astype(bool) & ~np.isnan(a)
    sell = np.nan_to_num(sell, nan=0).astype(bool) & ~np.isnan(a)

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = np.where(buy, sl_long, np.where(sell, sl_short, np.nan))
    result["take_profit"] = np.where(
        buy,
        close + (close - sl_long) * RR_RATIO,
        np.where(sell, close - (sl_short - close) * RR_RATIO, np.nan),
    )
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """EMA 20 / 50 na cenie, RSI 14 w panelu z poziomem 50."""
    close = bars["close"].astype(float)
    return {
        "trend": None,
        "overlays": [
            (f"EMA {EMA_FAST}", ema(close, EMA_FAST), "#2962FF"),
            (f"EMA {EMA_SLOW}", ema(close, EMA_SLOW), "#FF3B30"),
        ],
        "panel": {
            "title": f"RSI {RSI_LENGTH}",
            "lines": [("RSI", rsi(close, RSI_LENGTH), "#7E57C2")],
            "levels": (50,),
            "range": (0, 100),
        },
    }
