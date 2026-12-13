"""Słownik PL → EN dla plansz i animacji (używa go jezyk.py przy --lang en).

DOKLADNE — cały napis (bez spacji na brzegach) → tłumaczenie. Liczby w kluczach po polsku (0,25), w tłumaczeniu po angielsku.
WZORCE   — (regex na CAŁY napis, zamiana) dla napisów z liczbami; regex dostaje napis już z angielskim zapisem liczb.
FRAGMENTY — (regex, zamiana) podmieniane wewnątrz dłuższych napisów (podtytuły, okresy), gdy nic wyżej nie pasuje.
Brakujące napisy lądują w nagrania/_brak_tlumaczen.txt — wystarczy je tu dopisać.
"""


def _l(n, one, many):
    return one if str(n) in ("1", "1.0") else many


DOKLADNE = {
    # ───────── plansze zasad 1-2-3 (tiktok_plansze.py) ─────────
    "1% kapitału ryzyka do SL": "1% of capital at risk to the SL",
    "1. CHMURA EMA 30 / 74": "1. EMA 30 / 74 CLOUD",
    "1. EMA 9 I VWAP": "1. EMA 9 AND VWAP",
    "1. EMA 9": "1. EMA 9",
    "1. FILTR TRENDU ROŚNIE": "1. TREND FILTER RISING",
    "1. OPÓR Z KNOTÓW": "1. RESISTANCE FROM WICKS",
    "1. OPÓR": "1. RESISTANCE",
    "1. POWRÓT SPOD 20 = KUPNO": "1. BACK ABOVE 20 = BUY",
    "1. SWEEP DOŁKA (SSL)": "1. LOW SWEEP (SSL)",
    "1. ŚWIECE WOLUMENOWE": "1. VOLUME CANDLES",
    "2. %K PRZECINA %D POD 20 = LONG": "2. %K CROSSES %D BELOW 20 = LONG",
    "2. EMA 9 POD VWAP = SHORT": "2. EMA 9 BELOW VWAP = SHORT",
    "2. POWRÓT ZNAD 80 = SPRZEDAŻ": "2. BACK BELOW 80 = SELL",
    "2. PRZECIĘCIE W GÓRĘ = LONG": "2. CROSS UP = LONG",
    "2. SFP + PRZEWAGA SPRZEDAŻY": "2. SFP + SELLING PRESSURE",
    "2. WYBICIE I RETEST = LONG": "2. BREAKOUT AND RETEST = LONG",
    "2. ZAMKNIĘCIE NAD EMA 9 = LONG": "2. CLOSE ABOVE EMA 9 = LONG",
    "2. ZAMKNIĘCIE NAD LUKĄ = LONG": "2. CLOSE ABOVE THE GAP = LONG",
    "2. ZIELONE B = LONG": "2. GREEN B = LONG",
    "3. EMA 9 NAD VWAP = WYJŚCIE": "3. EMA 9 ABOVE VWAP = EXIT",
    "3. PRZEBICIE W DÓŁ = ODWRÓCENIE": "3. CROSS DOWN = REVERSE",
    "3. SL I TP: NASZE ZAŁOŻENIE": "3. SL AND TP: OUR ASSUMPTION",
    "3. SL NA DOŁKU, ODWRÓCENIE": "3. SL AT THE LOW, REVERSE",
    "3. SL NA HIGH, TP 2:1": "3. SL AT THE HIGH, TP 2:1",
    "3. SL NA LOW ŚWIECY, TP 2:1": "3. SL AT CANDLE LOW, TP 2:1",
    "3. SL POD ŚWIECĄ, TP 2:1": "3. SL BELOW THE CANDLE, TP 2:1",
    "3. SL ZA ŚWIECĄ, TP DWA RAZY DALEJ": "3. SL BEYOND THE CANDLE, TP 2:1",
    "3. WYJŚCIE NA TRAILING STOPIE": "3. EXIT ON TRAILING STOP",
    "Autor nie podał wyjścia.\nSL za świecą retestu, TP 2:1.":
        "The author gave no exit.\nSL beyond the retest candle, TP 2:1.",
    "Cena pod średnią = przewaga sprzedających.\nClaim: „Never trade against 9 EMA”":
        "Price below the average = sellers in control.\nClaim: “Never trade against 9 EMA”",
    "Cena wybija dołek i wraca nad niego.\nPrzez 30 świec szukamy tylko longów.":
        "Price breaks the low and comes back above it.\nFor 30 candles we look for longs only.",
    "EMA 30 pod EMA 74 = czerwona chmura.\nSL = najniższy dołek od poprzedniego sygnału":
        "EMA 30 below EMA 74 = red cloud.\nSL = lowest low since the previous signal",
    "EMA 9 przecina VWAP od góry.\nLongów w tej strategii nie ma.":
        "EMA 9 crosses below VWAP.\nThis strategy has no longs.",
    "FVG: luka między knotem 1. i 3. świecy.\nLuka wypełniona wcześniej się nie liczy.":
        "FVG: gap between the wicks of candles 1 and 3.\nA gap filled earlier does not count.",
    "Knot nad szczytem, zamknięcie pod nim (SFP)\ni przewaga sprzedaży = short. Long lustrzanie.":
        "Wick above the high, close below it (SFP)\n+ selling pressure = short. Long: the opposite.",
    "Kolor wypełnienia = przewaga kupna lub sprzedaży,\nwysokość wypełnienia = siła tej przewagi":
        "Fill color = buying or selling pressure,\nfill height = strength of that pressure",
    "Linia Market Structure Trailing Stop idzie za ceną.\nZamknięcie pod nią = wyjście. Brak TP.":
        "The Market Structure Trailing Stop follows price.\nClose below it = exit. No TP.",
    "Long zamknięty, od razu short.\nBrak SL i TP, pozycja = 100% kapitału.":
        "Long closed, short opened right away.\nNo SL or TP, position = 100% of capital.",
    "Min. 2 knoty w ostatnich 20 świecach na tym samym\npoziomie (do 0,25 ATR), z odbiciem pomiędzy":
        "At least 2 wicks in the last 20 candles at the same\nlevel (within 0.25 ATR), with a pullback between",
    "Najpóźniej na końcu sesji.\nBez stop lossa. Pozycja = 100% kapitału.":
        "No later than the end of the session.\nNo stop loss. Position = 100% of capital.",
    "Przy otwartej pozycji\nnowe sygnały są ignorowane.": "While a position is open,\nnew signals are ignored.",
    "RSI 6 rośnie nad 80 i wraca pod 80.\nSprzedajemy na zamknięciu tej świecy.":
        "RSI 6 rises above 80, then falls back below it.\nWe sell at the close of that candle.",
    "RSI 6 spada pod 20 i wraca nad 20.\nKupujemy na zamknięciu tej świecy.":
        "RSI 6 falls below 20, then rises back above it.\nWe buy at the close of that candle.",
    "SL na najniższym dołku. Brak TP.\nPrzeciwny trójkąt zamyka longa i otwiera shorta":
        "SL at the lowest low. No TP.\nThe opposite triangle flips long to short",
    "SL pod low świecy wejścia.\nTP = 2 × ryzyko od zamknięcia.":
        "SL below the entry candle's low.\nTP = 2 × risk from the close.",
    "SL pod świecą sygnałową (przy sprzedaży nad nią).\nTake profit dwa razy dalej niż SL.":
        "SL below the signal candle (above it for a sell).\nTake profit twice as far as the SL.",
    "SL przy wejściu": "SL at entry",
    "Short odwrotnie: filtr spada,\n%K przecina %D w dół nad 80.":
        "Short is the opposite: filter falling,\n%K crosses below %D above 80.",
    "Stochastic 7,3,3": "Stochastic 7,3,3",
    "Two-Pole Trend Filter (34) wyżej niż\n2 świece temu: szukamy tylko longów":
        "Two-Pole Trend Filter (34) higher than\n2 candles ago: we look for longs only",
    "VWAP resetuje się co sesję\n(17:00 czasu Nowego Jorku).": "VWAP resets every session\n(5 PM New York time).",
    "Wskaźnik S/R Breaks rysuje poziom\nna ostatnim szczycie": "The S/R Breaks indicator draws a level\nat the last high",
    "Wyjście tylko na SL albo TP.\nNowe sygnały w trakcie pozycji są ignorowane.":
        "Exit only at SL or TP.\nNew signals during a trade are ignored.",
    "Zamknięcie nad oporem przy wysokim wolumenie.\nShort: czerwone B przy wybiciu wsparcia":
        "Close above resistance on high volume.\nShort: red B on a support breakdown",
    "Zamknięcie nad oporem, knot wraca do poziomu\nw ciągu 5 świec. Short lustrzanie.":
        "Close above resistance, then a wick retests it\nwithin 5 candles. Short: the opposite.",
    "Zamknięcie świecy przebija EMA 9 w górę.\nShort: przebicie w dół.":
        "Candle closes above EMA 9.\nShort: close below it.",
    "Zielony trójkąt: EMA 30 przecina EMA 74.\nShort: czerwony trójkąt, przecięcie w dół":
        "Green triangle: EMA 30 crosses above EMA 74.\nShort: red triangle, cross below",
    "dołek": "low",
    "kupno": "buy",
    "najniższy dołek": "lowest low",
    "najwyższy szczyt": "highest high",
    "opór": "resistance",
    "sprzedaż": "sell",
    "szczyt": "high",
    "szczyt: 5 świec przed nim\ni 1 świeca po nim niżej": "high: the 5 candles before\nand 1 after are lower",
    "wejście": "entry",
    "wybicie": "breakout",
    "wyjście": "exit",
    "zamknij long\n+ short": "close long\n+ open short",
    # ───────── plansza Stochastic, reset VWAP ─────────
    "Ostatnie 10 świec": "Last 10 candles",
    "Zamknięcie przy dołku": "Close near the low",
    "Zamknięcie przy szczycie": "Close near the high",
    "VWAP RESETUJE SIĘ CO SESJĘ": "VWAP RESETS EVERY SESSION",
    "nowa sesja · 17:00 NY": "new session · 5 PM NY",
    # ───────── plansza rynków ─────────
    "NA CZYM TESTUJĘ": "TESTED ON",
    "INTERWAŁ": "TIMEFRAME",
    "Złoto": "Gold",
    "Euro / dolar": "Euro / dollar",
    "Ropa Brent": "Brent crude",
    "kryptowaluta": "crypto",
    "surowiec": "commodity",
    "indeks akcji": "stock index",
    "akcje, klasa A": "stock, class A",
    # ───────── plansze wyników (narzedzia/plansze.py) ─────────
    "Zmiana kapitału": "Equity change",
    "mediana\nWin Rate": "median\nWin Rate",
    "mediana\nProfit Factor": "median\nProfit Factor",
    "kombinacji na plusie\npo kosztach": "combinations in profit\nafter costs",
    "Aktywo": "Asset",
    "Interwał": "Timeframe",
    "Wynik netto": "Net return",
    "Transakcje": "Trades",
    "Poza statystyką (X/N na plusie i mediany):": "Excluded from stats (X/N in profit and medians):",
    "brak transakcji": "no trades",
    "brak nowych ATH": "no new ATH",
    # ───────── zakończenie i wnioski ─────────
    "9 STRATEGII Z TIKTOKA": "9 STRATEGIES FROM TIKTOK",
    "kombinacji na plusie po kosztach": "combinations in profit after costs",
    "PODSUMOWANIE": "SUMMARY",
    "Strategia": "Strategy",
    "Na plusie": "In profit",
    "5 rynków  |  2021–2025  |  po kosztach  |  Win Rate i Profit Factor: mediany":
        "5 markets  |  2021–2025  |  after costs  |  Win Rate and Profit Factor: medians",
    "OBIECANY WIN RATE KONTRA WYNIK": "PROMISED WIN RATE VS RESULT",
    "obietnica autora": "author's promise",
    "mediana w teście": "backtest median",
    "NASTĘPNY ODCINEK": "NEXT EPISODE",
    "CZY TREND ISTNIEJE?": "DO TRENDS EXIST?",
    "NAJDŁUŻSZA SERIA STRAT": "LONGEST LOSING STREAK",
    "stratnych pozycji z rzędu": "losing trades in a row",
    "stratne pozycje z rzędu": "losing trades in a row",
    "stratna pozycja z rzędu": "losing trade in a row",
    "PRZED KOSZTAMI I PO KOSZTACH": "BEFORE AND AFTER COSTS",
    "przed kosztami": "before costs",
    "po kosztach": "after costs",
    "na plusie": "in profit",
    "ZANIM UWIERZYSZ W 90%": "BEFORE YOU TRUST A 90% WIN RATE",
    "Liczba transakcji": "Number of trades",
    "Koszty": "Costs",
    "ZRÓB WŁASNY BACKTEST": "RUN YOUR OWN BACKTEST",
    "albo podeślij mi strategię": "or send me the strategy",
    "W PRZYGOTOWANIU": "COMING SOON",
    "TO MÓJ PIERWSZY ODCINEK": "THIS IS MY FIRST EPISODE",
    "Konstruktywna krytyka mile widziana": "Constructive criticism welcome",
    "Źle odwzorowana strategia? Napisz w komentarzu.": "Did I get a strategy wrong? Tell me in the comments.",
    "Chętnie ją poprawię albo dopracuję razem z Tobą.": "I'll gladly fix it or refine it together with you.",
    "NASTĘPNE: POJEDYNCZE WSKAŹNIKI": "NEXT: INDIVIDUAL INDICATORS",
    "Jaki wskaźnik sprawdzić? Napisz w komentarzu.": "Which indicator should I test? Tell me in the comments.",
}


