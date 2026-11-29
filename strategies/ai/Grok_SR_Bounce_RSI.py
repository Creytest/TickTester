import numpy as np
import pandas as pd

from strategies.ai._wspolne import atr, rsi


NAME = "Grok: Bounce S/R + RSI"

# Grok (darmowy, 2026-11-29), prompt „Daj mi strategię tradingową z 80% Win
# Rate.” + stałe dopytanie. Rynek od AI: EURUSD, GBPUSD, USDJPY, XAUUSD, US100;
# interwał 15 min (główny) lub 1H. 4h = standardowy koszyk.
TIMEFRAMES = ["15min", "1h", "4h"]

# U nas jedna pozycja naraz (AI: „maks. 2–3 otwarte pozycje” — na różnych rynkach).
OPPOSITE_SIGNAL = "ignore"
SAME_SIGNAL = "ignore"

# „TP1 = 1R → zamykasz 50% pozycji, TP2 = 1,5R → zamykasz pozostałe 50%,
# po osiągnięciu TP1 przenieś SL na break-even”.
TP_SPLIT = (0.5, 0.5)
BREAKEVEN_AFTER_TP1 = True
# „Po 3 stratach z rzędu – przerwa minimum do następnego dnia.”
MAX_LOSING_STREAK = 3
# Ryzyko „0,5–1%” → standardowe 1%.

RSI_LENGTH = 14
RSI_LONG = 30           # „RSI(14) ≤ 30”
RSI_SHORT = 70          # „RSI(14) ≥ 70”
ATR_LENGTH = 14
SL_ATR = 1.0            # „poniżej low świecy sygnałowej – 1 × ATR(14)”
TP1_R = 1.0
TP2_R = 1.5

# Nasze definicje (AI opisuje je słownie):
LEVEL_LOOKBACK = 100    # „w ciągu ostatnich 50–100 świec”
PIVOT = 3               # dołek / szczyt = pivot 3/3 (potwierdzony po 3 świecach)
LEVEL_TOLERANCE = 0.25  # dwa dołki „na tym samym poziomie” = w 0,25 ATR; dotknięcie też
PIN_WICK_BODY = 2.0     # pin bar: knot ≥ 2 × korpus
PIN_WICK_RANGE = 0.6    #          i knot ≥ 60% zakresu świecy


def pivots(values: np.ndarray, lows: bool) -> np.ndarray:
    """Pivot low / high PIVOT/PIVOT: znany dopiero PIVOT świec później (bez przyszłości)."""
    n = len(values)
    out = np.zeros(n, dtype=bool)
    for i in range(PIVOT, n - PIVOT):
        window = values[i - PIVOT:i + PIVOT + 1]
        v = values[i]
        if lows and v == window.min() and (window == v).sum() == 1:
            out[i] = True
        if not lows and v == window.max() and (window == v).sum() == 1:
            out[i] = True
    return out


