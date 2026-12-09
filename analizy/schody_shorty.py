"""Rozpiska do odcinka „Czy trend istnieje?”: na których rynkach są schody i co to robi z longami i shortami.

Schody = długoterminowy dryf ceny. Z badania wynika, że trend nie przewiduje ruchu, ale wyścig TP = SL
częściej wygrywa strona, w którą jadą schody. Ten skrypt bierze wyniki z event_study_trend.py --szeroki
i dla każdego rynku liczy:
  - longi i shorty z trendu: % wyścigów TP = SL wygranych po potwierdzeniu trendu wzrostowego (long)
    i spadkowego (short), trend średni, średnio z 4 definicji (Murphy A-B-C, 4 tygodnie, SMA 200,
    rok temu), ważone liczbą zdarzeń,
  - schody: zmiana ceny w okresie badania (ten sam okres co w summary.csv), średnio rocznie
    i „siła schodów” t = średni dzienny zwrot / błąd średniej (wzrost względem szumu),
  - klasę rynku: schody w górę (t ≥ 2), schody w dół (t ≤ −2), bez wyraźnych schodów (pomiędzy).
Tylko z przeszłości: schody z ostatnich dekad nie gwarantują, że będą dalej.

Uruchomienie (po event_study_trend.py --szeroki: pliki z Yahoo są już na dysku):
    python analizy/schody_shorty.py
    python analizy/schody_shorty.py --sztuczne     # test na wymyślonych danych, bez plików
Wyniki: nagrania/Trend/schody_shorty/ (z --sztuczne: podfolder sztuczne/)
    schody_shorty.csv               tabela rynek po rynku (też wyniki samej reguły z książki)
    rozpiska_schody_shorty.pdf      rozpiska A4 do pobrania (link w opisie)
    rozpiska_schody_shorty.png      to samo jako obraz
    plansza_schody_grupy.png        1920×1080: trzy grupy rynków, longi i shorty
    wykres_schody_shorty.png        1920×1080: siła schodów kontra wynik shortów, rynek po rynku
Ponowne uruchomienie nadpisuje pliki pod tymi samymi nazwami.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from analizy import event_study_trend as ets  # noqa: E402

TREND = ROOT / "nagrania" / "Trend"
SUMMARY_SZ = TREND / "wyniki_event_study_szeroki" / "summary.csv"
OUT = TREND / "schody_shorty"
DEFINICJE = ["murphy", "donchian", "sma", "momentum"]
STOPIEN = ets.MAIN_DEGREE
PROG_T = 2.0          # |t| ≥ 2: wzrost (spadek) wyraźnie większy niż szum

for f in (ROOT / "narzedzia" / "plansze_objasniajace" / "fonts").glob("*.[ot]tf"):
    font_manager.fontManager.addfont(str(f))
BG, FG, GREEN, RED = "#0B0D10", "#F2F2F2", "#00D084", "#FF3B30"
GREY, DIM, PANEL, YELLOW = "#6B7280", "#3A3F47", "#14181E", "#F5C542"
plt.rcParams["font.family"] = ["Inter", "DejaVu Sans"]
TITLE_FONT = "Anton" if any(f.name == "Anton" for f in font_manager.fontManager.ttflist) else "DejaVu Sans"

KLASY = [  # klucz, podpis, kolor
    ("gora", "SCHODY W GÓRĘ", GREEN),
    ("brak", "BEZ WYRAŹNYCH SCHODÓW", GREY),
    ("dol", "SCHODY W DÓŁ", RED),
]
SYMBOL = {n: s for g in ets.SZEROKI.values() for n, s in g.items()}
GRUPA = {n: g for g, rynki in ets.SZEROKI.items() for n in rynki}


def pl(x: float, d: int = 0) -> str:
    s = f"{abs(x):.{d}f}".replace(".", ",")
    return ("−" if x < 0 and s.strip("0,") else "") + s


def znak(x: float, d: int = 1) -> str:
    return ("+" if x >= 0 else "") + pl(x, d)


# ============================================================
# DANE
# ============================================================

def longi_shorty(df: pd.DataFrame, definicje=DEFINICJE) -> pd.DataFrame:
    """% wygranych longów i shortów na rynek, ważone liczbą zdarzeń z podanych definicji."""
    d = df[(df["stopien"] == STOPIEN) & df["definicja"].isin(definicje)
           & ~df["rynek"].isin(ets.pooled_names())].copy()
    d["wl"] = d["wygrane_w_gore_pct"] * d["zdarzenia_w_gore"] / 100
    d["ws"] = d["wygrane_w_dol_pct"] * d["zdarzenia_w_dol"] / 100
    g = d.groupby("rynek").agg(wl=("wl", "sum"), nl=("zdarzenia_w_gore", "sum"),
                               ws=("ws", "sum"), ns=("zdarzenia_w_dol", "sum"),
                               start=("start", "first"), koniec=("koniec", "first"))
    g["longi_pct"] = 100 * g["wl"] / g["nl"]
    g["shorty_pct"] = 100 * g["ws"] / g["ns"]
    return g


def schody(close: pd.Series) -> dict:
    """Dryf w okresie: zmiana ceny, średnio rocznie (geometrycznie) i t średniego dziennego zwrotu."""
    close = close[close > 0].dropna()
    r = np.diff(np.log(close.to_numpy(dtype=float)))
    lata = (close.index[-1] - close.index[0]).days / 365.25
    t = r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))
    return {"zmiana_pct": 100 * (close.iloc[-1] / close.iloc[0] - 1),
            "rocznie_pct": 100 * ((close.iloc[-1] / close.iloc[0]) ** (1 / lata) - 1),
            "sila_t": t, "lata": lata}


def klasa(t: float) -> str:
    return "gora" if t >= PROG_T else "dol" if t <= -PROG_T else "brak"


def zamkniecia(rynek: str, od, do) -> pd.Series:
    from narzedzia.swiece_dzienne import wczytaj
    return wczytaj(f"yahoo:{SYMBOL[rynek]}", od=od, do=do)["close"]


def sztuczne():
    """Wymyślone summary.csv i ceny: rynki z dryfem w górę, płaskie i w dół."""
    rng = np.random.default_rng(46)
    nazwy = [n for g in ets.SZEROKI.values() for n in g][:46]
    dates = pd.bdate_range("1995-01-02", "2025-12-31")
    rows, ceny = [], {}
    for k, n in enumerate(nazwy):
        mu = rng.choice([0.45, 0.0, -0.3], p=[0.5, 0.35, 0.15]) * 0.0012
        r = rng.normal(mu, 0.012, len(dates))
        ceny[n] = pd.Series(100 * np.exp(np.cumsum(r)), index=dates)
        przewaga = mu / 0.0012 * 12
        for d in DEFINICJE:
            nl, ns = int(rng.integers(40, 90)), int(rng.integers(40, 90))
            rows.append(dict(rynek=n, stopien=STOPIEN, definicja=d, start="1995-01-02", koniec="2025-12-31",
                             zdarzenia_w_gore=nl, zdarzenia_w_dol=ns,
                             wygrane_w_gore_pct=50 + przewaga + rng.normal(0, 5),
                             wygrane_w_dol_pct=50 - przewaga + rng.normal(0, 5),
                             wygrane_pct=np.nan, zdarzenia=nl + ns))
    return pd.DataFrame(rows), ceny


def tabela(summary: pd.DataFrame, ceny: dict | None) -> pd.DataFrame:
    ls = longi_shorty(summary)
    ksiazka = longi_shorty(summary, ["murphy"])
    wiersze = []
    for rynek, r in ls.iterrows():
        try:
            close = ceny[rynek] if ceny is not None else zamkniecia(rynek, r["start"], r["koniec"])
        except Exception as error:   # jeden rynek bez pliku nie przerywa całej rozpiski
            print(f"POMINIĘTO {rynek}: {type(error).__name__}: {error}")
            continue
        s = schody(close)
        wiersze.append({"rynek": rynek, "grupa": GRUPA.get(rynek, ""), "od": str(r["start"])[:4],
                        "do": str(r["koniec"])[:4], **s, "schody": klasa(s["sila_t"]),
                        "longi_pct": r["longi_pct"], "longi_n": int(r["nl"]),
                        "shorty_pct": r["shorty_pct"], "shorty_n": int(r["ns"]),
                        "ksiazka_longi_pct": ksiazka.loc[rynek, "longi_pct"],
                        "ksiazka_shorty_pct": ksiazka.loc[rynek, "shorty_pct"]})
    if not wiersze:
        sys.exit("Brak rynków do rozpiski.")
    t = pd.DataFrame(wiersze)
    kolej = {k: i for i, (k, _, _) in enumerate(KLASY)}
    return t.sort_values(["schody", "sila_t"], key=lambda c: c.map(kolej) if c.name == "schody" else -c)


def grupy(t: pd.DataFrame) -> pd.DataFrame:
    """Longi i shorty razem w każdej klasie, ważone liczbą zdarzeń."""
    rows = []
    for k, podpis, kolor in KLASY:
        g = t[t["schody"] == k]
        if g.empty:
            continue
        rows.append({"schody": k, "podpis": podpis, "kolor": kolor, "rynki": len(g),
                     "longi_pct": (g["longi_pct"] * g["longi_n"]).sum() / g["longi_n"].sum(),
                     "shorty_pct": (g["shorty_pct"] * g["shorty_n"]).sum() / g["shorty_n"].sum(),
                     "longi_n": int(g["longi_n"].sum()), "shorty_n": int(g["shorty_n"].sum())})
    return pd.DataFrame(rows)


# ============================================================
# GRAFIKA
# ============================================================

def kolor_wyniku(p: float) -> str:
    return GREEN if p >= 52.5 else RED if p <= 47.5 else FG


def rozpiska(t: pd.DataFrame, g: pd.DataFrame, sztuczne_dane: bool) -> plt.Figure:
    """A4 pionowo: tabela wszystkich rynków pogrupowana na klasy schodów."""
    fig = plt.figure(figsize=(8.27, 11.69))
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 141.4)
    ax.axis("off")
    y = 135.5
    ax.text(5, y, "SCHODY, LONGI I SHORTY", fontsize=24, fontfamily=TITLE_FONT, color=FG, va="center")
    y -= 4.6
    ax.text(5, y, f"{len(t)} rynków · trend średni · TP = SL, więc powyżej 50% to zysk przed kosztami",
            fontsize=8.5, color=GREY, va="center")
    if sztuczne_dane:
        ax.text(95, 135.5, "WYMYŚLONE DANE", fontsize=9, color=YELLOW, ha="right", va="center")
    kol = [(5, "Rynek", "left"), (42, "Lata", "left"), (62, "Cena rocznie", "right"),
           (74, "Siła schodów", "right"), (85, "Longi", "right"), (95, "Shorty", "right")]
    y -= 6
    for x, s, ha in kol:
        ax.text(x, y, s, fontsize=8, color=GREY, ha=ha, va="center", fontweight="bold")
    wiersz = (y - 15.5) / (len(t) + 3 * len(g) + 2)
    wiersz = min(2.35, wiersz)
    y -= 2.2
    for _, gr in g.iterrows():
        y -= wiersz * 1.25
        ax.text(5, y, f"{gr['podpis']}  ·  {gr['rynki']} rynków  ·  razem: longi {pl(gr['longi_pct'])}%, "
                      f"shorty {pl(gr['shorty_pct'])}%", fontsize=8.5, color=gr["kolor"], va="center",
                fontweight="bold")
        y -= wiersz * 0.35
        ax.plot([5, 95], [y, y], color=DIM, lw=0.6)
        for _, r in t[t["schody"] == gr["schody"]].iterrows():
            y -= wiersz
            ax.text(5, y, r["rynek"], fontsize=7.8, color=FG, va="center")
            ax.text(42, y, f"{r['od']}–{r['do']}", fontsize=7.8, color=GREY, va="center")
            ax.text(62, y, f"{znak(r['rocznie_pct'])}%", fontsize=7.8, color=FG, ha="right", va="center")
            ax.text(74, y, znak(r["sila_t"]), fontsize=7.8, color=GREY, ha="right", va="center")
            ax.text(85, y, f"{pl(r['longi_pct'])}%", fontsize=7.8, color=kolor_wyniku(r["longi_pct"]),
                    ha="right", va="center")
            ax.text(95, y, f"{pl(r['shorty_pct'])}%", fontsize=7.8, color=kolor_wyniku(r["shorty_pct"]),
                    ha="right", va="center")
    stopka = [
        "Longi / shorty: jak często po potwierdzeniu trendu wzrostowego (spadkowego) cena doszła do take profitu",
        "przed stop lossem. TP i SL w tej samej odległości (typowy ruch rynku w 2 tygodnie). Średnio z 4 definicji",
        "trendu: wyższe szczyty i dołki (A-B-C), najwyżej od 4 tygodni, cena vs SMA 200, wyżej niż rok temu.",
        "Siła schodów: średni dzienny ruch ceny podzielony przez jego błąd (t). Schody, gdy siła ≥ 2 albo ≤ −2,",
        "czyli wzrost (spadek) wyraźnie większy niż wahania. Cena rocznie: średnia zmiana ceny",
        "w okresie testu, bez dywidend i rolowania kontraktów. Dane: Yahoo Finance, dzienne zamknięcia.",
        "Wyniki historyczne nie gwarantują przyszłych. Schody z ostatnich dekad mogą się skończyć.",
    ]
    for k, s in enumerate(stopka):
        ax.text(5, 12.4 - 1.7 * k, s, fontsize=6.6, color=GREY, va="center")
    ax.text(95, 1.6, "BACKTEST INTERNETU", fontsize=9, fontfamily=TITLE_FONT, color=DIM, ha="right", va="center")
    return fig


def plansza_grupy(g: pd.DataFrame, sztuczne_dane: bool) -> plt.Figure:
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    n = len(g)
    szer = 4.4
    x0 = 8 - (n * szer + (n - 1) * 0.5) / 2
    for i, (_, gr) in enumerate(g.iterrows()):
        x = x0 + i * (szer + 0.5)
        ax.add_patch(plt.Rectangle((x, 1.3), szer, 6.2, color=PANEL, lw=0))
        ax.text(x + szer / 2, 6.85, gr["podpis"], fontsize=30, fontfamily=TITLE_FONT, color=gr["kolor"],
                ha="center", va="center")
        ax.text(x + szer / 2, 6.15, f"{gr['rynki']} rynków", fontsize=20, color=GREY, ha="center", va="center")
        for j, (nazwa, p) in enumerate([("LONGI", gr["longi_pct"]), ("SHORTY", gr["shorty_pct"])]):
            yy = 4.55 - 2.0 * j
            ax.text(x + szer / 2, yy + 0.55, nazwa, fontsize=20, color=GREY, ha="center", va="center")
            ax.text(x + szer / 2, yy - 0.35, f"{pl(p)}%", fontsize=74, fontfamily=TITLE_FONT,
                    color=kolor_wyniku(p), ha="center", va="center")
    if sztuczne_dane:
        ax.text(15.75, 0.2, "PODGLĄD NA WYMYŚLONYCH DANYCH", fontsize=16, color=YELLOW, ha="right")
    return fig


def wykres(t: pd.DataFrame, sztuczne_dane: bool) -> plt.Figure:
    """Siła schodów (oś X) kontra wynik shortów (oś Y): każdy rynek to kropka."""
    fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
    fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0.08, 0.12, 0.86, 0.78])
    ax.set_facecolor(BG)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(DIM)
    ax.tick_params(colors=GREY, labelsize=16)
    ax.axhline(50, color=DIM, lw=2, zorder=1)
    for x in (-PROG_T, PROG_T):
        ax.axvline(x, color=DIM, lw=1.5, ls=(0, (4, 4)), zorder=1)
    kol = {k: c for k, _, c in KLASY}
    ax.scatter(t["sila_t"], t["shorty_pct"], s=150, c=[kol[k] for k in t["schody"]], edgecolors=BG,
               linewidths=1.5, zorder=3)
    a, b = np.polyfit(t["sila_t"], t["shorty_pct"], 1)
    xs = np.linspace(t["sila_t"].min(), t["sila_t"].max(), 2)
    ax.plot(xs, a * xs + b, color=FG, lw=2, alpha=0.6, zorder=2)
    ax.set_xlabel("siła schodów (← w dół · w górę →)", color=GREY, fontsize=18)
    ax.set_ylabel("shorty z trendu: % trafionych", color=GREY, fontsize=18)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:.0f}%"))
    fig.text(0.08, 0.95, "SIŁA SCHODÓW A SHORTY Z TRENDU", fontsize=34, fontfamily=TITLE_FONT,
             color=FG, va="center")
    if sztuczne_dane:
        fig.text(0.985, 0.02, "PODGLĄD NA WYMYŚLONYCH DANYCH", fontsize=16, color=YELLOW, ha="right")
    return fig


# ============================================================
# START
# ============================================================

def main():
    global OUT
    sztuczne_dane = "--sztuczne" in sys.argv
    if sztuczne_dane:
        summary, ceny = sztuczne()
        OUT = OUT / "sztuczne"
    else:
        if not SUMMARY_SZ.exists():
            sys.exit(f"Brak {SUMMARY_SZ.relative_to(ROOT)}: najpierw python analizy/event_study_trend.py --szeroki")
        summary, ceny = pd.read_csv(SUMMARY_SZ), None
    OUT.mkdir(parents=True, exist_ok=True)

    t = tabela(summary, ceny)
    g = grupy(t)
    t.round(2).to_csv(OUT / "schody_shorty.csv", index=False)

    fig = rozpiska(t, g, sztuczne_dane)
    with PdfPages(OUT / "rozpiska_schody_shorty.pdf") as pdf:
        pdf.savefig(fig, facecolor=BG)
    fig.savefig(OUT / "rozpiska_schody_shorty.png", dpi=200, facecolor=BG)
    plt.close(fig)
    for nazwa, fig in [("plansza_schody_grupy", plansza_grupy(g, sztuczne_dane)),
                       ("wykres_schody_shorty", wykres(t, sztuczne_dane))]:
        fig.savefig(OUT / f"{nazwa}.png", dpi=100, facecolor=BG)
        plt.close(fig)

    print(f"{len(t)} rynków (trend {STOPIEN}, średnio z {len(DEFINICJE)} definicji):")
    for _, gr in g.iterrows():
        print(f"  {gr['podpis']:24s} {gr['rynki']:3d} rynków | longi {gr['longi_pct']:.1f}% (n={gr['longi_n']}) "
              f"| shorty {gr['shorty_pct']:.1f}% (n={gr['shorty_n']})")
    print(f"\nWyniki: {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