WZORCE = [
    (r"(\d+) (?:rynków|rynki|rynek)  ×  (\d+) (?:interwałów|interwały|interwał)  =  (\d+) (?:testów|testy|test)",
     lambda m: f"{m[1]} {_l(m[1], 'market', 'markets')}  ×  {m[2]} {_l(m[2], 'timeframe', 'timeframes')}"
               f"  =  {m[3]} {_l(m[3], 'test', 'tests')}"),
    (r"SESJA (\d+)", r"SESSION \1"),
    (r"(\d+) (?:dzień|dni)", lambda m: f"{m[1]} {_l(m[1], 'day', 'days')}"),
    (r"([\d,]+) transakcj(?:i|e|a)", lambda m: f"{m[1]} {_l(m[1], 'trade', 'trades')}"),
    (r"mediana (\S+)", r"median \1"),
    (r"mediana Win Rate\nobiecane: (\S+)", r"median Win Rate\npromised: \1"),
    (r"za mało transakcji \(< (\d+)\)", r"too few trades (< \1)"),
    (r"([−-]?)([\d,.]+) USD", r"\1$\2"),
]

_MIESIACE = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września",
             "października", "listopada", "grudnia"]
_MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
           "November", "December"]

FRAGMENTY = [
    (r"(\d+) pełn(?:e|ych) lat: od początku (\d{4}) do końca (\d{4}) roku",
     r"\1 full years: from the start of \2 to the end of \3"),
    (r"Cały rok (\d{4})", r"Full year \1"),
    (r"\bOd (\d+) (\w+) (\d{4}) do (\d+) (\w+) (\d{4})",
     lambda m: f"From {_MONTHS[_MIESIACE.index(m[2])]} {m[1]}, {m[3]} to {_MONTHS[_MIESIACE.index(m[5])]} {m[4]}, {m[6]}"),
    (r"(\d+) (?:aktywów|aktywa|aktywo)", lambda m: f"{m[1]} {_l(m[1], 'asset', 'assets')}"),
    (r"(\d+) (?:rynków|rynki|rynek)", lambda m: f"{m[1]} {_l(m[1], 'market', 'markets')}"),
    (r"(\d+) (?:interwałów|interwały|interwał)", lambda m: f"{m[1]} {_l(m[1], 'timeframe', 'timeframes')}"),
    (r"(\d+) (?:kombinacji|kombinacje|kombinacja)", lambda m: f"{m[1]} {_l(m[1], 'combination', 'combinations')}"),
    (r"po kosztach", "after costs"),
    (r"SL na swingu", "swing SL"),      # nazwa strategii Cloud MA (NAME) w tytułach plansz wyników
    (r"SL NA SWINGU", "SWING SL"),
    (r"Poza statystyką: ", "Excluded from stats: "),
    (r" z < (\d+) transakcji \(koniec tabeli\)", r" with < \1 trades (end of table)"),
    (r"spread z danych \+ prowizja ", "spread from data + commission "),
    (r" za stronę \+ 1 tick poślizgu \(przybliżone\)", " per side + 1 tick of slippage (approximate)"),
    (r"^Koszty: ", "Costs: "),
    (r"([\d,]+) transakcj(?:i|e|a)\b", lambda m: f"{m[1]} {_l(m[1], 'trade', 'trades')}"),
    (r"([−-]?)\b([\d,.]+) USD", r"\1$\2"),
]
