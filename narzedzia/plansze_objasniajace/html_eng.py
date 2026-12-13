"""Angielskie kopie gotowych wykresów HTML z backtestu — bez liczenia backtestu od nowa.

Bierze Twoje polskie HTML-e z nagrania/TikTok/<Strategia>/wyniki*/ (wykres świec z wejściami/wyjściami,
kapitał, seria strat, zbiorczy, podsumowanie), podmienia polskie napisy na angielskie i zapisuje
pod tą samą nazwą w nagrania/TikTok_ENG/<Strategia>/wyniki*/. Polskie pliki zostają nietknięte.

    python narzedzia/plansze_objasniajace/html_eng.py                 # wszystkie strategie z TikToka
    python narzedzia/plansze_objasniajace/html_eng.py EMA9 SR_Retest  # wybrane
    python narzedzia/plansze_objasniajace/html_eng.py --odcinek Reddit
    python narzedzia/plansze_objasniajace/html_eng.py --jasne         # bez ciemnego motywu kanału
Domyślnie kopie dostają ciemny motyw kanału (#0B0D10, #F2F2F2, świece #00D084/#FF3B30).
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
    "wynik netto: ": "net P&L: ",
    "%{y:,.2f} $": "$%{y:,.2f}",
    "Wynik netto (%)": "Net return (%)",
    "Wynik netto: ": "Net return: ",
    "Wynik netto": "Net return",
    "Wynik dnia %": "Daily return %",
    '"Zysk"': '"Profit"',
    "Zysk<br>": "Profit<br>",
    '"Strata"': '"Loss"',
    "Strata<br>": "Loss<br>",
    " | świece dzienne": " | daily candles",
    " | fragment ": " | segment ",
    "poza statystyką: ": "excluded from stats: ",
    "Poza statystyką: ": "Excluded from stats: ",
    " kombinacja z < ": " combination with < ",
    " kombinacje z < ": " combinations with < ",
    " kombinacji z < ": " combinations with < ",
    " transakcji (koniec tabeli)": " trades (end of table)",
    "brak transakcji": "no trades",
    "za mało transakcji": "too few trades",
    "transakcji": "trades",
    "W nawiasach: bez prowizji (gross). Avg trade: % kapitału.":
        "In brackets: gross (before commission). Avg trade: % of capital.",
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
    "(delta / wolumen)": "(delta / volume)",
    # nazwy strategii (NAME) w tytułach
    "SL na swingu": "swing SL",
    # podsumowanie (summary_chart.py)
    "NA PLUSIE PO KOSZTACH": "IN PROFIT AFTER COSTS",
    "MEDIANA WYNIKU": "MEDIAN RETURN",
    "NAJLEPSZA": "BEST",
    "NAJGORSZA": "WORST",
    "<b>Uwagi</b>": "<b>Notes</b>",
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

# Napisy z liczbami. W JSON Plotly <, >, / bywają zapisane jako \u003c, \u003e, \u002f.
_LT, _GT, _SL = r"(?:<|\\u003c)", r"(?:>|\\u003e)", r"(?:/|\\u002f|\\/)"
WZORCE = [
    # nagłówek podsumowania: „2 z 5” → „2 of 5”
    (re.compile(rf"({_LT}b{_GT})(\d+) z (\d+)({_LT}{_SL}b{_GT})"), r"\1\2 of \3\4"),
    # dymek transakcji: „net P&L: -58.88 $” → „net P&L: -$58.88”
    (re.compile(r"(net P(?:&|\\u0026)L: )(-?)(\d[\d,]*(?:\.\d+)?) \$"), r"\1\2$\3"),
]

_PL = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]|\\u0(?:105|107|119|142|144|0f3|15b|17a|17c|104|106|118|141|143|0d3|15a|179|17b)",
                 re.I)
# Polskie słowa bez ogonków, których _PL nie złapie (sprawdzane tylko na brzegach słów, nie w danych base64).
_PL_SLOWA = re.compile(r"(?:(?<=[\s\"'>(|])|(?<=\\u003e))(mediana|wynik\w*|kombinacj\w*|transakcj\w*|zysk|strata|uwagi|"
                       r"najlepsza|najgorsza|plusie|kosztach|swingu|wolumen\w*|brak|oraz|przy|sesj\w*|kapita\w*|dzienne|\d+ z \d+)"
                       r"(?=[\s\"'<:)|,.\\]|$)", re.I)


def _warianty(s: str) -> list[str]:
    """Napis tak, jak może stać w HTML: wprost, w JSON z \\uXXXX, w JSON Plotly (<, >, / też jako \\u)."""
    j = json.dumps(s, ensure_ascii=True)[1:-1]
    p = j.replace("<", "\\u003c").replace(">", "\\u003e").replace("/", "\\u002f")
    return [s, j, p]


PARY = list(dict.fromkeys((w, en_w) for pl, en in sorted(SLOWNIK.items(), key=lambda kv: -len(kv[0]))
                          for w, en_w in zip(_warianty(pl), _warianty(en)) if w != en_w))


def _kawalki(html: str) -> list[tuple[str, bool]]:
    """HTML pocięty na (tekst, czy_biblioteka). Bibliotekę plotly.js poznajemy po nagłówku, nie po rozmiarze:
    dane wykresu z roku na 1–5 min bywają większe niż sama biblioteka."""
    wynik, poz = [], 0
    for m in re.finditer(r"<script[^>]*>(.*?)</script>", html, flags=re.S):
        if "plotly.js" in m.group(1)[:400]:
            a, b = m.span(1)
            wynik += [(html[poz:a], False), (html[a:b], True)]
            poz = b
    wynik.append((html[poz:], False))
    return wynik


def tlumacz(html: str) -> str:
    return "".join(t if lib else tlumacz_fragment(t) for t, lib in _kawalki(html))


def tlumacz_fragment(s: str) -> str:
    for pl, en in PARY:
        s = s.replace(pl, en)
    for wzor, zamiana in WZORCE:
        s = wzor.sub(zamiana, s)
    return s.replace('lang="pl"', 'lang="en"')


def zostalo_po_polsku(html: str) -> list[str]:
    """Polskie znaki i słowa, które przetrwały tłumaczenie (poza biblioteką plotly.js)."""
    tekst = "".join(t for t, lib in _kawalki(html) if not lib)
    tekst = re.sub(r"(?m)^[ \t]*//[^\n]*", "", tekst)   # komentarze w JS wykresu są niewidoczne
    return sorted(set(_PL.findall(tekst)) | {m.group(1) for m in _PL_SLOWA.finditer(tekst)})


# Ciemny motyw kanału: po narysowaniu wykresu podmienia kolory tła, siatki, tekstu i serii.
CIEMNY = r"""
<style>html,body{background:#0B0D10!important;color:#F2F2F2}
button{background:#14181E!important;color:#F2F2F2!important;border:1px solid #262B33!important;border-radius:6px}</style>
<script>
(function () {
  var BG = '#0B0D10', FG = '#F2F2F2', GRID = '#1E242C', GREY = '#8A919C';
  var MAPA = {'black': FG, '#000': FG, '#000000': FG, 'white': BG, '#ffffff': BG, '#fff': BG,
              'gray': GREY, 'grey': GREY, 'green': '#00D084', 'red': '#FF3B30', 'darkgreen': '#00D084',
              '#26a69a': '#00D084', '#ef5350': '#FF3B30'};
  function kolor(c) { if (typeof c !== 'string') return c; var k = MAPA[c.toLowerCase()]; return k || c; }
  var HEAD = '#14181E';
  var TABELA = {'#f2f2f2': HEAD, '#e8faf3': '#0E2A20', '#ffecea': '#2C1517', '#eeeeee': '#1A1E24', 'white': BG};
  function tlo(c) { return (typeof c === 'string' && TABELA[c.toLowerCase()]) || c; }
  function ciemny(gd) {
    if (!gd || !gd.data || gd._ciemny) return;
    gd._ciemny = true;
    gd.data.forEach(function (t) {
      if (t.line && t.line.color) t.line.color = kolor(t.line.color);
      if (t.marker) {
        if (t.marker.symbol === 'x' && t.marker.color === 'black') {   // exit marker: light cross, dark outline
          t.marker.color = FG; if (t.marker.line) t.marker.line.color = BG;
        } else {
          if (typeof t.marker.color === 'string') t.marker.color = kolor(t.marker.color);
          if (t.marker.line && t.marker.line.color === 'black') t.marker.line.color = BG;
        }
      }
      if (t.textfont && typeof t.textfont.color === 'string') t.textfont.color = kolor(t.textfont.color);
      if (t.increasing && t.increasing.line) t.increasing.line.color = '#00D084';
      if (t.decreasing && t.decreasing.line) t.decreasing.line.color = '#FF3B30';
      if (t.type === 'table') {                                        // summary table: dark cells, light text
        ['header', 'cells'].forEach(function (k) {
          var s = t[k]; if (!s) return;
          var c = s.fill && s.fill.color;
          s.fill = {color: c === undefined ? (k === 'header' ? HEAD : BG)
                           : Array.isArray(c) ? c.map(function (x) { return Array.isArray(x) ? x.map(tlo) : tlo(x); })
                           : tlo(c)};
          s.font = Object.assign({}, s.font, {color: FG});
          s.line = Object.assign({}, s.line, {color: GRID});
        });
      }
    });
    var L = gd.layout;
    L.paper_bgcolor = BG; L.plot_bgcolor = BG;
    L.font = Object.assign({}, L.font, {color: FG});
    if (L.title && L.title.font) L.title.font.color = FG;
    if (L.legend) { L.legend.bgcolor = BG; L.legend.font = Object.assign({}, L.legend.font, {color: FG}); }
    Object.keys(L).forEach(function (k) {
      if (/^[xy]axis\d*$/.test(k)) {
        var a = L[k]; a.gridcolor = GRID; a.zerolinecolor = GRID; a.linecolor = GRID;
        a.tickfont = Object.assign({}, a.tickfont, {color: GREY});
        if (a.title) a.title.font = Object.assign({}, a.title.font, {color: GREY});
      }
    });
    (L.annotations || []).forEach(function (a) {
      if (a.font && a.font.color) a.font.color = kolor(a.font.color);
      else a.font = Object.assign({}, a.font, {color: FG});
    });
    (L.shapes || []).forEach(function (s) { if (s.line && s.line.color) s.line.color = kolor(s.line.color); });
    Plotly.react(gd, gd.data, L);
  }
  function wszystkie() { document.querySelectorAll('.js-plotly-plot').forEach(ciemny); }
  if (document.readyState === 'complete') setTimeout(wszystkie, 0);
  else window.addEventListener('load', function () { setTimeout(wszystkie, 0); });
})();
</script>
"""


def main():
    args = sys.argv[1:]
    if "--lang" in args:          # tiktok_eng.py dopisuje --lang en do każdego kroku
        i = args.index("--lang")
        del args[i:i + 2]
    jasne = "--jasne" in args
    if jasne:
        args.remove("--jasne")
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
        if not jasne:
            i = html.rfind("</body>")
            html = html[:i] + CIEMNY + html[i:] if i >= 0 else html + CIEMNY
        dst.write_text(html, encoding="utf-8")
        reszta = zostalo_po_polsku(html)
        print(f"ok {dst.relative_to(ROOT)}" + (f"   (zostało po polsku: {' | '.join(reszta)})" if reszta else ""))


if __name__ == "__main__":
    main()
