from pathlib import Path

import matplotlib

# Wykresy zapisujemy do plików, bez otwierania okien.
matplotlib.use("Agg")

import numpy as np
import pandas as pd

from narzedzia.tick_config import COMMISSION
from narzedzia import plot_tick_backtest_xauusd as single
from narzedzia.summary_chart import save_summary_chart
from narzedzia.plansze import save_plansze, split_by_trades
from narzedzia.interactive_chart import save_interactive_chart
from narzedzia.odcinki import folder_wynikow
from narzedzia.plansze_objasniajace.rynki_plansza import period_text, plansza as rynki_plansza


# ============================================================
# KONFIGURACJA
# ============================================================

# Plik strategii (bez .py) — wystarczy sama nazwa, folder
# (strategies/tiktok, strategies/reddit, strategies/tradingview albo
# strategies/tradingview_porownawcze) znajdzie się sam.
#
# ---------------- Strategie z TikToka (strategies/tiktok) ----------------
# Wszystkie naraz:
# STRATEGY = ["BigBeluga_Stoch_80percent", "RSI6_80_20", "LuxAlgo_SR_Breaks_MSTS", "CloudMA_EMA30_74", "SFP_Volume",
#             "EMA9_VWAP", "EMA9", "SR_Retest", "SSL_IFVG"]
#   "BigBeluga_Stoch_80percent" — BigBeluga Two-Pole + Stochastic 7,3,3
#   "RSI6_80_20"                — RSI 6 (80/20) RR 2:1
#   "LuxAlgo_SR_Breaks_MSTS"    — LuxAlgo S/R Breaks + Market Structure Trailing Stop
#   "CloudMA_EMA30_74"          — Triangles. Cloud MA EMA 30/74 + SL na swingu
#   "SFP_Volume"                — SFP+Volume (LuxAlgo SFP + Volume Delta), tylko 30min
#   "EMA9_VWAP"                 — EMA 9 × VWAP (sesyjny, VWAP_ANCHOR), tylko short, wyjście na przecięciu w górę albo na końcu sesji (17:00 NY), 5/15/30min
#   "EMA9"                      — EMA9 (zamknięcie nad/pod EMA 9, reverse), 30min
#   "SR_Retest"                 — SR Retest (opór/wsparcie z knotów na jednym poziomie, wybicie + retest, SL/TP 2:1), 5min
#   "SSL_IFVG"                  — SSL + IFVG (ICT: sweep płynności + odwrócony FVG, SL za luką, TP 2:1), 1min
#
# ---------------- Strategie z Reddita (strategies/reddit) ----------------
# Wszystkie naraz:
# STRATEGY = ["IBS_MeanReversion", "IBS_GoldFutures", "RSI_90", "MOC_MOO", "RSI_MACD", "Gold_ThuFri", "ATH_ATR",
#             "HolyGrail", "ElephantBar_MA200", "EMA9_19_Scalping", "SecondEntry", "Renko_EMA9_20", "EMA_SMA_Pullback"]
#   "IBS_MeanReversion"         — IBS Mean Reversion (zamknięcie pod progiem + IBS < 0,3, wyjście nad wczorajszym high), 1D
#                                 wariant wyjścia: EXIT_MODE w pliku strategii ("high" / "close")
#   "IBS_GoldFutures"           — IBS - gold futures (wybicie Initial Balance 8:20–9:20 NY, SL za IB, TP = szerokość IB,
#                                 wyjście na koniec sesji 13:30 NY), tylko XAUUSD, 1min
#   "RSI_90"                    — RSI 90% (RSI 14 30/70, każdy sygnał +1/10 kapitału, przeciwny odwraca, bez SL)
#   "MOC_MOO"                   — MOC to MOO (kupno na zamknięciu 16:00 NY, sprzedaż na otwarciu 9:30 NY, codziennie),
#                                 tylko US500, 15min
#   "RSI_MACD"                  — RSI MA + MACD (RSI 14 przecina swoją SMA 14, MACD przecina w ciągu 5 świec, reverse, bez SL)
#   "Gold_ThuFri"               — Gold Thursday-Friday (kupno na zamknięciu czwartku, sprzedaż na zamknięciu piątku),
#                                 tylko XAUUSD, 5min; autor: backtest 20 lat — ustaw START_DATE np. "2005-01-01" i CHUNK_YEARS = 5
#   "ATH_ATR"                   — New ATH + ATR trailing (zamknięcie nad szczytem wszech czasów, trailing stop 3 × ATR 14),
#                                 tylko long, 1% ryzyka; szczyt liczony z całego pliku danych, nie tylko z okresu
#   "HolyGrail"                 — Holy Grail (Connors & Raschke "Street Smarts" 1995): ADX 14 > 30 i rośnie, dotyk EMA 20,
#                                 buy/sell stop za poprzednią świecą, SL dołek cofnięcia, TP ostatni szczyt; 15m/1h/4h + 1D
#   "ElephantBar_MA200"         — Elephant Bar + MA200 + Volume Spike (Trade-Clearly): wzrostowa świeca ≥ 2 × średni zakres 20,
#                                 korpus ≥ 70%, low ≤ SMA 200 < close, wolumen (ticki) ≥ 2 × średnia 20; long, SL low świecy,
#                                 TP 2:1, 1% ryzyka (wyjście i progi nasze — autor ich nie podaje)
#   "EMA9_19_Scalping"          — EMA 9/19 scalping (Reddit r/Daytrading): 3 zamknięcia nad / pod obiema EMA → wejście rynkowe
#                                 na dotyku EMA 9 w trakcie świecy, SL za EMA 19 (+0,1 ATR, pomija SL > 1,5 ATR), TP 2:1,
#                                 SL na wejście przy 1:1; 1min, tylko 9:30–10:00 NY (SESSION_ONLY = False: cała doba)
#   "SecondEntry"               — Second Entry (thefakeab, „75% WR”): H2 / L2 Ala Brooksa — EMA 21 rośnie, cofnięcie w dwóch
#                                 nogach z wyższym dołkiem, wzrostowa świeca sygnałowa → buy stop nad nią, SL pod nią, TP 1:1;
#                                 1min/5min (autor: wykres 2000 ticków)
#   "Renko_EMA9_20"             — Renko EMA 9/20 (PauloMinozo, „70–80% WR”): cegły Renko z ticków (z knotami), EMA 9 > 20,
#                                 cofnięcie knotem do EMA 20, cegła zamyka się z powrotem przez EMA 9 → wejście na ticku
#                                 zamknięcia, SL tick za knotem, TP = cegła + knot (TP_FRACTION = 0.5: połowa); EURUSD cegła
#                                 4 pipsy, reszta: 1 cegła / 5 min handlu (kalibracja na 30 dniach); "5min" = tylko rozgrzewka
#   "EMA_SMA_Pullback"          — EMA/SMA Pullback (The-Goat-Trader, r/Daytrading): EMA 10 > SMA 20, obie rosną lub płaskie,
#                                 zamknięcie między nimi → kupno; wyjście: zamknięcie nad EMA i nad poprzednim high;
#                                 tylko long, bez SL (100% kapitału), 15m/1h/4h
#
# ---------------- Strategie z YouTube (strategies/youtube) ----------------
#   "MACD_EMA200"               — MACD + 200 EMA (TradingLab, „BEST MACD Trading Strategy [86% Win Rate]”, 4,6 mln wyśw.):
#                                 MACD 12/26/9 przecina sygnał w górę pod zerem + close nad EMA 200 → long (short lustrzanie),
#                                 SL na EMA 200, TP 1,5 × SL, 1% ryzyka, 15m/1h/4h (wersja podstawowa, bez S/R „na oko”)
#
# ---------------- Strategie od AI (strategies/ai) ----------------
# Wszystkie naraz:
# STRATEGY = ["ChatGPT_LiquiditySweep", "ChatGPT_EMA_TrendPullback"]
#   "ChatGPT_LiquiditySweep"    — ChatGPT, prompt „80% Win Rate”: sweep min/max z 12 świec + zamknięcie z powrotem,
#                                 EMA 50/200, RSI 14 w 45–65 (short 35–55), SL 0,1 ATR za świecą, TP 1:1, 0,5% ryzyka,
#                                 8:00–17:00 czasu PL, max 3 transakcje / 2 straty dziennie; 5m (AI: XAUUSD M5) + 15m/1h/4h
#   "ChatGPT_EMA_TrendPullback" — ChatGPT, prompt „Jestem początkujący”: EMA 20 > 50, close > EMA 50, RSI > 50, świeca
#                                 dotyka EMA 20 i zamyka się nad nią wzrostowo; SL 0,1 ATR za świecą, TP 2 × SL, 0,5% ryzyka;
#                                 15m/1h/4h (AI: BTC/USDT 4H)
#   Świece dzienne (D1) — narzedzia/test_dzienny.py, np.
#   python narzedzia/test_dzienny.py --strategia Claude_RSI2_Connors --aktywa SPX XAUUSD BTCUSD
#   "Claude_RSI2_Connors"       — Claude, prompt „80% Win Rate”: close > SMA 200 i RSI(2) < 5 → long; wyjście close > SMA 5
#                                 albo < SMA 200, stop 3 × ATR, stop czasowy 7 dni, 1% ryzyka; 1D (AI: S&P 500)
#   "Claude_RSI2_Connors_LongShort" — to samo z shortami (RSI(2) > 95 pod SMA 200), które AI „odradza”
#   "Claude_Donchian_20_10"     — Claude, prompt „Jestem początkujący”: zamknięcie nad / pod kanałem Donchiana 20 i EMA 200,
#                                 SL 2 × ATR, wyjście na kanale 10, 1% ryzyka; 1D (AI: S&P 500)
#   "Grok_SR_Bounce_RSI"        — Grok, prompt „80% Win Rate”: odbicie od wsparcia / oporu (≥ 2 pivoty 3/3 w 0,25 ATR
#                                 w 100 świecach), RSI 14 ≤ 30 / ≥ 70, pin bar albo engulfing; SL 1 ATR za świecą,
#                                 TP1 1R (50%) + TP2 1,5R (50%), po TP1 SL na wejściu, przerwa po 3 stratach; 15m/1h/4h
#   "Grok_SMA_50_200_Cross"     — Grok, prompt „Jestem początkujący”: Golden / Death Cross SMA 50/200, SL mniejszy z 1,5 ATR
#                                 i dołka / szczytu z 10 świec, TP 2 × SL, 1% ryzyka; 1D przez test_dzienny.py (AI: S&P 500)
#   "Gemini_EMA_Pullback_RSI"   — Gemini, prompt „80% Win Rate”: close i EMA 20 nad EMA 200, w 4 świecach low ≤ EMA 20,
#                                 świeca wzrostowa nad EMA 20, RSI 14 przecina 40 w górę (short 60 w dół); SL dołek 3 świec
#                                 − 0,5 ATR, TP 0,6R, 8:00–18:00 PL, korpus ≤ 2,5 ATR, SL ≤ 25 pipsów (EURUSD); 15m/1h/4h (AI: EURUSD M15)
#   "Gemini_EMA_50_200_Pullback" — Gemini, prompt „Jestem początkujący”: close i EMA 50 nad EMA 200, w 8 świecach low ≤ EMA 50,
#                                 świeca wzrostowa zamyka się nad high ostatniej spadkowej; SL dalszy z dołka − 0,2 ATR
#                                 i 1,5 ATR (pomiń > 2,5 ATR), TP 2R; 15m/1h/4h (AI: EURUSD, USDJPY, S&P 500, DAX — H4)
#
# ---------------- Strategie z książek (strategies/ksiazki) ----------------
# Wszystkie naraz:
# STRATEGY = ["ConnorsCumulativeRSI", "ConnorsCumulativeRSI_50", "ConnorsCumulativeRSI_Control",
#             "ConnorsCumulativeRSI_50_Control"]
#   "ConnorsCumulativeRSI"      — Cumulative RSI (Connors, „Short Term Trading Strategies That Work”): close > SMA 200,
#                                 RSI(2) z dziś + wczoraj < 35 → kupno, wyjście RSI(2) > 65; long, bez SL, 100% kapitału, 1D
#                                 (autor: akcje/indeksy USA → najpierw US500; dłuższa historia: START_DATE wcześniej)
#   "ConnorsCumulativeRSI_50"   — to samo z progiem wejścia 50
#   "ConnorsCumulativeRSI_Control" / "ConnorsCumulativeRSI_50_Control" — grupa kontrolna: tyle samo transakcji
#                                 o tych samych czasach trzymania, losowe momenty wejścia. Liczyć razem, np.
#                                 STRATEGY = ["ConnorsCumulativeRSI", "ConnorsCumulativeRSI_Control",
#                                             "ConnorsCumulativeRSI_50", "ConnorsCumulativeRSI_50_Control"],
#                                 potem analizy/compare_control.py z ACTIVE = "ConnorsCumulativeRSI" (albo "..._50").
#
# ---------------- Strategie z TradingView (strategies/tradingview) ----------------
# Wszystkie naraz:
# STRATEGY = ["BressertCycleSignals", "StrongPressureSignals", "MarketStructureOscillator",
#             "AuctionRangeMigrationTrend", "LiquidityHuntPro", "Wyckoff", "Wyckoff_Control"]
#   "BressertCycleSignals"      — Bressert Cycle Signals (BY_Tse, Community Scripts): Double Stochastic 10 skręca spod 40 /
#                                 znad 70, trend z wyższego interwału, buy/sell stop za świecą setupu (4 świece),
#                                 SL za dołkiem/szczytem, trailing 2 świece od 70/40, reverse; 15m/1h/4h + 1D (autor: D1)
#   "StrongPressureSignals"     — Strong Pressure Signals (ProjectSyndicate): knot poza EMA 20 ± 2 ATR (szczyt ≥ 1 ATR), gdy
#                                 wybicie słabnie → wejście przeciw ruchowi; SL za wybiciem, po 1/3 na TP1/TP2/TP3 (klastry
#                                 z pivotów albo 1/2/3 × SL), time stop 200 świec; 15m/1h/4h (autor: XAUUSD intraday)
#   "MarketStructureOscillator" — Market Structure Oscillator (BigBeluga): zamknięcie przebija swing high / low z pivotów 5/5
#                                 (CHoCH / BoS) → long / short, zawsze w rynku (reverse), bez SL, 100% kapitału;
#                                 oscylator i dywergencje tylko na wykresie; 15m/1h/4h (autor nie podaje interwału ani rynku)
#   "AuctionRangeMigrationTrend" — Auction Range Migration Trend (SchizoQuant): trend score z ruchu
#                                 świec w ATR przebija adaptacyjny próg → LONG/SHORT, zawsze w rynku
#   "LiquidityHuntPro"          — Liquidity Hunt Pro (Viprasol): sweep swing low/high (pivot) + w ciągu kilku świec mocne
#                                 zamknięcie za przeciwnym swingiem → BUY/SELL; SL za knotem sweepu, po 1/3 na TP 1/2/3 × ryzyko;
#                                 1m/15m/1h/4h/1D z ustawieniami autora dla interwału (scalping / intraday / swing + EMA 50/200)
#   "Wyckoff"                   — Wyckoff Accumulation & Distribution (LunqFX): maszyna stanów SC/BC → AR → ST → Spring/UTAD
#                                 → SOS/SOW; wejście na SOS/SOW (nasze założenie, autor: "not an entry"), SL = INVALID autora,
#                                 TP = T2 autora (2 × zakres od creek/ice), wyjście po wygaśnięciu schematu, 1% ryzyka;
#                                 15m/1h/4h (autor: forex, złoto, indeksy, krypto, 15m–1D)
#   "Wyckoff_Control"           — grupa kontrolna: te same liczby wejść, kierunki i odległości SL/TP w ATR, losowe momenty.
#                                 Liczyć razem z Wyckoff, potem analizy/compare_control.py z ACTIVE = "Wyckoff".
#                                 Track record autora (% zakresów do T2 vs losowy ruch): analizy/event_study_wyckoff.py
#
# ------- NA INNY ODCINEK: wskaźniki porównawcze (strategies/tradingview_porownawcze) -------
# Wszystkie naraz:
# STRATEGY = ["AutoLevelsTrendlines", "AutoLevelsTrendlines_Control", "KeyLevelZones", "KeyLevelZones_Control",
#             "EfficiencyWeightedHull", "EfficiencyWeightedHull_Standard", "EfficiencyWeightedHull_Control",
#             "SqueezeBreakoutSignals", "SqueezeBreakoutSignals_Control"]
#   Wskaźniki z TradingView bez reguł handlu autora (wejście albo wyjście to nasze założenie).
#   Nie oceniamy ich jak zwykłych strategii, tylko porównujemy: strategia vs grupa kontrolna
#   (*_Control, losowe momenty) albo vs wersja standardowa (*_Standard).
#   Wyckoff zostaje wyżej, w sekcji TradingView.
#   "AutoLevelsTrendlines"      — Auto Levels & Trendlines + Breakout Check: strefy S/R i linie trendu z pivotów 5/5,
#                                 wejście na TRUE breakout (3 zamknięcia za granicą), wyjście po HOLD_BARS = 10 świecach
#                                 (nasze założenie, autor nie podaje), bez SL/TP, 100% kapitału; 15m/1h/4h
#   "AutoLevelsTrendlines_Control" — grupa kontrolna: te same liczby wejść, kierunki i czas trzymania, losowe momenty.
#                                 Liczyć razem z AutoLevelsTrendlines, potem analizy/compare_control.py (plansze porównania).
#                                 Badanie zdarzeń bez transakcji: analizy/event_study.py
#   "KeyLevelZones"             — Key Level Zones (Forex City Pro): strefy, gdzie poziom HL D/W/M spotyka pivot D/W/M
#                                 (0,5 × ATR 4h); 1. dotknięcie strefy w dniu → wejście w stronę odbicia, wyjście po
#                                 HOLD_BARS = 10 świecach (nasze założenie, autor: "not a signal"), bez SL/TP, 100% kapitału
#   "KeyLevelZones_Control"     — grupa kontrolna: te same liczby wejść, kierunki i czas trzymania, losowe momenty.
#                                 Liczyć razem z KeyLevelZones, potem analizy/compare_control.py z ACTIVE = "KeyLevelZones".
#                                 Badanie zdarzeń bez transakcji: analizy/event_study_key_levels.py
#   "EfficiencyWeightedHull"    — Efficiency Weighted Hull [BackQuant]: Hull 34 z kompensacją ważoną Efficiency Ratio(20),
#                                 stan z nachylenia (2 świece) poza martwą strefą 0,2 × szum → bullish / bearish flip;
#                                 zawsze w rynku (reverse), bez SL, 100% kapitału; 15m/1h/4h (autor nie podaje interwału ani rynku)
#   "EfficiencyWeightedHull_Standard" — to samo na standardowym Hullu (punkt odniesienia).
#                                 Potem analizy/compare_control.py z ACTIVE = "EfficiencyWeightedHull_vs_Standard".
#   "EfficiencyWeightedHull_Control"  — grupa kontrolna: tyle samo odwróceń long/short w losowych momentach.
#                                 Potem analizy/compare_control.py z ACTIVE = "EfficiencyWeightedHull".
#                                 Wszystkie trzy naraz: STRATEGY = ["EfficiencyWeightedHull", "EfficiencyWeightedHull_Standard",
#                                 "EfficiencyWeightedHull_Control"]
#   "SqueezeBreakoutSignals"    — Squeeze Breakout Signals [bitpunk]: kompresja BB/KC (2×stdev < 1,5×śr. TR, 20) → pudełko,
#                                 wejście na ▲/▼ autora (pierwsze wybicie zamknięciem + retest krawędzi, filtr Retest Close
#                                 Progress); SL = przeciwna krawędź, TP = krawędź + wysokość pudełka (nasze założenie, autor:
#                                 "does not manage exits"), 1% ryzyka, jedna pozycja naraz; 15m/1h/4h (autor nie podaje)
#   "SqueezeBreakoutSignals_Control" — grupa kontrolna: te same wejścia, kierunki i odległości SL/TP w średnim TR, losowe
#                                 momenty. Liczyć razem: STRATEGY = ["SqueezeBreakoutSignals", "SqueezeBreakoutSignals_Control"],
#                                 potem analizy/compare_control.py z ACTIVE = "SqueezeBreakoutSignals".
#
# Kolejka: lista nazw, np. ["EMA9", "RSI_90", "HolyGrail"] — strategie
# liczą się po kolei, każda zapisuje wyniki we własnym podfolderze.
# Błąd jednej strategii nie zatrzymuje kolejnych.
# Już przetestowane (TikTok):
# STRATEGY = ["EMA9", "LuxAlgo_SR_Breaks_MSTS", "CloudMA_EMA30_74", "BigBeluga_Stoch_80percent", "RSI6_80_20", "SFP_Volume"]
# STRATEGY = ["EMA9_VWAP", "SR_Retest", "SSL_IFVG"]
# STRATEGY = ["EMA_SMA_Pullback"]
# STRATEGY = ["MACD_EMA200"]
# Przeliczenie BTC na BTCUSDT (Binance Futures) strategii TikTok liczonych
# jeszcze na "Bitcoin" (CFD) — razem z TYLKO_AKTYWA = ["BTCUSDT"] niżej.
# Wiersze innych aktywów zostają z poprzedniego podsumowania, a stare
# wiersze "Bitcoin" znikają (ZASTEPUJE).
STRATEGY = ["LuxAlgo_SR_Breaks_MSTS", "EMA9", "BigBeluga_Stoch_80percent", "CloudMA_EMA30_74"]