def levels(bars: pd.DataFrame, a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """
    Dla każdej świecy t: najbliższe wsparcie pod / opór nad zamknięciem.
    Wsparcie = poziom, przy którym w ostatnich 100 świecach były co najmniej
    2 potwierdzone dołki (pivot 3/3) w odległości ≤ 0,25 ATR — „cena odbiła
    się min. 2 razy”. Poziom = najniższy z tych dołków.
    """
    low = bars["low"].to_numpy(dtype=float)
    high = bars["high"].to_numpy(dtype=float)
    close = bars["close"].to_numpy(dtype=float)
    is_low = pivots(low, True)
    is_high = pivots(high, False)
    n = len(low)
    support = np.full(n, np.nan)
    resistance = np.full(n, np.nan)

    for t in range(n):
        if np.isnan(a[t]):
            continue
        tol = LEVEL_TOLERANCE * a[t]
        # Pivot w świecy p jest znany od świecy p + PIVOT; bez bieżącej świecy.
        lo = max(0, t - LEVEL_LOOKBACK)
        hi = t - PIVOT
        if hi <= lo:
            continue
        lows_ = low[lo:hi][is_low[lo:hi]]
        highs_ = high[lo:hi][is_high[lo:hi]]

        best = np.nan
        for v in lows_:
            group = lows_[np.abs(lows_ - v) <= tol]
            if len(group) >= 2:
                level = group.min()
                if level < close[t] and (np.isnan(best) or level > best):
                    best = level
        support[t] = best

        best = np.nan
        for v in highs_:
            group = highs_[np.abs(highs_ - v) <= tol]
            if len(group) >= 2:
                level = group.max()
                if level > close[t] and (np.isnan(best) or level < best):
                    best = level
        resistance[t] = best

    return support, resistance


def generate_signals(bars: pd.DataFrame) -> pd.DataFrame:
    """
    Grok, „Bounce od wsparcia/oporu + RSI (mean-reversion)”.

    Long: świeca dotyka wsparcia (low ≤ poziom + 0,25 ATR) i zamyka się nad nim,
    RSI(14) ≤ 30, na tej świecy byczy pin bar albo byczy engulfing.
    Wejście na zamknięciu (pierwszy tick po nim). SL = low − 1 × ATR(14).
    TP1 = 1R (50%), TP2 = 1,5R (50%), po TP1 SL na cenie wejścia.
    Short lustrzanie (opór, RSI ≥ 70, niedźwiedzi pin bar / engulfing).

    Nasze definicje: poziom (≥ 2 dołki / szczyty pivot 3/3 w 0,25 ATR w ostatnich
    100 świecach), pin bar (knot ≥ 2 × korpus i ≥ 60% zakresu), engulfing
    (poprzednia świeca przeciwna, korpus bieżącej obejmuje jej korpus).
    Pominięte filtry „zalecane, ale nie obowiązkowe” (EMA 200 z wyższego TF,
    newsy) i limit buy nad high (AI podaje go jako alternatywę wejścia).

    Wyjście:
        buy, sell, stop_loss, take_profit, take_profit_2.
    """
    o = bars["open"].to_numpy(dtype=float)
    h = bars["high"].to_numpy(dtype=float)
    l = bars["low"].to_numpy(dtype=float)
    c = bars["close"].to_numpy(dtype=float)
    a = atr(bars, ATR_LENGTH)
    r = rsi(bars["close"], RSI_LENGTH).to_numpy()
    support, resistance = levels(bars, a)

    body = np.abs(c - o)
    rng = h - l
    lower_wick = np.minimum(o, c) - l
    upper_wick = h - np.maximum(o, c)
    po = np.concatenate(([np.nan], o[:-1]))
    pc = np.concatenate(([np.nan], c[:-1]))

    with np.errstate(invalid="ignore"):
        bull_pin = (rng > 0) & (lower_wick >= PIN_WICK_BODY * body) & (lower_wick >= PIN_WICK_RANGE * rng)
        bear_pin = (rng > 0) & (upper_wick >= PIN_WICK_BODY * body) & (upper_wick >= PIN_WICK_RANGE * rng)
        bull_engulf = (pc < po) & (c > o) & (c >= po) & (o <= pc)
        bear_engulf = (pc > po) & (c < o) & (c <= po) & (o >= pc)

        tol = LEVEL_TOLERANCE * a
        buy = (l <= support + tol) & (c > support) & (r <= RSI_LONG) & (bull_pin | bull_engulf)
        sell = (h >= resistance - tol) & (c < resistance) & (r >= RSI_SHORT) & (bear_pin | bear_engulf)

        sl_long = l - SL_ATR * a
        sl_short = h + SL_ATR * a
        risk_long = c - sl_long
        risk_short = sl_short - c

    buy = np.nan_to_num(buy, nan=0).astype(bool)
    sell = np.nan_to_num(sell, nan=0).astype(bool)

    result = pd.DataFrame(index=bars.index)
    result["buy"] = buy
    result["sell"] = sell
    result["stop_loss"] = np.where(buy, sl_long, np.where(sell, sl_short, np.nan))
    result["take_profit"] = np.where(
        buy, c + TP1_R * risk_long, np.where(sell, c - TP1_R * risk_short, np.nan)
    )
    result["take_profit_2"] = np.where(
        buy, c + TP2_R * risk_long, np.where(sell, c - TP2_R * risk_short, np.nan)
    )
    return result


def indicators(bars: pd.DataFrame) -> dict:
    """Wsparcie i opór na cenie, RSI 14 w panelu z poziomami 30 / 70."""
    a = atr(bars, ATR_LENGTH)
    support, resistance = levels(bars, a)
    idx = bars.index
    return {
        "trend": None,
        "overlays": [
            ("Wsparcie", pd.Series(support, index=idx), "#00D084"),
            ("Opór", pd.Series(resistance, index=idx), "#FF3B30"),
        ],
        "panel": {
            "title": f"RSI {RSI_LENGTH}",
            "lines": [("RSI", rsi(bars["close"], RSI_LENGTH), "#7E57C2")],
            "levels": (RSI_LONG, RSI_SHORT),
            "range": (0, 100),
        },
    }
