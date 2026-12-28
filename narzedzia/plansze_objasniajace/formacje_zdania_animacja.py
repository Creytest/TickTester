"""Krótkie animacje pod pojedyncze zdania skryptu o formacjach świecowych (MP4 + PNG, 1920×1080).

Uzupełnia formacje_tablica.py, formacje_pas_animacja.py i formacje_wyniki_animacja.py tak, żeby
prawie każde zdanie skryptu miało własny klip. Rysunki są ilustracyjne (bez danych), poza
tablicą formacji, która bierze tylko nazwy i kierunki z planszy.

Sceny (plik → zdanie w skrypcie /mnt/project-files/odcinek_formacje/):
    1_01_plansza_najazd    „natknąłem się na planszę” — powolny najazd na zrzut planszy autora
                           (wymaga nagrania/FormacjeSwiecowe/plansza_autora.png albo --plansza-autora),
    1_02_obietnice         „wygląda jak gotowa ściąga” — przy każdej formacji wskakuje strzałka ▲/▼,
    1_03_sprawdzimy        „Dzisiaj to sprawdzimy” — strzałki dostają znak zapytania,
    2_01_wybierz           „Wybierz ulubioną formację” — podświetlenie skacze po kafelkach,
    3_01_brak_zasad        „bez stop lossa, take profitu…” — lista z czerwonymi krzyżykami,
    3_02_tylko_kierunek    „czy po formacji cena idzie we wskazanym kierunku” — młot i strzałka „?”,
    4_01_mylil_doji        „mylił odwrócony młot z doji” — dwie podobne świece i znak zapytania,
    4_02_objecie_knot      „knot pierwszej świecy wystawał” — knot zaznaczony na czerwono,
    4_03_poprawione        „Poprawiłem definicje” — poprawne kształty z ✓,
    4_04_poza_pasem        „Jeśli średnia wyjdzie poza pas…” — linia wychodzi z szarego pasa,
    4_05_w_pasie           „Jeśli zostanie w środku…” — linia zostaje w pasie,
    4_06_dwa_warianty      „wszystkie wykrycia i tylko te po spadku” — znaczniki nad SMA20 gasną,
    4_07_co_odwracac       „musi być co odwracać” — spadek, młot, odbicie,
    4_08_rynki_20          „W sumie 20 kombinacji” — siatka 5 rynków × 4 interwały z licznikiem,
    5_02a_przypadek_1_na_20  „Jedna na dwadzieścia to tyle, ile daje przypadek”,
    5_02b_doji_kolory      „Na planszy doji są w kolorze”,
    5_04a_inverted_kolumna „Plansza wrzuca go do formacji spadkowych”,
    5_06a_tweezer_odwrotnie  „tweezer top jest narysowany odwrotnie”,
    8_01_werdykt           „Formacje z planszy nie mówią, w którą stronę pójdzie cena” — 12 linii w pasie.

Użycie:
    python narzedzia/plansze_objasniajace/formacje_zdania_animacja.py
    python narzedzia/plansze_objasniajace/formacje_zdania_animacja.py --tylko 3_01_brak_zasad 4_08_rynki_20
Opcje: --trzymaj (stopklatka, domyślnie 1,5 s), --png, --wyjscie, --plansza-autora.
Wyniki (poza gitem): nagrania/FormacjeSwiecowe/zdania/<nazwa>.mp4 + .png.
Ponowne uruchomienie nadpisuje pliki pod tymi samymi nazwami (montaż w DaVinci się nie rozjedzie).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parents[1]))
import formacje_tablica as T  # noqa: E402
import formacje_wyniki_animacja as W  # noqa: E402
from formacje_tablica import P, plt, ease  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from narzedzia.odcinki import folder_badania  # noqa: E402

head_kw, body_kw, nowa_figura, kolko = W.head_kw, W.body_kw, W.nowa_figura, W.kolko
DIM = W.DIM
SCENY = {}


def scena(nazwa: str, dlugosc: float):
    def deko(fn):
        SCENY[nazwa] = (fn, dlugosc)
        return fn
    return deko


def lin(t, a, b):
    return min(max((t - a) / (b - a), 0.0), 1.0)


def swieca(ax, i, o, h, l, c, kolor=None, alfa=1.0, szer=0.56, lw=3.0):
    kol = kolor or (P.GREEN if c >= o else P.RED)
    knot, = ax.plot([i, i], [l, h], color=kol, linewidth=lw, solid_capstyle="butt", alpha=alfa)
    body = Rectangle((i - szer / 2, min(o, c)), szer, max(abs(c - o), 0.08), facecolor=kol,
                     edgecolor=kol, linewidth=0, alpha=alfa)
    ax.add_patch(body)
    return knot, body


def os_rysunku(fig, rect, xlim, ylim):
    ax = fig.add_axes(rect)
    ax.set_axis_off()
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    return ax


def tytul(fig, tekst, pod=""):
    fig.text(0.04, 0.91, tekst, ha="left", va="center", color=P.WHITE, **head_kw(64))
    if pod:
        fig.text(0.04, 0.835, pod, ha="left", va="center", color=P.GRAY, **body_kw(24))


# ============================================================
# 1. HOOK I ZAGADKA (tablica formacji bez wyników)
# ============================================================

def tablica_pusta():
    tab = T.Tablica({}, plansza=False)
    tab.stan(len(T.RZEDY) + 1)
    kier = {n: (b == 0) for pair in T.RZEDY for b, n in enumerate(pair)}
    strz = []
    for r, k, name in tab.kafelki:
        box = k["box"]
        x, y, w, h = box.get_x(), box.get_y(), box.get_width(), box.get_height()
        up = kier[name]
        s = tab.fig.text(x + w - 0.03, y + h / 2, "▲" if up else "▼", ha="center", va="center",
                         color=P.GREEN if up else P.RED, fontsize=44, fontfamily=P._body_font(), alpha=0)
        q = tab.fig.text(x + w - 0.065, y + h / 2, "?", ha="center", va="center", color=P.YELLOW,
                         **head_kw(44))
        q.set_alpha(0)
        strz.append((r, k, s, q))
    return tab, strz


@scena("1_02_obietnice", 3.0)
def s_obietnice():
    tab, strz = tablica_pusta()

    def stan(t):
        for i, (r, k, s, q) in enumerate(strz):
            a = ease((t - 0.2 - 0.18 * i) / 0.3)
            s.set_alpha(a)
            s.set_fontsize(44 * (0.5 + 0.5 * a))
    return tab.fig, stan


@scena("1_03_sprawdzimy", 1.8)
def s_sprawdzimy():
    tab, strz = tablica_pusta()

    def stan(t):
        for i, (r, k, s, q) in enumerate(strz):
            s.set_alpha(1)
            a = ease((t - 0.2 - 0.08 * i) / 0.3)
            q.set_alpha(a)
    return tab.fig, stan


@scena("2_01_wybierz", 4.0)
def s_wybierz():
    tab, strz = tablica_pusta()
    rng = np.random.default_rng(3)
    kolejnosc = rng.permutation(len(strz)).tolist() * 4
    # skoki coraz wolniej: czasy skoków rosną geometrycznie
    czasy = np.cumsum(0.08 * 1.12 ** np.arange(len(kolejnosc)))
    czasy = czasy[czasy < 3.4]

    def stan(t):
        n = int(np.searchsorted(czasy, t))
        akt = kolejnosc[n % len(kolejnosc)] if t < 3.4 else None
        for i, (r, k, s, q) in enumerate(strz):
            s.set_alpha(1)
            on = i == akt
            k["box"].set_edgecolor(P.YELLOW if on else T.DIM)
            k["box"].set_linewidth(5 if on else 2.5)
    return tab.fig, stan


# ============================================================
# 3. CZEGO PLANSZA NIE MÓWI
# ============================================================

@scena("3_01_brak_zasad", 3.6)
def s_brak_zasad():
    fig = nowa_figura()
    tytul(fig, "CO PODAJE PLANSZA?")
    pozycje = ["STOP LOSS", "TAKE PROFIT", "INTERWAŁ", "RYNEK", "ZARZĄDZANIE KAPITAŁEM"]
    el = []
    for i, p in enumerate(pozycje):
        y = 0.68 - i * 0.12
        a = fig.text(0.12, y, p, ha="left", va="center", color=P.WHITE, **head_kw(52))
        b = fig.text(0.07, y, "✗", ha="center", va="center", color=P.RED, fontsize=54,
                     fontfamily=P._body_font())
        el.append((a, b))

    def stan(t):
        for i, (a, b) in enumerate(el):
            x = ease((t - 0.2 - 0.6 * i) / 0.3)
            a.set_alpha(x)
            b.set_alpha(ease((t - 0.45 - 0.6 * i) / 0.25))
    return fig, stan


@scena("3_02_tylko_kierunek", 2.6)
def s_tylko_kierunek():
    fig = nowa_figura()
    tytul(fig, "SPRAWDZAM TYLKO KIERUNEK", "czy po formacji cena idzie tam, gdzie obiecuje plansza")
    ax = os_rysunku(fig, [0.05, 0.12, 0.9, 0.66], (-1, 12), (0, 12))
    for i, (o, h, l, c) in enumerate([(8, 8.3, 6.6, 7), (7, 7.2, 5.6, 6), (6, 6.2, 4.4, 4.8)]):
        swieca(ax, i, o, h, l, c, alfa=0.45)
    swieca(ax, 3, 4.4, 4.8, 2.0, 4.7)
    strz = ax.annotate("", xy=(3.6, 4.7), xytext=(3.6, 4.7),
                       arrowprops=dict(arrowstyle="-|>", color=P.GREEN, lw=5, mutation_scale=40,
                                       linestyle=(0, (4, 2))))
    q = ax.text(10.6, 10.0, "?", ha="center", va="center", color=P.YELLOW, **head_kw(130))
    obiet = ax.text(5.2, 2.2, "PLANSZA: CENA W GÓRĘ", ha="left", va="center", color=P.GREEN, **body_kw(30))

    def stan(t):
        a = ease((t - 0.3) / 1.0)
        strz.xy = (3.6 + 6.0 * a, 4.7 + 5.0 * a)
        obiet.set_alpha(ease((t - 0.2) / 0.5))
        q.set_alpha(ease((t - 1.4) / 0.4))
    return fig, stan


# ============================================================
# 4. JAK SPRAWDZAM
# ============================================================

@scena("4_01_mylil_doji", 2.4)
def s_mylil_doji():
    fig = nowa_figura()
    tytul(fig, "DOJI CZY MŁOT?", "pierwsza wersja kodu nie zawsze je odróżniała")
    ax = os_rysunku(fig, [0.1, 0.12, 0.8, 0.62], (-1.5, 5.5), (0, 11))
    swieca(ax, 0, 3.2, 9.6, 3.0, 3.0, kolor=P.RED, szer=0.7, lw=4)
    swieca(ax, 4, 3.0, 9.6, 2.9, 3.9, kolor=P.RED, szer=0.7, lw=4)
    l1 = ax.text(0, 1.6, "GRAVESTONE DOJI", ha="center", va="center", color=P.WHITE, **head_kw(36))
    l2 = ax.text(4, 1.6, "INVERTED HAMMER", ha="center", va="center", color=P.WHITE, **head_kw(36))
    q = ax.text(2, 6.0, "?", ha="center", va="center", color=P.YELLOW, **head_kw(160))

    def stan(t):
        l1.set_alpha(ease((t - 0.2) / 0.4))
        l2.set_alpha(ease((t - 0.6) / 0.4))
        q.set_alpha(ease((t - 1.2) / 0.4))
    return fig, stan


@scena("4_02_objecie_knot", 2.4)
def s_objecie_knot():
    fig = nowa_figura()
    tytul(fig, "OBJĘCIE?", "korpus objęty, ale knot pierwszej świecy wystaje poza drugą")
    ax = os_rysunku(fig, [0.25, 0.10, 0.5, 0.66], (-1.2, 2.2), (0, 11))
    swieca(ax, 0, 6.6, 6.9, 1.6, 6.0, szer=0.6, lw=4)
    swieca(ax, 1, 5.9, 9.8, 4.2, 9.0, szer=0.6, lw=4)
    linia = ax.axhline(4.2, color=P.GRAY, lw=2, ls="--", alpha=0)
    wystaje, = ax.plot([0, 0], [1.6, 4.2], color=P.YELLOW, lw=9, alpha=0, solid_capstyle="butt")
    x = ax.text(-0.75, 2.9, "✗", ha="center", va="center", color=P.RED, fontsize=90,
                fontfamily=P._body_font(), alpha=0)

    def stan(t):
        linia.set_alpha(ease((t - 0.3) / 0.4))
        wystaje.set_alpha(ease((t - 0.7) / 0.4))
        x.set_alpha(ease((t - 1.3) / 0.3))
    return fig, stan


@scena("4_03_poprawione", 2.6)
def s_poprawione():
    fig = nowa_figura()
    tytul(fig, "PO POPRAWCE", "każda świeca wygląda jak na planszy")
    ax = os_rysunku(fig, [0.06, 0.12, 0.88, 0.6], (-1, 9), (0, 11))
    swieca(ax, 0, 3.0, 9.6, 2.95, 3.05, kolor=P.RED, szer=0.7, lw=4)
    swieca(ax, 3, 7.2, 7.4, 1.6, 8.6, kolor=P.GREEN, szer=0.7, lw=4)
    swieca(ax, 6, 7.0, 7.3, 6.3, 6.2, szer=0.6, lw=4)
    swieca(ax, 7, 6.0, 8.8, 5.8, 8.4, szer=0.6, lw=4)
    nazwy = [(0, "DOJI"), (3, "MŁOT"), (6.5, "OBJĘCIE")]
    el = []
    for x, n in nazwy:
        a = ax.text(x, 1.6, n, ha="center", va="center", color=P.WHITE, **head_kw(36))
        b = ax.text(x, 10.4, "✓", ha="center", va="center", color=P.GREEN, fontsize=70, fontfamily=P._body_font())
        el.append((a, b))

    def stan(t):
        for i, (a, b) in enumerate(el):
            a.set_alpha(ease((t - 0.2 - 0.5 * i) / 0.3))
            b.set_alpha(ease((t - 0.4 - 0.5 * i) / 0.3))
    return fig, stan


def _pas(fig):
    ax = fig.add_axes([0.08, 0.14, 0.86, 0.64], facecolor=P.BLACK)
    x = np.arange(21)
    sd = 0.05 * np.sqrt(x)
    ax.fill_between(x, -2.2 * sd, 2.2 * sd, color=P.GRAY, alpha=0.3, lw=0)
    for y in (-2.2 * sd, 2.2 * sd):
        ax.plot(x, y, color=P.WHITE, lw=2)
    ax.axhline(0, color=DIM, lw=1.2)
    ax.set_xlim(0, 20.5)
    ax.set_ylim(-0.75, 0.75)
    ax.axis("off")
    ax.text(20, -0.62, "świece po formacji →", ha="right", va="center", color=P.GRAY, **body_kw(20))
    return ax, x, sd


@scena("4_04_poza_pasem", 2.4)
def s_poza_pasem():
    fig = nowa_figura()
    tytul(fig, "POZA PASEM", "formacja robi coś, czego nie robi przypadek")
    ax, x, sd = _pas(fig)
    y = 0.032 * x
    ln, = ax.plot([], [], color=P.GREEN, lw=5)
    ok = ax.text(19.6, 0.70, "✓", ha="center", va="center", color=P.GREEN, fontsize=80, fontfamily=P._body_font())

    def stan(t):
        k = 20 * ease((t - 0.2) / 1.4)
        xs = np.linspace(0, k, 60)
        ln.set_data(xs, np.interp(xs, x, y))
        ok.set_alpha(ease((t - 1.6) / 0.3))
    return fig, stan


@scena("4_05_w_pasie", 2.4)
def s_w_pasie():
    fig = nowa_figura()
    tytul(fig, "W PASIE", "wejście na formacji = rzut monetą")
    ax, x, sd = _pas(fig)
    rng = np.random.default_rng(5)
    y = np.r_[0, np.cumsum(rng.normal(0, 0.03, 20))]
    y = np.clip(y, -1.3 * sd, 1.3 * sd)
    ln, = ax.plot([], [], color=P.WHITE, lw=5)
    eq = ax.text(19.4, 0.62, "= MONETA", ha="right", va="center", color=P.GRAY, **head_kw(44))

    def stan(t):
        k = 20 * ease((t - 0.2) / 1.4)
        xs = np.linspace(0, k, 60)
        ln.set_data(xs, np.interp(xs, x, y))
        eq.set_alpha(ease((t - 1.6) / 0.3))
    return fig, stan


def _wykres_z_sma(seed=11, n=140):
    rng = np.random.default_rng(seed)
    c = 100 * np.exp(np.cumsum(rng.normal(0, 0.006, n) + 0.0015 * np.sin(np.arange(n) / 14)))
    o = np.r_[c[0], c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.002, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.002, n)))
    sma = np.convolve(c, np.ones(20) / 20, mode="full")[:n]
    sma[:19] = np.nan
    return o, h, l, c, sma


@scena("4_06_dwa_warianty", 3.2)
def s_dwa_warianty():
    fig = nowa_figura()
    tyt = fig.text(0.04, 0.91, "", ha="left", va="center", color=P.WHITE, **head_kw(64))
    pod = fig.text(0.04, 0.835, "", ha="left", va="center", color=P.GRAY, **body_kw(24))
    o, h, l, c, sma = _wykres_z_sma()
    n = len(c)
    ax = fig.add_axes([0.04, 0.08, 0.92, 0.70], facecolor=P.BLACK)
    for i in range(n):
        swieca(ax, i, o[i], h[i], l[i], c[i], szer=0.6, lw=1.4)
    ax.plot(np.arange(n), sma, color=P.YELLOW, lw=2.5)
    ax.text(n - 1, sma[-1] * 1.004, "SMA 20", ha="right", va="bottom", color=P.YELLOW, **body_kw(20))
    ax.set_xlim(-1, n)
    ax.axis("off")
    rng = np.random.default_rng(2)
    idx = np.sort(rng.choice(np.arange(25, n - 2), 22, replace=False))
    pod_sma = c[idx] < sma[idx]
    pkt = ax.scatter(idx, l[idx] * 0.996, s=160, marker="^", color=P.WHITE, zorder=5)

    def stan(t):
        a = ease((t - 1.5) / 0.6)
        kol = np.array([[*matplotlib_rgb(P.GREEN), 1.0] if p else [*matplotlib_rgb(P.WHITE), 1 - a] for p in pod_sma])
        pkt.set_facecolor(kol)
        pkt.set_edgecolor("none")
        if t < 1.5:
            tyt.set_text(f"WSZYSTKIE: {len(idx)}")
            pod.set_text("każda formacja, gdziekolwiek wypadła")
        else:
            tyt.set_text(f"PO SPADKU: {int(pod_sma.sum())}")
            pod.set_text("tylko formacje wzrostowe pod średnią z 20 świec")
        pkt.set_alpha(None)
        pkt.set_sizes(np.full(len(idx), 160 * ease((t - 0.2) / 0.4)))
    return fig, stan


def matplotlib_rgb(c):
    import matplotlib.colors as mc
    return mc.to_rgb(c)


@scena("4_07_co_odwracac", 2.6)
def s_co_odwracac():
    fig = nowa_figura()
    tytul(fig, "MUSI BYĆ CO ODWRACAĆ", "młot ma znaczenie dopiero po spadku")
    ax = os_rysunku(fig, [0.06, 0.1, 0.88, 0.68], (-1, 13), (0, 12))
    spadek = [(10.5, 10.8, 9.3, 9.6), (9.6, 9.8, 8.2, 8.5), (8.5, 8.7, 7.0, 7.3), (7.3, 7.5, 5.9, 6.1),
              (6.1, 6.3, 4.8, 5.0)]
    el = [swieca(ax, i, *s) for i, s in enumerate(spadek)]
    mlot = swieca(ax, 5, 4.7, 5.1, 2.0, 5.0, lw=4)
    odb = [(5.0, 6.4, 4.8, 6.2), (6.2, 7.5, 6.0, 7.3), (7.3, 8.6, 7.1, 8.4)]
    el2 = [swieca(ax, 6 + i, *s) for i, s in enumerate(odb)]
    ram = Rectangle((4.5, 1.6), 1.0, 3.9, facecolor="none", edgecolor=P.YELLOW, lw=3)
    ax.add_patch(ram)

    def stan(t):
        for i, (k, b) in enumerate(el):
            a = ease((t - 0.1 - 0.15 * i) / 0.25)
            k.set_alpha(a)
            b.set_alpha(a)
        a = ease((t - 0.95) / 0.25)
        mlot[0].set_alpha(a)
        mlot[1].set_alpha(a)
        ram.set_alpha(ease((t - 1.1) / 0.3))
        for i, (k, b) in enumerate(el2):
            a = ease((t - 1.5 - 0.2 * i) / 0.25)
            k.set_alpha(a)
            b.set_alpha(a)
    return fig, stan


@scena("4_08_rynki_20", 3.0)
def s_rynki():
    fig = nowa_figura()
    tytul(fig, "5 RYNKÓW × 4 INTERWAŁY")
    licz = fig.text(0.96, 0.91, "", ha="right", va="center", color=P.WHITE, **head_kw(64))
    rynki = ["ZŁOTO", "BITCOIN", "EURUSD", "ROPA BRENT", "US500"]
    inter = ["15 MIN", "1 H", "4 H", "1 D"]
    cw, rh, x0 = 0.15, 0.14, 0.28
    kr = []
    for j, r in enumerate(rynki):
        fig.text(x0 + j * cw, 0.74, r, ha="center", va="center", color=P.GRAY, **body_kw(24))
    for i, it in enumerate(inter):
        y = 0.60 - i * rh
        fig.text(x0 - 0.08, y, it, ha="right", va="center", color=P.GRAY, **body_kw(26))
        for j in range(5):
            kr.append(kolko(fig, x0 + j * cw, y, 0.03, DIM))

    def stan(t):
        n = 0
        for k, c in enumerate(kr):
            a = ease((t - 0.3 - 0.1 * k) / 0.2)
            c.set_facecolor(W._mix(DIM, P.WHITE, a))
            n += a > 0.5
        licz.set_text(f"{n}" if n else "")
    return fig, stan


# ============================================================
# 5. CIEKAWOSTKI PRZY FORMACJACH
# ============================================================

@scena("5_02a_przypadek_1_na_20", 2.8)
def s_przypadek():
    fig = nowa_figura()
    tytul(fig, "1 NA 20 = PRZYPADEK", "przy progu 5% jedna kombinacja na dwadzieścia wychodzi z pasa sama z siebie")
    kr = []
    for k in range(20):
        i, j = divmod(k, 5)
        kr.append(kolko(fig, 0.28 + j * 0.11, 0.62 - i * 0.13, 0.03, DIM))
    los = 13

    def stan(t):
        for k, c in enumerate(kr):
            a = ease((t - 0.2 - 0.03 * k) / 0.2)
            kol = P.GREEN if (k == los and t > 1.4) else P.GRAY
            c.set_facecolor(W._mix(DIM, kol, a))
    return fig, stan


@scena("5_02b_doji_kolory", 2.4)
def s_doji_kolory():
    fig = nowa_figura()
    tytul(fig, "DOJI W KOLORZE", "druga wersja testu: kolory dokładnie jak na planszy")
    ax = os_rysunku(fig, [0.15, 0.12, 0.7, 0.62], (-1.5, 4.5), (0, 11))
    a1 = swieca(ax, 0, 9.0, 9.2, 3.0, 9.1, kolor=P.GRAY, szer=0.7, lw=4)
    a2 = swieca(ax, 3, 3.1, 9.2, 3.0, 3.0, kolor=P.GRAY, szer=0.7, lw=4)
    t1 = ax.text(0, 1.6, "DRAGONFLY", ha="center", va="center", color=P.WHITE, **head_kw(36))
    t2 = ax.text(3, 1.6, "GRAVESTONE", ha="center", va="center", color=P.WHITE, **head_kw(36))
    wynik = fig.text(0.5, 0.06, "wynik ten sam", ha="center", va="center", color=P.GRAY, **body_kw(30))

    def stan(t):
        a = ease((t - 0.5) / 0.6)
        for art in a1:
            art.set_color(W._mix(P.GRAY, P.GREEN, a))
        for art in a2:
            art.set_color(W._mix(P.GRAY, P.RED, a))
        t1.set_alpha(1)
        t2.set_alpha(1)
        wynik.set_alpha(ease((t - 1.5) / 0.4))
    return fig, stan


@scena("5_04a_inverted_kolumna", 2.4)
def s_inverted():
    fig = nowa_figura()
    tytul(fig, "INVERTED HAMMER", "ten sam kształt, dwie różne obietnice")
    ax = os_rysunku(fig, [0.06, 0.12, 0.3, 0.62], (-1.5, 1.5), (0, 11))
    swieca(ax, 0, 3.0, 9.6, 2.9, 4.0, kolor=P.RED, szer=0.7, lw=4)
    a = fig.text(0.45, 0.56, "PLANSZA: BEARISH  ▼", ha="left", va="center", color=P.RED, **head_kw(56))
    b = fig.text(0.45, 0.36, "PODRĘCZNIKI: BULLISH  ▲", ha="left", va="center", color=P.GREEN, **head_kw(56))

    def stan(t):
        a.set_alpha(ease((t - 0.2) / 0.4))
        b.set_alpha(ease((t - 1.0) / 0.4))
    return fig, stan


@scena("5_06a_tweezer_odwrotnie", 2.6)
def s_tweezer():
    fig = nowa_figura()
    tytul(fig, "TWEEZER TOP", "na planszy narysowany odwrotnie")
    ax = os_rysunku(fig, [0.08, 0.12, 0.84, 0.6], (-1, 7), (0, 11))
    swieca(ax, 0, 8.5, 9.5, 4.0, 5.5, szer=0.6, lw=4)
    swieca(ax, 1, 5.5, 9.5, 4.5, 8.5, szer=0.6, lw=4)
    swieca(ax, 5, 5.5, 9.5, 4.5, 8.5, szer=0.6, lw=4)
    swieca(ax, 6, 8.5, 9.5, 4.0, 5.5, szer=0.6, lw=4)
    l1 = ax.text(0.5, 2.2, "NA PLANSZY", ha="center", va="center", color=P.WHITE, **head_kw(36))
    l2 = ax.text(5.5, 2.2, "TESTOWANE", ha="center", va="center", color=P.WHITE, **head_kw(36))
    x1 = ax.text(0.5, 10.4, "✗", ha="center", va="center", color=P.RED, fontsize=70, fontfamily=P._body_font())
    x2 = ax.text(5.5, 10.4, "✓", ha="center", va="center", color=P.GREEN, fontsize=70, fontfamily=P._body_font())

    def stan(t):
        x1.set_alpha(ease((t - 0.5) / 0.3))
        l2.set_alpha(ease((t - 0.9) / 0.3))
        x2.set_alpha(ease((t - 1.3) / 0.3))
        l1.set_alpha(1)
    return fig, stan


# ============================================================
# 8. WERDYKT
# ============================================================

@scena("8_01_werdykt", 3.0)
def s_werdykt():
    fig = nowa_figura()
    tytul(fig, "12 FORMACJI · W PASIE", "po każdej cena zachowywała się jak po losowym wejściu")
    ax, x, sd = _pas(fig)
    rng = np.random.default_rng(9)
    linie = []
    for k in range(12):
        y = np.clip(np.r_[0, np.cumsum(rng.normal(0, 0.025, 20))], -1.6 * sd, 1.6 * sd)
        ln, = ax.plot([], [], color=P.WHITE, lw=2.2, alpha=0.8)
        linie.append((ln, y))

    def stan(t):
        for k, (ln, y) in enumerate(linie):
            a = 20 * ease((t - 0.2 - 0.12 * k) / 1.0)
            xs = np.linspace(0, a, 60)
            ln.set_data(xs, np.interp(xs, x, y))
    return fig, stan


# ============================================================
# 1_01: NAJAZD NA ZRZUT PLANSZY (opcjonalny, wymaga obrazka)
# ============================================================

def scena_najazd(path: Path):
    from PIL import Image
    img = np.asarray(Image.open(path).convert("RGB"))
    fig = nowa_figura()
    ax = fig.add_axes([0, 0, 1, 1], facecolor=P.BLACK)
    ax.axis("off")
    ih, iw = img.shape[:2]
    ax.imshow(img, extent=(0, iw, ih, 0))
    sk = min(1920 / iw, 1080 / ih)
    vw, vh = 1920 / sk, 1080 / sk

    def stan(t):
        z = 1 + 0.12 * ease(t / 4.0)
        w, h = vw / z, vh / z
        cx, cy = iw / 2, ih / 2
        ax.set_xlim(cx - w / 2, cx + w / 2)
        ax.set_ylim(cy + h / 2, cy - h / 2)
    return fig, stan


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--tylko", nargs="+", help="nazwy scen (bez rozszerzenia)")
    ap.add_argument("--trzymaj", type=float, default=1.5)
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--wyjscie", type=Path)
    ap.add_argument("--plansza-autora", type=Path, help="zrzut planszy TredWithRahul do sceny 1_01")
    args = ap.parse_args()
    video = not args.png
    if video and not T.ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")
    out = (args.wyjscie or folder_badania("FormacjeSwiecowe")) / "zdania"
    wybrane = args.tylko or ["1_01_plansza_najazd"] + list(SCENY)
    with plt.style.context("default"):
        for nazwa in wybrane:
            if nazwa == "1_01_plansza_najazd":
                obraz = args.plansza_autora or folder_badania("FormacjeSwiecowe") / "plansza_autora.png"
                if not obraz.exists():
                    print(f"Pomijam 1_01_plansza_najazd: brak {obraz} (zapisz tam zrzut planszy autora)")
                    continue
                fig, stan = scena_najazd(obraz)
                W.zapisz(fig, stan, 4.0, out / nazwa, 0.0, video)
                continue
            if nazwa not in SCENY:
                print(f"Nie ma sceny {nazwa}")
                continue
            fn, dl = SCENY[nazwa]
            fig, stan = fn()
            W.zapisz(fig, stan, dl, out / nazwa, args.trzymaj, video)


if __name__ == "__main__":
    main()