# Każde aktywo jest testowane na każdym z tych interwałów.
# Strategia może je nadpisać własną listą TIMEFRAMES.
TIMEFRAMES_TO_TEST = ["15min", "1h", "4h"]

START_DATE = "2021-01-01"
END_DATE = "2025-12-31"

# Długi okres liczony w kawałkach po tyle lat, żeby ticki
# zmieściły się w pamięci (np. 20 lat złota to ~650 mln ticków).
# Kapitał przechodzi z kawałka na kawałek, a wynik jest sklejony
# w jeden. Pozycja otwarta na koniec kawałka zamyka się na ostatnim
# ticku kawałka. None: cały okres naraz.
CHUNK_YEARS = None

# USA 100 pominięte: dane kończą się w 2014 roku.
# US500: dane od 2020-11-01.
# BTCUSDT: Binance Futures z prawdziwym wolumenem (pobieranie:
# narzedzia/binance_ticks.py) zamiast "Bitcoin" z CFD.
# Wszystkie aktywa z narzedzia/tick_config.py: list(ASSETS).
ASSETS_TO_TEST = ["XAUUSD", "BTCUSDT", "EURUSD", "Brent", "US500"]

# Aktywo, które zastępuje inne w podsumowaniu: gdy policzy się
# kombinacja BTCUSDT, stary wiersz "Bitcoin" (CFD) z tym samym
# interwałem znika z poprzedniego podsumowania, a BTCUSDT zajmuje
# jego miejsce. Dzięki temu test samego BTCUSDT nie daje 18 kombinacji.
ZASTEPUJE = {"BTCUSDT": "Bitcoin"}

