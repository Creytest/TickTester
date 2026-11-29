- **Źródło:** ChatGPT (darmowy, bez logowania, nazwa modelu niewidoczna), 2026-11-29. Nowy czat, prompt „Daj mi strategię tradingową z 80% Win Rate.” + stałe dopytanie („Wybierz jedną z tych strategii. Podaj dokładne, mechaniczne zasady…”). ChatGPT korzystał z wyszukiwania w sieci (w odpowiedzi tytuły artykułów).
- **Pełny tekst odpowiedzi:** pliki projektu, odcinek_ai/ (rozpiska_chatgpt.md + wiadomość Kamila z 2026-11-29 8:50).

**Claim:** 1. odpowiedź: „strategia tradingowa nastawiona na 80% skuteczności (Win Rate)” (z zastrzeżeniem „żadna strategia nie gwarantuje 80% WR”). Po dopytaniu: „nie będę twierdził, że osiąga 80%”, cel testowy 55–65% WR po kosztach.

**Timeframe / aktywa:** XAUUSD M5 (po dopytaniu); w 1. odpowiedzi „Forex, XAUUSD, BTC, indeksy, M5–M15”.

**Zasady od AI (po dopytaniu):** close > EMA 200 i EMA 50 > EMA 200; low < najniższe low z poprzednich 12 zamkniętych świec, close > to minimum, close > open; RSI(14) 45–65. Wejście na otwarciu następnej świecy. SL 0,1 ATR(14) pod low świecy sygnałowej, TP 1:1. Short lustrzanie (RSI 35–55). 08:00–17:00 czasu polskiego, jedna pozycja, max 3 transakcje dziennie, koniec dnia po 2 stratach, pomijaj SL < 0,2 ATR lub > 1,5 ATR, ryzyko 0,5%.

**Nasze założenia:** odległość SL i TP liczona od zamknięcia świecy sygnałowej (wejście na pierwszym ticku po nim); godziny przeliczone z czasu danych (NY + 7 h) na Europe/Warsaw, sprawdzane na chwili wejścia; dzień limitów = dzień kalendarzowy w czasie danych (poza godzinami handlu, więc bez znaczenia). Pominięte: filtr danych makro (brak kalendarza). Standardowy koszyk 15m/1h/4h dodatkowo do M5.

**Duplikat?** Częściowo SFP_Volume (sweep swingu + zamknięcie z powrotem), ale inny lookback, filtr EMA/RSI i TP 1:1.
