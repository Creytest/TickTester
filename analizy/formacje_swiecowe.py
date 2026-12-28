"""
Wykrywanie 12 formacji świecowych z planszy „Candlestick Patterns”
(TredWithRahul). Definicje: nagrania/FormacjeSwiecowe/zasady_testu.md.

detect_patterns(bars) -> dict {nazwa: tablica bool}, True na ostatniej
świecy formacji (sygnał na jej zamknięciu). Bez zaglądania w przyszłość.

PATTERNS: nazwa -> (kierunek obiecany na planszy +1/-1, liczba świec).
"""

import numpy as np
import pandas as pd

AVG_PERIOD = 10          # średni korpus / zakres z 10 świec przed świecą
DOJI_FACTOR = 0.10       # „nie doji” w tweezer: korpus > 10% śr. zakresu (TA-Lib BodyDoji)
VERY_SHORT_FACTOR = 0.10  # (dawny próg knotów świec pojedynczych, do 2026-12-27)
HAMMER_SHADOW = 2.0      # knot młota ≥ 2 × korpus
# Świece pojedyncze (doji i młoty) — od 2026-12-27 progi liczone od wysokości
# SAMEJ świecy (jak u Nisona), a nie od średniej z 10 świec. Między doji
# (korpus ≤ 5%) a młotem (korpus 15–35%) jest przerwa, więc się nie mylą.
SINGLE_DOJI_BODY = 0.05     # doji: korpus ≤ 5% wysokości świecy
SINGLE_DOJI_SHADOW = 0.70   # doji: długi knot ≥ 70% wysokości
SINGLE_DOJI_OTHER = 0.05    # doji: drugi knot ≤ 5% wysokości
HAMMER_BODY_MIN = 0.15      # młot: korpus ≥ 15% wysokości
HAMMER_BODY_MAX = 0.35      # młot: korpus ≤ 35% wysokości
HAMMER_SHADOW_RANGE = 0.60  # młot: długi knot ≥ 60% wysokości (i ≥ 2 × korpus)
HAMMER_OTHER = 0.10         # młot: drugi knot ≤ 10% wysokości
SINGLE_MIN_RANGE = 1.0      # świeca co najmniej tak wysoka jak średnia z 10 poprzednich
TWEEZER_ATR = 0.05       # dołki / szczyty różnią się o ≤ 5% ATR 14
SOLDIER_SHADOW = 0.25    # knot w kierunku ruchu ≤ 25% korpusu

# Kolejność = plansza (bullish | bearish w parach).
PATTERNS = {
    "Dragonfly Doji": (+1, 1),
    "Gravestone Doji": (-1, 1),
    "Hammer": (+1, 1),
    "Inverted Hammer": (-1, 1),
    "Tweezer Bottom": (+1, 2),
    "Tweezer Top": (-1, 2),
    "Morning Star": (+1, 3),
    "Evening Star": (-1, 3),
    "Bullish Engulfing": (+1, 2),
    "Bearish Engulfing": (-1, 2),
    "Three White Soldiers": (+1, 3),
    "Three Black Crows": (-1, 3),
}


def _prior_mean(x: np.ndarray, n: int) -> np.ndarray:
    """Średnia z n wartości PRZED każdą świecą (bez niej)."""
    return pd.Series(x).rolling(n).mean().shift(1).to_numpy()


def _shift(x: np.ndarray, k: int) -> np.ndarray:
    """x[t - k] na pozycji t (NaN / False na początku)."""
    out = np.empty_like(x)
    if x.dtype == bool:
        out[:k] = False
    else:
        out[:k] = np.nan
    out[k:] = x[:-k]
    return out