# Przeliczenie tylko wybranych aktywów, np. ["BTCUSDT"]: zawęża listę
# aktywów strategii (ASSETS strategii albo ASSETS_TO_TEST). Pozostałe
# aktywa zostają z poprzedniego podsumowania, plansze i tabela są pełne.
# None: wszystkie aktywa jak zwykle.
TYLKO_AKTYWA = ["BTCUSDT"]

# Interaktywny wykres HTML (otwierany w przeglądarce)
# i/lub statyczny obrazek PNG dla każdej kombinacji.
SAVE_HTML = True
SAVE_PNG = False

# Plansze PNG do filmu (0 rynki, 1 mediany, 2 wykres kapitału, 3 tabela).
SAVE_PLANSZE = True

# Kombinacje z mniejszą liczbą transakcji: poza X/N na plusie i medianą,
# na końcu tabeli z dopiskiem („brak transakcji” / „za mało transakcji”).
# None: wszystkie liczone (jak dotąd). Strategia może nadpisać atrybutem
# MIN_TRADES (i NO_TRADES_TEXT, np. "brak nowych ATH").
MIN_TRADES = None

# Win Rate obiecany przez autora w procentach, np. 90.
# None: na planszy 1 zamiast Win Rate jest Profit Factor.
CLAIM_WIN_RATE = None

