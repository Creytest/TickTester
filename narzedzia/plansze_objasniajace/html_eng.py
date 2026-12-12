"""Angielskie kopie gotowych wykresów HTML z backtestu — bez liczenia backtestu od nowa.

Bierze Twoje polskie HTML-e z nagrania/TikTok/<Strategia>/wyniki*/ (wykres świec z wejściami/wyjściami,
kapitał, seria strat, zbiorczy, podsumowanie), podmienia polskie napisy na angielskie i zapisuje
pod tą samą nazwą w nagrania/TikTok_ENG/<Strategia>/wyniki*/. Polskie pliki zostają nietknięte.

    python narzedzia/plansze_objasniajace/html_eng.py                 # wszystkie strategie z TikToka
    python narzedzia/plansze_objasniajace/html_eng.py EMA9 SR_Retest  # wybrane
    python narzedzia/plansze_objasniajace/html_eng.py --odcinek Reddit
Polskie znaki, które zostały w pliku po zamianie, skrypt wypisuje (do dopisania w SLOWNIK).
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

# Dłuższe frazy idą pierwsze (sortowanie niżej), więc „Kapitał początkowy” nie rozpadnie się na „Kapitał”.
SLOWNIK = {
    # interactive_chart.py / plot_tick_backtest_xauusd.py
    "Kapitał ($)": "Equity ($)",
    "Kapitał początkowy": "Starting capital",
    "Kapitał końcowy": "Final capital",
    "Kapitał": "Equity",
    "Cena Bid": "Bid price",
    '"Cena"': '"Price"',
    "Seria strat": "Losing streak",
    "Najdłuższa seria strat: ": "Longest losing streak: ",
    " z rzędu (": " in a row (",
    "kliknij, żeby przybliżyć": "click to zoom in",
    "Sygnał long": "Long signal",
    "Sygnał short": "Short signal",
    "Wejście long": "Long entry",
    "Wejście short": "Short entry",
    "Wyjście": "Exit",
    "wejście ": "entry ",
    "wyjście ": "exit ",
    "wynik netto: ": "net result: ",
    "Wynik netto (%)": "Net result (%)",
    "Wynik netto: ": "Net result: ",
    "Wynik netto": "Net result",
    "Wynik dnia %": "Daily result %",
    "poza statystyką: ": "excluded from stats: ",
    "brak transakcji": "no trades",
    "za mało transakcji": "too few trades",
    "transakcji": "trades",
    "W nawiasach: bez prowizji (gross). Avg trade: % kapitału.":
        "In brackets: without commission (gross). Avg trade: % of capital.",
    "Podpisy linii": "Line labels",
    "Pokaż wyniki": "Show results",
    "Schowaj wyniki": "Hide results",
    '"Linie"': '"Lines"',
    '"Strefy"': '"Zones"',
    '"Data"': '"Date"',
    # wskaźniki strategii z TikToka (indicators())
    "Różnica EMA %": "EMA difference %",
    "Różnica %": "Difference %",
    "Opór": "Resistance",
    "Wsparcie": "Support",
    "Wybicie oporu": "Resistance breakout",
    "Wybicie wsparcia": "Support breakdown",
    "Dotknięcie oporu": "Resistance touch",
    "Dotknięcie wsparcia": "Support touch",
    "Szczyt": "High",
    "Dołek": "Low",
    "SFP long (sygnał)": "SFP long (signal)",
    "SFP short (sygnał)": "SFP short (signal)",
    "SFP long (zła świeca)": "SFP long (wrong candle)",
    "SFP short (zła świeca)": "SFP short (wrong candle)",
    "BSL (płynność nad szczytem)": "BSL (liquidity above the high)",
    "SSL (płynność pod dołkiem)": "SSL (liquidity below the low)",
    # podsumowanie (summary_chart.py)
    "Aktywo": "Asset",
    "Interwał": "Timeframe",
    "Transakcje": "Trades",
    "Koszty: ": "Costs: ",
    "spread z danych + prowizja ": "spread from data + commission ",
    " za stronę + 1 tick poślizgu (przybliżone)": " per side + 1 tick of slippage (approximate)",
    "po kosztach": "after costs",
    "na plusie": "in profit",
    "mediana": "median",
}

_PL = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]|\\u0(?:105|107|119|142|144|0f3|15b|17a|17c|104|106|118|141|143|0d3|15a|179|17b)",
                 re.I)


def _warianty(s: str) -> list[str]:
    """Napis tak, jak może stać w HTML: wprost, w JSON z \\uXXXX, w JSON Plotly (<, >, / też jako \\u)."""
    j = json.dumps(s, ensure_ascii=True)[1:-1]
    p = j.replace("<", "\\u003c").replace(">", "\\u003e").replace("/", "\\u002f")
    return [s, j, p]


PARY = list(dict.fromkeys((w, en_w) for pl, en in sorted(SLOWNIK.items(), key=lambda kv: -len(kv[0]))
                          for w, en_w in zip(_warianty(pl), _warianty(en)) if w != en_w))


def tlumacz(html: str) -> str:
    # Biblioteki plotly.js (największy <script>) nie ruszamy — tłumaczymy tylko resztę.
    skrypty = list(re.finditer(r"<script[^>]*>(.*?)</script>", html, flags=re.S))
    lib = max(skrypty, key=lambda m: len(m.group(1)), default=None)
    if lib and len(lib.group(1)) > 500_000:
        a, b = lib.span(1)
        return tlumacz_fragment(html[:a]) + html[a:b] + tlumacz_fragment(html[b:])
    return tlumacz_fragment(html)


def tlumacz_fragment(s: str) -> str:
    for pl, en in PARY:
        s = s.replace(pl, en)
    return s.replace('lang="pl"', 'lang="en"')


def main():
    args = sys.argv[1:]
    if "--lang" in args:          # tiktok_eng.py dopisuje --lang en do każdego kroku
        i = args.index("--lang")
        del args[i:i + 2]
    odcinek = "TikTok"
    if "--odcinek" in args:
        i = args.index("--odcinek")
        odcinek = args[i + 1]
        del args[i:i + 2]
    src_root = ROOT / "nagrania" / odcinek
    pliki = sorted(p for p in src_root.glob("*/wyniki*/**/*.html") if not args or p.relative_to(src_root).parts[0] in args)
    if not pliki:
        sys.exit(f"Brak HTML-i w {src_root}/<Strategia>/wyniki*/ — odpal u siebie, gdzie są wyniki.")
    for src in pliki:
        dst = ROOT / "nagrania" / f"{odcinek}_ENG" / src.relative_to(src_root)
        dst.parent.mkdir(parents=True, exist_ok=True)
        html = tlumacz(src.read_text(encoding="utf-8"))
        dst.write_text(html, encoding="utf-8")
        reszta = sorted(set(m.group(0) for m in _PL.finditer(re.sub(r"<script[^>]*>.{500000,}?</script>", "", html,
                                                                      flags=re.S))))
        print(f"ok {dst.relative_to(ROOT)}" + (f"   (zostały polskie znaki: {' '.join(reszta)})" if reszta else ""))


if __name__ == "__main__":
    main()