# Wersja „kolory jak na planszy”: kolor każdej świecy dokładnie jak na rysunku
# (Kamil, 2026-11-10). Klucz = formacja, wartość = kolory świec od najstarszej
# (+1 zielona, -1 czerwona). Różnice względem wersji podręcznikowej:
# doji i młoty mają kolor, środkowa świeca gwiazd ma kolor. Tweezer Top
# zostaje zielona + czerwona: plansza rysuje odwrotnie, ale to błąd autora
# (Kamil, 2026-11-10).
PLANSZA_COLORS = {
    "Dragonfly Doji": (+1,),
    "Gravestone Doji": (-1,),
    "Hammer": (+1,),
    "Inverted Hammer": (-1,),
    "Tweezer Bottom": (-1, +1),
    "Tweezer Top": (+1, -1),
    "Morning Star": (-1, -1, +1),
    "Evening Star": (+1, +1, -1),
    "Bullish Engulfing": (-1, +1),
    "Bearish Engulfing": (+1, -1),
    "Three White Soldiers": (+1, +1, +1),
    "Three Black Crows": (-1, -1, -1),
}


def detect_patterns(bars: pd.DataFrame, atr: np.ndarray, plansza: bool = False) -> dict:
    """
    plansza=False: definicje podręcznikowe (nagrania/FormacjeSwiecowe/zasady_testu.md).
    plansza=True:  te same definicje + kolor każdej świecy jak na planszy
                   (PLANSZA_COLORS).
    """
    o = bars["open"].to_numpy(dtype=float)
    h = bars["high"].to_numpy(dtype=float)
    l = bars["low"].to_numpy(dtype=float)
    c = bars["close"].to_numpy(dtype=float)

    body = np.abs(c - o)
    rng = h - l
    top = np.maximum(o, c)
    bottom = np.minimum(o, c)
    upper = h - top
    lower = bottom - l
    green = c > o
    red = c < o

    avg_body = _prior_mean(body, AVG_PERIOD)
    avg_rng = _prior_mean(rng, AVG_PERIOD)
    ready = ~np.isnan(avg_body) & ~np.isnan(avg_rng) & (avg_rng > 0)

    with np.errstate(invalid="ignore"):
        doji = ready & (body <= DOJI_FACTOR * avg_rng)
        not_doji = ready & ~doji
        very_short_up = upper <= VERY_SHORT_FACTOR * avg_rng
        very_short_low = lower <= VERY_SHORT_FACTOR * avg_rng
        long_body = ready & (body > avg_body)
        small_body = ready & (body < avg_body)

    out = {}

    # 1 świeca: progi względem wysokości samej świecy (zmiana 2026-12-27,
    # zasady_testu.md → „Zmiany”). Świeca musi być co najmniej średniej wielkości,
    # żeby drobne świeczki nie łapały się na formacje.
    with np.errstate(invalid="ignore", divide="ignore"):
        big = ready & (rng > 0) & (rng >= SINGLE_MIN_RANGE * avg_rng)
        b, up, low = body / rng, upper / rng, lower / rng
        doji1 = big & (b <= SINGLE_DOJI_BODY)
        hammer_body = big & (b >= HAMMER_BODY_MIN) & (b <= HAMMER_BODY_MAX)
        out["Dragonfly Doji"] = doji1 & (low >= SINGLE_DOJI_SHADOW) & (up <= SINGLE_DOJI_OTHER)
        out["Gravestone Doji"] = doji1 & (up >= SINGLE_DOJI_SHADOW) & (low <= SINGLE_DOJI_OTHER)
        out["Hammer"] = (hammer_body & (lower >= HAMMER_SHADOW * body)
                         & (low >= HAMMER_SHADOW_RANGE) & (up <= HAMMER_OTHER))
        out["Inverted Hammer"] = (hammer_body & (upper >= HAMMER_SHADOW * body)
                                  & (up >= HAMMER_SHADOW_RANGE) & (low <= HAMMER_OTHER))

    # 2 świece: [t-1, t]
    o1, c1, h1, l1 = _shift(o, 1), _shift(c, 1), _shift(h, 1), _shift(l, 1)
    body1 = _shift(body, 1)
    green1, red1 = _shift(green, 1), _shift(red, 1)
    not_doji1 = _shift(not_doji, 1)
    tol = TWEEZER_ATR * atr
    with np.errstate(invalid="ignore"):
        out["Tweezer Bottom"] = (red1 & green & not_doji1 & not_doji
                                 & (np.abs(l - l1) <= tol))
        out["Tweezer Top"] = (green1 & red & not_doji1 & not_doji
                              & (np.abs(h - h1) <= tol))
        # Objęcie: korpus 2 zakrywa korpus 1, a cała świeca 1 (z knotami)
        # mieści się w zakresie świecy 2 (Kamil, 2026-12-28).
        whole_inside = (h >= h1) & (l <= l1)
        out["Bullish Engulfing"] = (red1 & green & (o <= c1) & (c >= o1)
                                    & (body > body1) & whole_inside)
        out["Bearish Engulfing"] = (green1 & red & (o >= c1) & (c <= o1)
                                    & (body > body1) & whole_inside)

    # 3 świece: [t-2, t-1, t]
    o2, c2 = _shift(o, 2), _shift(c, 2)
    green2, red2 = _shift(green, 2), _shift(red, 2)
    long2 = _shift(long_body, 2)
    long1 = _shift(long_body, 1)
    small1 = _shift(small_body, 1)
    top1, bottom1 = _shift(top, 1), _shift(bottom, 1)
    mid2 = (o2 + c2) / 2
    with np.errstate(invalid="ignore"):
        out["Morning Star"] = (red2 & long2 & small1 & (bottom1 < c2)
                               & green & long_body & (c > mid2))
        out["Evening Star"] = (green2 & long2 & small1 & (top1 > c2)
                               & red & long_body & (c < mid2))

        upper1, upper2 = _shift(upper, 1), _shift(upper, 2)
        lower1, lower2 = _shift(lower, 1), _shift(lower, 2)
        body2 = _shift(body, 2)
        out["Three White Soldiers"] = (
            green2 & green1 & green & long2 & long1 & long_body
            & (c1 > c2) & (c > c1)
            & (o1 >= o2) & (o1 <= c2) & (o >= o1) & (o <= c1)
            & (upper2 <= SOLDIER_SHADOW * body2)
            & (upper1 <= SOLDIER_SHADOW * body1)
            & (upper <= SOLDIER_SHADOW * body)
        )
        out["Three Black Crows"] = (
            red2 & red1 & red & long2 & long1 & long_body
            & (c1 < c2) & (c < c1)
            & (o1 <= o2) & (o1 >= c2) & (o <= o1) & (o >= c1)
            & (lower2 <= SOLDIER_SHADOW * body2)
            & (lower1 <= SOLDIER_SHADOW * body1)
            & (lower <= SOLDIER_SHADOW * body)
        )

    if plansza:
        for name, colors in PLANSZA_COLORS.items():
            for k, col in enumerate(colors):
                lag = len(colors) - 1 - k
                ok = green if col > 0 else red
                out[name] = out[name] & (_shift(ok, lag) if lag else ok)

    return {name: np.asarray(out[name], dtype=bool) for name in PATTERNS}


def context_mask(bars: pd.DataFrame, length_sma: int = 20) -> dict:
    """
    Kontekst trendu dla każdej formacji: zamknięcie świecy tuż przed
    pierwszą świecą formacji poniżej SMA (bullish) / powyżej SMA (bearish).
    Zwraca {nazwa: tablica bool} wyrównaną do ostatniej świecy formacji.
    """
    c = bars["close"].to_numpy(dtype=float)
    sma = pd.Series(c).rolling(length_sma).mean().to_numpy()
    with np.errstate(invalid="ignore"):
        below = c < sma
        above = c > sma
    out = {}
    for name, (direction, n_candles) in PATTERNS.items():
        base = below if direction > 0 else above
        out[name] = _shift(base, n_candles)
    return out