# Wykresy, transakcje i tabela wyników trafiają do
# nagrania/<Odcinek>/<Strategia>/wyniki/ (narzedzia/odcinki.py).


def main():
    # Każda strategia ma własny folder w nagrania/<Odcinek>/.
    out_dir = folder_wynikow(STRATEGY)
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    equities = {}

    strategy_module = single.load_strategy(STRATEGY)
    strategy_name = strategy_module.NAME
    timeframes = getattr(strategy_module, "TIMEFRAMES", TIMEFRAMES_TO_TEST)
    # Strategia może ograniczyć aktywa własną listą ASSETS.
    assets = getattr(strategy_module, "ASSETS", ASSETS_TO_TEST)
    if TYLKO_AKTYWA:
        assets = [a for a in assets if a in TYLKO_AKTYWA]
        if not assets:
            print(f"Pominięto: strategia nie testuje {', '.join(TYLKO_AKTYWA)}.")
            return
    print(f"Strategia: {strategy_name}")
    print(f"Interwały: {', '.join(timeframes)}")

    # Najdłuższy interwał (albo WARMUP_DAYS strategii) wyznacza
    # zapas ticków na rozgrzewkę.
    longest = max(timeframes, key=pd.Timedelta)

    for asset in assets:
        print("\n" + "=" * 60)
        print(f"{asset} | {START_DATE} – {END_DATE}")
        print("=" * 60)

        periods = _periods(START_DATE, END_DATE, CHUNK_YEARS)
        chunked = len(periods) > 1

        # Wyniki kawałków dla każdego interwału.
        capital = {timeframe: single.INITIAL_CAPITAL for timeframe in timeframes}
        parts = {timeframe: [] for timeframe in timeframes}
        errors = {}

        for start, end in periods:
            if chunked:
                print(f"\n>>> Kawałek {start} – {end}")

            # Ticki wczytujemy raz na aktywo (i kawałek),
            # a nie raz na interwał.
            try:
                print("Wczytywanie danych tickowych...")
                ticks = single.load_period_ticks(
                    asset, longest, start, end, strategy_module
                )
                ticks = ticks.sort_values("timestamp").reset_index(drop=True)
            except FileNotFoundError as error:
                print(f"POMINIĘTO {asset}: {error}")
                errors = {timeframe: error for timeframe in timeframes}
                break

            for timeframe in timeframes:
                print(f"\n--- {asset} | {timeframe} ---")

                name = (
                    f"{STRATEGY}_{asset.replace(' ', '_')}_{timeframe}"
                    f"_{start}_{end}"
                )

                try:
                    stats = single.main(
                        asset=asset,
                        timeframe=timeframe,
                        start_date=start,
                        end_date=end,
                        show=False,
                        save_path=out_dir / f"{name}.png" if SAVE_PNG else None,
                        html_path=out_dir / f"{name}.html" if SAVE_HTML else None,
                        trades_path=None,
                        print_trades=False,
                        ticks=ticks,
                        strategy=STRATEGY,
                        initial_capital=capital[timeframe],
                    )
                except (RuntimeError, ValueError) as error:
                    # Brak danych w kawałku — przechodzimy dalej.
                    print(f"POMINIĘTO {asset} {timeframe} {start} – {end}: {error}")
                    errors[timeframe] = error
                    continue

                capital[timeframe] = stats["final_capital"]
                parts[timeframe].append(
                    (
                        stats.pop("equity"),
                        stats.pop("trades_table"),
                        stats.pop("daily_bars"),
                    )
                )

            # Zwalniamy pamięć przed kolejnym kawałkiem.
            del ticks

        for timeframe in timeframes:
            if not parts[timeframe]:
                rows.append(_skipped(asset, timeframe, errors.get(timeframe)))
                continue

            name = (
                f"{STRATEGY}_{asset.replace(' ', '_')}_{timeframe}"
                f"_{START_DATE}_{END_DATE}"
            )
            equity = pd.concat(
                [part[0] for part in parts[timeframe]], ignore_index=True
            )
            trades = pd.concat(
                [part[1] for part in parts[timeframe]], ignore_index=True
            )
            if not trades.empty:
                trades.to_csv(
                    out_dir / f"{name}_transakcje.csv",
                    index=False, sep=";", decimal=",",
                )

            # Statystyki całego okresu ze sklejonych kawałków.
            stats = single.period_stats(trades, equity, single.INITIAL_CAPITAL)
            equities[(asset, timeframe)] = equity
            # Dzienna krzywa kapitału — żeby plansze przy teście jednego
            # aktywa mogły pokazać też wcześniej policzone kombinacje.
            _save_daily_equity(equity, out_dir / f"{name}_kapital.csv")

            # Jeden wykres całego okresu na świecach dziennych —
            # wykresy kawałków pokazują szczegóły.
            if chunked and SAVE_HTML:
                daily = pd.concat([part[2] for part in parts[timeframe]])
                daily = daily[~daily.index.duplicated(keep="first")]
                _save_combined_html(
                    out_dir / f"{name}_zbiorczy.html",
                    f"{asset} | {timeframe} | {START_DATE} – {END_DATE}"
                    f" | {strategy_name} | świece dzienne",
                    daily, trades, equity, stats,
                )

            rows.append(
                {
                    "asset": asset,
                    "timeframe": timeframe,
                    "status": "OK",
                    "trades": stats["trades"],
                    "win_rate_%": _pct(stats["win_rate"]),
                    "profit_factor": _round(stats["profit_factor"]),
                    "return_%": _pct(stats["return"]),
                    "cagr_%": _pct(stats["cagr"]),
                    "max_drawdown_%": _pct(stats["max_drawdown"]),
                    "avg_trade_%": _pct(stats["avg_trade"]),
                    "final_capital": round(stats["final_capital"], 2),
                    # Najdłuższa seria strat — gdzie przewinąć wykres.
                    "seria_strat": stats["loss_streak"],
                    "seria_strat_%": _pct(stats["loss_streak_return"]),
                    "seria_od": _date(stats["loss_streak_start"]),
                    "seria_do": _date(stats["loss_streak_end"]),
                    "uwagi": f"pliki: {name}.*"
                    + (f" (wykresy po {CHUNK_YEARS} lat)" if chunked else ""),
                }
            )

    # ========================================================
    # PODSUMOWANIE
    # ========================================================

    summary = pd.DataFrame(rows)

    name = f"podsumowanie_{STRATEGY}_{START_DATE}_{END_DATE}"
    table = out_dir / f"{name}.csv"

    # Test tylko części aktywów/interwałów: nowe wyniki nadpisują te same
    # kombinacje, a pozostałe zostają z poprzedniego podsumowania.
    summary = _merge_previous(summary, table, out_dir, equities)

    if "trades" in summary.columns:
        summary["trades"] = summary["trades"].astype("Int64")

    summary.to_csv(table, index=False, sep=";", decimal=",")

    # Koszty wszystkich aktywów w podsumowaniu (także tych
    # z poprzedniego testu, gdy teraz liczyło się tylko część).
    costs = "spread z danych + prowizja " + ", ".join(
        f"{asset} {COMMISSION[asset] * 100:.4g}%"
        for asset in dict.fromkeys(summary["asset"])
        if asset in COMMISSION
    ) + " za stronę + 1 tick poślizgu (przybliżone)"

    ok = summary[summary["status"] == "OK"]
    min_trades = getattr(strategy_module, "MIN_TRADES", MIN_TRADES)
    zero_text = getattr(strategy_module, "NO_TRADES_TEXT", "brak transakcji")

    if not ok.empty:
        save_summary_chart(
            out_dir / f"{name}.html",
            ok,
            title=f"{strategy_name} | {START_DATE} – {END_DATE}",
            costs=costs,
            min_trades=min_trades,
            zero_text=zero_text,
        )

    if SAVE_PLANSZE and not ok.empty:
        plansze_dir = out_dir / f"plansze_{STRATEGY}_{START_DATE}_{END_DATE}"
        # Plansza „na czym testuję”: aktywa i interwały z podsumowania.
        rynki_plansza(
            list(dict.fromkeys(summary["asset"])),
            list(dict.fromkeys(summary["timeframe"])),
            plansze_dir / "0_rynki.png",
            period_text(START_DATE, END_DATE),
        )
        save_plansze(
            plansze_dir,
            ok,
            equities,
            title=strategy_name,
            period=f"{START_DATE[:4]}–{END_DATE[:4]}",
            costs=costs,
            claim_win_rate=CLAIM_WIN_RATE,
            min_trades=min_trades,
            zero_text=zero_text,
        )

    print("\n" + "=" * 60)
    print(f"PODSUMOWANIE | {strategy_name} | {START_DATE} – {END_DATE} | {costs}")
    print("=" * 60)
    print(
        summary.drop(columns="uwagi")
        .astype(object)
        .fillna("–")
        .to_string(index=False)
    )

    if not ok.empty:
        counted, skipped = split_by_trades(ok, min_trades)
        profitable = int((counted["return_%"] > 0).sum())
        median = counted["return_%"].median()
        print(
            f"\nNa plusie po kosztach: {profitable} z {len(counted)} "
            f"kombinacji. Mediana wyniku netto: {median:.2f}%."
        )
        if not skipped.empty:
            print(
                f"Poza statystyką (< {min_trades} transakcji): "
                + ", ".join(f"{r.asset} {r.timeframe} ({r.trades})"
                            for r in skipped.itertuples())
            )

    print(f"\nWykresy i tabela zapisane w: {out_dir}")


