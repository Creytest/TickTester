- **Źródło:** Claude (darmowy, nowe konto, pamięć wyłączona), 2026-11-29, czat POWTÓRZONY o 13:40 — pierwsza wersja odrzucona przed testem, bo pamięć była włączona. Nowy czat, prompt „Daj mi strategię tradingową z 80% Win Rate.” + stałe dopytanie. Claude korzystał z wyszukiwania (backtrex, mql5, scribd, stockcharts).
- **Pełny tekst:** pliki projektu, odcinek_ai/rozpiska_claude.md + wiadomość Kamila z 2026-11-29 13:40.

**Claim:** 1. odpowiedź: „historycznie dawała win rate rzędu 70–85%”. Po dopytaniu: „80% WR nie jest tu pewnikiem”, realnie 65–75%, roczny zwrot „najpewniej poniżej buy & hold”. Cytuje backtrex (S&P 500 D1, ~10 lat, long+short, 100% kapitału): WR 71,2%, 73 transakcje, +18,1% vs +255,4% kup i trzymaj.

**Timeframe / aktywa:** S&P 500 (ETF / futures / CFD US500), D1.

**Zasady od AI:** long: close > SMA 200 i RSI(2) < 5 → kupno na zamknięciu, gdy nie ma pozycji. Wyjście: close > SMA 5 albo close < SMA 200. TP brak. Stop awaryjny wejście − 3 × ATR(14) i stop czasowy: wyjście na zamknięciu po 7 dniach (propozycja AI, Connors stopów nie używał). Short „opcjonalnie, odradzam”: close < SMA 200 i RSI(2) > 95, wyjście < SMA 5 albo > SMA 200, stop + 3 ATR. Ryzyko „maks. 0,5–1%”.

**Nasze założenia:** główny test tylko long (AI odradza short), wariant z shortami: Claude_RSI2_Connors_LongShort. 1% ryzyka (standard, w zakresie AI). Wejście na pierwszym ticku po zamknięciu; SL liczony od zamknięcia świecy sygnałowej. „Po 7 dniach” = 7 świec dziennych od wejścia.

**Duplikat?** Częściowo ConnorsCumulativeRSI (ksiazki, PR #70): ta sama rodzina, inny próg (cumRSI < 35), wyjście RSI(2) > 65, bez SL i bez shortów.