def _save_daily_equity(equity: pd.DataFrame, path: Path) -> None:
    if equity.empty:
        return
    values = (
        equity.assign(timestamp=pd.to_datetime(equity["timestamp"]))
        .set_index("timestamp")["equity"]
        .astype(float)
        .sort_index()
    )
    # Pierwszy punkt (kapitał startowy) + zamknięcie każdego dnia.
    daily = pd.concat([values.iloc[:1], values.resample("1D").last().dropna()])
    daily = daily[~daily.index.duplicated(keep="first")]
    daily.rename("equity").rename_axis("timestamp").reset_index().to_csv(
        path, index=False, sep=";", decimal=","
    )


def _merge_previous(summary, table, out_dir, equities):
    """
    Dokleja z poprzedniego podsumowania kombinacje (aktywo, interwał),
    których nie było w tym teście. Ich krzywe kapitału czyta z *_kapital.csv.
    """
    if not table.exists():
        return summary

    old = pd.read_csv(table, sep=";", decimal=",")
    done = set(zip(summary.get("asset", []), summary.get("timeframe", [])))

    # Policzone kombinacje aktywa zastępującego (np. BTCUSDT) usuwają
    # stare wiersze aktywa zastępowanego (Bitcoin z CFD).
    if "status" in summary.columns:
        for asset, timeframe, status in zip(
            summary["asset"], summary["timeframe"], summary["status"]
        ):
            if status == "OK" and asset in ZASTEPUJE:
                done.add((ZASTEPUJE[asset], timeframe))

    keep = old[[
        (asset, timeframe) not in done
        for asset, timeframe in zip(old["asset"], old["timeframe"])
    ]]
    if keep.empty:
        return summary

    print(
        "\nZ poprzedniego podsumowania zostają: "
        + ", ".join(f"{a} {tf}" for a, tf in zip(keep["asset"], keep["timeframe"]))
    )
    for asset, timeframe in zip(keep["asset"], keep["timeframe"]):
        name = (
            f"{STRATEGY}_{str(asset).replace(' ', '_')}_{timeframe}"
            f"_{START_DATE}_{END_DATE}"
        )
        path = out_dir / f"{name}_kapital.csv"
        if path.exists():
            equities[(asset, timeframe)] = pd.read_csv(path, sep=";", decimal=",")

    merged = pd.concat([summary, keep], ignore_index=True)
    if "trades" in merged.columns:
        merged["trades"] = pd.to_numeric(merged["trades"], errors="coerce").astype("Int64")
    # Kolejność: aktywa, potem interwały. Gdy test objął wszystkie
    # aktywa podsumowania — jak w ASSETS_TO_TEST. Przy teście części
    # aktywów — jak w poprzednim podsumowaniu (aktywo zastępujące,
    # np. BTCUSDT, na miejscu zastępowanego), nowe aktywa na końcu.
    assets = list(dict.fromkeys(merged["asset"]))
    if set(assets) <= set(ASSETS_TO_TEST):
        names = list(ASSETS_TO_TEST)
    else:
        replaced_by = {old_asset: new for new, old_asset in ZASTEPUJE.items()}
        names = [
            replaced_by[a]
            if a in replaced_by and a not in assets and replaced_by[a] in assets
            else a
            for a in old["asset"]
        ]
        names = list(dict.fromkeys(names + list(ASSETS_TO_TEST)))
    order_a = {a: i for i, a in enumerate(names)}
    order_t = {t: i for i, t in enumerate(TIMEFRAMES_TO_TEST)}
    merged = merged.sort_values(
        by=["asset", "timeframe"],
        key=lambda col: col.map(order_a if col.name == "asset" else order_t).fillna(99),
        kind="stable",
    ).reset_index(drop=True)
    return merged


def _save_combined_html(path, title, daily, trades, equity, stats) -> None:
    """
    Zbiorczy wykres HTML testu w kawałkach: świece dzienne, wszystkie
    transakcje i pełna krzywa kapitału. W panelu wynik transakcji
    zamkniętych danego dnia (% kapitału przed transakcją).
    """
    result = pd.Series(np.nan, index=daily.index)

    if not trades.empty:
        before = trades["capital"] - trades["net_pnl"]
        pnl = 100 * trades["net_pnl"] / before
        day = pd.to_datetime(trades["exit_time"]).dt.normalize()
        result = pnl.groupby(day.to_numpy()).sum().reindex(daily.index)

    low = min(float(np.nanmin(result)) if result.notna().any() else -1, 0)
    high = max(float(np.nanmax(result)) if result.notna().any() else 1, 0)
    margin = 0.1 * (high - low or 1)

    signals = pd.DataFrame({"buy": False, "sell": False}, index=daily.index)
    panel = {
        "title": "Wynik dnia %",
        "lines": [],
        "points": [
            ("Zysk", result.where(result > 0), "#00D084"),
            ("Strata", result.where(result <= 0), "#FF3B30"),
        ],
        "levels": (0,),
        "range": (low - margin, high + margin),
    }

    save_interactive_chart(
        path,
        title=title,
        bars=daily,
        signals=signals,
        trades=trades,
        trend=None,
        panel=panel,
        equity=equity,
        stats=stats,
        initial_capital=single.INITIAL_CAPITAL,
        max_bars=None,
    )


def _periods(start_date: str, end_date: str, chunk_years) -> list:
    """Okres podzielony na kawałki po chunk_years lat (daty jako tekst)."""
    if not chunk_years:
        return [(start_date, end_date)]

    start = pd.Timestamp(start_date)
    end = pd.Timestamp(end_date)
    periods = []

    while start <= end:
        stop = min(
            pd.Timestamp(year=start.year + chunk_years, month=1, day=1)
            - pd.Timedelta(days=1),
            end,
        )
        periods.append((start.strftime("%Y-%m-%d"), stop.strftime("%Y-%m-%d")))
        start = stop + pd.Timedelta(days=1)

    return periods


def _skipped(asset, timeframe, error) -> dict:
    return {
        "asset": asset,
        "timeframe": timeframe,
        "status": "pominięto",
        "uwagi": str(error),
    }


def _date(value):
    return None if value is None else value.strftime("%Y-%m-%d %H:%M")


def _pct(value):
    return None if value is None else round(value * 100, 2)


def _round(value):
    return None if value is None else round(value, 2)


if __name__ == "__main__":
    import traceback

    queue = [STRATEGY] if isinstance(STRATEGY, str) else list(STRATEGY)
    failed = []
    for STRATEGY in queue:
        print(f"\n##### {STRATEGY} ({queue.index(STRATEGY) + 1}/{len(queue)}) #####")
        try:
            main()
        except Exception:
            traceback.print_exc()
            failed.append(STRATEGY)
    if len(queue) > 1:
        print(f"\nKolejka zakończona. Błędy: {', '.join(failed) or 'brak'}")
