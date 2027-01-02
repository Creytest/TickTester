"""Animacje do odcinka „Czy trend istnieje?” pod skrypt v2 (29.11.2026).

Każda animacja to osobny MP4 1920×1080, 30 kl./s (BT.709), a obok PNG z ostatnią klatką pod tą samą nazwą.
Numer przed nazwą to segment skryptu (0 cold open … 6 zakończenie), więc pliki leżą w kolejności odcinka.
Lista z miejscem w skrypcie i potrzebnymi danymi: --lista.

Użycie:
    python narzedzia/plansze_objasniajace/trend_animacje.py              # wszystko, do czego są dane
    python narzedzia/plansze_objasniajace/trend_animacje.py 2_02 4_09    # tylko wybrane (początek nazwy)
    python narzedzia/plansze_objasniajace/trend_animacje.py --lista
    python narzedzia/plansze_objasniajace/trend_animacje.py --sztuczne   # podgląd na wymyślonych danych
    python narzedzia/plansze_objasniajace/trend_animacje.py --png        # tylko ostatnie klatki, bez wideo
    python narzedzia/plansze_objasniajace/trend_animacje.py --lang en    # po angielsku → nagrania/Trend_ENG/ (te same nazwy)
    python narzedzia/plansze_objasniajace/trend_eng.py                   # cała wersja ENG (quiz, rynki, animacje) naraz
Efekty pod skrypt 16.12 (podświetlenia, wyszarzenia, podkreślenia, przekreślenia, najazdy na ostatnią klatkę)
są osobnymi plikami z nowymi nazwami (0_02a…, 3_04a/b, 4_14a/b, *_najazd, 5_05–5_08): starych nazw nie ruszamy.
Zapis: nagrania/Trend/wyniki_animacje_odcinka/ (z --sztuczne: podfolder sztuczne/). Ponowne uruchomienie
nadpisuje pliki pod tymi samymi nazwami, więc ścieżki w montażu zostają.
Animacje do nakładania na inne ujęcie (oznaczone „alfa” w --lista) mają też <nazwa>_alfa.mov
(ProRes 4444 z przezroczystym tłem) i <nazwa>_alfa.png.

Skąd liczby (bez pliku animacja jest pomijana z komunikatem POMINIĘTO):
    nagrania/Trend/wyniki_event_study/summary.csv           python analizy/event_study_trend.py
    nagrania/Trend/wyniki_event_study_szeroki/summary.csv   python analizy/event_study_trend.py --szeroki
    nagrania/Trend/wyniki_tsmom/tsmom_*.csv                 python analizy/tsmom.py (po 29.11, z tsmom_kapital.csv;
                                                            tsmom_okresy.csv od 8.12)
    nagrania/Trend/moneta/okres.json, rzuty.txt             moneta_wykres.py losuj, rzuty na kamerę, moneta_wykres.py rzuty OORR…
Animacje oznaczone „ilustracja” nie pokazują wyników badań (schody to symulacja, reguły na wymyślonych wykresach).
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import json
import shutil
import sys
from collections import namedtuple
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jezyk  # noqa: E402  (--lang en: napisy po angielsku, zapis do nagrania/Trend_ENG/)

ARGV = sys.argv[1:]
sys.argv = sys.argv[:1]      # tiktok_plansze czyta sys.argv[1] przy imporcie (folder zapisu)
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.collections import LineCollection  # noqa: E402
from matplotlib.colors import to_rgb, to_rgba  # noqa: E402
from matplotlib.patches import Ellipse, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

from tiktok_plansze import BG, FG, GREEN, RED, GREY, DIM, PANEL, YELLOW, TITLE_FONT, rsi  # noqa: E402
import moneta_wykres as mw  # noqa: E402
from narzedzia.plansze import count_text  # noqa: E402
from analizy import event_study_trend as ets  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
TREND = ROOT / "nagrania" / "Trend"
OUT = jezyk.sciezka(TREND / "wyniki_animacje_odcinka")   # po angielsku: nagrania/Trend_ENG/wyniki_animacje_odcinka/
if jezyk.EN:
    import jezyk_en_trend
    jezyk.dodaj_slownik(jezyk_en_trend.DOKLADNE, jezyk_en_trend.WZORCE, jezyk_en_trend.FRAGMENTY)
SUMMARY_5 = TREND / "wyniki_event_study" / "summary.csv"
SUMMARY_SZ = TREND / "wyniki_event_study_szeroki" / "summary.csv"
TSMOM_DIR = TREND / "wyniki_tsmom"
FPS = 30
W, H = 16.0, 9.0                  # współrzędne sceny (16:9)
PX = 1920 / W                     # pikseli na jednostkę sceny
PT = 86.4                         # punktów czcionki na jednostkę sceny
# RGB → YUV wg BT.709 i oznaczenie pliku jako BT.709. Bez tego ffmpeg liczy BT.601,
# a DaVinci/odtwarzacze czytają HD jako BT.709 — czerwony #FF3B30 robi się pomarańczowy.
YUV_BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
ALFA_PRORES = ["-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vf", "scale=out_color_matrix=bt709:out_range=tv",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
INF = float("inf")
STOPIEN = ets.MAIN_DEGREE
POOLED = ets.POOLED_NAME
ZLOTO_5 = "XAUUSD"                # nazwa złota w badaniu na 5 rynkach
# porównania w tsmom_podsumowanie.csv (analizy/tsmom.py)
TS_REGULA, TS_LONG = "TSMOM (reguła z artykułu)", "Zawsze long (sam dryf)"
TS_LOSOWY, TS_MONETA = "TSMOM vs losowy kierunek co miesiąc", "TSMOM vs wykresy z monety"
DEFINICJE = [   # klucz w summary.csv, tytuł karty, podpis
    ("donchian", "NAJWYŻEJ OD 4 TYGODNI", "reguła 4 tygodni (Donchian)"),
    ("sma", "NAD ŚREDNIĄ Z 200 DNI", "cena nad SMA 200"),
    ("momentum", "WYŻEJ NIŻ ROK TEMU", "momentum 12 miesięcy"),
]
RUNDY = ["ZŁOTO", "„JEDEN RYNEK TO ZA MAŁO”", "„ZŁA DEFINICJA TRENDU”", "„FUNDUSZE NA TYM ZARABIAJĄ”"]
WERDYKT = {1: ("WYGRANA TRENDU", GREEN), 0: ("REMIS", GREY), -1: ("WYGRANA MONETY", RED)}
STEMPEL = {1: ("NAD PASEM", GREEN), 0: ("W PASIE", GREY), -1: ("POD PASEM", RED)}
KROPKA = {1: GREEN, 0: FG, -1: RED}
RADY = [
    ("PORÓWNAJ Z LOSOWYMI WEJŚCIAMI",
     "Ten sam rynek, ten sam stop loss i take profit, tylko dzień wejścia losowy."),
    ("SPRAWDŹ DRUGĄ STRONĘ",
     "Odwróć kierunek albo weź rynek bez schodów, na przykład EUR/USD."),
    ("NIE OPIERAJ ANALIZY NA SAMYM KIERUNKU TRENDU",
     "Na jednym wykresie jego przewagi nie odróżnisz od szczęścia."),
]
SZTUCZNE = False
VIDEO = True


class Brak(Exception):
    """Brak danych do animacji: animacja jest pomijana z komunikatem."""


# ============================================================
# DROBIAZGI
# ============================================================

def pl(x: float, d: int = 1) -> str:
    """Liczba z przecinkiem i prawdziwym minusem: -3.39 → „−3,4”."""
    s = f"{abs(x):.{d}f}".replace(".", ",")
    return "−" + s if x < 0 and s.strip("0,") else s


def znak(x: float, d: int = 1) -> str:
    return ("+" if x >= 0 else "") + pl(x, d)


def proc0(x: float) -> str:
    """Procent zaokrąglony do całości (połówki w górę, jak w narracji: 54,7 → 55%)."""
    return f"{int(np.floor(x + 0.5))}%"


def lin(t: float, t0: float, t1: float) -> float:
    """Postęp 0..1 w stałym tempie (linie i liczniki)."""
    if t < t0:
        return 0.0
    if t >= t1:
        return 1.0
    return (t - t0) / (t1 - t0)


def gladko(t: float, t0: float, t1: float) -> float:
    """Postęp 0..1 z łagodnym startem i końcem (pojawianie się, przesunięcia)."""
    u = lin(t, t0, t1)
    return u * u * (3 - 2 * u)


def mix(c1, c2, u: float):
    a, b = np.array(to_rgb(c1)), np.array(to_rgb(c2))
    return tuple(a + (b - a) * u)


def rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT)).replace("\\", "/")
    except ValueError:
        return str(path)


# ============================================================
# SCENA I RYSOWANIE
# ============================================================

class Scena:
    def __init__(self, dane: bool = False):
        self.fig = plt.figure(figsize=(19.2, 10.8), dpi=100)
        self.fig.patch.set_facecolor(BG)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, W)
        self.ax.set_ylim(0, H)
        self.ax.axis("off")
        self._r = self.fig.canvas.get_renderer()
        self._szer: dict = {}
        if dane and SZTUCZNE:
            self.tekst(W - 0.25, 0.2, "PODGLĄD NA WYMYŚLONYCH DANYCH", 16, YELLOW, "Inter", ha="right", zorder=50)

    def szer(self, s: str, size: float, font: str = TITLE_FONT, weight: str = "normal") -> float:
        """Szerokość napisu w jednostkach sceny (spacje na końcu też się liczą)."""
        key = (s, size, font, weight, jezyk._SUROWO[0] > 0)
        if key not in self._szer:
            if not s:
                self._szer[key] = 0.0
            else:
                t = self.ax.text(0, 0, s, fontsize=size, fontfamily=font, fontweight=weight)
                self._szer[key] = t.get_window_extent(self._r).width / PX
                t.remove()
        return self._szer[key]

    def tekst(self, x, y, s, size, color=FG, font=TITLE_FONT, weight="normal", ha="center", va="center",
              alpha=1.0, **kw):
        return self.ax.text(x, y, s, fontsize=size, color=color, fontfamily=font, fontweight=weight,
                            ha=ha, va=va, alpha=alpha, **kw)

    def dopasuj(self, s, size, max_w, font=TITLE_FONT, weight="normal") -> float:
        """Rozmiar czcionki, przy którym napis mieści się w max_w."""
        w = self.szer(s, size, font, weight)
        return size if w <= max_w else size * max_w / w

    def panel(self, x, y, w, h, color=PANEL, alpha=1.0, r=0.18, ec="none", lw=0, zorder=0):
        p = FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=color, ec=ec, lw=lw,
                           alpha=alpha, zorder=zorder)
        self.ax.add_patch(p)
        return p


class Napis:
    """Linijka pisana literka po literce, części mogą mieć różne kolory.
    Pozycje liczone z pełnej szerokości, więc litery nie przesuwają się w trakcie pisania."""

    def __init__(self, sc: Scena, x, y, czesci, size, font=TITLE_FONT, weight="normal", ha="center"):
        if isinstance(czesci, str):
            czesci = [(czesci, FG)]
        czesci = [(jezyk.tr(s), col) for s, col in czesci]   # po angielsku: tłumaczenie całych części, potem bez słownika
        self.sc, self.size, self.font, self.weight, self.y = sc, size, font, weight, y
        self.full = "".join(s for s, _ in czesci)
        with jezyk.surowo():
            self.w = sc.szer(self.full, size, font, weight)
            self.x0 = x - self.w / 2 if ha == "center" else x if ha == "left" else x - self.w
            self.parts = []
            off = 0
            for s, col in czesci:
                xs = self.x0 + sc.szer(self.full[:off], size, font, weight)
                self.parts.append((sc.tekst(xs, y, "", size, col, font, weight, ha="left", va="baseline"), s, off))
                off += len(s)
        self.n = off

    def pokaz(self, k: int, alpha: float = 1.0) -> None:
        with jezyk.surowo():
            for t, s, off in self.parts:
                t.set_text(s[:max(0, min(len(s), k - off))])
                t.set_alpha(alpha)

    def pisz(self, t: float, t0: float, cps: float = 20.0, alpha: float = 1.0) -> int:
        k = 0 if t < t0 else min(self.n, int((t - t0) * cps) + 1)
        self.pokaz(k, alpha)
        return k

    def koniec(self, t0: float, cps: float = 20.0) -> float:
        return t0 + self.n / cps

    def x_po(self, k: int) -> float:
        with jezyk.surowo():
            return self.x0 + self.sc.szer(self.full[:k], self.size, self.font, self.weight)

    def kolor(self, col) -> None:
        for t, _, _ in self.parts:
            t.set_color(col)


class Kursor:
    """Migający kursor za pisanym tekstem."""

    def __init__(self, sc: Scena, size: float, color=GREEN):
        self.r = Rectangle((0, 0), 0.08, size / PT * 0.74, color=color, zorder=5, visible=False)
        sc.ax.add_patch(self.r)

    def ustaw(self, t: float, napis: Napis | None, k: int = 0, pisze: bool = False) -> None:
        if napis is None:
            self.r.set_visible(False)
            return
        self.r.set_xy((napis.x_po(k) + 0.05, napis.y))
        self.r.set_visible(pisze or (t * 1.6) % 1 < 0.55)


class Pieczatka:
    """Napis w ramce, który „przybija się” do ekranu (W PASIE, REMIS…)."""

    def __init__(self, sc: Scena, x, y, s, color, size=28, ha="center", lw=3.5):
        self.size = size
        self.t = sc.tekst(x, y, s, size, color, ha=ha, zorder=8,
                          bbox=dict(boxstyle="round,pad=0.38", fc="none", ec=color, lw=lw))
        self.ustaw(0.0)

    def ustaw(self, u: float) -> None:
        self.t.set_visible(u > 0)
        self.t.set_alpha(u)
        self.t.get_bbox_patch().set_alpha(u)
        self.t.set_fontsize(self.size * (1 + 0.6 * (1 - u) ** 2))

    def pokaz(self, t: float, t0: float, dur: float = 0.28) -> None:
        self.ustaw(lin(t, t0, t0 + dur))


class Wynik:
    """Wynik trendu na tle kontroli z monety: średnia i pas 95%."""

    def __init__(self, wynik, srodek, dol, gora, n=0):
        vals = [float(v) for v in (wynik, srodek, dol, gora)]
        if any(np.isnan(vals)):
            raise Brak("w wierszu brakuje wyniku albo pasa monety")
        self.wynik, self.srodek, self.dol, self.gora = vals
        self.n = int(n) if n == n else 0

    @property
    def stan(self) -> int:
        return 1 if self.wynik > self.gora else -1 if self.wynik < self.dol else 0


class OsWyniku:
    """Oś procentów z pasem monety, kreską średniej monety i kropką wyniku trendu (jeden rząd)."""

    def __init__(self, sc: Scena, y, zakres, x0, x1, w: Wynik, krok=10, opis="koncowki", fmt=proc0,
                 stempel_x=None, moneta_txt=True, size_val=34):
        ax = sc.ax
        lo, hi = zakres
        self.fx = lambda p: x0 + (x1 - x0) * (p - lo) / (hi - lo)
        self.y, self.w = y, w
        self.os = [ax.plot([x0, x1], [y, y], color=DIM, lw=2.5, solid_capstyle="round")[0]]
        kreski = np.arange(krok * np.ceil(lo / krok), hi + 0.01, krok)
        for p in kreski:
            self.os.append(ax.plot([self.fx(p)] * 2, [y - 0.09, y + 0.09], color=DIM, lw=2.5)[0])
            if opis == "wszystkie" or (opis == "koncowki" and p in (kreski[0], kreski[-1])):
                self.os.append(sc.tekst(self.fx(p), y - 0.4, f"{p:.0f}%", 18, GREY, "Inter"))
        self.band = Rectangle((self.fx(w.dol), y - 0.26), self.fx(w.gora) - self.fx(w.dol), 0.52,
                              color=GREY, alpha=0, lw=0, zorder=2)
        ax.add_patch(self.band)
        self.mid, = ax.plot([self.fx(w.srodek)] * 2, [y - 0.26, y + 0.26], color=FG, lw=2.5, alpha=0, zorder=3)
        self.mid_txt = sc.tekst(self.fx(w.srodek), y - 0.48, f"moneta {fmt(w.srodek)}", 18, GREY, "Inter",
                                va="top", alpha=0) if moneta_txt else None
        col = KROPKA[w.stan]
        self.dot, = ax.plot([], [], "o", ms=24, color=col, mec=BG, mew=2.5, zorder=5)
        self.val = sc.tekst(self.fx(w.wynik), y + 0.6, fmt(w.wynik), size_val, col, alpha=0, zorder=6)
        s, c = STEMPEL[w.stan]
        self.stamp = Pieczatka(sc, stempel_x if stempel_x is not None else x1 - 0.9, y + 0.72, s, c, 24)

    def update(self, t, t_os, t_pas, t_kropka, t_stempel) -> None:
        a = gladko(t, t_os, t_os + 0.4)
        for e in self.os:
            e.set_alpha(a)
        b = gladko(t, t_pas, t_pas + 0.5)
        self.band.set_alpha(0.38 * b)
        self.mid.set_alpha(0.9 * b)
        if self.mid_txt is not None:
            self.mid_txt.set_alpha(b)
        c = lin(t, t_kropka, t_kropka + 0.35)
        if c > 0:
            self.dot.set_data([self.fx(self.w.wynik)], [self.y + 1.0 * (1 - c) ** 2])
            self.dot.set_alpha(min(1.0, 2 * c))
        else:
            self.dot.set_data([], [])
        self.val.set_alpha(gladko(t, t_kropka + 0.2, t_kropka + 0.5))
        self.stamp.pokaz(t, t_stempel)


def zakres_pct(*wartosci, min_lo=40.0, min_hi=60.0, krok=5.0, zapas=2.0):
    lo = min(min_lo, krok * np.floor((min(wartosci) - zapas) / krok))
    hi = max(min_hi, krok * np.ceil((max(wartosci) + zapas) / krok))
    return lo, hi


def zawijaj(sc: Scena, tekst: str, size, max_w, font=TITLE_FONT, weight="normal") -> list:
    """Łamie tekst na linie (po angielsku: najpierw tłumaczy cały tekst, potem łamie)."""
    tekst = jezyk.tr(tekst)
    lines, cur = [], ""
    with jezyk.surowo():
        for word in tekst.split():
            cand = f"{cur} {word}".strip()
            if cur and sc.szer(cand, size, font, weight) > max_w:
                lines.append(cur)
                cur = word
            else:
                cur = cand
    lines.append(cur)
    jezyk._WYJSCIA.update(lines)       # linie są już przetłumaczone
    return lines


class Linia:
    """Linia rysowana od lewej do prawej w stałym tempie (z częścią odcinka między punktami)."""

    def __init__(self, ax, xs, ys, **kw):
        self.xs, self.ys = np.asarray(xs, float), np.asarray(ys, float)
        self.ln, = ax.plot([], [], solid_capstyle="round", solid_joinstyle="round", **kw)

    def do(self, u: float) -> tuple:
        """Rysuje ułamek u linii, zwraca punkt końcowy."""
        n = len(self.xs)
        f = u * (n - 1)
        i = int(np.floor(f))
        if u <= 0:
            self.ln.set_data([], [])
            return self.xs[0], self.ys[0]
        if i >= n - 1:
            self.ln.set_data(self.xs, self.ys)
            return self.xs[-1], self.ys[-1]
        r = f - i
        xe = self.xs[i] + (self.xs[i + 1] - self.xs[i]) * r
        ye = self.ys[i] + (self.ys[i + 1] - self.ys[i]) * r
        self.ln.set_data(np.r_[self.xs[:i + 1], xe], np.r_[self.ys[:i + 1], ye])
        return xe, ye


class Moneta:
    """Moneta: kontur przed rzutem, obrót w powietrzu, potem orzeł (zielony, O) albo reszka (czerwona, R)."""

    def __init__(self, ax, x, y, r, wynik, litera=True, size=30, obroty=5):
        self.x, self.y, self.r, self.obroty = x, y, r, obroty
        self.kol = GREEN if wynik == "O" else RED
        self.inny = RED if wynik == "O" else GREEN
        self.e = Ellipse((x, y), 2 * r, 2 * r, fc="none", ec=DIM, lw=2.5, zorder=4)
        ax.add_patch(self.e)
        self.txt = ax.text(x, y, wynik if litera else "", color=BG, fontsize=size, fontfamily=TITLE_FONT,
                           ha="center", va="center", zorder=5, alpha=0)

    def update(self, t, t0, dur=0.5, wysokosc=0.4) -> None:
        e = self.e
        if t < t0:
            e.set_width(2 * self.r)
            e.set_facecolor("none")
            e.set_edgecolor(DIM)
            e.set_center((self.x, self.y))
            self.txt.set_alpha(0)
            return
        u = lin(t, t0, t0 + dur)
        if u < 1:
            phi = u * self.obroty * np.pi
            face = self.kol if int(np.floor(phi / np.pi + 0.5)) % 2 == self.obroty % 2 else self.inny
            e.set_width(2 * self.r * max(abs(np.cos(phi)), 0.06))
            e.set_facecolor(face)
            e.set_edgecolor(face)
            e.set_center((self.x, self.y + wysokosc * np.sin(np.pi * u)))
            self.txt.set_alpha(0)
        else:
            e.set_width(2 * self.r)
            e.set_facecolor(self.kol)
            e.set_edgecolor(self.kol)
            e.set_center((self.x, self.y))
            self.txt.set_alpha(1)


class Swieca:
    """Świeca rosnąca od otwarcia: v' = open + (v - open) · g."""

    def __init__(self, ax, x, o, h, lo, c, w=0.5, lw=3.0):
        self.x, self.o, self.h, self.lo, self.c, self.w = x, o, h, lo, c, w
        col = GREEN if c >= o else RED
        self.wick, = ax.plot([], [], color=col, lw=lw, solid_capstyle="round", zorder=3)
        self.body = Rectangle((x - w / 2, o), w, 0, color=col, lw=0, zorder=4)
        ax.add_patch(self.body)

    def update(self, g: float, min_h=0.02) -> None:
        if g <= 0:
            self.wick.set_data([], [])
            self.body.set_visible(False)
            return
        f = lambda v: self.o + (v - self.o) * g  # noqa: E731
        c = f(self.c)
        self.body.set_visible(True)
        self.body.set_y(min(self.o, c))
        self.body.set_height(max(abs(c - self.o), min_h))
        self.wick.set_data([self.x, self.x], [f(self.lo), f(self.h)])


# ============================================================
# DANE
# ============================================================

def _czytaj(path: Path, jak: str) -> pd.DataFrame:
    if not path.exists():
        raise Brak(f"brak {rel(path)}: {jak}")
    return pd.read_csv(path)


def wiersz(df: pd.DataFrame, rynek: str, definicja: str = "murphy", stopien: str = STOPIEN):
    m = df[(df["rynek"] == rynek) & (df["definicja"] == definicja) & (df["stopien"] == stopien)]
    if m.empty:
        raise Brak(f"w summary.csv brak wiersza {rynek} / {definicja} / {stopien}")
    return m.iloc[0]


def wynik(row) -> Wynik:
    return Wynik(row["wygrane_pct"], row["moneta_srednia_pct"], row["moneta_pas_dol_pct"],
                 row["moneta_pas_gora_pct"], row["zdarzenia"])


def rynki_badania(df: pd.DataFrame) -> pd.DataFrame:
    """Wiersze pojedynczych rynków (bez wyników wspólnych), reguła z książki, trend średni."""
    return df[(df["definicja"] == "murphy") & (df["stopien"] == STOPIEN) & ~df["rynek"].isin(ets.pooled_names())]


def n_w_puli_5(df: pd.DataFrame) -> int:
    w_puli = set(ets.TICK_ASSETS) | {n for n, (_, _, p) in ets.YAHOO_ASSETS.items() if p}
    return int(rynki_badania(df)["rynek"].isin(w_puli).sum())


def ts_wiersz(df: pd.DataFrame, porownanie: str, portfel: str = "Wszystkie rynki"):
    m = df[(df["portfel"] == portfel) & (df["porownanie"] == porownanie)]
    if m.empty:
        raise Brak(f"w tsmom_podsumowanie.csv brak wiersza {portfel} / {porownanie}")
    return m.iloc[0]


def ts_wynik(row) -> Wynik:
    return Wynik(row["zwrot_roczny_pct"], row["kontrola_zwrot_przy_tym_ryzyku_pct"],
                 row["kontrola_zwrot_pas_dol_pct"], row["kontrola_zwrot_pas_gora_pct"])


def zwrot_roczny(eq: pd.Series) -> float:
    """% rocznie jak w tsmom.py: średni miesięczny zwrot × 12 (kapitał startuje od 1)."""
    r = eq / eq.shift(1, fill_value=1.0) - 1
    return float(r.mean() * 12 * 100)


class Dane:
    """Wyniki badań (z plików albo wymyślone przy --sztuczne). Brak pliku → wyjątek Brak."""

    def __init__(self, sztuczne: bool):
        self.sztuczne = sztuczne
        self._c: dict = {}

    def _raz(self, key, fn):
        if key not in self._c:
            try:
                self._c[key] = fn()
            except Brak as e:
                self._c[key] = e
        v = self._c[key]
        if isinstance(v, Brak):
            raise v
        return v

    def s5(self) -> pd.DataFrame:
        return self._raz("s5", lambda: _sztuczne_s5() if self.sztuczne else
                         _czytaj(SUMMARY_5, "python analizy/event_study_trend.py"))

    def sz(self) -> pd.DataFrame:
        return self._raz("sz", lambda: _sztuczne_sz() if self.sztuczne else
                         _czytaj(SUMMARY_SZ, "python analizy/event_study_trend.py --szeroki"))

    def ts(self) -> pd.DataFrame:
        def wczytaj():
            df = _czytaj(TSMOM_DIR / "tsmom_podsumowanie.csv", "python analizy/tsmom.py")
            if "kontrola_zwrot_pas_dol_pct" not in df.columns:
                raise Brak("tsmom_podsumowanie.csv jest sprzed poprawki z 29.11: uruchom ponownie python analizy/tsmom.py")
            return df
        return self._raz("ts", lambda: _sztuczne_ts() if self.sztuczne else wczytaj())

    def kap(self) -> pd.DataFrame:
        def wczytaj():
            df = _czytaj(TSMOM_DIR / "tsmom_kapital.csv",
                         "uruchom python analizy/tsmom.py (ten plik zapisuje od 29.11)")
            return df.set_index(pd.PeriodIndex(df.pop("miesiac"), freq="M"))
        return self._raz("kap", lambda: _sztuczne_kap() if self.sztuczne else wczytaj())

    def okresy(self) -> pd.DataFrame:
        return self._raz("okresy", lambda: _sztuczne_okresy() if self.sztuczne else
                         _czytaj(TSMOM_DIR / "tsmom_okresy.csv", "python analizy/tsmom.py (ten plik zapisuje od 8.12)"))

    def n_ts(self) -> int | None:
        """Liczba rynków w regule z badań (tsmom_rynki.csv), a bez niej z badania --szeroki."""
        if self.sztuczne:
            return 46
        path = TSMOM_DIR / "tsmom_rynki.csv"
        if path.exists():
            return len(pd.read_csv(path))
        try:
            return len(rynki_badania(self.sz()))
        except Brak:
            return None

    def rzuty(self) -> str:
        def wczytaj():
            path = mw.OUT / "rzuty.txt"
            if not path.exists():
                raise Brak("brak nagrania/Trend/moneta/rzuty.txt: najpierw moneta_wykres.py losuj, "
                           "rzuty na kamerę, potem moneta_wykres.py rzuty OORR…")
            rz = path.read_text(encoding="utf-8").strip().upper()
            if len(rz) != mw.N_DNI or set(rz) - {"O", "R"}:
                raise Brak(f"rzuty.txt: potrzeba {mw.N_DNI} znaków O/R")
            return rz
        rng = np.random.default_rng(50)
        return self._raz("rzuty", lambda: "".join(rng.choice(["O", "R"], mw.N_DNI)) if self.sztuczne else wczytaj())

    def okres_zloto(self):
        """(okres, prawdziwe świece złota: dzień startowy + N_DNI dni)."""
        def wczytaj():
            if not mw.OKRES.exists():
                raise Brak("brak nagrania/Trend/moneta/okres.json: najpierw moneta_wykres.py losuj")
            okres = json.loads(mw.OKRES.read_text(encoding="utf-8"))
            bars = mw.dni_zlota(okres.get("sztuczne", False))
            real = bars.loc[okres["dzien_startowy"]:okres["do"]]
            if len(real) != mw.N_DNI + 1:
                raise Brak(f"okres.json: {len(real)} świec zamiast {mw.N_DNI + 1}")
            return okres, real

        def sztuczne():
            bars = mw.dni_zlota(True)
            i = 1500
            okres = {"od": str(bars.index[i + 1].date()), "do": str(bars.index[i + mw.N_DNI].date()),
                     "dzien_startowy": str(bars.index[i].date()), "prawdziwy_wykres": "A", "sztuczne": True}
            return okres, bars.iloc[i:i + mw.N_DNI + 1]
        return self._raz("okres", sztuczne if self.sztuczne else wczytaj)

    def nikkei(self) -> pd.Series:
        """Zamknięcia dzienne Nikkei 225 od 1965 (Yahoo ^N225 jako „N225” w swiece_dzienne.py: osobny plik,
        bo badanie --szeroki ma Nikkei dopiero od 1990, czyli już po szczycie)."""
        def wczytaj():
            if self.sztuczne:
                wezly = [("1965-01-05", 1200), ("1973-01-24", 5300), ("1974-10-09", 3400), ("1984-01-04", 9900),
                         ("1989-12-29", 38900), ("1992-08-18", 14300), ("1996-06-26", 22600), ("1998-10-09", 13000),
                         ("2000-04-12", 20800), ("2003-04-28", 7600), ("2007-07-09", 18200), ("2009-03-10", 7050),
                         ("2013-05-22", 15600), ("2015-06-24", 20900), ("2018-10-02", 24300), ("2020-03-19", 16500),
                         ("2021-02-16", 30500), ("2024-02-22", 39100), ("2024-07-11", 42200), ("2025-12-30", 50000)]
                idx = pd.bdate_range(wezly[0][0], wezly[-1][0])
                d = pd.DatetimeIndex([pd.Timestamp(w) for w, _ in wezly])
                baza = np.interp(idx.asi8, d.asi8, np.log([v for _, v in wezly]))
                rng = np.random.default_rng(225)
                szum = np.cumsum(rng.normal(0, 0.011, len(idx)))
                k = np.searchsorted(d.asi8, idx.asi8, side="right") - 1
                k = np.clip(k, 0, len(d) - 2)
                ia = np.searchsorted(idx.asi8, d.asi8[k])
                ib = np.searchsorted(idx.asi8, d.asi8[k + 1])
                u = (np.arange(len(idx)) - ia) / np.maximum(1, ib - ia)
                most = szum - (szum[ia] + (szum[np.minimum(ib, len(idx) - 1)] - szum[ia]) * u)   # most: trafia w węzły
                return pd.Series(np.exp(baza + 0.6 * most), index=idx)
            from narzedzia.swiece_dzienne import wczytaj as swiece
            try:
                return swiece("N225", do=ets.END)["close"]
            except Exception as error:
                raise Brak(f"brak świec Nikkei 225 (N225 = yahoo ^N225 od 1965): {type(error).__name__}: {error}")
        return self._raz("nikkei", wczytaj)

    def spx(self) -> pd.Series:
        """Zamknięcia dzienne S&P 500 (^GSPC) za okres badania (2003–2025)."""
        def wczytaj():
            if self.sztuczne:
                rng = np.random.default_rng(500)
                idx = pd.bdate_range(ets.START, ets.END)
                r = rng.normal(0, 0.012, len(idx)) * np.repeat(rng.uniform(0.6, 1.8, len(idx) // 60 + 1), 60)[:len(idx)]
                r += (np.log(7.0) - r.sum()) / len(idx)
                return pd.Series(1000 * np.exp(np.cumsum(r)), index=idx)
            from narzedzia.swiece_dzienne import wczytaj as swiece
            try:
                return swiece("yahoo:^GSPC", od=ets.START, do=ets.END)["close"]
            except Exception as error:
                raise Brak(f"brak świec S&P 500 (yahoo:^GSPC): {type(error).__name__}: {error}")
        return self._raz("spx", wczytaj)

    def zamkniecia(self, rynek_5: str, od, do) -> pd.Series | None:
        """Zamknięcia dzienne rynku z rundy 1 (do mini wykresu). None, gdy nie da się wczytać."""
        def wczytaj():
            if self.sztuczne:
                mnoznik = {ZLOTO_5: 12.0, "Bitcoin": 190.0, "EURUSD": 1.03}[rynek_5]
                rng = np.random.default_rng(len(rynek_5))
                idx = pd.bdate_range(od, do)
                r = rng.normal(0, 0.012 if rynek_5 != "Bitcoin" else 0.035, len(idx))
                r += (np.log(mnoznik) - r.sum()) / len(idx)
                return pd.Series(np.exp(np.cumsum(r)), index=idx)
            from narzedzia.swiece_dzienne import wczytaj as swiece
            asset = {ZLOTO_5: "XAUUSD", "Bitcoin": "BTCUSD", "EURUSD": "yahoo:EURUSD=X"}[rynek_5]
            try:
                return swiece(asset, od=od, do=do)["close"]
            except Exception as error:  # mini wykres to dodatek: bez niego rząd też działa
                print(f"  uwaga: bez mini wykresu {rynek_5} ({type(error).__name__}: {error})")
                return None
        return self._raz(("cl", rynek_5), wczytaj)


def _wiersz_s(rynek, definicja, w, n, mid, lo, hi, wg=np.nan, ng=np.nan, wd=np.nan, nd=np.nan,
              start="2003-08-04", prog=3.39):
    return dict(rynek=rynek, stopien=STOPIEN, definicja=definicja, start=start, koniec="2025-12-31",
                prog_pct=prog, zdarzenia=n, wygrane_pct=w, wygrane_w_gore_pct=wg, zdarzenia_w_gore=ng,
                wygrane_w_dol_pct=wd, zdarzenia_w_dol=nd, moneta_srednia_pct=mid, moneta_pas_dol_pct=lo,
                moneta_pas_gora_pct=hi)


def _sztuczne_s5() -> pd.DataFrame:
    rows = [_wiersz_s(ZLOTO_5, "murphy", 56.1, 80, 52.3, 42.0, 62.6, 60.5, 52, 46.4, 28),
            _wiersz_s("EURUSD", "murphy", 49.0, 90, 50.0, 39.8, 60.2, prog=1.8),
            _wiersz_s("Brent", "murphy", 48.0, 44, 50.2, 36.0, 64.0, start="2010-12-02", prog=6.9),
            _wiersz_s("S&P 500", "murphy", 55.5, 90, 52.0, 41.0, 63.0, start="2003-01-02", prog=3.7),
            _wiersz_s("Bitcoin", "murphy", 44.2, 41, 52.5, 37.2, 67.4, start="2014-09-17", prog=13.0),
            _wiersz_s(POOLED, "murphy", 51.8, 350, 51.4, 46.0, 56.7, 56.5, 200, 45.3, 150, start=np.nan),
            _wiersz_s(POOLED, "donchian", 52.0, 700, 50.0, 46.9, 53.2, start=np.nan),
            _wiersz_s(POOLED, "sma", 50.6, 700, 50.1, 47.3, 52.6, start=np.nan),
            _wiersz_s(POOLED, "momentum", 50.9, 460, 50.2, 47.6, 53.0, start=np.nan)]
    return pd.DataFrame(rows)


def _sztuczne_sz() -> pd.DataFrame:
    nazwy = [n for g in ets.SZEROKI.values() for n in g][:46]
    rng = np.random.default_rng(46)
    rows = [_wiersz_s(n, "murphy", 50 + rng.normal(0.8, 3), 105, 50.5, 41.0, 60.0, start="1990-01-02")
            for n in nazwy]
    rows += [_wiersz_s(POOLED, "murphy", 51.2, 4850, 50.9, 49.5, 52.3, start=np.nan),
             _wiersz_s(POOLED, "donchian", 50.6, 9000, 50.0, 48.9, 51.1, start=np.nan),
             _wiersz_s(POOLED, "sma", 50.2, 9000, 50.0, 49.0, 51.0, start=np.nan),
             _wiersz_s(POOLED, "momentum", 49.9, 6000, 50.0, 48.9, 51.1, start=np.nan)]
    return pd.DataFrame(rows)


def _sztuczne_ts() -> pd.DataFrame:
    base = dict(portfel="Wszystkie rynki", zwrot_roczny_pct=10.2, zmiennosc_pct=18.6, sharpe=0.55, t_stat=3.25,
                miesiace=431)
    return pd.DataFrame([
        dict(base, porownanie=TS_REGULA),
        dict(base, porownanie=TS_LONG, zwrot_roczny_pct=17.3, zmiennosc_pct=19.9, sharpe=0.87),
        dict(base, porownanie=TS_LOSOWY, kontrola_zwrot_przy_tym_ryzyku_pct=0.2, kontrola_zwrot_pas_dol_pct=-6.4,
             kontrola_zwrot_pas_gora_pct=6.9, p=0.002),
        dict(base, porownanie=TS_MONETA, kontrola_zwrot_przy_tym_ryzyku_pct=7.1, kontrola_zwrot_pas_dol_pct=2.6,
             kontrola_zwrot_pas_gora_pct=11.9, p=0.21),
    ])


def _sztuczne_okresy() -> pd.DataFrame:
    rows = []
    for okres, r, lg, m, lo, hi in [("1991–2009", 16.0, 22.0, 8.0, -3.0, 19.0), ("2010–2025", 3.0, 9.0, 5.0, -2.0, 12.0)]:
        rows += [{"portfel": okres, "porownanie": TS_REGULA, "zwrot_roczny_pct": r},
                 {"portfel": okres, "porownanie": TS_LONG, "zwrot_roczny_pct": lg},
                 {"portfel": okres, "porownanie": "TSMOM vs wykresy z monety", "zwrot_roczny_pct": r,
                  "kontrola_zwrot_przy_tym_ryzyku_pct": m, "kontrola_zwrot_pas_dol_pct": lo,
                  "kontrola_zwrot_pas_gora_pct": hi}]
    return pd.DataFrame(rows)


def _sztuczne_kap() -> pd.DataFrame:
    rng = np.random.default_rng(12)
    idx = pd.period_range("1990-02", "2025-12", freq="M")
    yr = np.asarray(idx.year)
    ts = rng.normal(0.0085, 0.052, len(idx))
    ts[yr == 2008] += 0.03
    ts[yr >= 2009] -= 0.0075
    lg = rng.normal(0.0145, 0.058, len(idx))
    lg[yr == 2008] -= 0.045
    coin = rng.normal(0.0055, 0.05, (len(idx), 400))
    eq = lambda r: np.exp(np.cumsum(np.log1p(r), axis=0))  # noqa: E731
    c = eq(coin)
    return pd.DataFrame({"tsmom": eq(ts), "zawsze_long": eq(lg), "moneta_pas_dol": np.quantile(c, 0.025, axis=1),
                         "moneta_mediana": np.median(c, axis=1), "moneta_pas_gora": np.quantile(c, 0.975, axis=1)},
                        index=idx)


# ============================================================
# 0. COLD OPEN
# ============================================================

def a_cytaty(D):
    sc = Scena()
    linie = ["„THE TREND IS YOUR FRIEND”", "„ZAWSZE GRAJ Z TRENDEM”", "„NIGDY NIE WALCZ Z TRENDEM”"]
    ys, starts, cps, size = [5.85, 4.15, 2.45], [0.4, 2.5, 4.6], 20.0, 84
    napisy = [Napis(sc, W / 2, y, s, size) for s, y in zip(linie, ys)]
    kursor = Kursor(sc, size)

    def update(t):
        akt = None
        for i, (n, t0) in enumerate(zip(napisy, starts)):
            k = n.pisz(t, t0, cps)
            nxt = starts[i + 1] if i + 1 < len(starts) else INF
            n.kolor(mix(FG, GREY, gladko(t, nxt, nxt + 0.5)))
            if t >= t0:
                akt = (n, k, t < n.koniec(t0, cps))
        kursor.ustaw(t, *(akt or (None,)))

    return sc, update, 8.5


POJEDYNEK = (54.0, 55.0)   # trafienia: podręcznik (A-B-C) i moneta; nadpisz liczbami z TV: --pojedynek 54.2,55.1


def a_pojedynek(D):
    """Pierwszy kadr odcinka: podręcznik kontra rzut monetą na tym samym wykresie. Wykres i rozmieszczenie
    wejść to ilustracja, procenty z TV (złoto D1, Tylko long) podajesz flagą --pojedynek."""
    p_abc, p_mon = POJEDYNEK
    sc = Scena()
    ax = sc.ax
    N, n_tr = 400, 41
    rng = np.random.default_rng(17)
    r = rng.normal(0.0009, 0.012, N)
    cena = np.exp(np.cumsum(r))
    L = [(0.55, 7.65), (8.35, 15.45)]
    ax.plot([W / 2, W / 2], [0.9, 8.7], color=DIM, lw=2)
    lo, hi = cena.min(), cena.max()
    fy = lambda v: 3.0 + 3.9 * (np.asarray(v) - lo) / (hi - lo)  # noqa: E731
    T0, T1 = 0.5, 7.0
    strony = []
    for k, ((X0, X1), tyt, pct) in enumerate(zip(L, ["PODRĘCZNIK", "RZUT MONETĄ"], [p_abc, p_mon])):
        fx = lambda d, X0=X0, X1=X1: X0 + (X1 - X0) * np.asarray(d) / (N - 1)  # noqa: E731
        sc.tekst((X0 + X1) / 2, 8.15, tyt, 52)
        sc.tekst((X0 + X1) / 2, 7.5, "trend A-B-C, kupuję po zamknięciu nad B" if k == 0
                 else "orzeł = kupuję, dzień wejścia losowy", 22, GREY, "Inter")
        linia = Linia(ax, fx(np.arange(N)), fy(cena), color=FG, lw=2.4, zorder=3)
        wej = np.sort(rng.choice(np.arange(10, N - 10), n_tr, replace=False))
        wygr = int(round(pct / 100 * n_tr))
        wynik_ = np.zeros(n_tr, bool)
        wynik_[rng.choice(n_tr, wygr, replace=False)] = True
        kropki = ax.scatter([], [], s=70, zorder=5, linewidths=0)
        licz = sc.tekst((X0 + X1) / 2, 2.45, "", 34, GREY)
        duzy = sc.tekst((X0 + X1) / 2, 1.35, f"{pl(pct, 0 if pct == int(pct) else 1)}%", 96,
                        GREEN if k == 1 else FG, alpha=0)
        strony.append(dict(fx=fx, linia=linia, wej=wej, w=wynik_, kropki=kropki, licz=licz, duzy=duzy, k=k))
    sc.tekst(W / 2, 0.25, "ilustracja · wyniki: złoto D1, tylko long, ten sam stop loss i take profit", 16, GREY,
             "Inter")

    def update(t):
        u = lin(t, T0, T1)
        dzien = u * (N - 1)
        for st in strony:
            st["linia"].do(u)
            ok = st["wej"] + 6 <= dzien                     # wynik widać kilka świec po wejściu
            e = st["wej"][ok]
            if ok.any():
                st["kropki"].set_offsets(np.column_stack([st["fx"](e), fy(cena[e])]))
                st["kropki"].set_facecolors([GREEN if v else RED for v in st["w"][ok]])
            else:
                st["kropki"].set_offsets(np.empty((0, 2)))
            n, wy = int(ok.sum()), int(st["w"][ok].sum())
            st["licz"].set_text(f"TRAFIONE: {wy} Z {n}" if n else "")
            st["licz"].set_alpha(1 - 0.6 * gladko(t, 7.4, 7.9))
            a = gladko(t, 7.4 + 0.5 * st["k"], 7.9 + 0.5 * st["k"])
            st["duzy"].set_alpha(a)
            if st["k"] == 1:
                st["duzy"].set_fontsize(96 * (1 + 0.12 * np.sin(np.pi * lin(t, 7.9, 8.4))))

    return sc, update, 10.5


def a_tytul(D):
    sc = Scena()
    size, gap, y = 150, 0.5, 4.25
    w_tr, w_dw, w_mo = sc.szer("TREND", size), sc.szer(":", size), sc.szer("MONETA", size)
    x0 = W / 2 - (w_tr + w_dw + w_mo + 2 * gap) / 2
    tr = sc.tekst(x0, y, "TREND", size, GREEN, ha="left", va="baseline")
    dw = sc.tekst(x0 + w_tr + gap, y, ":", size, DIM, ha="left", va="baseline")
    x_mo = x0 + w_tr + w_dw + 2 * gap
    mo = sc.tekst(x_mo, y, "MONETA", size, FG, ha="left", va="baseline")
    sub = sc.tekst(W / 2, 2.85, "najczęstsza rada w tradingu kontra rzut monetą", 34, GREY, "Inter")

    def update(t):
        u = gladko(t, 0.2, 1.0)
        tr.set_x(x0 - (1 - u) * 5)
        tr.set_alpha(u)
        mo.set_x(x_mo + (1 - u) * 5)
        mo.set_alpha(u)
        dw.set_alpha(gladko(t, 0.9, 1.3))
        sub.set_alpha(gladko(t, 1.4, 2.0))

    return sc, update, 4.5


# ============================================================
# 1. TREND Z PODRĘCZNIKA
# ============================================================

def a_cytat_ksiazki(D):
    sc = Scena()
    size, cps = 54, 26.0
    l1 = Napis(sc, W / 2, 5.2, "„Trend wykazuje silniejszą tendencję", size, "Inter", "semibold")
    l2 = Napis(sc, W / 2, 4.05, [("do kontynuacji", GREEN), (" niż do zmiany.”", FG)], size, "Inter", "semibold")
    bar = Rectangle((min(l1.x0, l2.x0) - 0.55, 3.72), 0.09, 2.1, color=GREEN, alpha=0, lw=0)
    sc.ax.add_patch(bar)
    podpis = sc.tekst(W / 2, 2.55, "John J. Murphy, „Analiza techniczna rynków finansowych”, s. 25", 26, GREY,
                      "Inter", alpha=0)
    podkr, = sc.ax.plot([], [], color=GREEN, lw=4, solid_capstyle="round")
    xa, xb = l2.x0, l2.x_po(len("do kontynuacji"))
    t1 = 0.6
    t2 = l1.koniec(t1, cps) + 0.2
    t3 = l2.koniec(t2, cps)

    def update(t):
        bar.set_alpha(gladko(t, 0.1, 0.5))
        l1.pisz(t, t1, cps)
        l2.pisz(t, t2, cps)
        podpis.set_alpha(gladko(t, t3 + 0.4, t3 + 1.0))
        u = lin(t, t3 + 1.4, t3 + 2.0)
        podkr.set_data(([xa, xa + (xb - xa) * u], [3.8, 3.8]) if u > 0 else ([], []))

    return sc, update, t3 + 4.5


def a_dow(D):
    """„Trend wzrostowy to coraz wyższe szczyty i coraz wyższe dołki” (teoria Dowa): zygzak rysowany od lewej,
    każdy szczyt i dołek dostaje kropkę i podpis, przerywane poziomy pokazują, że następny jest wyżej."""
    sc = Scena()
    ax = sc.ax
    pkt = [(1.0, 1.6), (3.2, 4.0), (4.6, 2.6), (6.9, 5.0), (8.3, 3.6), (10.6, 6.1), (12.0, 4.7), (14.6, 7.3)]
    xs, ys = zip(*pkt)
    linia = Linia(ax, xs, ys, color=FG, lw=4, zorder=4)
    sc.tekst(W / 2, 8.35, "TREND WZROSTOWY", 54, alpha=1)
    T0, T1 = 0.4, 5.4
    n = len(pkt) - 1
    znaczniki = []
    for i in range(1, n):
        x, y = pkt[i]
        szczyt = y > pkt[i - 1][1]
        kol = FG if szczyt else GREEN
        dot, = ax.plot([x], [y], "o", ms=16, color=kol, mec=BG, mew=2.5, zorder=6, alpha=0)
        opis = ("wyższy szczyt" if szczyt else "wyższy dołek") if i > 2 else ("szczyt" if szczyt else "dołek")
        tx = sc.tekst(x, y + (0.5 if szczyt else -0.5), opis, 24, kol, "Inter", "semibold", alpha=0, zorder=6)
        poz = None
        if i > 2:                                   # poziom poprzedniego szczytu/dołka
            xp, yp = pkt[i - 2]
            poz, = ax.plot([xp, x], [yp, yp], color=GREY, lw=2, ls=(0, (5, 4)), alpha=0, zorder=2)
        znaczniki.append((T0 + (T1 - T0) * i / n, dot, tx, poz))
    sc.tekst(W / 2, 0.45, "ilustracja", 18, GREY, "Inter")

    def update(t):
        linia.do(lin(t, T0, T1))
        for tk, dot, tx, poz in znaczniki:
            a = gladko(t, tk, tk + 0.3)
            dot.set_alpha(a)
            tx.set_alpha(a)
            if poz is not None:
                poz.set_alpha(0.9 * gladko(t, tk + 0.1, tk + 0.4))

    return sc, update, 8.0


def _prog_zlota(D) -> float:
    try:
        return float(wiersz(D.s5(), ZLOTO_5)["prog_pct"])
    except Brak:
        return 3.39


class RegulaABC:
    """Ilustracja reguły z książki: dołek A, szczyt B, wyższy dołek C, zamknięcie nad B, potem TP i SL po a%."""

    def __init__(self, sc: Scena, a_pct: float):
        a = a_pct / 100
        self.a_pct = a_pct
        entry = 2005.0
        tp, sl = entry * np.exp(a), entry * np.exp(-a)
        knots = [(0, 1950), (6, 1880), (16, 2000), (23, 1930), (30, entry), (34, 1987), (39, min(2032, tp - 25)),
                 (41, min(2016, tp - 40)), (45, tp)]
        days = np.arange(46)
        kd, kp = zip(*knots)
        p = np.interp(days, kd, kp) + np.random.default_rng(4).normal(0, 6, len(days))
        p[list(kd)] = kp
        for (d0, p0), (d1, p1) in zip(knots[:-1], knots[1:]):
            p[d0 + 1:d1] = np.clip(p[d0 + 1:d1], min(p0, p1) + 2, max(p0, p1) - 2)
        p[24:30] = np.minimum(p[24:30], 1994)          # bez wcześniejszego zamknięcia nad B
        p[31:45] = np.clip(p[31:45], sl + 10, tp - 5)  # po wejściu: między SL a TP aż do dnia 45
        self.p, self.entry, self.tp, self.sl = p, entry, tp, sl
        lo, hi = min(p.min(), sl) - 30, max(p.max(), tp) + 30
        self.fx = lambda d: 1.2 + np.asarray(d) * 13.6 / 46
        self.fy = lambda v: 1.45 + (np.asarray(v) - lo) / (hi - lo) * 5.7
        ax = sc.ax
        fx, fy = self.fx, self.fy
        self.l1 = Linia(ax, fx(days[:31]), fy(p[:31]), color=FG, lw=3.5, zorder=4)
        self.l2 = Linia(ax, fx(days[30:]), fy(p[30:]), color=FG, lw=3.5, zorder=4)
        # A, B, C
        self.pkt = []
        for d, lit, opis, kol, gora in [(6, "A", "dołek", GREEN, False), (16, "B", "szczyt", FG, True),
                                        (23, "C", "wyższy dołek", GREEN, False)]:
            x, y = fx(d), fy(p[d])
            dot, = ax.plot([x], [y], "o", ms=16, color=kol, mec=BG, mew=2.5, zorder=6, alpha=0)
            s = 1 if gora else -1
            lt = sc.tekst(x, y + s * 0.5, lit, 44, kol, alpha=0, zorder=6)
            ot = sc.tekst(x, y + s * 1.0, opis, 20, GREY, "Inter", alpha=0, zorder=6)
            self.pkt.append((d, [dot, lt, ot]))
        self.ac, = ax.plot(fx([6, 23]), fy([p[6], p[23]]), color=GREEN, lw=2, ls=(0, (5, 4)), alpha=0, zorder=3)
        self.bpoz, = ax.plot(fx([16, 46]), fy([p[16]] * 2), color=GREY, lw=2, ls=(0, (6, 5)), alpha=0, zorder=2)
        self.bpoz_txt = sc.tekst(fx(46), fy(p[16]) + 0.25, "szczyt B", 20, GREY, "Inter", ha="right", alpha=0)
        self.wej, = ax.plot([fx(30)], [fy(entry)], "o", ms=18, color=GREEN, mec=BG, mew=2.5, zorder=7, alpha=0)
        self.ring, = ax.plot([], [], "o", mfc="none", mec=GREEN, mew=3, zorder=7)
        self.top1 = sc.tekst(W / 2, 8.15, "ZAMKNIĘCIE NAD B = TREND POTWIERDZONY", 46, GREEN, alpha=0)
        self.top2 = sc.tekst(W / 2, 8.15, f"KUPUJESZ NA ZAMKNIĘCIU · TP I SL PO {pl(a_pct)}%", 46, FG, alpha=0)
        # TP / SL
        x0, x1 = fx(30), fx(46)
        self.ztp = Rectangle((x0, fy(entry)), x1 - x0, fy(tp) - fy(entry), color=GREEN, alpha=0, lw=0, zorder=1)
        self.zsl = Rectangle((x0, fy(sl)), x1 - x0, fy(entry) - fy(sl), color=RED, alpha=0, lw=0, zorder=1)
        ax.add_patch(self.ztp)
        ax.add_patch(self.zsl)
        self.ltp, = ax.plot([x0, x1], [fy(tp)] * 2, color=GREEN, lw=2.5, alpha=0, zorder=2)
        self.lsl, = ax.plot([x0, x1], [fy(sl)] * 2, color=RED, lw=2.5, alpha=0, zorder=2)
        self.ttp = sc.tekst(x1, fy(tp) + 0.3, f"TAKE PROFIT +{pl(a_pct)}%", 30, GREEN, ha="right", alpha=0)
        self.tsl = sc.tekst(x1, fy(sl) - 0.3, f"STOP LOSS −{pl(a_pct)}%", 30, RED, ha="right", alpha=0)
        self.twej = sc.tekst(x0 - 0.3, fy(entry) + 0.38, "WEJŚCIE", 22, FG, "Inter", "semibold", ha="right",
                             alpha=0)
        self.hit, = ax.plot([fx(45)], [fy(tp)], "o", ms=18, color=GREEN, mec=BG, mew=2.5, zorder=7, alpha=0)

    @staticmethod
    def _ring(ring, x, y, t, t0):
        u = lin(t, t0, t0 + 0.7)
        if 0 < u < 1:
            ring.set_data([x], [y])
            ring.set_markersize(18 + 50 * u)
            ring.set_alpha(1 - u)
        else:
            ring.set_data([], [])

    def faza_abc(self, t, T0=0.3, T1=4.5) -> None:
        """Linia do dnia 30 (zamknięcie nad B) między T0 a T1, potem napis u góry."""
        self.l1.do(lin(t, T0, T1))
        td = lambda d: T0 + (T1 - T0) * d / 30  # noqa: E731
        for d, els in self.pkt:
            a = gladko(t, td(d) + 0.05, td(d) + 0.35)
            for e in els:
                e.set_alpha(a)
        self.ac.set_alpha(0.9 * gladko(t, td(23) + 0.3, td(23) + 0.7))
        b = gladko(t, td(16) + 0.5, td(16) + 0.9)
        self.bpoz.set_alpha(0.9 * b)
        self.bpoz_txt.set_alpha(b)
        self.wej.set_alpha(1.0 if t >= T1 else 0.0)
        self._ring(self.ring, self.fx(30), self.fy(self.entry), t, T1)
        self.top1.set_alpha(gladko(t, T1 + 0.2, T1 + 0.6))

    def faza_tp(self, t) -> None:
        self.faza_abc(INF)
        self.top1.set_alpha(1 - gladko(t, 0.2, 0.5))
        self.top2.set_alpha(gladko(t, 0.5, 0.9))
        z = gladko(t, 0.5, 1.1)
        self.ztp.set_alpha(0.16 * z)
        self.zsl.set_alpha(0.16 * z)
        for e in (self.ltp, self.lsl, self.tsl, self.twej):
            e.set_alpha(gladko(t, 0.7, 1.2))
        self.ttp.set_alpha(gladko(t, 0.7, 1.2))
        # poziom B kończy się na wejściu, żeby nie wchodził w strefy TP i SL
        self.bpoz.set_data(self.fx([16, 46 - 16 * z]), self.fy([self.p[16]] * 2))
        self.bpoz_txt.set_alpha(1 - z)
        self.l2.do(lin(t, 1.8, 4.8))
        self.hit.set_alpha(1.0 if t >= 4.8 else 0.0)
        self._ring(self.ring, self.fx(45), self.fy(self.tp), t, 4.8)
        u = lin(t, 4.8, 5.4)
        self.ttp.set_fontsize(30 * (1 + 0.25 * np.sin(np.pi * u)))


def a_regula_abc(D):
    sc = Scena()
    r = RegulaABC(sc, _prog_zlota(D))
    sc.tekst(W / 2, 0.45, "ilustracja", 18, GREY, "Inter")
    return sc, r.faza_abc, 8.0


def a_tp_sl(D):
    sc = Scena()
    r = RegulaABC(sc, _prog_zlota(D))
    sc.tekst(W / 2, 0.45, "ilustracja", 18, GREY, "Inter")
    return sc, r.faza_tp, 7.5


def a_typowy_ruch(D):
    """„Kontynuacja jest wtedy, gdy cena poruszy się dalej o swój typowy ruch z dwóch tygodni. Dla złota to 3,4%,
    dla SPX 3,7%.”: nagłówek i dwie karty, liczby (próg z summary.csv) odliczane od zera."""
    try:
        df = D.s5()
        progi = [float(wiersz(df, ZLOTO_5)["prog_pct"]), float(wiersz(df, "S&P 500")["prog_pct"])]
    except Brak:
        progi = [3.39, 3.68]
    sc = Scena()
    tyt = sc.tekst(W / 2, 7.75, "TYPOWY RUCH Z DWÓCH TYGODNI", 60, alpha=0)
    karty = []
    for i, (nazwa, v) in enumerate(zip(["ZŁOTO", "SPX"], progi)):
        x = 1.3 + i * 7.0
        t0 = 0.6 + 0.5 * i
        els = [sc.panel(x, 1.6, 6.4, 4.9, PANEL, r=0.25, alpha=0),
               sc.tekst(x + 3.2, 5.5, nazwa, 54, GREY, alpha=0)]
        liczba = sc.tekst(x + 3.2, 3.55, "", 190, GREEN, alpha=0)
        kreska, = sc.ax.plot([], [], color=GREEN, lw=4, solid_capstyle="round", alpha=0.6)
        karty.append((els, liczba, kreska, x, v, t0))

    def update(t):
        a = gladko(t, 0.1, 0.5)
        tyt.set_alpha(a)
        tyt.set_y(7.75 + 0.2 * (1 - a))
        for els, liczba, kreska, x, v, t0 in karty:
            u = gladko(t, t0, t0 + 0.5)
            for e in els:
                e.set_alpha(u)
            els[0].set_y(1.6 - 0.4 * (1 - u))
            els[1].set_y(5.5 - 0.4 * (1 - u))
            liczba.set_y(3.55 - 0.4 * (1 - u))
            c = gladko(t, t0 + 0.2, t0 + 1.4)        # odliczanie 0 → próg
            liczba.set_alpha(u)
            with jezyk.surowo():
                liczba.set_text(f"{pl(v * c)}%")
            w = 3.6 * gladko(t, t0 + 1.3, t0 + 1.8)
            kreska.set_data(([x + 3.2 - w / 2, x + 3.2 + w / 2], [2.0, 2.0]) if w > 0 else ([], []))

    return sc, update, 4.5


def a_sl_1do1(D):
    """„Jeśli cena zawróci o tę samą wartość, trend się nie utrzymał. Take profit i stop loss są więc tak samo daleko…”:
    start jak 1_03 (strefy TP i SL już są), cena jedzie w dół do stop lossu, potem strzałki: tyle samo w górę
    co w dół, napis RYZYKO DO ZYSKU 1 : 1 i „powyżej 50% = zysk”."""
    sc = Scena()
    r = RegulaABC(sc, _prog_zlota(D))
    sc.tekst(W / 2, 0.45, "ilustracja", 18, GREY, "Inter")
    fx, fy, e, tp, sl = r.fx, r.fy, r.entry, r.tp, r.sl
    # spadek po wejściu: lekkie odbicie, potem w dół do SL (dzień 42)
    kn = [(30, e), (32, e + 0.35 * (tp - e)), (35, e - 0.3 * (e - sl)), (37, e - 0.1 * (e - sl)),
          (40, e - 0.7 * (e - sl)), (42, sl)]
    dni = np.arange(30, 43)
    kd, kp = zip(*kn)
    p = np.interp(dni, kd, kp) + np.random.default_rng(7).normal(0, 4, len(dni))
    p[[d - 30 for d in kd]] = kp
    p[1:-1] = np.clip(p[1:-1], sl + 6, tp - 15)
    spad = Linia(sc.ax, fx(dni), fy(p), color=FG, lw=3.5, zorder=4)
    hit, = sc.ax.plot([fx(42)], [fy(sl)], "o", ms=18, color=RED, mec=BG, mew=2.5, zorder=7, alpha=0)
    ring, = sc.ax.plot([], [], "o", mfc="none", mec=RED, mew=3, zorder=7)
    # strzałki: od wejścia w górę do TP i w dół do SL, ta sama długość
    xa = fx(44.2)
    s_gora, = sc.ax.plot([], [], color=GREEN, lw=5, solid_capstyle="butt", zorder=8)
    s_dol, = sc.ax.plot([], [], color=RED, lw=5, solid_capstyle="butt", zorder=8)
    g_gora, = sc.ax.plot([], [], "^", ms=20, color=GREEN, zorder=8)
    g_dol, = sc.ax.plot([], [], "v", ms=20, color=RED, zorder=8)
    kropka, = sc.ax.plot([xa], [fy(e)], "o", ms=12, color=FG, zorder=9, alpha=0)
    rr = Napis(sc, W / 2, 8.0, [("RYZYKO DO ZYSKU ", FG), ("1 : 1", GREEN)], 56)
    pod = sc.tekst(W / 2, 7.45, "skuteczność powyżej 50% = teoretycznie zysk", 26, GREY, "Inter", alpha=0)
    T_SL, T_STR, T_RR, T_POD = 2.6, 3.2, 4.0, 5.2

    def update(t):
        r.faza_tp(1.6)                       # stan 1_03 tuż przed ruchem ceny po wejściu
        r.l2.do(0)
        r.hit.set_alpha(0)
        r.ring.set_data([], [])
        spad.do(lin(t, 0.3, T_SL))
        hit.set_alpha(1.0 if t >= T_SL else 0.0)
        RegulaABC._ring(ring, fx(42), fy(sl), t, T_SL)
        u = lin(t, T_SL, T_SL + 0.6)
        r.tsl.set_fontsize(30 * (1 + 0.25 * np.sin(np.pi * u)))
        r.top2.set_alpha(1 - gladko(t, T_RR - 0.4, T_RR))
        v = gladko(t, T_STR, T_STR + 0.7)
        kropka.set_alpha(gladko(t, T_STR - 0.2, T_STR))
        if v > 0:
            yg, yd = fy(e) + (fy(tp) - fy(e)) * v, fy(e) - (fy(e) - fy(sl)) * v
            s_gora.set_data([xa, xa], [fy(e), yg - 0.12])
            s_dol.set_data([xa, xa], [fy(e), yd + 0.12])
            g_gora.set_data([xa], [yg - 0.1])
            g_dol.set_data([xa], [yd + 0.1])
        else:
            for a in (s_gora, s_dol, g_gora, g_dol):
                a.set_data([], [])
        a_rr = gladko(t, T_RR, T_RR + 0.4)
        rr.pokaz(rr.n, a_rr)
        pod.set_alpha(gladko(t, T_POD, T_POD + 0.5))

    return sc, update, 7.5


def a_powyzej_50(D):
    """„Take profit i stop loss są więc tak samo daleko, a to oznacza, że każda skuteczność powyżej 50% daje
    teoretycznie zysk”: po lewej TP i SL tej samej długości, po prawej wynik na transakcję w zależności od
    skuteczności (2p − 1): linia przecina zero dokładnie w 50%, poniżej strata, powyżej zysk. Schemat."""
    sc = Scena()
    ax = sc.ax
    # TP i SL: strzałki tej samej długości od linii wejścia
    XA, YE, L = 2.3, 4.4, 2.0
    ax.plot([XA - 0.85, XA + 0.85], [YE, YE], color=DIM, lw=3, solid_capstyle="round", zorder=2)
    s_gora, = ax.plot([], [], color=GREEN, lw=6, solid_capstyle="butt", zorder=3)
    s_dol, = ax.plot([], [], color=RED, lw=6, solid_capstyle="butt", zorder=3)
    g_gora, = ax.plot([], [], "^", ms=24, color=GREEN, zorder=3)
    g_dol, = ax.plot([], [], "v", ms=24, color=RED, zorder=3)
    t_tp = sc.tekst(XA + 0.5, YE + L / 2, "TP", 40, GREEN, ha="left", alpha=0)
    t_sl = sc.tekst(XA + 0.5, YE - L / 2, "SL", 40, RED, ha="left", alpha=0)
    # wykres: wynik na transakcję = (2p − 1) × ruch; skala pionowa umowna
    X0, X1, LO, HI, Y0, K = 5.6, 15.0, 35.0, 65.0, 4.4, 8.6
    fx = lambda p: X0 + (X1 - X0) * (np.asarray(p) - LO) / (HI - LO)  # noqa: E731
    fy = lambda p: Y0 + K * (2 * np.asarray(p) / 100 - 1)  # noqa: E731
    osie = []
    osie += ax.plot([X0, X1], [Y0, Y0], color=FG, lw=2, alpha=0, zorder=2)
    osie.append(sc.tekst(X0 - 0.3, Y0, "0", 30, FG, "Inter", "semibold", ha="right", alpha=0))
    YB = 1.15
    osie += ax.plot([X0, X1], [YB, YB], color=DIM, lw=2.5, alpha=0)
    ticks = {}
    for p in (40, 50, 60):
        osie += ax.plot([fx(p)] * 2, [YB - 0.09, YB + 0.09], color=DIM, lw=2.5, alpha=0)
        ticks[p] = sc.tekst(fx(p), YB - 0.42, f"{p}%", 24, GREY, "Inter", alpha=0)
        osie.append(ticks[p])
    osie.append(sc.tekst(X1, YB + 0.42, "skuteczność", 22, GREY, "Inter", ha="right", alpha=0))
    pion, = ax.plot([fx(50)] * 2, [YB + 0.15, fy(HI) + 0.3], color=FG, lw=2, ls=(0, (5, 5)), alpha=0, zorder=1)
    ps = np.linspace(LO, HI, 241)
    xs, ys = fx(ps), fy(ps)
    segs = [np.array([[xs[i], ys[i]], [xs[i + 1], ys[i + 1]]]) for i in range(len(ps) - 1)]
    kol = [GREEN if (ps[i] + ps[i + 1]) / 2 > 50 else RED for i in range(len(ps) - 1)]
    lc = LineCollection([], linewidths=5, capstyle="round", zorder=4)
    ax.add_collection(lc)
    pola = []
    for c_ in (RED, GREEN):
        pole = Polygon(np.zeros((3, 2)), closed=True, color=c_, alpha=0.22, lw=0, zorder=1, visible=False)
        ax.add_patch(pole)
        pola.append(pole)

    def wypelnij(p_do):
        """Pole między linią a zerem od 35% do p_do: czerwone pod zerem, zielone nad."""
        for pole, a_, b_ in ((pola[0], LO, min(p_do, 50.0)), (pola[1], 50.0, p_do)):
            if b_ <= a_:
                pole.set_visible(False)
                continue
            pp = np.linspace(a_, b_, 30)
            pole.set_xy(np.column_stack([np.r_[fx(pp), fx(b_), fx(a_)], np.r_[fy(pp), Y0, Y0]]))
            pole.set_visible(True)
    kropka, = ax.plot([], [], "o", ms=22, mec=BG, mew=3, zorder=6)
    t_str = sc.tekst(fx(40.5), Y0 - 0.55, "STRATA", 50, RED, alpha=0, zorder=5)
    t_zysk = sc.tekst(fx(59.5), Y0 + 0.55, "ZYSK", 50, GREEN, alpha=0, zorder=5)
    T_STRZ, T_OSIE, T_LIN = (0.3, 1.2), (1.5, 2.0), (2.2, 5.2)
    t_50 = T_LIN[0] + (T_LIN[1] - T_LIN[0]) * (50 - LO) / (HI - LO)

    def update(t):
        v = gladko(t, *T_STRZ)
        if v > 0:
            for s_, g_, kier in ((s_gora, g_gora, 1), (s_dol, g_dol, -1)):
                y_ = YE + kier * L * v
                s_.set_data([XA, XA], [YE, y_ - kier * 0.15])
                g_.set_data([XA], [y_ - kier * 0.12])
        a = gladko(t, T_STRZ[1] - 0.3, T_STRZ[1] + 0.1)
        t_tp.set_alpha(a)
        t_sl.set_alpha(a)
        o = gladko(t, *T_OSIE)
        for e in osie:
            e.set_alpha(o)
        u = lin(t, *T_LIN)
        k = int(len(segs) * u)
        lc.set_segments(segs[:k])
        lc.set_colors(kol[:k])
        if u > 0:
            p = LO + (HI - LO) * u
            wypelnij(p)
            kropka.set_data([fx(p)], [fy(p)])
            kropka.set_color(GREEN if p > 50 else RED if p < 50 else FG)
        else:
            kropka.set_data([], [])
        puls = np.sin(np.pi * lin(t, t_50, t_50 + 0.8))
        pion.set_alpha(o * (0.35 + 0.5 * puls))
        ticks[50].set_color(mix(GREY, FG, max(puls, gladko(t, t_50, t_50 + 0.3))))
        ticks[50].set_fontsize(24 * (1 + 0.35 * puls))
        t_str.set_alpha(gladko(t, T_LIN[0] + 0.6, T_LIN[0] + 1.0))
        t_zysk.set_alpha(gladko(t, t_50 + 0.5, t_50 + 0.9))

    return sc, update, 7.0


# ============================================================
# 2. JEST JEDEN PROBLEM
# ============================================================

def a_longi_shorty(D):
    df = D.s5()
    zl, razem = wiersz(df, ZLOTO_5), wiersz(df, POOLED)
    n5 = n_w_puli_5(df)
    sc = Scena(dane=True)
    sc.tekst(W / 2, 8.2, "TREND Z KSIĄŻKI: LONGI KONTRA SHORTY", 50)
    sc.tekst(W / 2, 7.5, "jak często cena doszła do take profitu przed stop lossem", 24, GREY, "Inter")
    lo, hi, X0, X1 = 35.0, 65.0, 4.4, 15.2
    fx = lambda v: X0 + (X1 - X0) * (v - lo) / (hi - lo)  # noqa: E731
    x50 = fx(50)
    ax = sc.ax
    ax.plot([x50, x50], [1.75, 6.95], color=FG, lw=2, ls=(0, (5, 5)), alpha=0.45, zorder=1)
    sc.tekst(x50, 1.4, "50% = na zero, bo TP i SL są tak samo daleko", 20, GREY, "Inter")
    grupy = [("ZŁOTO", zl, 6.15, 5.3, 1.0), (f"{count_text(n5, 'RYNEK', 'RYNKI', 'RYNKÓW')} RAZEM", razem, 3.45, 2.6, 3.4)]
    elems = []
    for nazwa, row, y_l, y_s, t0 in grupy:
        g = sc.tekst(0.6, (y_l + y_s) / 2, nazwa, 40, ha="left", alpha=0)
        for y, kol, pct, n, napis, kier, dt in [
                (y_l, GREEN, row["wygrane_w_gore_pct"], row["zdarzenia_w_gore"], "LONGI", 1, 0.4),
                (y_s, RED, row["wygrane_w_dol_pct"], row["zdarzenia_w_dol"], "SHORTY", -1, 1.0)]:
            if pct != pct:
                raise Brak(f"brak wyniku {napis.lower()} dla {row['rynek']}")
            bar = Rectangle((x50, y - 0.3), 0, 0.6, color=kol, lw=0, zorder=2)
            ax.add_patch(bar)
            lab = sc.tekst(x50 + kier * 0.15, y, napis, 20, BG, "Inter", "semibold",
                           ha="left" if kier > 0 else "right", alpha=0, zorder=3)
            val = sc.tekst(0, y, f"{pl(pct)}%", 36, kol, ha="left" if kier > 0 else "right", alpha=0)
            nn = sc.tekst(0, y - 0.47, count_text(n, "sygnał", "sygnały", "sygnałów"), 18, GREY, "Inter",
                          ha="left" if kier > 0 else "right", alpha=0)
            elems.append((g, bar, lab, val, nn, pct, kier, t0, t0 + dt))

    def update(t):
        for g, bar, lab, val, nn, pct, kier, tg, tb in elems:
            g.set_alpha(gladko(t, tg, tg + 0.4))
            u = gladko(t, tb, tb + 1.0)
            w = abs(fx(pct) - x50) * u
            bar.set_x(x50 if kier > 0 else x50 - w)
            bar.set_width(w)
            lab.set_alpha(gladko(t, tb + 0.4, tb + 0.8))
            a = gladko(t, tb + 0.8, tb + 1.2)
            xe = x50 + kier * (w + 0.18)
            val.set_x(xe)
            val.set_alpha(a)
            nn.set_x(xe + kier * 0.03)
            nn.set_alpha(a)

    return sc, update, 8.5


def _transakcje(x: np.ndarray, wej: np.ndarray, a: float):
    """Losowe longi: wygrana, gdy cena najpierw wzrośnie o a (log), przegrana, gdy spadnie o a."""
    e_l, r_l, w_l = [], [], []
    for e in wej:
        d = x[e + 1:] - x[e]
        hit = np.flatnonzero(np.abs(d) >= a)
        if hit.size:
            e_l.append(e)
            r_l.append(e + 1 + hit[0])
            w_l.append(d[hit[0]] > 0)
    return np.array(e_l), np.array(r_l), np.array(w_l, bool)


def a_schody(D):
    # Ten sam szum dwa razy: raz bez dryfu, raz z dryfem złota (log +0,044%/dzień ≈ ×12 w 22 lata).
    # Ziarno 32: wyniki blisko teorii (50% i 56,1% = 1 / (1 + exp(−2·μ·a / σ²))).
    N, SIG, MU, A, P = 2520, 0.011, 0.00044, 0.0339, 0.08
    rng = np.random.default_rng(32)
    z = rng.standard_normal(N) * SIG
    z -= z.mean()
    sciezki = [np.r_[0, np.cumsum(z)], np.r_[0, np.cumsum(z + MU)]]
    wej = np.flatnonzero(rng.random(N) < P)
    sc = Scena()
    ax = sc.ax
    lo = min(s.min() for s in sciezki)
    hi = max(s.max() for s in sciezki)
    pad = (hi - lo) * 0.06
    Y0, Y1 = 2.55, 7.0
    fy = lambda v: Y0 + (Y1 - Y0) * (np.asarray(v) - lo + pad) / (hi - lo + 2 * pad)  # noqa: E731
    T0, T1 = 0.8, 9.0
    panele = []
    for k, (x, tyt) in enumerate(zip(sciezki, ["RYNEK BEZ SCHODÓW", "RYNEK ZE SCHODAMI JAK ZŁOTO"])):
        X0 = 0.7 + k * 7.8
        fx = lambda d, X0=X0: X0 + 6.8 * np.asarray(d) / N  # noqa: E731
        ax.plot([X0, X0 + 6.8], [fy(0)] * 2, color=DIM, lw=1.5, ls=(0, (4, 4)), zorder=1)
        sc.tekst(X0 + 3.4, 7.6, tyt, 34)
        linia = Linia(ax, fx(np.arange(N + 1)), fy(x), color=FG, lw=1.6, zorder=3)
        e, r, w = _transakcje(x, wej, A)
        kropki = ax.scatter([], [], s=34, zorder=4, linewidths=0)
        licznik = sc.tekst(X0 + 3.4, 1.95, "", 32, GREY)
        duzy = sc.tekst(X0 + 3.4, 0.95, f"{proc0(100 * w.mean())}", 84, GREEN if k else GREY, alpha=0)
        panele.append(dict(linia=linia, e=e, r=r, w=w, fx=fx, x=x, kropki=kropki, licznik=licznik, duzy=duzy))
    podpis = sc.tekst(W / 2, 8.45, "Ten sam szum. Jedyna różnica: schody.", 30, FG, "Inter", "semibold", alpha=0)
    sc.tekst(W / 2, 0.22, "symulacja: ten sam losowy wykres na 10 lat, raz płaski, raz z dryfem jak złoto · "
             "losowe wejścia long, TP = SL = 3,4%", 16, GREY, "Inter")

    def update(t):
        u = lin(t, T0, T1)
        dzien = u * N
        for k, p in enumerate(panele):
            p["linia"].do(u)
            ok = p["r"] <= dzien
            if ok.any():
                p["kropki"].set_offsets(np.column_stack([p["fx"](p["e"][ok]), fy(p["x"][p["e"][ok]])]))
                p["kropki"].set_facecolors([GREEN if v else RED for v in p["w"][ok]])
            else:
                p["kropki"].set_offsets(np.empty((0, 2)))
            n, wy = int(ok.sum()), int(p["w"][ok].sum())
            p["licznik"].set_text(f"TRAFIONE: {wy} Z {n}" if n else "")
            p["duzy"].set_alpha(gladko(t, 9.4 + 0.4 * k, 9.8 + 0.4 * k))
        podpis.set_alpha(gladko(t, 10.8, 11.4))

    return sc, update, 14.0


def a_trend_czy_schody(D):
    sc = Scena()
    size, y = 150, 3.95
    sc_panel = sc.panel(1.0, 3.4, 14.0, 2.65, BG, alpha=0, r=0.3, ec=DIM, lw=2, zorder=1)
    slowa = [(jezyk.tr(w), col) for w, col in [("TREND", GREEN), ("CZY", GREY), ("SCHODY?", FG)]]
    with jezyk.surowo():                          # słowa już przetłumaczone, mierzone bez słownika
        spacja = sc.szer("TREND X", 150) - sc.szer("TRENDX", 150)
        szer_slow = lambda sz: sum(sc.szer(w, sz) for w, _ in slowa) + 2 * spacja * sz / 150  # noqa: E731
        if szer_slow(size) > 13.4:               # po angielsku „TREND OR ESCALATOR?” jest dłuższe
            size *= 13.4 / szer_slow(size)
        xs = W / 2 - szer_slow(size) / 2
        teksty = []
        for w, col in slowa:
            ww = sc.szer(w, size)
            teksty.append(sc.tekst(xs + ww / 2, y, w, size, col, va="baseline", alpha=0, zorder=2))
            xs += ww + spacja * size / 150

    def update(t):
        sc_panel.set_alpha(0.92 * gladko(t, 0.0, 0.3))
        for i, tx in enumerate(teksty):
            u = lin(t, 0.35 + 0.6 * i, 0.6 + 0.6 * i)
            tx.set_alpha(u)
            tx.set_fontsize(size * (1 + 0.25 * (1 - u) ** 2))

    return sc, update, 4.5


class PanelWyscigu:
    """Połowa ekranu: wykres rysowany dzień po dniu i trzy longi z wyścigiem do TP albo SL (po a%)."""

    def __init__(self, sc: Scena, X0, X1, knots, wejscia, a_pct, seed, abc=None):
        days = np.arange(knots[-1][0] + 1)
        kd, kp = zip(*knots)
        p = np.interp(days, kd, kp) + np.random.default_rng(seed).normal(0, 0.22, len(days))
        p[list(kd)] = kp
        for (d0, p0), (d1, p1) in zip(knots[:-1], knots[1:]):
            p[d0 + 1:d1] = np.clip(p[d0 + 1:d1], min(p0, p1) + 0.1, max(p0, p1) - 0.1)
        a = a_pct / 100
        x = np.log(p)
        self.rundy = []
        for e in wejscia:
            d = x[e + 1:] - x[e]
            hit = np.flatnonzero(np.abs(d) >= a)
            if not hit.size:
                raise ValueError("wyścig bez rozstrzygnięcia w ilustracji")
            self.rundy.append((e, e + 1 + hit[0], bool(d[hit[0]] > 0)))
        self.p, self.N = p, len(days)
        lo = min(p.min(), min(p[e] * np.exp(-a) for e in wejscia)) - 0.6
        hi = max(p.max(), max(p[e] * np.exp(a) for e in wejscia)) + 0.6
        self.fx = lambda d: X0 + (X1 - X0) * np.asarray(d) / (self.N - 1)
        self.fy = lambda v: 1.75 + (np.asarray(v) - lo) / (hi - lo) * 4.75
        fx, fy, ax = self.fx, self.fy, sc.ax
        self.linia = Linia(ax, fx(days), fy(p), color=FG, lw=3.0, zorder=4)
        self.el = []
        for e, h, won in self.rundy:
            tp, sl = p[e] * np.exp(a), p[e] * np.exp(-a)
            ztp = Rectangle((fx(e), fy(p[e])), fx(h) - fx(e), fy(tp) - fy(p[e]), color=GREEN, alpha=0, lw=0, zorder=1)
            zsl = Rectangle((fx(e), fy(sl)), fx(h) - fx(e), fy(p[e]) - fy(sl), color=RED, alpha=0, lw=0, zorder=1)
            ax.add_patch(ztp)
            ax.add_patch(zsl)
            ltp, = ax.plot(fx([e, h]), fy([tp, tp]), color=GREEN, lw=2, alpha=0, zorder=2)
            lsl, = ax.plot(fx([e, h]), fy([sl, sl]), color=RED, lw=2, alpha=0, zorder=2)
            wej, = ax.plot([fx(e)], [fy(p[e])], "o", ms=15, color=GREEN, mec=BG, mew=2.5, zorder=7, alpha=0)
            kol = GREEN if won else RED
            yh = fy(p[h])
            znak_ = sc.tekst(fx(h), yh + (0.55 if won else -0.55), "✓" if won else "✗", 40, kol, "DejaVu Sans",
                             "bold", alpha=0, zorder=8)
            kropka, = ax.plot([fx(h)], [yh], "o", ms=13, color=kol, mec=BG, mew=2, zorder=7, alpha=0)
            self.el.append(dict(z=[ztp, zsl], l=[ltp, lsl], wej=wej, znak=znak_, kropka=kropka, won=won))
        self.abc = []
        if abc:
            for trojka, bdo in abc:
                pk = []
                for d, lit, gora in zip(trojka, "ABC", (False, True, False)):
                    xx, yy = fx(d), fy(p[d])
                    kol = FG if gora else GREEN
                    dot, = ax.plot([xx], [yy], "o", ms=11, color=kol, mec=BG, mew=2, zorder=6, alpha=0)
                    lt = sc.tekst(xx, yy + (0.42 if gora else -0.42), lit, 30, kol, alpha=0, zorder=6)
                    pk.append((d, [dot, lt]))
                bl, = ax.plot(fx([trojka[1], bdo]), fy([p[trojka[1]]] * 2), color=GREY, lw=1.8,
                              ls=(0, (5, 4)), alpha=0, zorder=2)
                self.abc.append((pk, trojka[1], bl))
        self.licznik = sc.tekst((X0 + X1) / 2, 0.95, "", 40, GREY)

    def dzien(self, t, starty, T_WEJ, T_STOP, T_HIT, T_KON):
        ts, ds = [0.0], [0.0]
        for (e, h, _), s0 in zip(self.rundy, starty):
            ts += [s0, s0 + T_WEJ, s0 + T_STOP, s0 + T_HIT]
            ds += [ds[-1], e, e, h]
        ts.append(T_KON)
        ds.append(self.N - 1)
        return float(np.interp(t, ts, ds))

    def update(self, t, starty, T_WEJ, T_STOP, T_HIT, T_KON, t_zony):
        d = self.dzien(t, starty, T_WEJ, T_STOP, T_HIT, T_KON)
        self.linia.do(d / (self.N - 1))
        for pk, b, bl in self.abc:
            for dd, els in pk:
                for e_ in els:
                    e_.set_alpha(1.0 if d >= dd + 0.5 else 0.0)
            bl.set_alpha(0.9 if d >= b + 2 else 0.0)
        n = wy = 0
        for (e, h, won), s0, el in zip(self.rundy, starty, self.el):
            el["wej"].set_alpha(1.0 if d >= e else 0.0)
            z = gladko(t, s0 + t_zony, s0 + t_zony + 0.35)
            for r in el["z"]:
                r.set_alpha(0.15 * z)
            for ln in el["l"]:
                ln.set_alpha(0.9 * z)
            th = s0 + T_HIT
            el["kropka"].set_alpha(1.0 if t >= th else 0.0)
            u = lin(t, th, th + 0.3)
            el["znak"].set_alpha(u)
            el["znak"].set_fontsize(40 * (1 + 0.6 * (1 - u) ** 2))
            if t >= th:
                n += 1
                wy += won
        self.licznik.set_text(f"TRAFIONE: {wy} Z {n}" if n else "")
        self.licznik.set_color(FG if n else GREY)


def a_moneta_kontra_abc(D):
    """Lewa połowa: moneta decyduje o kupnie. Prawa: A-B-C z książki. Obie: TP = SL = próg, wynik 2 z 3."""
    a_pct = _prog_zlota(D)
    sc = Scena()
    ax = sc.ax
    L0, L1, R0, R1 = 0.6, 7.5, 8.5, 15.4
    ax.plot([W / 2, W / 2], [0.6, 8.6], color=DIM, lw=2)
    sc.tekst((L0 + L1) / 2, 8.2, "RZUT MONETĄ", 46)
    sc.tekst((L0 + L1) / 2, 7.6, "orzeł = kupuję", 22, GREY, "Inter")
    sc.tekst((R0 + R1) / 2, 8.2, "TREND Z KSIĄŻKI", 46)
    sc.tekst((R0 + R1) / 2, 7.6, "A-B-C, zamknięcie nad B = kupuję", 22, GREY, "Inter")
    sc.tekst(W / 2, 0.25, f"ilustracja · tylko longi · TP i SL po {pl(a_pct)}%", 16, GREY, "Inter")
    lewa = PanelWyscigu(sc, L0, L1, [
        (0, 100), (5, 98.8), (9, 99.6), (13, 98.4), (18, 101.4), (24, 103.4),
        (28, 101.2), (33, 103.3), (38, 102.4), (42, 101.0), (48, 98.8),
        (53, 100.3), (58, 99.3), (64, 100.6), (69, 99.6), (75, 102.8), (81, 104.3), (84, 103.6)],
        [9, 38, 64], a_pct, seed=11)
    prawa = PanelWyscigu(sc, R0, R1, [
        (0, 100), (4, 97.6), (10, 101.3), (15, 99.2), (19, 101.8), (26, 105.6),
        (30, 102.9), (36, 106.8), (41, 104.7), (45, 107.2), (50, 105.0), (55, 103.3),
        (59, 102.4), (64, 105.9), (69, 103.9), (73, 106.4), (80, 110.2), (84, 109.6)],
        [19, 45, 73], a_pct, seed=5,
        abc=[((4, 10, 15), 19), ((30, 36, 41), 45), ((59, 64, 69), 73)])
    monety = [Moneta(ax, lewa.fx(e), 7.0, 0.3, "O", size=24) for e, _, _ in lewa.rundy]
    ringi = [ax.plot([], [], "o", mfc="none", mec=GREEN, mew=3, zorder=7)[0] for _ in range(2)]
    T0, RUNDA = 0.8, 4.6
    T_WEJ, T_STOP, T_HIT = 1.7, 2.8, 4.0
    starty = [T0 + RUNDA * i for i in range(3)]
    T_KON = starty[-1] + RUNDA

    def update(t):
        lewa.update(t, starty, T_WEJ, T_STOP, T_HIT, T_KON, 2.1)
        prawa.update(t, starty, T_WEJ, T_STOP, T_HIT, T_KON, 1.9)
        for m, s0 in zip(monety, starty):
            m.update(t, s0 + T_WEJ - 0.05, 0.5, 0.35)
        for ring, panel in zip(ringi, (lewa, prawa)):
            ring.set_data([], [])
            for (e, _, _), s0 in zip(panel.rundy, starty):
                u = lin(t, s0 + T_WEJ, s0 + T_WEJ + 0.7)
                if 0 < u < 1:
                    ring.set_data([panel.fx(e)], [panel.fy(panel.p[e])])
                    ring.set_markersize(15 + 45 * u)
                    ring.set_alpha(1 - u)

    return sc, update, T_KON + 2.0


# ---------- ruchome schody z dolarami ----------

def a_schody_dolary(D):
    """Wykres jak schody ruchome: w dołkach dolary, schody jadą w górę, na górze dolar
    zamienia się w banknot i wpada do worka, który rośnie (ilustracja)."""
    sc = Scena()
    ax = sc.ax
    X0, X1, Y0, Y1 = 0.8, 11.0, 1.35, 7.25
    nach = (Y1 - Y0) / (X1 - X0)
    P, A = 2.0, 0.9
    xs = np.linspace(X0, X1, 500)

    def profil(u):
        f = np.mod(u, P) / P
        sk = np.where(f < 0.35, A * np.sin(np.pi / 2 * f / 0.35), A * (1 - (f - 0.35) / 0.65))
        return sk + 0.05 * np.sin(2 * np.pi * u * 1.7) + 0.035 * np.sin(2 * np.pi * u * 3.3 + 1.0)

    def cena(x, przes):
        return Y0 + nach * (np.asarray(x) - X0) + profil(np.asarray(x) - X0 - 0.9 - przes)

    # konstrukcja schodów: poręcz i podstawa (stoją, jedzie tylko wykres)
    gx = np.array([X0, X1])
    ax.plot(gx, Y0 + nach * (gx - X0) + A + 0.75, color=GREY, lw=4, solid_capstyle="round", zorder=1)
    for xp in np.linspace(X0 + 0.4, X1 - 0.4, 6):
        yp = Y0 + nach * (xp - X0)
        ax.plot([xp, xp], [yp + A + 0.3, yp + A + 0.75], color=DIM, lw=2.5, zorder=1)
    pod = Polygon([(X0, Y0 - 0.25), (X1, Y1 - 0.25), (X1, Y1 - 1.0), (X0, Y0 - 1.0)], closed=True,
                  fc=PANEL, ec=DIM, lw=2, zorder=0)
    ax.add_patch(pod)
    ln, = ax.plot([], [], color=FG, lw=3.5, solid_capstyle="round", solid_joinstyle="round", zorder=4)

    V, T_RUCH, ROZB = 0.9, 1.9, 0.8

    def przes(t):
        if t < T_RUCH:
            return 0.0
        if t < T_RUCH + ROZB:
            return V * (t - T_RUCH) ** 2 / (2 * ROZB)
        return V * (ROZB / 2 + t - T_RUCH - ROZB)

    KONIEC = 14.5
    tt = np.linspace(0, KONIEC, 3000)
    pp = np.array([przes(t) for t in tt])
    # dołek k jest w x = X0 + 0.9 + k·P + przesunięcie
    dolki = []
    for k in range(-8, 5):
        x_start = X0 + 0.9 + k * P
        x_wej = X0 + 0.25
        t_wej = 1.0 + 0.12 * k if x_start >= x_wej else float(np.interp(x_wej - x_start, pp, tt))
        t_gora = float(np.interp(X1 - x_start, pp, tt)) if X1 - x_start <= pp[-1] else INF
        kolo = Ellipse((0, 0), 0.62, 0.62, fc=GREEN, ec=BG, lw=2.5, zorder=6, visible=False)
        ax.add_patch(kolo)
        txt = sc.tekst(0, 0, "$", 30, BG, zorder=7, alpha=0)
        bank = FancyBboxPatch((0, 0), 0.95, 0.5, boxstyle="round,pad=0,rounding_size=0.06", fc=GREEN, ec=BG,
                              lw=2, zorder=8, visible=False)
        ax.add_patch(bank)
        btxt = sc.tekst(0, 0, "$", 26, BG, zorder=9, alpha=0)
        dolki.append(dict(x0=x_start, t_wej=t_wej, t_gora=t_gora, kolo=kolo, txt=txt, bank=bank, btxt=btxt))
    przyloty = sorted(d["t_gora"] + 0.85 for d in dolki if d["t_gora"] < KONIEC)

    # worek
    BX, GRUNT = 13.75, 0.9
    worek = Ellipse((BX, 0), 1.0, 1.0, fc=YELLOW, ec=BG, lw=3, zorder=5)
    szyja = Polygon([(0, 0)] * 4, closed=True, fc=YELLOW, ec=BG, lw=3, zorder=4)
    wiazanie, = ax.plot([], [], color=BG, lw=5, solid_capstyle="round", zorder=6)
    ax.add_patch(worek)
    ax.add_patch(szyja)
    wtxt = sc.tekst(BX, 0, "$", 50, BG, zorder=7)

    def skala(t):
        s = 1.0
        for tp in przyloty:
            u = lin(t, tp, tp + 0.45)
            if u > 0:
                s += 0.2 * (u + 0.35 * np.sin(np.pi * u))
        return s

    def ustaw_worek(t):
        s = skala(t)
        a = gladko(t, 0.6, 1.2)
        h = 1.35 * s
        worek.set_center((BX, GRUNT + h / 2))
        worek.width, worek.height = 1.5 * s, h
        top = GRUNT + h * 0.96
        szyja.set_xy([(BX - 0.2 * s, top - 0.25 * s), (BX + 0.2 * s, top - 0.25 * s), (BX + 0.42 * s, top + 0.48 * s),
                      (BX - 0.42 * s, top + 0.48 * s)])
        wiazanie.set_data([BX - 0.24 * s, BX + 0.24 * s], [top + 0.06 * s] * 2)
        wtxt.set_position((BX, GRUNT + h * 0.46))
        wtxt.set_fontsize(50 * s)
        for e in (worek, szyja):
            e.set_alpha(a)
        wiazanie.set_alpha(a)
        wtxt.set_alpha(a)
        return BX, top + 0.45 * s

    def update(t):
        p = przes(t)
        u = lin(t, 0.2, 1.0)
        n = max(2, int(len(xs) * u))
        ln.set_data(xs[:n], cena(xs[:n], p)) if u > 0 else ln.set_data([], [])
        wx, wy = ustaw_worek(t)
        for d in dolki:
            x = d["x0"] + p
            pokaz = t >= d["t_wej"] and t < d["t_gora"] + 0.2 and X0 + 0.1 <= x <= X1 + 0.05
            a = gladko(t, d["t_wej"], d["t_wej"] + 0.3) * (1 - lin(t, d["t_gora"], d["t_gora"] + 0.2))
            xk = min(x, X1)
            yk = float(cena(xk, p)) + 0.36
            d["kolo"].set_visible(pokaz and a > 0)
            d["kolo"].set_center((xk, yk))
            d["kolo"].set_alpha(a)
            d["txt"].set_position((xk, yk - 0.02))
            d["txt"].set_alpha(a if pokaz else 0)
            # banknot: z góry schodów po łuku do worka
            v = lin(t, d["t_gora"], d["t_gora"] + 0.85)
            if 0 < v < 1:
                sx, sy = X1, Y1 + 0.3
                bx = sx + (wx - sx) * v
                by = sy + (wy - sy) * v + 1.4 * 4 * v * (1 - v)
                sk = 1 - 0.45 * v ** 2
                w, h = 0.95 * sk, 0.5 * sk
                d["bank"].set_visible(True)
                d["bank"].set_bounds(bx - w / 2, by - h / 2, w, h)
                d["btxt"].set_position((bx, by - 0.02))
                d["btxt"].set_fontsize(26 * sk)
                d["btxt"].set_alpha(1)
            else:
                d["bank"].set_visible(False)
                d["btxt"].set_alpha(0)

    return sc, update, KONIEC


# ---------- shorty jadą pod prąd ----------

def _wyscigi(mu, sig, a, n_dni, ile, gora, seed0=0):
    """Ścieżki od wejścia do pierwszego dotknięcia ±a (log), wszystkie rozstrzygnięte w n_dni.
    Szuka ziarna, przy którym dokładnie `gora` z `ile` ścieżek dochodzi najpierw do +a."""
    for seed in range(seed0, seed0 + 5000):
        rng = np.random.default_rng(seed)
        out = []
        while len(out) < ile:
            x = np.r_[0, np.cumsum(rng.normal(mu, sig, n_dni))]
            hit = np.flatnonzero(np.abs(x) >= a)
            if hit.size and hit[0] <= n_dni:
                h = hit[0]
                x = x[:h + 1].copy()
                x[-1] = a if x[-1] > 0 else -a
                out.append(x)
        if sum(p[-1] > 0 for p in out) == gora:
            return out
    raise ValueError("nie znaleziono ziarna")


def a_shorty_pod_prad(D):
    """Ten sam wyścig do ±3,4% oglądany przez longa i shorta. Schody (średni wzrost złota)
    przechylają wyścig w górę: long częściej trafia TP, short częściej SL (symulacja).
    44 wejścia: short 20 z 44 = 45,5% jak w tabeli TV (shorty na złocie), long 24 z 44 = 54,5%.
    Długość klipu jak w pierwszej wersji (40 wejść), żeby plik podmienił się w DaVinci bez zmian na osi."""
    a_pct = _prog_zlota(D)
    a = a_pct / 100
    MU, SIG, NDNI, ILE = 0.00044, 0.011, 90, 44
    sciezki = _wyscigi(MU, SIG, a, NDNI, ILE, gora=24)
    sc = Scena()
    ax = sc.ax
    X0, X1, YM = 2.2, 11.0, 4.45
    SY = 1.95 / a
    fx = lambda d: X0 + (X1 - X0) * np.asarray(d) / NDNI  # noqa: E731
    fy = lambda v: YM + SY * np.asarray(v)  # noqa: E731
    elem_poz = []
    for v, kol_l, kol_s, t_l, t_s in [(a, GREEN, RED, "LONG: TAKE PROFIT", "SHORT: STOP LOSS"),
                                      (-a, RED, GREEN, "LONG: STOP LOSS", "SHORT: TAKE PROFIT")]:
        l, = ax.plot([X0, X1], [fy(v)] * 2, color=GREY, lw=2.5, alpha=0, zorder=2)
        s = 1 if v > 0 else -1
        e1 = sc.tekst(X0 + 0.1, fy(v) + s * 0.32, t_l, 22, kol_l, "Inter", "semibold", ha="left", alpha=0)
        e2 = sc.tekst(X0 + 0.1, fy(v) + s * 0.72, t_s, 22, kol_s, "Inter", "semibold", ha="left", alpha=0)
        e3 = sc.tekst(X1 + 0.1, fy(v), f"{'+' if v > 0 else '−'}{pl(a_pct)}%", 22, GREY, "Inter", ha="left",
                      alpha=0)
        elem_poz += [l, e1, e2, e3]
    wej, = ax.plot([X0], [YM], "o", ms=16, color=FG, mec=BG, mew=2.5, zorder=8, alpha=0)
    twej = sc.tekst(X0 - 0.15, YM, "WEJŚCIE", 20, FG, "Inter", "semibold", ha="right", alpha=0)
    # schody: średni wzrost złota od wejścia
    dni = np.arange(NDNI + 1)
    sch = Linia(ax, fx(dni), fy(MU * dni), color=YELLOW, lw=3, ls=(0, (6, 4)), zorder=3)
    stxt = sc.tekst(fx(NDNI) - 0.1, fy(MU * NDNI) - 0.35, "schody", 24, YELLOW, ha="right", alpha=0)
    linie = []
    T0, TEMPO = 3.4, 75.0
    koniec = lambda sc_, odst: max(T0 + odst * i + (len(p) - 1) / TEMPO for i, p in enumerate(sc_))  # noqa: E731
    T_STARY = koniec(_wyscigi(MU, SIG, a, NDNI, 40, gora=22), 0.19)   # koniec ostatniej ścieżki w wersji z 40
    lo_, hi_ = 0.0, 0.19                                                 # odstęp, przy którym 44 kończą się tak samo
    for _ in range(50):
        mid = (lo_ + hi_) / 2
        lo_, hi_ = (mid, hi_) if koniec(sciezki, mid) < T_STARY else (lo_, mid)
    ODST = lo_
    for i, p in enumerate(sciezki):
        kol = GREEN if p[-1] > 0 else RED
        lnk = Linia(ax, fx(np.arange(len(p))), fy(p), color=kol, lw=2.2, zorder=4)
        kr, = ax.plot([fx(len(p) - 1)], [fy(p[-1])], "o", ms=9, color=kol, mec=BG, mew=1.5, zorder=5, alpha=0)
        ts = T0 + ODST * i
        linie.append((lnk, kr, ts, ts + (len(p) - 1) / TEMPO, p[-1] > 0))
    T_KON = T_STARY
    # liczniki
    PX0 = 12.3
    sc.tekst(PX0, 6.35, "LONG", 40, GREEN, ha="left")
    sc.tekst(PX0, 3.75, "SHORT", 40, RED, ha="left")
    lt = sc.tekst(PX0, 5.65, "", 24, GREY, "Inter", ha="left")
    st = sc.tekst(PX0, 3.05, "", 24, GREY, "Inter", ha="left")
    lp = sc.tekst(PX0, 4.85, "", 54, GREEN, ha="left", alpha=0)
    sp = sc.tekst(PX0, 2.25, "", 54, RED, ha="left", alpha=0)
    sc.tekst(W / 2, 0.3, f"symulacja: dzienne wahania i średni wzrost jak złoto · TP i SL po {pl(a_pct)}% · "
             f"{ILE} losowych wejść", 16, GREY, "Inter")

    def update(t):
        a1 = gladko(t, 0.3, 0.8)
        for e in elem_poz:
            e.set_alpha(a1 * (0.9 if hasattr(e, "get_xydata") else 1))
        wej.set_alpha(a1)
        twej.set_alpha(a1)
        sch.do(lin(t, 1.6, 2.8))
        stxt.set_alpha(gladko(t, 2.6, 3.0))
        n = g = 0
        for lnk, kr, ts, te, up in linie:
            lnk.do(lin(t, ts, te))
            if t >= te:
                n += 1
                g += up
                lnk.ln.set_alpha(1 - 0.72 * lin(t, te, te + 0.6))
                kr.set_alpha(1 - 0.6 * lin(t, te, te + 0.6))
            else:
                lnk.ln.set_alpha(1)
                kr.set_alpha(0)
        lt.set_text(f"trafia: {g} z {n}" if n else "")
        st.set_text(f"trafia: {n - g} z {n}" if n else "")
        b = gladko(t, T_KON + 0.3, T_KON + 0.7)
        lp.set_text(f"{pl(100 * g / max(n, 1))}%")
        sp.set_text(f"{pl(100 * (n - g) / max(n, 1))}%")
        lp.set_alpha(b)
        sp.set_alpha(b)

    return sc, update, T_KON + 2.5


# ============================================================
# 3. PIĘĆDZIESIĄT MONET
# ============================================================

def a_jeden_dzien(D):
    sc = Scena()
    ax = sc.ax
    zmiany = [0.8, -1.3, 0.4, 1.6, -0.6, -1.1]               # prawdziwe dni (ilustracja), %
    knoty = [(0.3, 0.25), (0.2, 0.45), (0.35, 0.2), (0.25, 0.3), (0.4, 0.3), (0.3, 0.35)]
    rzuty = "OORROR"
    S = 0.55                                                   # jednostek sceny na 1%
    Y1, YM, Y3 = 6.35, 4.45, 2.2
    for y, tyt, opis in [(Y1, "PRAWDZIWY DZIEŃ", "złoto"), (YM, "RZUT MONETĄ", "orzeł = w górę, reszka = w dół"),
                         (Y3, "DZIEŃ Z MONETY", "ta sama wielkość ruchu")]:
        sc.tekst(0.5, y + 0.12, tyt, 28, ha="left")
        sc.tekst(0.5, y - 0.38, opis, 18, GREY, "Inter", ha="left")
    kol = []
    o1, o3 = Y1 - 0.25, Y3 - 0.35       # wykresy: każda świeca otwiera się na zamknięciu poprzedniej
    for k, (zm, (g, d), rz) in enumerate(zip(zmiany, knoty, rzuty)):
        x = 4.9 + 2.0 * k
        c1 = o1 + zm * S
        s1 = Swieca(ax, x, o1, max(o1, c1) + g * S, min(o1, c1) - d * S, c1)
        t1 = sc.tekst(x, 7.75, f"{znak(zm)}%", 22, GREEN if zm > 0 else RED, "Inter", "semibold", alpha=0)
        kier = 1 if rz == "O" else -1
        zm3 = abs(zm) * kier
        odwr = (zm > 0) != (kier > 0)
        g3, d3 = (d, g) if odwr else (g, d)
        c3 = o3 + zm3 * S
        s3 = Swieca(ax, x, o3, max(o3, c3) + g3 * S, min(o3, c3) - d3 * S, c3)
        t3 = sc.tekst(x, 0.95, f"{znak(zm3)}%", 22, GREEN if zm3 > 0 else RED, "Inter", "semibold", alpha=0)
        m = Moneta(ax, x, YM, 0.42, rz)
        # cienka linia od zamknięcia do otwarcia następnej świecy, żeby było widać ciągłość wykresu
        p1, = ax.plot([x, x + 2.0], [c1, c1], color=DIM, lw=1.5, ls=(0, (3, 3)), zorder=1, alpha=0)
        p3, = ax.plot([x, x + 2.0], [c3, c3], color=DIM, lw=1.5, ls=(0, (3, 3)), zorder=1, alpha=0)
        kol.append((s1, t1, m, s3, t3, p1, p3, k < len(zmiany) - 1))
        o1, o3 = c1, c3
    sc.tekst(W / 2, 0.3, "ilustracja: wielkość ruchu i knoty zostają z prawdziwego dnia, kierunek wybiera moneta",
             18, GREY, "Inter")

    def update(t):
        for k, (s1, t1, m, s3, t3, p1, p3, dalej) in enumerate(kol):
            tf = 1.9 + 1.2 * k
            s1.update(gladko(t, tf - 0.55, tf - 0.25))
            t1.set_alpha(gladko(t, tf - 0.45, tf - 0.15))
            m.update(t, tf, 0.55, 0.45)
            s3.update(gladko(t, tf + 0.6, tf + 0.95))
            t3.set_alpha(gladko(t, tf + 0.8, tf + 1.1))
            if dalej:
                p1.set_alpha(0.9 * gladko(t, tf - 0.25, tf + 0.1))
                p3.set_alpha(0.9 * gladko(t, tf + 0.95, tf + 1.25))

    return sc, update, 11.0


def a_rzuty(D):
    rz = D.rzuty()
    sc = Scena(dane=True)
    sc.panel(2.0, 0.55, 12.0, 8.2, BG, alpha=0.85, r=0.3, zorder=0)
    sc.tekst(W / 2, 8.05, f"{mw.N_DNI} RZUTÓW = {mw.N_DNI} DNI ZŁOTA", 54)
    monety = []
    for i, w in enumerate(rz):
        r_, c_ = divmod(i, 10)
        monety.append(Moneta(sc.ax, 3.05 + 1.1 * c_, 6.75 - 1.08 * r_, 0.42, w))
    orly = sc.tekst(7.7, 1.25, "", 44, GREEN, ha="right")
    sc.tekst(8.0, 1.25, "·", 44, GREY)
    reszki = sc.tekst(8.3, 1.25, "", 44, RED, ha="left")
    T0, KROK = 0.8, 0.24

    def update(t):
        n = 0
        for i, m in enumerate(monety):
            tl = T0 + KROK * i
            m.update(t, tl - 0.3, 0.3, 0.3)
            n += t >= tl
        o = rz[:n].count("O")
        orly.set_text(f"ORŁY: {o}")
        reszki.set_text(f"RESZKI: {n - o}")

    return sc, update, T0 + KROK * (mw.N_DNI - 1) + 2.2


def a_rzuty_wykres(D):
    rz = D.rzuty()
    okres, real = D.okres_zloto()
    moneta = mw.z_monety(real, rz)
    lo, hi = mw.wspolna_skala(moneta)    # własna skala: wykres z monety na cały kadr
    sc = Scena(dane=True)
    ax = sc.ax
    fy = lambda v: 2.25 + 5.2 * (v - lo) / (hi - lo)  # noqa: E731
    swiece, monety = [], []
    for k, (o, h, l_, c) in enumerate(moneta[["open", "high", "low", "close"]].to_numpy()):
        x = 1.05 + 0.285 * k
        swiece.append(Swieca(ax, x, fy(o), fy(h), fy(l_), fy(c), w=0.18, lw=2.0))
        kol = GREEN if rz[k] == "O" else RED
        monety.append(ax.add_patch(Ellipse((x, 1.5), 0.24, 0.24, color=kol, alpha=0, zorder=4)))
    sc.tekst(1.0, 8.3, "WYKRES Z MONETY", 54, ha="left")
    licznik = sc.tekst(15.05, 8.3, "", 26, GREY, "Inter", ha="right")
    o = rz.count("O")
    sc.tekst(W / 2, 0.6, f"Te same {mw.N_DNI} dni złota ({okres['od']} – {okres['do']}), kierunek każdego dnia "
             f"z rzutu ({count_text(o, 'orzeł', 'orły', 'orłów')}, {count_text(mw.N_DNI - o, 'reszka', 'reszki', 'reszek')}).",
             20, GREY, "Inter")
    T0, KROK = 0.6, 0.2

    def update(t):
        n = 0
        for k, (s, m) in enumerate(zip(swiece, monety)):
            tk = T0 + KROK * k
            s.update(gladko(t, tk, tk + 0.15))
            m.set_alpha(gladko(t, tk, tk + 0.15))
            n += t >= tk
        licznik.set_text(f"dzień {n} z {mw.N_DNI}" if n else "")

    return sc, update, T0 + KROK * (mw.N_DNI - 1) + 2.4


def a_pas(D, wariant: str = ""):
    """wariant "": całość. "chmura": tylko kropki i szary pas (bez złota), na „Na każdym z tych wykresów…”.
    "zloto": start od gotowej chmury z pasem, kropka złota, podkreślony pas i pieczątka werdyktu na „Remis.”."""
    razem = wariant == "razem"          # „Skuteczność trendu wynosi 51,2%…”: wynik wspólny wszystkich rynków
    if razem:
        sz = D.sz()
        row = wiersz(sz, POOLED)
        n_r = len(rynki_badania(sz))
    else:
        row = wiersz(D.s5(), ZLOTO_5)
    w = wynik(row)
    n = max(int(row["zdarzenia"]), 1)
    sc = Scena(dane=True)
    ax = sc.ax
    if razem:
        sc.tekst(W / 2, 8.25, f"{count_text(n_r, 'RYNEK', 'RYNKI', 'RYNKÓW')} RAZEM", 54)
        sc.tekst(W / 2, 7.55, "każda kropka to jeden zestaw wykresów z monety, po jednym na każdy rynek",
                 24, GREY, "Inter")
        lo, hi = zakres_pct(w.dol, w.gora, w.wynik, min_lo=45, min_hi=55, zapas=1)
    else:
        sc.tekst(W / 2, 8.25, "1000 WYKRESÓW Z MONETY", 54)
        sc.tekst(W / 2, 7.55, "każda kropka to jeden wykres: jak często cena szła dalej po potwierdzeniu trendu",
                 24, GREY, "Inter")
        lo, hi = zakres_pct(w.dol, w.gora, w.wynik, min_lo=35, min_hi=65, zapas=8)
    X0, X1, YA = 1.0, 15.0, 1.7
    fx = lambda p: X0 + (X1 - X0) * (np.asarray(p) - lo) / (hi - lo)  # noqa: E731
    ax.plot([X0, X1], [YA, YA], color=DIM, lw=2.5)
    for p in np.arange(lo, hi + 0.1, 1 if razem else 5):
        ax.plot([fx(p)] * 2, [YA - 0.08, YA + 0.08], color=DIM, lw=2.5)
        sc.tekst(fx(p), YA - 0.36, f"{p:.0f}%", 18, GREY, "Inter")
    # Rozkład z pasa w badaniu (średnia i pas 95%), wyniki co 1/n jak prawdziwe procenty trafień.
    rng = np.random.default_rng(7)
    step = 100 / n
    v = np.round(rng.normal(w.srodek, (w.gora - w.dol) / 3.92, 1000) / step) * step
    vals, counts = np.unique(v, return_counts=True)
    bin_w = fx(step) - fx(0)
    s = 0.115
    while True:
        m = max(1, int(bin_w / s))
        if np.ceil(counts.max() / m) * s <= 3.9 or s < 0.03:
            break
        s *= 0.92
    xs, ys, ts = np.zeros(1000), np.zeros(1000), np.zeros(1000)
    czasy = np.sort(rng.uniform(0.6, 5.2, 1000))
    kolejnosc = rng.permutation(1000)        # kropki spadają w losowej kolejności kolumn …
    i = 0
    przydzial = []
    for val, c in zip(vals, counts):
        for j in range(c):
            xs[i] = fx(val) + ((j % m) - (m - 1) / 2) * s
            ys[i] = YA + 0.16 + (j // m) * s
            przydzial.append((val, j, i))
            i += 1
    # … ale w każdej kolumnie od dołu do góry (żadna kropka nie wisi w powietrzu)
    los = czasy[kolejnosc]
    for val in vals:
        idx = [ii for vv, _, ii in przydzial if vv == val]
        ts[idx] = np.sort(los[idx])
    w_pasie = np.array([w.dol <= vv <= w.gora for vv, _, _ in przydzial])
    kropki = ax.scatter([], [], s=(s * PT * 0.82) ** 2, color=FG, linewidths=0, zorder=3)
    band = Rectangle((fx(w.dol), YA - 0.1), fx(w.gora) - fx(w.dol), 4.2, color=GREY, alpha=0, lw=0, zorder=1)
    ax.add_patch(band)
    band_txt = sc.tekst(W / 2, 0.75, f"moneta: średnio {pl(w.srodek)}%, 95 ze 100 wykresów w pasie "
                        f"{pl(w.dol)}–{pl(w.gora)}%", 24, GREY, "Inter", alpha=0)
    xt = float(fx(w.wynik))
    trend, = ax.plot([], [], color=KROPKA[w.stan], lw=4, zorder=5, solid_capstyle="round")
    trend_txt = sc.tekst(xt, 6.6, f"TREND: {pl(w.wynik)}%", 44, KROPKA[w.stan], alpha=0, zorder=6)
    st, c_ = (WERDYKT if wariant in ("zloto", "razem") else STEMPEL)[w.stan]
    x_st = xt + sc.szer(f"TREND: {pl(w.wynik)}%", 44) / 2 + (0.65 + sc.szer(st, 28) / 2 if wariant in ("zloto", "razem")
                                                             else 1.25)
    stamp = Pieczatka(sc, x_st, 6.6, st, c_, 28)
    rgba = np.array(to_rgba(FG, 0.6))
    with jezyk.surowo():
        T_band = band_txt.get_text()
        w_band = sc.szer(T_band, 24, "Inter")
        # dwa podkreślenia (Kamil 31.12): najpierw „średnio 52,6%”, potem zakres „42,5–62,4%”
        import re
        liczby = list(re.finditer(r"\d+[.,]\d+", T_band))
        i0 = T_band.rfind(" ", 0, T_band.rfind(" ", 0, liczby[0].start())) + 1   # słowo przed średnią
        i1 = T_band.find("%", liczby[0].end()) + 1
        i2, i3 = liczby[1].start(), T_band.find("%", liczby[2].end()) + 1
        x_band0 = W / 2 - w_band / 2
        odcinki = [(x_band0 + sc.szer(T_band[:a_], 24, "Inter"), x_band0 + sc.szer(T_band[:b_], 24, "Inter"))
                   for a_, b_ in ((i0, i1), (i2, i3))]
    podkr, = ax.plot([], [], color=FG, lw=3, solid_capstyle="round", zorder=6)
    podkr2, = ax.plot([], [], color=FG, lw=3, solid_capstyle="round", zorder=6)

    def update_zloto(t):
        # chmura i pas od początku; kropka złota na „A wynik?”, pas podkreślony na „Na wykresach z monety…”,
        # złoto podświetlone na „Złoto mieści się w zakresie”, pieczątka na „Remis.”
        update(INF, bez_zlota=True)
        # razem: „Skuteczność trendu… 51,2%” (trend), „a monety średnio…” (2,4 s), „Zakres monety…” (3,9 s),
        # „…trend się w nim mieści” (6,3 s), „Znowu remis.” (7,6 s)
        T_ = dict(trend=0.4, puls=3.7, p1=2.4, p2=3.9, mig=6.3, stamp=7.6) if razem else \
            dict(trend=0.8, puls=4.6, p1=4.8, p2=6.0, mig=9.2, stamp=11.0)
        puls = np.sin(np.pi * lin(t, T_["puls"], T_["puls"] + 1.2))
        band.set_alpha(0.25 + 0.2 * puls)
        for ln_, (xa, xb), ta in ((podkr, odcinki[0], T_["p1"]), (podkr2, odcinki[1], T_["p2"])):
            u = lin(t, ta, ta + 0.45)
            ln_.set_data(([xa, xa + (xb - xa) * u], [0.5, 0.5]) if u > 0 else ([], []))
        g = gladko(t, T_["trend"], T_["trend"] + 0.5)
        trend.set_data([xt, xt], [6.2, 6.2 - (6.2 - 1.55) * g]) if g > 0 else trend.set_data([], [])
        trend_txt.set_alpha(gladko(t, T_["trend"] + 0.5, T_["trend"] + 0.9))
        trend.set_linewidth(4 + 3 * np.sin(np.pi * lin(t, T_["mig"], T_["mig"] + 1.0)))
        stamp.pokaz(t, T_["stamp"])

    def update(t, bez_zlota=False):
        u = np.clip((t - ts) / 0.45, 0, 1)
        y = 7.1 - (7.1 - ys) * u ** 2
        widac = t >= ts
        kropki.set_offsets(np.column_stack([xs[widac], y[widac]]) if widac.any() else np.empty((0, 2)))
        b = gladko(t, 6.0, 6.8)
        band.set_alpha(0.25 * b)
        band_txt.set_alpha(b)
        cols = np.tile(rgba, (1000, 1))
        cols[~w_pasie, 3] = 0.6 - 0.42 * b
        cols[:, 3] *= np.clip(u * 4, 0, 1)
        kropki.set_facecolors(cols[widac])
        if bez_zlota:
            return
        g = gladko(t, 7.4, 7.9)
        if g > 0:
            trend.set_data([xt, xt], [6.2, 6.2 - (6.2 - 1.55) * g])
        else:
            trend.set_data([], [])
        trend_txt.set_alpha(gladko(t, 7.9, 8.3))
        stamp.pokaz(t, 8.8)

    if wariant == "chmura":
        return sc, lambda t: update(t, bez_zlota=True), 9.5
    if wariant == "zloto":
        return sc, update_zloto, 13.5
    if razem:
        return sc, update_zloto, 9.5
    return sc, update, 11.5


# ---------- orzeł zostawia świecę, reszka ją odwraca ----------

class SwiecaOdwr:
    """Świeca liczona od otwarcia: rośnie (g 0→1) i może się odbić lustrzanie wokół otwarcia (m 1→−1)."""

    def __init__(self, ax, x, o, h, lo, c, w=0.55, lw=3.0):
        self.x, self.o, self.h, self.lo, self.c, self.w = x, o, h, lo, c, w
        self.wick, = ax.plot([], [], lw=lw, solid_capstyle="round", zorder=3)
        self.body = Rectangle((x - w / 2, o), w, 0, lw=0, zorder=4)
        ax.add_patch(self.body)

    def update(self, g: float, m: float = 1.0, min_h=0.03) -> None:
        if g <= 0:
            self.wick.set_data([], [])
            self.body.set_visible(False)
            return
        f = lambda v: self.o + (v - self.o) * g * m  # noqa: E731
        c = f(self.c)
        col = GREEN if (self.c - self.o) * m >= 0 else RED
        self.wick.set_color(col)
        self.body.set_color(col)
        self.body.set_visible(True)
        self.body.set_y(min(self.o, c))
        self.body.set_height(max(abs(c - self.o), min_h))
        self.wick.set_data([self.x, self.x], [f(self.lo), f(self.h)])


def a_orzel_reszka(D):
    """Wykres z monety budowany dzień po dniu: prawdziwa świeca złota schodzi na dół,
    orzeł ją zostawia, reszka odwraca (ta sama wielkość ruchu). Ilustracja."""
    zmiany = [0.8, -1.3, 0.5, 1.6, -0.6, -1.1, 0.9, 0.6]      # %, prawdziwe dni (ilustracja)
    knoty = [(0.3, 0.25), (0.2, 0.45), (0.35, 0.2), (0.25, 0.3), (0.4, 0.3), (0.3, 0.35), (0.25, 0.3), (0.3, 0.2)]
    rzuty = "ORORRORO"
    S = 0.42                                                    # jednostek sceny na 1%
    sc = Scena()
    ax = sc.ax
    YG, YM, YD = 6.55, 4.45, 1.65
    for y, tyt, opis in [(YG + 0.55, "PRAWDZIWE ZŁOTO", "dzień po dniu"),
                         (YM + 0.12, "RZUT MONETĄ", "orzeł zostaje, reszka odwraca"),
                         (YD + 0.55, "WYKRES Z MONETY", "ta sama wielkość ruchu")]:
        sc.tekst(0.5, y + 0.12, tyt, 28, ha="left")
        sc.tekst(0.5, y - 0.38, opis, 18, GREY, "Inter", ha="left")
    xs = [5.0 + 1.3 * k for k in range(len(zmiany))]
    gora, dol, monety, podpisy = [], [], [], []
    og, od = YG, YD
    for x, zm, (g, d), rz in zip(xs, zmiany, knoty, rzuty):
        cg = og + zm * S
        gora.append(SwiecaOdwr(ax, x, og, max(og, cg) + g * S, min(og, cg) - d * S, cg))
        cd = od + zm * S
        dol.append(SwiecaOdwr(ax, x, od, max(od, cd) + g * S, min(od, cd) - d * S, cd))
        monety.append(Moneta(ax, x, YM, 0.38, rz, size=26))
        podpisy.append(sc.tekst(x, YM - 0.62, "zostaje" if rz == "O" else "odwraca", 18,
                                GREY if rz == "O" else FG, "Inter", "semibold", alpha=0))
        og = cg
        od = od - zm * S if rz == "R" else cd   # następna świeca otwiera się na zamknięciu PO rzucie
    sc.tekst(W / 2, 0.3, "ilustracja: wielkość ruchu i knoty z prawdziwego dnia, kierunek wybiera moneta",
             18, GREY, "Inter")
    T0, KROK = 0.7, 1.55

    def update(t):
        for k, (sg, sd, m, p, rz) in enumerate(zip(gora, dol, monety, podpisy, rzuty)):
            tk = T0 + KROK * k
            sg.update(gladko(t, tk, tk + 0.3))
            m.update(t, tk + 0.35, 0.5, 0.35)
            sd.update(gladko(t, tk + 0.35, tk + 0.65),
                      1.0 if rz == "O" else 1 - 2 * gladko(t, tk + 0.95, tk + 1.3))
            p.set_alpha(gladko(t, tk + 0.9, tk + 1.1))

    return sc, update, T0 + KROK * len(zmiany) + 1.5


# ---------- S&P 500 na schodach, potem wykresy z monety ----------

def _monety_z(r: np.ndarray, seed: int) -> np.ndarray:
    """Wykres z monety jak w badaniu: r* = μ + ε·(r − μ), ε = ±1 z rzutu. Zwraca log-ceny od 0."""
    mu = r.mean()
    eps = np.random.default_rng(seed).choice([-1.0, 1.0], len(r))
    return np.r_[0, np.cumsum(mu + eps * (r - mu))]


def a_us500_monety(D, koniec=False):
    """koniec=True (3_06a): start z ostatniej klatki 3_06, potem 1000 wykresów, złoto i ich średnia gasną
    (trend znika), a schody zostają i się rozjaśniają.

    Złoto (XAUUSD, okres badania) z nałożonymi schodami (średni wzrost), potem kolejne wykresy z monety:
    inne dzień po dniu, ale na tych samych schodach. Na koniec 1000 wykresów z monety (rysowane z licznikiem,
    jak w narracji) i ich średnia. Pod osią klamra „N LAT” od pierwszego do ostatniego roku.
    Nazwa pliku zostaje 3_06_us500_monety (jest na timeline w DaVinci), choć od 23.12 to złoto jak w narracji."""
    row = wiersz(D.s5(), ZLOTO_5)
    cl = D.zamkniecia(ZLOTO_5, row["start"], row["koniec"])
    if cl is None or len(cl) < 100:
        raise Brak("brak zamknięć złota (XAUUSD) za okres badania")
    lg = np.log(cl.to_numpy())
    r = np.diff(lg)
    prawdziwy = lg - lg[0]
    N = len(prawdziwy)
    dryf = r.mean() * np.arange(N)
    # do pokazania trzy losowania, które najbliżej trzymają się schodów (z 2000), na tło 60 zwykłych
    odch = sorted((np.abs(_monety_z(r, s) - dryf).max(), s) for s in range(1, 2001))
    pokazowe = [_monety_z(r, s) for _, s in odch[:3]]
    N_TLO = 1000
    krok = max(1, N // 1200)
    idx = np.r_[np.arange(0, N, krok), N - 1]
    tlo = np.array([_monety_z(r, 10000 + s)[idx] for s in range(N_TLO)])   # tylko punkty do rysowania
    srednia = tlo.mean(axis=0)
    sc = Scena(dane=True)
    ax = sc.ax
    X0, X1, YB, YT = 1.0, 14.6, 1.75, 7.3
    wszystkie = [prawdziwy, dryf] + pokazowe
    lo = min(s.min() for s in wszystkie) - 0.1
    hi = max(s.max() for s in wszystkie) + 0.1
    fx = lambda i: X0 + (X1 - X0) * np.asarray(i) / (N - 1)  # noqa: E731
    fy = lambda v: YB + (YT - YB) * (np.asarray(v) - lo) / (hi - lo)  # noqa: E731
    okno = Rectangle((X0 - 0.05, YB - 0.05), X1 - X0 + 0.1, YT - YB + 0.1, transform=ax.transData, fc="none",
                     ec="none")
    ax.add_patch(okno)
    # lata: co 5 lat małe podpisy, pod spodem klamra od pierwszego do ostatniego roku z liczbą lat
    daty = cl.index
    for rok in range(daty[0].year + (5 - daty[0].year % 5) % 5, daty[-1].year + 1, 5):
        i = int(np.searchsorted(daty, pd.Timestamp(f"{rok}-01-01")))
        if 0.06 * N < i < 0.92 * N:
            sc.tekst(fx(i), YB - 0.35, str(rok), 18, GREY, "Inter")
    n_lat = int(round((daty[-1] - daty[0]).days / 365.25))
    YK = 0.95
    with jezyk.surowo():
        lat_s = count_text(n_lat, "ROK", "LATA", "LAT") if not jezyk.EN else f"{n_lat} YEARS"
        w_lat = sc.szer(lat_s, 40)
    xm = (X0 + X1) / 2
    klamra = [ax.plot([X0, xm - w_lat / 2 - 0.3], [YK, YK], color=FG, lw=2.5, alpha=0)[0],
              ax.plot([xm + w_lat / 2 + 0.3, X1], [YK, YK], color=FG, lw=2.5, alpha=0)[0],
              ax.plot([X0, X0], [YK - 0.18, YK + 0.18], color=FG, lw=2.5, alpha=0)[0],
              ax.plot([X1, X1], [YK - 0.18, YK + 0.18], color=FG, lw=2.5, alpha=0)[0]]
    with jezyk.surowo():
        lat_t = sc.tekst(xm, YK, lat_s, 40, FG, alpha=0)
        rok_t = [sc.tekst(X0, YB - 0.35, str(daty[0].year), 26, FG, "Inter", "semibold", alpha=0),
                 sc.tekst(X1, YB - 0.35, str(daty[-1].year), 26, FG, "Inter", "semibold", alpha=0)]
    # schody: stopnie wokół linii średniego wzrostu
    n_st = 11
    gr = np.linspace(0, N - 1, n_st + 1)
    sx, sy = [], []
    for k in range(n_st):
        yk = dryf[int((gr[k] + gr[k + 1]) / 2)]
        sx += [fx(gr[k]), fx(gr[k + 1])]
        sy += [fy(yk), fy(yk)]
    stopnie, = ax.plot(sx, sy, color=YELLOW, lw=4, alpha=0, zorder=2, solid_joinstyle="miter")
    stxt = sc.tekst(fx(N - 1), fy(dryf[-1]) - 0.45, "schody", 24, YELLOW, ha="right", alpha=0)
    xs_f = fx(idx)
    seg = [np.column_stack([xs_f, fy(m)]) for m in tlo]
    fan = LineCollection([], colors=[GREY], linewidths=1, zorder=1)
    fan.set_clip_path(okno)
    ax.add_collection(fan)
    licznik = sc.tekst(X0, 8.25, "", 56, ha="left", alpha=0)
    sr = Linia(ax, fx(idx), fy(srednia), color=GREEN, lw=3.5, zorder=5)
    srtxt = sc.tekst(X0 + 0.1, YT - 0.1, f"średnia z {N_TLO} wykresów z monety", 22, GREEN, "Inter", "semibold",
                     ha="left", alpha=0)
    glowna = Linia(ax, fx(idx), fy(prawdziwy[idx]), color=FG, lw=2.6, zorder=4)
    serie = [prawdziwy] + pokazowe
    nazwy = ["ZŁOTO", "MONETA 1", "MONETA 2", "MONETA 3"]
    etyk = [sc.tekst(X0, 8.25, nz, 56, ha="left", alpha=0) for nz in nazwy]
    sc.tekst(0.6, 0.3, f"{daty[0].year}–{daty[-1].year}, skala log. · wykres z monety: te same dzienne ruchy, "
             "kierunek z rzutu, średni wzrost zostaje", 16, GREY, "Inter", ha="left")
    T_RYS, T_SCH, T_M, ODST, T_FAN = (0.3, 2.8), (3.0, 3.8), 4.8, 2.0, 11.2
    T_SYP = 3.5                                     # 0 → 1000 wykresów, z przyspieszeniem

    def update(t):
        glowna.do(lin(t, *T_RYS))
        if t >= T_RYS[1]:
            y = serie[0]
            for k in range(1, len(serie)):
                u = gladko(t, T_M + ODST * (k - 1), T_M + ODST * (k - 1) + 0.8)
                if u > 0:
                    y = y + (serie[k] - y) * u
            glowna.ln.set_data(fx(idx), fy(y[idx]))
        a = gladko(t, *T_SCH)
        stopnie.set_alpha(0.9 * a)
        stxt.set_alpha(a)
        aktywna = 0
        for k in range(1, len(serie)):
            if t >= T_M + ODST * (k - 1) + 0.4:
                aktywna = k
        for k, e in enumerate(etyk):
            e.set_alpha(gladko(t, 0.0, 0.4) if k == aktywna else 0.0)
        kl = gladko(t, 0.8, 1.6)                     # klamra lat od początku rysowania
        for e in klamra + [lat_t] + rok_t:
            e.set_alpha(kl)
        f = gladko(t, T_FAN, T_FAN + 0.8)
        u = lin(t, T_FAN, T_FAN + T_SYP)
        k = int(round(N_TLO * u ** 2.2))
        if t >= T_FAN + T_SYP:
            k = N_TLO
        fan.set_segments(seg[:k])
        fan.set_alpha(float(np.clip(0.7 / np.sqrt(max(k, 1)), 0.035, 0.7)))
        glowna.ln.set_alpha(1 - 0.7 * f)
        licznik.set_alpha(gladko(t, T_FAN + 0.4, T_FAN + 0.8))
        licznik.set_text(count_text(max(k, 1), "WYKRES", "WYKRESY", "WYKRESÓW") + " Z MONETY")
        T_SR = T_FAN + T_SYP + 0.3
        sr.do(lin(t, T_SR, T_SR + 1.2))
        srtxt.set_alpha(gladko(t, T_SR + 1.0, T_SR + 1.4))
        for e in etyk:
            e.set_alpha(e.get_alpha() * (1 - f))

    T_KON = T_FAN + T_SYP + 4.5
    if not koniec:
        return sc, update, T_KON

    st_glow = [ax.plot(sx, sy, color=YELLOW, lw=lw_, alpha=0, zorder=2, solid_joinstyle="miter")[0]
               for lw_ in (22, 12)]

    def update_koniec(t):
        update(T_KON)
        f = gladko(t, 0.6, 2.4)                      # wykresy z monety i złoto gasną
        g = gladko(t, 1.6, 3.0)                      # średnia (trend) gaśnie za nimi
        fan.set_alpha(fan.get_alpha() * (1 - f))
        glowna.ln.set_alpha(glowna.ln.get_alpha() * (1 - f))
        licznik.set_alpha(1 - f)
        sr.ln.set_alpha(1 - g)
        srtxt.set_alpha(1 - g)
        h = gladko(t, 2.4, 3.4)                      # schody zostają i się rozjaśniają
        stopnie.set_alpha(0.9 + 0.1 * h)
        stopnie.set_linewidth(4 + 2.5 * h)
        for e, a_ in zip(st_glow, (0.06, 0.12)):
            e.set_alpha(a_ * h)
        stxt.set_fontsize(24 + 10 * h)
        stxt.set_position((fx(N - 1), fy(dryf[-1]) - 0.45 - 0.2 * h))

    return sc, update_koniec, 5.0


# ============================================================
# 4. TABLICA TREND : MONETA
# ============================================================

def fmt_cale(vals):
    return proc0(vals[0])


def fmt_trzy(vals):
    return " · ".join(proc0(v)[:-1] for v in vals) + "%"


def fmt_rok(vals):
    return f"{pl(vals[0])}%"


def rok_od(df: pd.DataFrame) -> str:
    starty = pd.to_datetime(rynki_badania(df)["start"], errors="coerce").dropna()
    return str(starty.min().year) if len(starty) else ""


def definicje_zrodlo(D):
    """Runda 3: wynik wszystkich rynków z --szeroki, a bez niego z 5 rynków."""
    try:
        sz = D.sz()
        return sz, len(rynki_badania(sz))
    except Brak:
        s5 = D.s5()
        return s5, n_w_puli_5(s5)


def rundy_dane(D, ile: int) -> list:
    rows = []
    if ile >= 1:
        r = wiersz(D.s5(), ZLOTO_5)
        w = wynik(r)
        rows.append(dict(trend=[w.wynik], moneta=[w.srodek], fmt=fmt_cale, stan=w.stan,
                         sub=f"trend z książki · złoto {str(r['start'])[:4]}–{str(r['koniec'])[:4]}"))
    if ile >= 2:
        sz = D.sz()
        w = wynik(wiersz(sz, POOLED))
        od = rok_od(sz)
        rows.append(dict(trend=[w.wynik], moneta=[w.srodek], fmt=fmt_cale, stan=w.stan,
                         sub=count_text(len(rynki_badania(sz)), "rynek", "rynki", "rynków") + (f" od {od} roku" if od else "")))
    if ile >= 3:
        src, _ = definicje_zrodlo(D)
        ws = [wynik(wiersz(src, POOLED, d)) for d, _, _ in DEFINICJE]
        st = [x.stan for x in ws]
        stan = 1 if st.count(1) >= 2 else -1 if st.count(-1) >= 2 else 0
        rows.append(dict(trend=[x.wynik for x in ws], moneta=[x.srodek for x in ws], fmt=fmt_trzy, stan=stan,
                         sub="4 tygodnie · SMA 200 · rok temu"))
    if ile >= 4:
        w = ts_wynik(ts_wiersz(D.ts(), TS_MONETA))
        rows.append(dict(trend=[w.wynik], moneta=[w.srodek], fmt=fmt_rok, stan=w.stan,
                         sub="momentum 12 mies. · zysk na rok"))
    return rows


class Tablica:
    Y = [6.05, 4.7, 3.35, 2.0]
    HR = 1.1
    XT, XM, XV = 7.0, 10.6, 13.55

    def __init__(self, sc: Scena, rows: list):
        self.sc, self.rows = sc, rows
        self.tr = sc.tekst(6.95, 8.15, "TREND", 64, GREEN, ha="right")
        self.l = sc.tekst(7.6, 8.15, "0", 72, FG, ha="right")
        sc.tekst(8.0, 8.2, ":", 72, DIM)
        self.p = sc.tekst(8.4, 8.15, "0", 72, FG, ha="left")
        sc.tekst(9.05, 8.15, "MONETA", 64, FG, ha="left")
        for x, s in [(self.XT, "trend"), (self.XM, "moneta"), (self.XV, "wynik rundy")]:
            sc.tekst(x, 7.05, s, 20, GREY, "Inter")
        self.r = []
        for i, y in enumerate(self.Y):
            pan = sc.panel(0.6, y - self.HR / 2, 14.8, self.HR, PANEL, r=0.14)
            tyt = sc.tekst(0.95, y + 0.17, f"{i + 1}. {RUNDY[i]}", 30, ha="left")
            sub = sc.tekst(0.95, y - 0.3, rows[i]["sub"] if i < len(rows) else "", 19, GREY, "Inter", ha="left")
            q1 = sc.tekst(self.XT, y, "?", 46, DIM)
            q2 = sc.tekst(self.XM, y, "?", 46, DIM)
            sep = sc.tekst((self.XT + self.XM) / 2, y + 0.04, ":", 46, DIM)
            el = dict(pan=pan, tyt=tyt, sub=sub, q1=q1, q2=q2, sep=sep)
            if i < len(rows):
                row = rows[i]
                for key, x in (("trend", self.XT), ("moneta", self.XM)):
                    final = row["fmt"](row[key])
                    size = sc.dopasuj(final, 46, 2.6)
                    w_f = sc.szer(final, size)
                    el[key] = sc.tekst(x - w_f / 2, y, "", size, FG, ha="left")
                s, c = WERDYKT[row["stan"]]
                el["stamp"] = Pieczatka(sc, self.XV, y, s, c, 26)
            self.r.append(el)
        self.baner = sc.panel(2.2, 0.32, 11.6, 0.95, PANEL, alpha=0, r=0.2, ec=GREY, lw=2)
        self.baner_txt = sc.tekst(W / 2, 0.8, self._podsumowanie(), 44, FG, alpha=0)

    def _podsumowanie(self) -> str:
        st = [r["stan"] for r in self.rows]
        czesci = []
        if st.count(0):
            czesci.append(count_text(st.count(0), "remis", "remisy", "remisów"))
        if st.count(1):
            czesci.append(count_text(st.count(1), "wygrana trendu", "wygrane trendu", "wygranych trendu"))
        if st.count(-1):
            czesci.append(count_text(st.count(-1), "wygrana monety", "wygrane monety", "wygranych monety"))
        return " · ".join(czesci).upper()

    def update(self, t, plan, baner_t=None) -> None:
        """plan[i] = (t_pojawienia, t_wpisania): -inf = już jest, inf = jeszcze nie."""
        wygr, przegr = 0, 0
        puls_l = puls_p = 0.0
        for i, el in enumerate(self.r):
            tp, tw = plan[i]
            a = gladko(t, tp, tp + 0.4)
            for k in ("pan", "tyt", "sep"):
                el[k].set_alpha(a)
            wpisane = t >= tw
            el["q1"].set_alpha(a if not wpisane else 0)
            el["q2"].set_alpha(a if not wpisane else 0)
            el["sub"].set_alpha(gladko(t, tw, tw + 0.4) if tw > -INF else a)
            if "trend" not in el:
                continue
            row = self.rows[i]
            for key, t0 in (("trend", tw), ("moneta", tw + 0.5)):
                u = 1.0 if tw == -INF else gladko(t, t0, t0 + 0.9)
                el[key].set_text(row["fmt"]([v * u for v in row[key]]) if t >= t0 else "")
            ts_ = tw + 1.6 if tw > -INF else -INF
            el["stamp"].ustaw(1.0 if tw == -INF else lin(t, ts_, ts_ + 0.28))
            if t >= ts_:
                wygr += row["stan"] == 1
                przegr += row["stan"] == -1
                if row["stan"] == 1:
                    puls_l = max(puls_l, 1 - lin(t, ts_, ts_ + 0.5))
                if row["stan"] == -1:
                    puls_p = max(puls_p, 1 - lin(t, ts_, ts_ + 0.5))
        self.l.set_text(str(wygr))
        self.p.set_text(str(przegr))
        self.l.set_fontsize(72 * (1 + 0.25 * puls_l))
        self.p.set_fontsize(72 * (1 + 0.25 * puls_p))
        if baner_t is not None:
            b = gladko(t, baner_t, baner_t + 0.5)
            self.baner.set_alpha(b)
            self.baner_txt.set_alpha(b)


def _tablica(runda: int):
    def scena(D):
        rows = rundy_dane(D, 4 if runda == 5 else runda)
        sc = Scena(dane=runda > 0)
        tb = Tablica(sc, rows)
        if runda == 0:
            plan, sek = [(0.5 + 0.45 * i, INF) for i in range(4)], 5.0
        elif runda == 5:
            plan, sek = [(-INF, -INF)] * 4, 6.0
        else:
            plan = [(-INF, -INF) if i < runda - 1 else (-INF, 0.6) if i == runda - 1 else (-INF, INF)
                    for i in range(4)]
            sek = 5.5

        def update(t):
            tb.update(t, plan, 0.8 if runda == 5 else None)

        return sc, update, sek
    return scena


BIT = 60 / 115                    # jedno uderzenie przy 115 BPM (muzyka z Artlist pod „wszystkie aktywa”)


def tys(n: int) -> str:
    """46000 → „46 000” (spacja co trzy cyfry, jak w polskim zapisie)."""
    return f"{int(n):,}".replace(",", " ")


def a_jedno_aktywo(D):
    """„Jedno aktywo to wciąż za mało, żeby wyciągać wnioski. Dlatego robimy to samo na 46 rynkach: indeksach,
    walutach, surowcach i obligacjach.”: samotny kafelek złota na środku, potem zjeżdża na swoje miejsce,
    a wokół niego pojawiają się pozostałe rynki z badania, grupa po grupie (podpis grupy zapala się na jej nazwę)."""
    zbadane = set(rynki_badania(D.sz())["rynek"])
    grupy = [(g, [n for n in nazwy if n in zbadane]) for g, nazwy in ets.SZEROKI.items()]
    grupy = [(g, n) for g, n in grupy if n]
    if not any("Złoto" in n for _, n in grupy):
        raise Brak("w summary.csv z --szeroki nie ma złota")
    sc = Scena(dane=True)
    ax = sc.ax
    KOL, TW, TH, DXT, DYT = 8, 1.45, 0.6, 1.57, 0.72
    GX0, GY0, PRZERWA = 3.45, 6.95, 0.28
    kafle, etyk, y = [], [], GY0
    for gi, (g, nazwy) in enumerate(grupy):
        y_g = []
        for k, nazwa in enumerate(nazwy):
            r, c = divmod(k, KOL)
            x, yy = GX0 + c * DXT, y - r * DYT
            y_g.append(yy)
            kafle.append(dict(nazwa=nazwa, gi=gi, x=x, y=yy))
        etyk.append(sc.tekst(GX0 - TW / 2 - 0.3, (max(y_g) + min(y_g)) / 2, g.upper(), 26, GREY, "Inter", "semibold",
                             ha="right", alpha=0))
        y = min(y_g) - DYT - PRZERWA
    for kf in kafle:
        zloto = kf["nazwa"] == "Złoto"
        kf["p"] = FancyBboxPatch((kf["x"] - TW / 2, kf["y"] - TH / 2), TW, TH, boxstyle="round,pad=0,rounding_size=0.08",
                                 fc=PANEL, ec=YELLOW if zloto else DIM, lw=3 if zloto else 1.5, alpha=0, zorder=3)
        ax.add_patch(kf["p"])
        nazwa = kf["nazwa"].replace("Obligacje korporacyjne", "korp.").replace("Obligacje ", "").replace(" (futures)", " fut.")
        nazwa = nazwa[:1].upper() + nazwa[1:]
        s = sc.dopasuj(jezyk.tr(nazwa), 17, TW - 0.16, "Inter")
        kf["t"] = sc.tekst(kf["x"], kf["y"], nazwa, s, FG if zloto else GREY, "Inter", "semibold" if zloto else "normal",
                           alpha=0, zorder=4)
        kf["s"] = s
    zl = next(k for k in kafle if k["nazwa"] == "Złoto")
    inne = [k for k in kafle if k is not zl]
    # kolejność pojawiania się: grupa po grupie, w grupie od lewej
    T_SOLO, T_ZJAZD, T_SIATKA, T_GRUPY = 0.2, (2.3, 3.0), (2.9, 4.4), [4.5, 5.0, 5.5, 6.0]
    SKALA = 3.2

    def update(t):
        # złoto: samo, duże na środku, potem zjeżdża do swojej grupy
        a = gladko(t, T_SOLO, T_SOLO + 0.4)
        m = gladko(t, *T_ZJAZD)
        k_ = SKALA + (1 - SKALA) * m
        cx = W / 2 + (zl["x"] - W / 2) * m
        cy = H / 2 + (zl["y"] - H / 2) * m
        zl["p"].set_bounds(cx - TW * k_ / 2, cy - TH * k_ / 2, TW * k_, TH * k_)
        zl["p"].set_alpha(a)
        zl["t"].set_position((cx, cy))
        zl["t"].set_fontsize(zl["s"] * k_)
        zl["t"].set_alpha(a)
        for i, kf in enumerate(inne):
            t0 = T_SIATKA[0] + (T_SIATKA[1] - T_SIATKA[0]) * i / max(len(inne) - 1, 1)
            u = gladko(t, t0, t0 + 0.25)
            kf["p"].set_alpha(u)
            kf["t"].set_alpha(u)
            kf["p"].set_y(kf["y"] - TH / 2 - 0.15 * (1 - u))
            kf["t"].set_y(kf["y"] - 0.15 * (1 - u))
        for gi, (e, tg) in enumerate(zip(etyk, T_GRUPY[:len(etyk)])):
            e.set_alpha(gladko(t, T_SIATKA[0] + 0.3 * gi, T_SIATKA[0] + 0.3 * gi + 0.4))
            puls = np.sin(np.pi * lin(t, tg, tg + 0.6))
            e.set_color(mix(GREY, FG, max(puls, 0.0) if t < tg + 0.6 else 0.35))
            for kf in kafle:
                if kf["gi"] == gi and kf is not zl:
                    kf["p"].set_edgecolor(mix(DIM, FG, 0.8 * puls))

    return sc, update, 7.5


def a_short_lepszy_powod(D):
    """„Nie oznacza to, że shorty nie mają sensu. Potrzebujesz po prostu lepszego powodu niż sam trend spadkowy.
    Czy jest wystarczająco dobry, sprawdzisz tak samo: porównaj swoje shorty z losowymi.”: SHORT z powodem
    „trend spadkowy” (przekreślony), w jego miejsce „lepszy powód?”, potem test: pas losowych shortów i kropka
    Twoich shortów, która musi wyjść ponad pas. Ilustracja, bez danych."""
    sc = Scena()
    ax = sc.ax
    # część 1: short i powód
    YS = 5.6
    short = sc.tekst(W / 2 - 0.5, YS + 1.0, "SHORT", 110, RED, alpha=0)
    x_str = W / 2 + sc.szer("SHORT", 110) / 2 + 0.1
    strz, = ax.plot([], [], color=RED, lw=9, solid_capstyle="butt")
    grot = Polygon(np.zeros((3, 2)), closed=True, color=RED, lw=0, visible=False)
    ax.add_patch(grot)
    pow1 = sc.tekst(W / 2, YS - 0.55, "powód: trend spadkowy", 40, FG, "Inter", "semibold", alpha=0)
    with jezyk.surowo():
        w1 = sc.szer(pow1.get_text(), 40, "Inter", "semibold")
    kr, = ax.plot([], [], color=RED, lw=6, solid_capstyle="round", zorder=6)
    pow2 = sc.tekst(W / 2, YS - 1.55, "lepszy powód?", 40, YELLOW, "Inter", "semibold", alpha=0)
    # część 2: test na tle losowych shortów
    X0, X1, YA, LO, HI = 2.0, 14.0, 2.0, 30.0, 70.0
    fx = lambda p: X0 + (X1 - X0) * (p - LO) / (HI - LO)  # noqa: E731
    os_ = ax.plot([X0, X1], [YA, YA], color=DIM, lw=2.5, alpha=0)
    tick = []
    for p in range(30, 71, 10):
        tick += ax.plot([fx(p)] * 2, [YA - 0.08, YA + 0.08], color=DIM, lw=2.5, alpha=0)
        tick.append(sc.tekst(fx(p), YA - 0.38, f"{p}%", 18, GREY, "Inter", alpha=0))
    B_LO, B_HI = 41.0, 49.0
    band = Rectangle((fx(B_LO), YA - 0.1), fx(B_HI) - fx(B_LO), 1.9, color=GREY, alpha=0, lw=0, zorder=1)
    ax.add_patch(band)
    band_t = sc.tekst((fx(B_LO) + fx(B_HI)) / 2, YA + 2.15, "losowe shorty", 26, GREY, "Inter", alpha=0)
    kropka, = ax.plot([], [], "o", ms=26, color=YELLOW, mec=BG, mew=3, zorder=5)
    kr_t = sc.tekst(0, YA + 1.0, "Twoje shorty", 26, YELLOW, "Inter", "semibold", alpha=0, zorder=5)
    ptaszek = _ptaszek(ax, fx(60) + 1.7, YA + 0.15, 0.8, GREEN, lw=12)
    opis = sc.tekst(W / 2, 0.55, "ilustracja", 18, GREY, "Inter", alpha=0)
    T_SH, T_P1, T_KR, T_P2, T_UP, T_TEST, T_KROPKA, T_PT = 0.2, 0.9, 2.3, 3.1, 5.0, 5.3, (6.3, 8.0), 8.2

    def update(t):
        # część 1 jedzie w górę i blednie, gdy zaczyna się test
        up = gladko(t, T_UP, T_UP + 0.6)
        dy = 1.3 * up
        a_sh = gladko(t, T_SH, T_SH + 0.35) * (1 - 0.55 * up)
        short.set_alpha(a_sh)
        short.set_y(YS + 1.0 + dy)
        v = gladko(t, T_SH + 0.3, T_SH + 0.8)
        if v > 0:
            y0, y1 = YS + 1.55 + dy, YS + 1.55 + dy - 1.2 * v
            strz.set_data([x_str + 0.35] * 2, [y0, y1 + 0.3])
            grot.set_xy([(x_str + 0.35, y1 - 0.05), (x_str + 0.05, y1 + 0.4), (x_str + 0.65, y1 + 0.4)])
            grot.set_visible(True)
        strz.set_alpha(a_sh)
        grot.set_alpha(a_sh)
        a1 = gladko(t, T_P1, T_P1 + 0.4) * (1 - 0.55 * up)
        pow1.set_alpha(a1)
        pow1.set_y(YS - 0.55 + dy)
        pow1.set_color(mix(FG, GREY, gladko(t, T_KR, T_KR + 0.4)))
        u = lin(t, T_KR, T_KR + 0.4)
        kr.set_data(([W / 2 - w1 / 2 - 0.1, W / 2 - w1 / 2 - 0.1 + (w1 + 0.2) * u], [YS - 0.52 + dy] * 2) if u > 0
                    else ([], []))
        kr.set_alpha(a1)
        a2 = gladko(t, T_P2, T_P2 + 0.35) * (1 - 0.3 * up)
        pow2.set_alpha(a2)
        pow2.set_y(YS - 1.55 + dy * 0.9)
        pow2.set_fontsize(40 * (1 + 0.3 * (1 - lin(t, T_P2, T_P2 + 0.3)) ** 2))
        # część 2
        o = gladko(t, T_TEST, T_TEST + 0.5)
        for e in os_ + tick:
            e.set_alpha(o)
        opis.set_alpha(o)
        band.set_alpha(0.3 * gladko(t, T_TEST + 0.3, T_TEST + 0.8))
        band_t.set_alpha(gladko(t, T_TEST + 0.3, T_TEST + 0.8))
        k = lin(t, *T_KROPKA)
        if k > 0:
            # kropka wpada w pas, chwilę w nim „waży się”, potem wychodzi ponad pas
            p = 45 + 15 * gladko(k, 0.45, 1.0) + 1.5 * np.sin(14 * k) * (1 - gladko(k, 0.3, 0.5)) * (k < 0.5)
            y = YA + 0.5 + 2.5 * (1 - gladko(k, 0, 0.25))
            kropka.set_data([fx(p)], [y])
            kr_t.set_position((fx(p), y + 0.55))
            kr_t.set_alpha(gladko(k, 0.1, 0.3))
        else:
            kropka.set_data([], [])
            kr_t.set_alpha(0)
        ptaszek(lin(t, T_PT, T_PT + 0.35))

    return sc, update, 10.0


def a_licznik(D):
    """Wejście w szeroki test, pod drop: 46 rynków × 1000 wykresów z monety, lata, licznik do 46 000."""
    sz = D.sz()
    rynki = rynki_badania(sz)
    n = len(rynki)
    if n == 0:
        raise Brak("w summary.csv z --szeroki nie ma pojedynczych rynków")
    n_sim = ets.N_SIM_SZEROKI
    od = rok_od(sz)
    konce = pd.to_datetime(rynki["koniec"], errors="coerce").dropna()
    do = str(konce.max().year) if len(konce) else ""
    trendy = int(wiersz(sz, POOLED)["zdarzenia"])

    sc = Scena(dane=True)
    slowo = count_text(n, "rynek", "rynki", "rynków").split(" ", 1)[1]
    kol = [(3.2, str(n), slowo), (8.0, tys(n_sim), "wykresów z monety na każdym"),
           (12.9, f"{od}–{do}" if od and do else "", "lata danych")]
    t_kol = [0.5 + 2 * BIT * k for k in range(3)]          # pierwsze uderzenie = drop
    duze, male = [], []
    for (x, s, opis) in kol:
        duze.append(sc.tekst(x, 6.35, s, 104, FG, alpha=0))
        male.append(sc.tekst(x, 5.05, opis, 28, GREY, "Inter", alpha=0))
    razy = sc.tekst(5.6, 6.35, "×", 60, DIM, "Inter", alpha=0)
    kreska, = sc.ax.plot([2.0, W - 2.0], [4.25, 4.25], color=DIM, lw=2.5, alpha=0)
    t_licz = t_kol[-1] + 2 * BIT
    t_stop = t_licz + 4 * BIT
    suma = n * n_sim
    licznik = sc.tekst(W / 2, 2.55, "0", 170, GREEN, alpha=0)
    pod = sc.tekst(W / 2, 1.3, "wykresów z monety", 34, GREY, "Inter", alpha=0)
    t_opis = t_stop + 2 * BIT
    opis = sc.tekst(W / 2, 0.6, f"na każdym ta sama reguła z książki · {tys(trendy)} trendów na prawdziwych "
                    f"rynkach", 22, GREY, "Inter", alpha=0)

    def uderz(txt, t, t0, size):
        u = lin(t, t0, t0 + 0.22)
        txt.set_alpha(u)
        txt.set_fontsize(size * (1 + 0.5 * (1 - u) ** 2))

    def update(t):
        for d, m, t0 in zip(duze, male, t_kol):
            uderz(d, t, t0, 104)
            m.set_alpha(gladko(t, t0 + 0.15, t0 + 0.5))
        razy.set_alpha(gladko(t, t_kol[1], t_kol[1] + 0.2))
        kreska.set_alpha(gladko(t, t_licz - BIT, t_licz))
        u = lin(t, t_licz, t_stop)
        licznik.set_alpha(gladko(t, t_licz, t_licz + 0.15))
        licznik.set_text(tys(round(suma * (1 - (1 - u) ** 3))))
        puls = lin(t, t_stop, t_stop + 0.35)
        licznik.set_fontsize(170 * (1 + 0.08 * np.sin(np.pi * puls)))
        pod.set_alpha(gladko(t, t_licz + 0.2, t_licz + 0.6))
        opis.set_alpha(gladko(t, t_opis, t_opis + 0.5))

    return sc, update, t_opis + 3.0


def a_runda1_rynki(D):
    df = D.s5()
    rynki = [(ZLOTO_5, "ZŁOTO"), ("Bitcoin", "BITCOIN"), ("EURUSD", "EUR/USD")]
    rows = [(wiersz(df, r), nazwa) for r, nazwa in rynki]
    ws = [wynik(r) for r, _ in rows]
    zakres = zakres_pct(*[x for w in ws for x in (w.dol, w.gora, w.wynik)], min_lo=30, min_hi=70, zapas=3)
    sc = Scena(dane=True)
    ax = sc.ax
    sc.tekst(W / 2, 8.4, "RUNDA 1: TREND Z KSIĄŻKI NA TRZECH RYNKACH", 44)
    elems = []
    for k, ((row, nazwa), w) in enumerate(zip(rows, ws)):
        y = 6.55 - 2.25 * k
        t0 = 0.4 + 4.6 * k
        nz = sc.tekst(0.6, y + 0.42, nazwa, 40, ha="left", alpha=0)
        lata = sc.tekst(0.6, y - 0.2, f"{str(row['start'])[:4]}–{str(row['koniec'])[:4]} · "
                        f"{count_text(w.n, 'sygnał', 'sygnały', 'sygnałów')}", 18, GREY, "Inter", ha="left", alpha=0)
        cl = D.zamkniecia(row["rynek"], row["start"], row["koniec"])
        mini = mnoz = None
        if cl is not None and len(cl) > 10:
            lg = np.log(cl.to_numpy())
            idx = np.linspace(0, len(lg) - 1, 160).astype(int)
            yy = (lg[idx] - lg[idx].min()) / max(lg[idx].max() - lg[idx].min(), 1e-9)
            mini = Linia(ax, np.linspace(3.55, 6.15, 160), y - 0.55 + 1.15 * yy, color=FG, lw=2, zorder=3)
            m = float(cl.iloc[-1] / cl.iloc[0])
            mnoz = sc.tekst(6.45, y, f"×{pl(m, 0 if m >= 10 else 1)}", 40, GREEN if m >= 1.5 else GREY,
                            ha="left", alpha=0)
        os_ = OsWyniku(sc, y - 0.05, zakres, 8.4, 15.2, w, stempel_x=14.35)
        elems.append((t0, nz, lata, mini, mnoz, os_))

    def update(t):
        for t0, nz, lata, mini, mnoz, os_ in elems:
            nz.set_alpha(gladko(t, t0, t0 + 0.3))
            lata.set_alpha(gladko(t, t0 + 0.1, t0 + 0.4))
            if mini is not None:
                mini.do(lin(t, t0 + 0.2, t0 + 1.2))
                mnoz.set_alpha(gladko(t, t0 + 1.2, t0 + 1.5))
            os_.update(t, t0 + 1.5, t0 + 1.9, t0 + 2.6, t0 + 3.3)

    return sc, update, 15.0


def a_definicje(D):
    src, n = definicje_zrodlo(D)
    ws = [wynik(wiersz(src, POOLED, d)) for d, _, _ in DEFINICJE]
    zakres = zakres_pct(*[x for w in ws for x in (w.dol, w.gora, w.wynik)], min_lo=40, min_hi=60, zapas=2)
    sc = Scena(dane=True)
    sc.tekst(W / 2, 8.3, "RUNDA 3: INNE DEFINICJE TRENDU", 48)
    sc.tekst(W / 2, 7.6, f"{count_text(n, 'rynek', 'rynki', 'rynków')} razem · szary pas = 95% wykresów z monety",
             24, GREY, "Inter")
    elems = []
    for k, ((_, tyt, opis), w) in enumerate(zip(DEFINICJE, ws)):
        y = 6.0 - 2.15 * k
        t0 = 0.5 + 3.3 * k
        a = sc.tekst(0.6, y + 0.3, tyt, 40, ha="left", alpha=0)
        b = sc.tekst(0.6, y - 0.3, opis, 20, GREY, "Inter", ha="left", alpha=0)
        os_ = OsWyniku(sc, y - 0.05, zakres, 7.6, 15.2, w, krok=5, stempel_x=14.35)
        elems.append((t0, a, b, os_))

    def update(t):
        for t0, a, b, os_ in elems:
            a.set_alpha(gladko(t, t0, t0 + 0.3))
            b.set_alpha(gladko(t, t0 + 0.1, t0 + 0.4))
            os_.update(t, t0 + 0.5, t0 + 0.8, t0 + 1.4, t0 + 1.9)

    return sc, update, 0.5 + 3.3 * 2 + 4.0


def a_trzy_definicje(D):
    """Trzy definicje trendu narysowane na wymyślonych wykresach: 1-2-3 na jednym kadrze, każda kończy się
    pieczątką TREND."""
    sc = Scena()
    ax = sc.ax
    rng = np.random.default_rng(7)
    SZ, ODST, X_START = 4.7, 0.45, 0.4
    Y0, Y1 = 2.0, 6.3
    T_KROK, T0 = 3.8, 0.4
    sceny, ramki = [], []

    def okno(k):
        x0 = X_START + k * (SZ + ODST)
        ramki.append(sc.panel(x0, 1.35, SZ, 6.0, alpha=0))
        return x0 + 0.3, x0 + SZ - 0.3

    def skala(p, x0, x1):
        lo, hi = p.min(), p.max()
        fx = lambda i: x0 + (x1 - x0) * np.asarray(i, float) / (len(p) - 1)  # noqa: E731
        fy = lambda v: Y0 + (Y1 - Y0) * (np.asarray(v, float) - lo) / (hi - lo)  # noqa: E731
        return fx, fy

    # 1) Donchian: boczniak, potem wybicie ponad szczyt z ostatnich 4 tygodni (20 sesji)
    x0, x1 = okno(0)
    n = 60
    i = np.arange(n)
    p = (10 + np.interp(i, [0, 12, 20, 30, 38, 46, 59], [0.9, 0.2, 0.7, 0.0, 0.8, 0.5, 3.4])
         + np.r_[rng.normal(0, 0.14, 46), rng.normal(0, 0.06, 14)])
    wyb = 46 + int(np.argmax(p[46:] > p[26:46].max()))     # pierwsza sesja nad szczytem z 20 poprzednich
    szczyt = p[wyb - 20:wyb].max()
    fx, fy = skala(p, x0, x1)
    l1 = Linia(ax, fx(np.arange(n)), fy(p), color=FG, lw=3.2, zorder=4)
    okno1 = Rectangle((fx(wyb - 20), Y0 - 0.15), fx(wyb) - fx(wyb - 20), Y1 - Y0 + 0.3, color=GREY, alpha=0,
                      lw=0, zorder=1)
    ax.add_patch(okno1)
    kres1, = ax.plot([fx(wyb - 20), x1], [fy(szczyt)] * 2, color=GREY, lw=2, ls=(0, (5, 4)), alpha=0, zorder=3)
    opis1 = sc.tekst((fx(wyb - 20) + fx(wyb)) / 2, Y0 - 0.4, "4 TYGODNIE", 18, GREY, "Inter", "semibold", alpha=0)
    sceny.append(dict(linia=l1, u_mark=(wyb + 1) / n, x=fx(wyb), y=fy(p[wyb]), dodatki=[okno1, kres1, opis1],
                      alfy=[0.22, 0.9, 1.0], tyt="NAJWYŻEJ OD 4 TYGODNI", xc=(x0 + x1) / 2))

    # 2) SMA 200: cena pod opadającą średnią, potem ją przebija
    x0, x1 = okno(1)
    n = 80
    i = np.arange(n)
    sma = 10 - 0.012 * i + 0.00015 * i ** 2
    odl = np.interp(i, [0, 20, 45, 58, 66, 79], [-1.0, -2.2, -1.6, -0.4, 0.5, 2.2])
    p = sma + odl + rng.normal(0, 0.18, n)
    prz = int(np.argmax((p > sma) & (i > 55)))
    fx, fy = skala(np.r_[p, sma], x0, x1)
    fx = lambda k, _x0=x0, _x1=x1: _x0 + (_x1 - _x0) * np.asarray(k, float) / (n - 1)  # noqa: E731
    l_sma = Linia(ax, fx(i), fy(sma), color=GREY, lw=2.6, zorder=3)
    l2 = Linia(ax, fx(i), fy(p), color=FG, lw=3.2, zorder=4)
    opis2 = sc.tekst(fx(4), fy(sma[4]) + 0.35, "SMA 200", 18, GREY, "Inter", "semibold", ha="left", alpha=0)
    sceny.append(dict(linia=l2, extra=l_sma, u_mark=(prz + 1) / n, x=fx(prz), y=fy(p[prz]), dodatki=[opis2],
                      alfy=[1.0], tyt="NAD ŚREDNIĄ Z 200 DNI", xc=(x0 + x1) / 2))

    # 3) Momentum 12 miesięcy: dziś wyżej niż rok temu
    x0, x1 = okno(2)
    n = 61
    i = np.arange(n)
    p = 10 + np.interp(i, [0, 10, 24, 38, 60], [0.5, 0.0, -1.0, 0.4, 2.4]) + rng.normal(0, 0.12, n)
    p[10] = 10.0
    p[-3:] = p[-4] + np.array([0.08, 0.16, 0.26])   # „dziś” na szczycie
    fx, fy = skala(p, x0, x1)
    r0 = 10
    kres3, = ax.plot([fx(r0), fx(n - 1)], [fy(p[r0])] * 2, color=GREY, lw=2, ls=(0, (5, 4)), alpha=0, zorder=3)
    strz3, = ax.plot([fx(n - 1)] * 2, [fy(p[r0]), fy(p[-1])], color=GREEN, lw=3.5, alpha=0, zorder=5)
    p_rok, = ax.plot([fx(r0)], [fy(p[r0])], "o", ms=13, color=GREY, alpha=0, zorder=6)
    t_rok = sc.tekst(fx(r0) - 0.1, fy(p[r0]) - 0.4, "ROK TEMU", 18, GREY, "Inter", "semibold", ha="right",
                    alpha=0)
    t_dzis = sc.tekst(fx(n - 1), fy(p[-1]) + 0.4, "DZIŚ", 18, FG, "Inter", "semibold", ha="right", alpha=0)
    l3 = Linia(ax, fx(i), fy(p), color=FG, lw=3.2, zorder=4)
    sceny.append(dict(linia=l3, u_mark=1.0, x=fx(n - 1), y=fy(p[-1]), dodatki=[p_rok, t_rok, kres3, strz3, t_dzis],
                      alfy=[1, 1, 0.9, 1, 1], tyt="WYŻEJ NIŻ ROK TEMU", xc=(x0 + x1) / 2, rok=r0 / (n - 1)))

    for k, s in enumerate(sceny):
        s["t0"] = T0 + T_KROK * k
        s["tyt_t"] = sc.tekst(s["xc"], 7.85, s["tyt"], sc.dopasuj(s["tyt"], 34, SZ - 0.3), alpha=0)
        s["nr"] = sc.tekst(s["xc"], 6.95, str(k + 1), 26, GREY, alpha=0)
        s["kolko"], = ax.plot([], [], "o", ms=34, mfc="none", mec=GREEN, mew=3.5, zorder=7)
        s["stamp"] = Pieczatka(sc, s["xc"], 0.75, "TREND", GREEN, 34)
    sc.tekst(W - 0.25, 0.2, "ilustracja", 16, GREY, "Inter", ha="right")

    def update(t):
        for s, ramka in zip(sceny, ramki):
            t0 = s["t0"]
            a = gladko(t, t0, t0 + 0.35)
            ramka.set_alpha(a)
            s["tyt_t"].set_alpha(a)
            s["nr"].set_alpha(a)
            if "extra" in s:
                s["extra"].do(lin(t, t0 + 0.2, t0 + 0.9))
            u = lin(t, t0 + 0.3, t0 + 2.3)
            s["linia"].do(u)
            # dodatki pojawiają się zaraz przed momentem sygnału (dla 3: punkt rok temu, gdy linia go mija)
            for j, (e, amax) in enumerate(zip(s["dodatki"], s["alfy"])):
                if "rok" in s:
                    start = s["rok"] if j < 2 else 0.96
                else:
                    start = s["u_mark"] - 0.25 if j == 0 or len(s["dodatki"]) == 1 else s["u_mark"] - 0.12
                e.set_alpha(amax * gladko(u, start, min(1.0, start + 0.08)) if u < 1 or start < 1 else amax)
            tm = t0 + 0.3 + 2.0 * s["u_mark"]
            c = lin(t, tm, tm + 0.3)
            if c > 0:
                s["kolko"].set_data([s["x"]], [s["y"]])
                s["kolko"].set_markersize(34 * (1.6 - 0.6 * c))
                s["kolko"].set_alpha(c)
            else:
                s["kolko"].set_data([], [])
            s["stamp"].pokaz(t, tm + 0.35)

    return sc, update, T0 + T_KROK * 3 + 1.2


def a_regula_funduszy(D):
    sc = Scena()
    ax = sc.ax
    knots = [(0, 0.0), (24, 0.35), (34, 0.42), (46, 0.05), (54, 0.0), (62, 0.12), (84, 0.45)]
    m = np.arange(85)
    p = np.interp(m, *zip(*knots)) + np.r_[0, np.cumsum(np.random.default_rng(21).normal(0, 0.018, 84))] * 0.6
    X0, X1, Y0, Y1 = 1.0, 15.0, 2.75, 6.75
    fx = lambda v: X0 + (X1 - X0) * np.asarray(v) / 84  # noqa: E731
    fy = lambda v: Y0 + (Y1 - Y0) * (np.asarray(v) - p.min()) / (p.max() - p.min())  # noqa: E731
    poz = np.zeros(85)                      # pozycja w miesiącu m+1 z sygnału na koniec miesiąca m
    poz[12:] = np.sign(p[12:] - p[:-12])
    kol_seg = [FG if mm < 12 else GREEN if poz[mm] > 0 else RED for mm in range(84)]
    segs = [np.array([[fx(mm), fy(p[mm])], [fx(mm + 1), fy(p[mm + 1])]]) for mm in range(84)]
    lc = LineCollection([], linewidths=3.2, zorder=4, capstyle="round")
    ax.add_collection(lc)
    pasek = []
    for mm in range(84):
        r = Rectangle((fx(mm), 1.55), fx(1) - fx(0), 0.42, lw=0, alpha=0,
                      color=DIM if mm < 12 else GREEN if poz[mm] > 0 else RED)
        ax.add_patch(r)
        pasek.append(r)
    sc.tekst(X0, 1.2, "pozycja w następnym miesiącu", 18, GREY, "Inter", ha="left", va="top")
    t_long = sc.tekst(4.3, 8.2, "WYŻEJ NIŻ ROK TEMU: KUPUJESZ", 36, GREEN, alpha=0.3)
    t_short = sc.tekst(11.7, 8.2, "NIŻEJ NIŻ ROK TEMU: SPRZEDAJESZ", 36, RED, alpha=0.3)
    kres, = ax.plot([], [], color=GREY, lw=2, ls=(0, (5, 4)), zorder=3)
    strz, = ax.plot([], [], lw=3, zorder=5)
    p_rok, = ax.plot([], [], "o", ms=12, color=GREY, zorder=6)
    p_teraz, = ax.plot([], [], "o", ms=14, color=FG, mec=BG, mew=2, zorder=6)
    t_12 = sc.tekst(0, 0, "12 MIESIĘCY", 20, GREY, "Inter", "semibold", alpha=0)
    sc.tekst(W / 2, 0.45, "co miesiąc, na każdym rynku osobno; wielkość pozycji według zmienności · ilustracja",
             18, GREY, "Inter")
    T0, T1 = 0.8, 11.8

    def update(t):
        c = 84 * lin(t, T0, T1)
        ci = int(np.floor(c))
        s_ = [segs[mm] for mm in range(min(ci, 84))]
        k_ = kol_seg[:min(ci, 84)]
        if ci < 84 and c > ci:
            r = c - ci
            a, b = segs[ci]
            s_.append(np.array([a, a + (b - a) * r]))
            k_.append(kol_seg[ci])
        lc.set_segments(s_)
        lc.set_colors(k_)
        for mm, r in enumerate(pasek):
            r.set_alpha(0.85 * lin(c, mm, mm + 1))
        if ci >= 12:
            x_t, y_t, x_r, y_r = fx(ci), fy(p[ci]), fx(ci - 12), fy(p[ci - 12])
            kolor = GREEN if p[ci] > p[ci - 12] else RED
            kres.set_data([x_r, x_t], [y_r, y_r])
            strz.set_data([x_t, x_t], [y_r, y_t])
            strz.set_color(kolor)
            p_rok.set_data([x_r], [y_r])
            p_teraz.set_data([x_t], [y_t])
            t_12.set_position(((x_r + x_t) / 2, y_r + (-0.3 if y_t >= y_r else 0.3)))   # po stronie bez linii
            t_12.set_alpha(1)
            t_long.set_alpha(1.0 if kolor == GREEN else 0.3)
            t_short.set_alpha(1.0 if kolor == RED else 0.3)
        else:
            for e in (kres, strz, p_rok, p_teraz):
                e.set_data([], [])
            t_12.set_alpha(0)

    return sc, update, 14.5


class Kapital:
    """Kapitał reguły z badań (skala logarytmiczna): zielona reguła, szary pas monety, szara linia zawsze long."""
    X0, X1, Y0, Y1 = 1.6, 15.3, 1.3, 7.0

    def __init__(self, sc: Scena, kap: pd.DataFrame, n_rynkow):
        self.sc, self.k = sc, kap
        ax = sc.ax
        n = len(kap)
        self.xs = self.X0 + (self.X1 - self.X0) * np.arange(n) / (n - 1)
        cols = ["tsmom", "zawsze_long", "moneta_pas_dol", "moneta_pas_gora"]
        lo, hi = np.log10(kap[cols].min().min()), np.log10(kap[cols].max().max())
        pad = (hi - lo) * 0.04
        self.lo, self.hi = lo - pad, hi + pad
        for v in [0.25, 0.5, 1, 2, 5, 10, 20, 50, 100, 200, 500, 1000]:
            if self.lo <= np.log10(v) <= self.hi:
                y = self.fy(v)
                ax.plot([self.X0, self.X1], [y, y], color="#1F242B", lw=1.2, zorder=0)
                sc.tekst(self.X0 - 0.12, y, f"{v:g}×".replace(".", ","), 18, GREY, "Inter", ha="right")
        lata = np.asarray(kap.index.year)
        for rok in range(lata.min(), lata.max() + 1):
            if rok % 5 == 0:
                i = int(np.argmax(lata == rok))
                sc.tekst(self.xs[i], self.Y0 - 0.32, str(rok), 18, GREY, "Inter")
        tyt = "MOMENTUM 12 MIESIĘCY" + (f" · {count_text(n_rynkow, 'RYNEK', 'RYNKI', 'RYNKÓW')}" if n_rynkow else "")
        sc.tekst(self.X0, 8.3, tyt, 44, ha="left")
        sc.tekst(self.X0, 7.65, "kapitał jako wielokrotność startu · skala logarytmiczna · bez kosztów", 22, GREY,
                 "Inter", ha="left")
        dol, gora = self.fy(kap["moneta_pas_dol"].to_numpy()), self.fy(kap["moneta_pas_gora"].to_numpy())
        self.band = Polygon(np.column_stack([np.r_[self.xs, self.xs[::-1]], np.r_[dol, gora[::-1]]]),
                            closed=True, color=GREY, alpha=0, lw=0, zorder=2)
        ax.add_patch(self.band)
        self.lg = Linia(ax, self.xs, self.fy(kap["zawsze_long"].to_numpy()), color=GREY, lw=2.6, zorder=3)
        self.ts = Linia(ax, self.xs, self.fy(kap["tsmom"].to_numpy()), color=GREEN, lw=3.6, zorder=4)
        self.leg = []
        for i, (opis, kol, typ) in enumerate([("reguła na prawdziwych rynkach", GREEN, "linia"),
                                              ("95% wykresów z monety (ta sama reguła)", GREY, "pas"),
                                              ("zawsze long", GREY, "linia")]):
            y = self.Y1 - 0.3 - 0.48 * i
            if typ == "linia":
                znak_, = ax.plot([self.X0 + 0.3, self.X0 + 0.9], [y, y], color=kol, lw=3.6 if i == 0 else 2.6)
            else:
                znak_ = Rectangle((self.X0 + 0.3, y - 0.13), 0.6, 0.26, color=kol, alpha=0.4, lw=0)
                ax.add_patch(znak_)
            tx = sc.tekst(self.X0 + 1.1, y, opis, 22, FG, "Inter", ha="left")
            self.leg.append((znak_, tx, 0.4 if typ == "pas" else 1.0))
        r_ts, r_lg = zwrot_roczny(kap["tsmom"]), zwrot_roczny(kap["zawsze_long"])
        self.ts_txt = sc.tekst(self.X1, self.fy(kap["tsmom"].iloc[-1]) - 0.42, f"{pl(r_ts)}% rocznie", 34, GREEN,
                               ha="right", alpha=0, zorder=6)
        self.lg_txt = sc.tekst(self.X1, self.fy(kap["zawsze_long"].iloc[-1]) + 0.4, f"zawsze long: {pl(r_lg)}% rocznie",
                               30, GREY, ha="right", alpha=0, zorder=6)
        self.r_ts, self.r_lg = r_ts, r_lg

    def fy(self, v):
        return self.Y0 + (self.Y1 - self.Y0) * (np.log10(v) - self.lo) / (self.hi - self.lo)

    def x_miesiaca(self, okres: str) -> float:
        i = self.k.index.get_indexer([pd.Period(okres, freq="M")])[0]
        if i < 0:
            raise Brak(f"w tsmom_kapital.csv brak miesiąca {okres}")
        return float(self.xs[i])

    def legenda(self, i: int, a: float) -> None:
        z, tx, amax = self.leg[i]
        z.set_alpha(a * amax)
        tx.set_alpha(a)

    def stan(self, t, ts=1.0, band=0.0, lg=0.0, ts_txt=0.0, lg_txt=0.0) -> None:
        self.ts.do(ts)
        self.lg.do(lg)
        self.band.set_alpha(0.32 * band)
        self.legenda(0, 1.0 if ts > 0 else 0.0)
        self.legenda(1, band)
        self.legenda(2, 1.0 if lg > 0 else 0.0)
        self.ts_txt.set_alpha(ts_txt)
        self.lg_txt.set_alpha(lg_txt)


def a_kapital_regula(D):
    kap = D.kap()
    sc = Scena(dane=True)
    k = Kapital(sc, kap, D.n_ts())

    def update(t):
        k.stan(t, ts=lin(t, 0.5, 7.5), ts_txt=gladko(t, 7.9, 8.4))

    return sc, update, 10.5


def a_kapital_moneta(D):
    kap = D.kap()
    sc = Scena(dane=True)
    k = Kapital(sc, kap, D.n_ts())

    def update(t):
        k.stan(t, band=gladko(t, 0.5, 1.8), ts_txt=1.0)

    return sc, update, 7.0


def a_kapital_long(D):
    kap = D.kap()
    sc = Scena(dane=True)
    k = Kapital(sc, kap, D.n_ts())

    def update(t):
        k.stan(t, band=1.0, lg=lin(t, 0.5, 6.5), ts_txt=1.0, lg_txt=gladko(t, 6.8, 7.3))

    return sc, update, 9.5


def a_okresy(D):
    """Reguła z badań, zawsze long i pas monety osobno do 2009 i od 2010 (tsmom_okresy.csv)."""
    df = D.okresy()
    grupy = list(dict.fromkeys(df["portfel"]))
    if len(grupy) != 2:
        raise Brak("tsmom_okresy.csv: oczekiwane dwa okresy")
    dane = []
    for g in grupy:
        s = df[df["portfel"] == g].set_index("porownanie")
        try:
            k = s.loc["TSMOM vs wykresy z monety"]
            dane.append(dict(okres=g, regula=float(s.loc[TS_REGULA, "zwrot_roczny_pct"]),
                             long=float(s.loc[TS_LONG, "zwrot_roczny_pct"]),
                             mon=float(k["kontrola_zwrot_przy_tym_ryzyku_pct"]),
                             dol=float(k["kontrola_zwrot_pas_dol_pct"]), gora=float(k["kontrola_zwrot_pas_gora_pct"])))
        except KeyError as e:
            raise Brak(f"tsmom_okresy.csv: brak wiersza {e}")
    wszystkie = [v for d in dane for v in (d["regula"], d["long"], d["dol"], d["gora"], 0.0)]
    lo, hi = min(wszystkie) - 1.5, max(wszystkie) + 3.5
    Y0, Y1 = 1.55, 6.9
    fy = lambda v: Y0 + (Y1 - Y0) * (v - lo) / (hi - lo)  # noqa: E731
    sc = Scena(dane=True)
    ax = sc.ax
    sc.tekst(W / 2, 8.25, "MOMENTUM 12 MIESIĘCY: PRZED I PO 2009", 46)
    ax.plot([0.8, 15.2], [fy(0)] * 2, color=DIM, lw=2.5, zorder=1)
    sc.tekst(0.7, fy(0), "0%", 18, GREY, "Inter", ha="right")
    BAR = 1.2
    elems = []
    for gi, d in enumerate(dane):
        xc = 4.4 + 7.2 * gi
        t0 = 0.4 + 2.6 * gi
        okres = sc.tekst(xc, 7.45, d["okres"], 36, GREY, alpha=0)
        kol = []
        for j, (klucz, opis, col) in enumerate([("regula", "reguła\ntrendu", GREEN), ("long", "zawsze\nlong", FG),
                                                ("mon", "wykresy\nz monety", GREY)]):
            x = xc + (j - 1) * (BAR + 0.75)
            t1 = t0 + 0.3 + 0.35 * j
            pod = sc.tekst(x, 0.75, opis, 20, GREY, "Inter", "semibold", alpha=0, linespacing=1.1)
            if klucz == "mon":
                pas = Rectangle((x - BAR / 2, fy(d["dol"])), BAR, fy(d["gora"]) - fy(d["dol"]), color=GREY, alpha=0,
                                lw=0, zorder=2)
                ax.add_patch(pas)
                kreska, = ax.plot([x - BAR / 2, x + BAR / 2], [fy(d["mon"])] * 2, color=FG, lw=3, alpha=0, zorder=3)
                val = sc.tekst(x, fy(d["mon"]) + 0.3, f"{proc0(d['mon'])}", 30, FG, alpha=0, zorder=6)
                zakres = sc.tekst(x, fy(d["gora"]) + 0.3, f"{proc0(d['dol'])} … {proc0(d['gora'])}", 18, GREY, "Inter",
                                  alpha=0, zorder=6)
                kol.append(("mon", t1, pas, kreska, val, zakres, pod))
            else:
                r = Rectangle((x - BAR / 2, fy(0)), BAR, 0, color=col, lw=0, zorder=3)
                ax.add_patch(r)
                val = sc.tekst(x, 0, proc0(d[klucz]), 40, col, alpha=0, zorder=6)
                kol.append(("bar", t1, r, d[klucz], val, pod))
        elems.append((t0, okres, kol))

    def update(t):
        for t0, okres, kol in elems:
            okres.set_alpha(gladko(t, t0, t0 + 0.35))
            for e in kol:
                if e[0] == "bar":
                    _, t1, r, v, val, pod = e
                    u = gladko(t, t1, t1 + 0.7)
                    r.set_height(fy(v * u) - fy(0))
                    top = max(fy(v * u), fy(0))
                    val.set_position((r.get_x() + BAR / 2, top + 0.38))
                    val.set_text(proc0(v * u))
                    val.set_alpha(min(1.0, 3 * u))
                    pod.set_alpha(gladko(t, t1 - 0.1, t1 + 0.2))
                else:
                    _, t1, pas, kreska, val, zakres, pod = e
                    a = gladko(t, t1, t1 + 0.5)
                    pas.set_alpha(0.38 * a)
                    kreska.set_alpha(a)
                    val.set_alpha(gladko(t, t1 + 0.3, t1 + 0.6))
                    zakres.set_alpha(gladko(t, t1 + 0.3, t1 + 0.6))
                    pod.set_alpha(gladko(t, t1 - 0.1, t1 + 0.2))

    return sc, update, 0.4 + 2.6 + 0.3 + 0.7 + 0.7 + 2.5


def a_kapital_2008(D):
    kap = D.kap()
    eq_ts, eq_lg = kap["tsmom"], kap["zawsze_long"]
    try:
        r08 = float(eq_ts.loc[pd.Period("2008-12", "M")] / eq_ts.loc[pd.Period("2007-12", "M")] - 1) * 100
        l08 = float(eq_lg.loc[pd.Period("2008-12", "M")] / eq_lg.loc[pd.Period("2007-12", "M")] - 1) * 100
    except KeyError:
        raise Brak("w tsmom_kapital.csv brak lat 2007–2008")
    if r08 <= 0:
        raise Brak(f"w 2008 reguła straciła ({pl(r08)}%): wytnij zdanie o 2008 z rundy 4")
    po = kap[kap.index >= pd.Period("2009-01", "M")]
    od09 = zwrot_roczny(po["tsmom"] / eq_ts.loc[pd.Period("2008-12", "M")])
    print(f"  2008: reguła {znak(r08)}%, zawsze long {znak(l08)}%; od 2009 reguła {pl(od09)}% rocznie "
          f"(całość {pl(zwrot_roczny(eq_ts))}%)")
    sc = Scena(dane=True)
    k = Kapital(sc, kap, D.n_ts())
    ax = sc.ax
    xa, xb = k.x_miesiaca("2008-01"), k.x_miesiaca("2008-12")
    pas08 = Rectangle((xa, k.Y0), xb - xa, k.Y1 - k.Y0, color=FG, alpha=0, lw=0, zorder=1)
    ax.add_patch(pas08)
    xm = (xa + xb) / 2
    t08 = sc.tekst(xm, k.Y1 + 0.25, "2008", 32, alpha=0)
    y_txt = k.Y0 + 0.45
    w1 = sc.tekst(xm + 0.25, y_txt + 0.45, f"reguła {znak(r08, 0)}%", 26, GREEN, ha="left", alpha=0, zorder=7)
    w2 = sc.tekst(xm + 0.25, y_txt, f"zawsze long {znak(l08, 0)}%", 26, GREEN if l08 >= 0 else RED, ha="left",
                  alpha=0, zorder=7)
    x9 = k.x_miesiaca("2009-01")
    v = k.fy(po["tsmom"].to_numpy())
    ramka = Rectangle((x9, v.min() - 0.15), k.X1 - x9, v.max() - v.min() + 0.3, fc="none", ec=GREEN, lw=2,
                      ls=(0, (5, 4)), alpha=0, zorder=5)
    ax.add_patch(ramka)
    t09 = sc.tekst(k.X1, v.min() - 0.5, f"od 2009: {pl(od09)}% rocznie", 26, GREEN, "Inter", "semibold",
                   ha="right", alpha=0, zorder=7)

    def update(t):
        k.stan(t, band=1.0, lg=1.0, ts_txt=1.0 - gladko(t, 0.3, 0.6), lg_txt=1.0 - gladko(t, 0.3, 0.6))
        a = gladko(t, 0.5, 1.1)
        pas08.set_alpha(0.08 * a)
        t08.set_alpha(a)
        w1.set_alpha(gladko(t, 1.1, 1.5))
        w2.set_alpha(gladko(t, 1.4, 1.8))
        b = gladko(t, 4.5, 5.1)
        ramka.set_alpha(b)
        t09.set_alpha(b)

    return sc, update, 9.0


def a_dwie_kontrole(D, tylko_prawa: bool = False):
    """tylko_prawa: sama kolumna „ta sama reguła na wykresach z monety” na środku (bez losowego kierunku)."""
    ts = D.ts()
    lewa, prawa = ts_wynik(ts_wiersz(ts, TS_LOSOWY)), ts_wynik(ts_wiersz(ts, TS_MONETA))
    real = lewa.wynik
    sc = Scena(dane=True)
    ax = sc.ax
    wart = [0.0, real, lewa.dol, lewa.gora, prawa.dol, prawa.gora]
    krok = 5 if max(wart) - min(wart) > 12 else 2
    lo = krok * np.floor((min(wart) - 1.5) / krok)
    hi = krok * np.ceil((max(wart) + 1.5) / krok)
    Y0, Y1, XA = 1.35, 6.95, 1.7
    fy = lambda v: Y0 + (Y1 - Y0) * (v - lo) / (hi - lo)  # noqa: E731
    osie = []
    for v in np.arange(lo, hi + 0.01, krok):
        osie.append(ax.plot([XA, 15.3], [fy(v)] * 2, color="#1F242B" if v else DIM, lw=1.2 if v else 2, zorder=0)[0])
        osie.append(sc.tekst(XA - 0.15, fy(v), f"{pl(v, 0)}%", 18, GREY, "Inter", ha="right"))
    osie.append(sc.tekst(0.35, (Y0 + Y1) / 2, "zysk roczny przy tym samym ryzyku", 18, GREY, "Inter", rotation=90))
    kolumny = []
    for x, w, tyt, opis in [(5.6, lewa, "LOSOWY KIERUNEK CO MIESIĄC", "na prawdziwych wykresach"),
                            (8.8 if tylko_prawa else 11.6, prawa, "TA SAMA REGUŁA NA WYKRESACH Z MONETY",
                             "te same schody, bez pamięci")]:
        a = sc.tekst(x, 8.15, tyt, 30, alpha=0)
        b = sc.tekst(x, 7.62, opis, 20, GREY, "Inter", alpha=0)
        band = Rectangle((x - 1.2, fy(w.dol)), 2.4, fy(w.gora) - fy(w.dol), color=GREY, alpha=0, lw=0, zorder=1)
        ax.add_patch(band)
        mid, = ax.plot([x - 1.2, x + 1.2], [fy(w.srodek)] * 2, color=FG, lw=2.5, alpha=0, zorder=2)
        bt = sc.tekst(x - 1.35, fy(w.gora) - 0.05, f"moneta: {pl(w.dol)} … {pl(w.gora)}%", 18, GREY, "Inter",
                      ha="right", va="top", alpha=0)
        s, c = STEMPEL[w.stan]
        st = Pieczatka(sc, x, 0.55, s, c, 28)
        kolumny.append(dict(x=x, w=w, a=a, b=b, band=band, mid=mid, bt=bt, st=st))
    kol = KROPKA[lewa.stan]
    dot, = ax.plot([], [], "o", ms=30, color=kol, mec=BG, mew=3, zorder=6)
    val = sc.tekst(0, 0, f"{pl(real)}%", 40, kol, ha="left", alpha=0, zorder=7)
    kol2 = KROPKA[prawa.stan]
    dot2, = ax.plot([], [], "o", ms=30, color=kol2, mec=BG, mew=3, zorder=6)
    val2 = sc.tekst(0, 0, f"{pl(real)}%", 40, kol2, ha="left", alpha=0, zorder=7)

    def kolumna(c, t, ta):
        c["a"].set_alpha(gladko(t, ta, ta + 0.4))
        c["b"].set_alpha(gladko(t, ta + 0.1, ta + 0.5))
        b = gladko(t, ta + 0.7, ta + 1.3)
        c["band"].set_alpha(0.35 * b)
        c["mid"].set_alpha(0.9 * b)
        c["bt"].set_alpha(b)

    def update(t):
        for e in osie:
            e.set_alpha(gladko(t, 0.2, 0.6))
        L, P = kolumny
        kolumna(L, t, 0.3)
        u = gladko(t, 2.2, 3.2)
        if t >= 2.2:
            y = fy(0) + (fy(real) - fy(0)) * u
            dot.set_data([L["x"]], [y])
            val.set_position((L["x"] + 0.45, y))
            val.set_alpha(u)
        else:
            dot.set_data([], [])
            val.set_alpha(0)
        L["st"].pokaz(t, 3.6)
        kolumna(P, t, 6.5)
        g = gladko(t, 7.9, 8.9)
        if t >= 7.9:
            x = L["x"] + (P["x"] - L["x"]) * g
            dot2.set_data([x], [fy(real)])
            val2.set_position((x + 0.45, fy(real)))
            val2.set_alpha(g)
        else:
            dot2.set_data([], [])
            val2.set_alpha(0)
        P["st"].pokaz(t, 9.4)

    def update_prawa(t):
        # „Na wykresach z monety reguła zarabiała średnio…” → pas; „Prawdziwe 10%…” → kropka; „Remis.” → pieczątka
        for e in osie:
            e.set_alpha(gladko(t, 0.2, 0.6))
        P = kolumny[1]
        kolumna(P, t, 0.3)
        u = gladko(t, 5.6, 6.6)
        if t >= 5.6:
            y = fy(0) + (fy(real) - fy(0)) * u
            dot2.set_data([P["x"]], [y])
            val2.set_position((P["x"] + 0.45, y))
            val2.set_alpha(u)
        else:
            dot2.set_data([], [])
            val2.set_alpha(0)
        P["st"].pokaz(t, 9.0)

    if tylko_prawa:
        return sc, update_prawa, 11.5
    return sc, update, 13.0


# ============================================================
# 5. CO TO ZNACZY DLA CIEBIE · 6. ZAKOŃCZENIE
# ============================================================

def _rada(nr: int, rady=RADY):
    def scena(D):
        sc = Scena()
        tytul, opis = rady[nr - 1]
        size, lh, cps = 80, 1.08, 26.0
        lines = zawijaj(sc, tytul, size, 11.2)
        subs = zawijaj(sc, opis, 32, 11.2, "Inter")
        h = len(lines) * lh + 0.25 + len(subs) * 0.55
        y_top = 4.6 + h / 2
        num = sc.tekst(2.05, 4.6, str(nr), 260, GREEN, alpha=0)
        napisy, t0 = [], 0.6
        for i, l in enumerate(lines):
            n = Napis(sc, 3.75, y_top - 0.8 - i * lh, l, size, ha="left")
            napisy.append((n, t0))
            t0 = n.koniec(t0, cps) + 0.08
        y_sub = y_top - 0.8 - (len(lines) - 1) * lh - 0.85
        sub = [sc.tekst(3.78, y_sub - 0.55 * i, s, 32, GREY, "Inter", ha="left", va="baseline", alpha=0)
               for i, s in enumerate(subs)]
        t_sub = t0 + 0.3

        def update(t):
            u = lin(t, 0.15, 0.45)
            num.set_alpha(u)
            num.set_fontsize(260 * (1 + 0.2 * (1 - u) ** 2))
            for n, ts_ in napisy:
                n.pisz(t, ts_, cps)
            for s in sub:
                s.set_alpha(gladko(t, t_sub, t_sub + 0.5))

        return sc, update, max(6.0, t_sub + 3.5)
    return scena


def a_rady_razem(D):
    sc = Scena()
    sc.tekst(W / 2, 8.25, "TRZY RADY", 54)
    karty = []
    for i, (tytul, opis) in enumerate(RADY):
        y = 6.35 - 2.05 * i
        els = [sc.panel(0.8, y - 0.85, 14.4, 1.7, PANEL, r=0.18),
               sc.tekst(1.75, y, str(i + 1), 90, GREEN),
               sc.tekst(2.75, y + 0.2, tytul, sc.dopasuj(tytul, 40, 12.2), ha="left"),
               sc.tekst(2.77, y - 0.42, opis, 22, GREY, "Inter", ha="left")]
        x0s = [e.get_x() if isinstance(e, FancyBboxPatch) else e.get_position()[0] for e in els]
        karty.append((els, x0s, 0.4 + 0.8 * i))

    def update(t):
        for els, x0s, t0 in karty:
            u = gladko(t, t0, t0 + 0.6)
            for e, x0 in zip(els, x0s):
                e.set_alpha(u)
                e.set_x(x0 + (1 - u) * 3.0)

    return sc, update, 7.0


def a_pytanie(D):
    sc = Scena()
    size, cps = 110, 18.0
    panel = sc.panel(1.0, 2.55, 14.0, 3.9, BG, alpha=0, r=0.3, zorder=0)
    l1 = Napis(sc, W / 2, 4.95, "A ILE ZAROBIŁYBY", size)
    l2 = Napis(sc, W / 2, 3.25, [("LOSOWE WEJŚCIA?", GREEN)], size)
    kursor = Kursor(sc, size)
    t1 = 0.4
    t2 = l1.koniec(t1, cps) + 0.15

    def update(t):
        panel.set_alpha(0.85 * gladko(t, 0.0, 0.3))
        k1 = l1.pisz(t, t1, cps)
        k2 = l2.pisz(t, t2, cps)
        if t < t2:
            kursor.ustaw(t, l1, k1, t < l1.koniec(t1, cps))
        else:
            kursor.ustaw(t, l2, k2, t < l2.koniec(t2, cps))

    return sc, update, l2.koniec(t2, cps) + 3.0


def a_nastepny_rsi(D):
    sc = Scena()
    ax = sc.ax
    sc.tekst(W / 2, 7.85, "NASTĘPNY ODCINEK", 34, GREY, "Inter", "semibold")
    duzy = sc.tekst(W / 2, 5.45, "RSI", 230, alpha=0)
    rng = np.random.default_rng(9)
    n = 170
    closes = 100 + np.cumsum(rng.normal(0, 0.8, n) + 1.5 * np.sin(np.arange(n) / 8.5))
    r = np.array(rsi(list(closes), 14))[20:]
    Y0, Y1, X0, X1 = 0.75, 3.35, 1.2, 14.8
    fy = lambda v: Y0 + (Y1 - Y0) * np.asarray(v) / 100  # noqa: E731
    xs = np.linspace(X0, X1, len(r))
    for lvl, kol in ((70, RED), (30, GREEN)):
        ax.plot([X0, X1], [fy(lvl)] * 2, color=kol, lw=1.8, ls=(0, (5, 4)), alpha=0.8)
        sc.tekst(X1 + 0.15, fy(lvl), str(lvl), 18, kol, "Inter", ha="left")
    kol = [RED if (a + b) / 2 > 70 else GREEN if (a + b) / 2 < 30 else FG for a, b in zip(r[:-1], r[1:])]
    segs = [np.array([[xs[i], fy(r[i])], [xs[i + 1], fy(r[i + 1])]]) for i in range(len(r) - 1)]
    lc = LineCollection([], linewidths=3, capstyle="round")
    ax.add_collection(lc)

    def update(t):
        u = lin(t, 0.2, 0.5)
        duzy.set_alpha(u)
        duzy.set_fontsize(230 * (1 + 0.2 * (1 - u) ** 2))
        k = int(len(segs) * lin(t, 0.9, 5.0))
        lc.set_segments(segs[:k])
        lc.set_colors(kol[:k])

    return sc, update, 6.5


def a_nastepny_swiece(D):
    """Zapowiedź odcinka o formacjach świecowych: świece spadają, na dnie rodzi się młot (knot w dół,
    powrót pod szczyt), a dalej dwie drogi (w górę / w dół) i znak zapytania. Bez wyniku odcinka."""
    sc = Scena()
    ax = sc.ax
    sc.tekst(W / 2, 7.85, "NASTĘPNY ODCINEK", 34, GREY, "Inter", "semibold")
    tytul = "FORMACJE ŚWIECOWE"
    size = sc.dopasuj(tytul, 150, 13.6)
    duzy = sc.tekst(W / 2, 6.05, tytul, size, alpha=0)
    # świece ilustracyjne: trend spadkowy, na końcu młot (korpus ok. 20% wysokości, górny knot 2%, dolny 78%)
    rng = np.random.default_rng(5)
    n, X0, DX, BW = 18, 1.3, 0.45, 0.26
    sw = []
    c = 4.4
    for i in range(n):
        o = c + rng.normal(0, 0.04)
        c = o - 0.14 + rng.normal(0, 0.13)
        hi = max(o, c) + abs(rng.normal(0, 0.06)) + 0.02
        lo = min(o, c) - abs(rng.normal(0, 0.06)) - 0.02
        sw.append((X0 + i * DX, o, hi, lo, c))
    xh = X0 + n * DX
    H_ = sw[-1][4] + 0.02
    o_h, c_h, lo_h = H_ - 0.24, H_ - 0.02, H_ - 1.1
    elems = []
    for x, o, hi, lo, cc in sw:
        col = GREEN if cc >= o else RED
        ax.plot([x, x], [lo, hi], color=col, lw=2.2, alpha=0, solid_capstyle="round", zorder=3)
        ax.add_patch(Rectangle((x - BW / 2, min(o, cc)), BW, max(abs(cc - o), 0.03), color=col, lw=0, alpha=0,
                               zorder=4))
        elems.append((ax.lines[-1], ax.patches[-1]))
    knot, = ax.plot([], [], lw=2.6, solid_capstyle="round", zorder=5)
    korpus = Rectangle((xh - 0.16, o_h), 0.32, 0, lw=0, zorder=6, visible=False)
    ax.add_patch(korpus)
    yc = (H_ + lo_h) / 2
    ring = Ellipse((xh, yc), 0.85, (H_ - lo_h) + 0.55, fc="none", ec=FG, lw=3, alpha=0, zorder=7)
    ax.add_patch(ring)
    etyk = sc.tekst(xh, H_ + 0.62, "MŁOT", 30, FG, "Inter", "semibold", alpha=0, zorder=7)
    # dwie drogi po młocie: w górę i w dół, obie przerywane (nie wiadomo, którą pójdzie cena)
    x_s, x_e = xh + 0.45, xh + 3.4
    drogi = []
    for dy, col in ((1.75, GREEN), (-1.05, RED)):
        ln, = ax.plot([], [], color=col, lw=4, ls=(0, (2.2, 1.6)), solid_capstyle="round", dash_capstyle="round",
                      zorder=5)
        ang = np.arctan2(dy, x_e - x_s)
        ux, uy = np.cos(ang), np.sin(ang)
        tip = np.array([x_e, c_h + dy])
        grot = Polygon([tip, tip - 0.38 * np.array([ux, uy]) + 0.17 * np.array([-uy, ux]),
                        tip - 0.38 * np.array([ux, uy]) - 0.17 * np.array([-uy, ux])], closed=True, color=col,
                       lw=0, alpha=0, zorder=6)
        ax.add_patch(grot)
        drogi.append((ln, grot, (x_s, c_h), tuple(tip - 0.3 * np.array([ux, uy]))))
    pyt = sc.tekst(x_e + 1.05, c_h + 0.3, "?", 170, FG, alpha=0, zorder=7)
    T_SW, T_MLOT, T_RING, T_DROGI, T_PYT = (0.6, 3.0), (3.0, 4.0), 4.0, (4.6, 5.0), 5.5

    def update(t):
        u = lin(t, 0.2, 0.5)
        duzy.set_alpha(u)
        duzy.set_fontsize(size * (1 + 0.2 * (1 - u) ** 2))
        for i, (ln, body) in enumerate(elems):
            a = gladko(t, T_SW[0] + (T_SW[1] - T_SW[0]) * i / n, T_SW[0] + (T_SW[1] - T_SW[0]) * (i + 1) / n)
            ln.set_alpha(a)
            body.set_alpha(a)
        # młot się rodzi: cena spada do dołka, potem wraca pod szczyt i zamyka się nad otwarciem
        p = lin(t, *T_MLOT)
        if p <= 0:
            knot.set_data([], [])
            korpus.set_visible(False)
        else:
            if p < 0.5:
                cur = o_h + (lo_h - o_h) * gladko(p, 0, 0.5)
                dol = cur
            else:
                cur = lo_h + (c_h - lo_h) * gladko(p, 0.5, 1.0)
                dol = lo_h
            gora = H_ if p >= 0.9 else max(o_h, cur)
            col = GREEN if cur >= o_h else RED
            knot.set_color(col)
            knot.set_data([xh, xh], [dol, gora])
            korpus.set_visible(True)
            korpus.set_color(col)
            korpus.set_y(min(o_h, cur))
            korpus.set_height(max(abs(cur - o_h), 0.03))
        r = gladko(t, T_RING, T_RING + 0.35)
        puls = np.sin(np.pi * lin(t, T_RING + 0.35, T_RING + 1.15))
        ring.set_alpha(0.9 * r)
        ring.set_linewidth(3 + 2.5 * puls)
        etyk.set_alpha(r)
        for k, (ln, grot, (xa, ya), (xb, yb)) in enumerate(drogi):
            g = gladko(t, T_DROGI[0] + 0.3 * k, T_DROGI[1] + 0.3 * k)
            if g > 0:
                ln.set_data([xa, xa + (xb - xa) * g], [ya, ya + (yb - ya) * g])
            else:
                ln.set_data([], [])
            grot.set_alpha(lin(g, 0.85, 1.0))
        q = lin(t, T_PYT, T_PYT + 0.3)
        pyt.set_alpha(q)
        pyt.set_fontsize(170 * (1 + 0.25 * (1 - q) ** 2))

    return sc, update, 8.5


# ============================================================
# EFEKTY POD SKRYPT 16.12: PODŚWIETLENIA, WYSZARZENIA, PODKREŚLENIA, PRZEKREŚLENIA, NAJAZDY
# (nowe pliki obok starych; stare nazwy zostają bez zmian, bo leżą na timeline w DaVinci)
# ============================================================

PYTANIA = ["Dlaczego rzut monetą dorównał podręcznikowi?", "Czy trend w ogóle istnieje?"]


def zaslon(sc: Scena, x, y, w, h, zorder=20):
    """Prostokąt w kolorze tła nad fragmentem kadru: alpha 0 = nic, ~0.7 = wyszarzenie."""
    r = Rectangle((x, y), w, h, color=BG, alpha=0, lw=0, zorder=zorder)
    sc.ax.add_patch(r)
    return r


def a_tytul_pytania(D, wariant: int = 0):
    """TREND : MONETA i dwa pytania odcinka.
    wariant 0: tytuł, potem pytania po kolei; 1: pierwsze podświetlone i podkreślone, drugie wyszarzone;
    2: drugie podświetlone, pierwsze wyszarzone."""
    sc = Scena()
    size, gap, y = 120, 0.4, 6.0
    w_tr, w_dw, w_mo = sc.szer("TREND", size), sc.szer(":", size), sc.szer("MONETA", size)
    x0 = W / 2 - (w_tr + w_dw + w_mo + 2 * gap) / 2
    tr = sc.tekst(x0, y, "TREND", size, GREEN, ha="left", va="baseline")
    dw = sc.tekst(x0 + w_tr + gap, y, ":", size, DIM, ha="left", va="baseline")
    x_mo = x0 + w_tr + w_dw + 2 * gap
    mo = sc.tekst(x_mo, y, "MONETA", size, FG, ha="left", va="baseline")
    psize, nsize, ys = 52, 64, [4.0, 2.55]
    pyt = []
    with jezyk.surowo():
        qs = [jezyk.tr(q) for q in PYTANIA]
        w_n = sc.szer("2.", nsize)
        w_max = max(sc.szer(q, psize, "Inter", "semibold") for q in qs)
        f = min(1.0, 14.2 / (w_max + w_n + 0.35))     # dłuższe pytanie: numer i tekst mniejsze, blok w kadrze
        if f < 1:
            psize, nsize = psize * f, nsize * f
            w_n = sc.szer("2.", nsize)
            w_max = max(sc.szer(q, psize, "Inter", "semibold") for q in qs)
    xq = W / 2 - (w_max + w_n + 0.35) / 2           # pytania wyrównane do lewej, blok na środku
    for i, (qq, yy) in enumerate(zip(qs, ys)):
        with jezyk.surowo():
            w_q = sc.szer(qq, psize, "Inter", "semibold")
        nr = sc.tekst(xq, yy, f"{i + 1}.", nsize, GREEN, ha="left", va="baseline", alpha=0)
        tx = sc.tekst(xq + w_n + 0.35, yy, qq, psize, FG, "Inter", "semibold", ha="left", va="baseline", alpha=0)
        ln, = sc.ax.plot([], [], color=GREEN, lw=5, solid_capstyle="round")
        pyt.append(dict(nr=nr, tx=tx, ln=ln, x0=xq + w_n + 0.35, w=w_q, y=yy - 0.3))
    akt = {1: 0, 2: 1}.get(wariant)
    if wariant in (3, 4):
        return _pytania_solo(sc, tr, dw, mo, pyt, w_n, psize, wariant, nsize)

    def update(t):
        if wariant == 0:
            u = gladko(t, 0.2, 1.0)
            tr.set_x(x0 - (1 - u) * 5)
            tr.set_alpha(u)
            mo.set_x(x_mo + (1 - u) * 5)
            mo.set_alpha(u)
            dw.set_alpha(gladko(t, 0.9, 1.3))
            for p, t0 in zip(pyt, (1.4, 3.4)):
                a = gladko(t, t0, t0 + 0.5)
                p["nr"].set_alpha(a)
                p["tx"].set_alpha(a)
                p["tx"].set_y(p["y"] + 0.3 - 0.25 * (1 - a))
            return
        g = gladko(t, 0.2, 0.7)
        for i, p in enumerate(pyt):
            if i == akt:
                p["nr"].set_alpha(1)
                p["tx"].set_alpha(1)
                p["tx"].set_color(FG)
                u = lin(t, 0.4, 1.0)
                p["ln"].set_data(([p["x0"], p["x0"] + p["w"] * u], [p["y"]] * 2) if u > 0 else ([], []))
            else:
                p["nr"].set_alpha(1 - 0.75 * g)
                p["tx"].set_alpha(1)
                p["tx"].set_color(mix(FG, DIM, g))

    return sc, update, 5.0 if wariant == 0 else 4.0


def _pytania_solo(sc, tr, dw, mo, pyt, w_n, psize, wariant, nsize=64):
    """Start z ostatniej klatki 0_02a.
    wariant 3: tytuł i pytanie 2 znikają, pytanie 1 jedzie na środek i rośnie.
    wariant 4: start z końca wariantu 3; pytanie 1 przekreślone, znika, na środku zostaje pytanie 2."""
    YC = H / 2 - 0.25                                    # pytanie samo na ekranie: większe, na środku
    SKALA = min(1.35, 14.4 / max(w_n + 0.35 + p["w"] for p in pyt))   # najdłuższe mieści się w kadrze
    h_kr = psize * SKALA / PT * 0.73 * 0.45              # kreska na wysokości środka małych/wielkich liter
    kreska, = sc.ax.plot([], [], color=RED, lw=7, solid_capstyle="round", zorder=6)

    def poloz(p, u, alpha=1.0):
        """u = 0: miejsce z 0_02a, u = 1: sam na środku (SKALA)."""
        k = 1 + (SKALA - 1) * u
        szer = (w_n + 0.35 + p["w"]) * SKALA
        x_cel = W / 2 - szer / 2
        x_nr = p["x0"] - w_n - 0.35
        x = x_nr + (x_cel - x_nr) * u
        y = p["y"] + 0.3 + (YC - p["y"] - 0.3) * u
        p["nr"].set_position((x, y))
        p["nr"].set_fontsize(nsize * k)
        p["tx"].set_position((x + (w_n + 0.35) * k, y))
        p["tx"].set_fontsize(psize * k)
        p["nr"].set_alpha(alpha)
        p["tx"].set_alpha(alpha)
        return x + (w_n + 0.35) * k, y, p["w"] * k

    def update(t):
        if wariant == 3:
            g = 1 - gladko(t, 0.2, 0.7)
            for e in (tr, dw, mo):
                e.set_alpha(g)
            poloz(pyt[1], 0.0, g)
            poloz(pyt[0], gladko(t, 0.6, 1.4))
            return
        for e in (tr, dw, mo):
            e.set_alpha(0)
        T_KR, T_ZNIKA, T_DRUGIE = 0.4, 1.6, 2.1
        g = gladko(t, T_KR, T_KR + 0.4)
        a1 = 1 - gladko(t, T_ZNIKA, T_ZNIKA + 0.45)
        x, y, w = poloz(pyt[0], 1.0, a1)
        pyt[0]["tx"].set_color(mix(FG, GREY, g))
        pyt[0]["nr"].set_color(mix(GREEN, GREY, g))
        u = lin(t, T_KR, T_KR + 0.4)
        kreska.set_data(([x - 0.15, x - 0.15 + (w + 0.3) * u], [y + h_kr] * 2) if u > 0 else ([], []))
        kreska.set_alpha(a1)
        a2 = gladko(t, T_DRUGIE, T_DRUGIE + 0.5)
        poloz(pyt[1], 1.0, a2)
        _, y2, _ = poloz(pyt[1], 1.0, a2)
        for e in (pyt[1]["nr"], pyt[1]["tx"]):
            e.set_y(y2 - 0.3 * (1 - a2))

    return sc, update, 3.5 if wariant == 3 else 5.0


def a_narzedzie_start(D):
    """„Żeby to sprawdzić, potrzebujemy specjalistycznego narzędzia statystycznego:”: przesadnie poważny rysunek
    techniczny urządzenia, które się uruchamia (obrys, wymiary, wskaźniki, kalibracja do 100%, GOTOWE).
    Nie pokazuje monety: puenta jest w następnym ujęciu („rzutu monetą”)."""
    sc = Scena()
    ax = sc.ax
    rng = np.random.default_rng(11)
    siatka = []
    for x in np.arange(0.5, W, 0.5):
        siatka += ax.plot([x, x], [0, H], color=FG, lw=0.6, alpha=0, zorder=0)
    for y in np.arange(0.5, H, 0.5):
        siatka += ax.plot([0, W], [y, y], color=FG, lw=0.6, alpha=0, zorder=0)
    naglowek = sc.tekst(W / 2, 7.45, "NARZĘDZIE STATYSTYCZNE", 30, GREY, "Inter", "semibold", alpha=0)
    # obudowa: obrys rysowany jednym pociągnięciem w stałym tempie
    BX0, BY0, BX1, BY1 = 4.4, 2.7, 11.6, 6.5
    rog = np.array([(BX0, BY0), (BX1, BY0), (BX1, BY1), (BX0, BY1), (BX0, BY0)])
    dl = np.r_[0, np.cumsum(np.hypot(*np.diff(rog, axis=0).T))]
    s_ = np.linspace(0, dl[-1], 240)
    obrys = Linia(ax, np.interp(s_, dl, rog[:, 0]), np.interp(s_, dl, rog[:, 1]), color=FG, lw=3, zorder=3)
    detale = []
    # ekran z przebiegiem
    EX0, EY0, EX1, EY1 = 4.9, 4.55, 8.3, 6.05
    detale += ax.plot([EX0, EX1, EX1, EX0, EX0], [EY0, EY0, EY1, EY1, EY0], color=FG, lw=2, alpha=0, zorder=3)
    przebieg, = ax.plot([], [], color=GREEN, lw=2, alpha=0, zorder=4)
    szum = np.cumsum(rng.normal(0, 0.12, 400))
    szum = (szum - np.convolve(szum, np.ones(25) / 25, mode="same")) * 1.6
    # dwa wskaźniki z igłami
    tarcze = []
    for cx in (9.35, 10.75):
        e = Ellipse((cx, 5.3), 1.0, 1.0, fc="none", ec=FG, lw=2, alpha=0, zorder=3)
        ax.add_patch(e)
        kreski = [ax.plot([cx + 0.38 * np.cos(a_), cx + 0.47 * np.cos(a_)],
                          [5.3 + 0.38 * np.sin(a_), 5.3 + 0.47 * np.sin(a_)], color=GREY, lw=1.5, alpha=0)[0]
                  for a_ in np.linspace(np.pi * 0.95, np.pi * 0.05, 7)]
        igla, = ax.plot([], [], color=YELLOW, lw=2.5, solid_capstyle="round", zorder=4)
        tarcze.append((cx, e, kreski, igla, rng.uniform(0, 6), rng.uniform(0.35, 0.65)))
    # diody i pokrętła
    diody = [ax.plot([5.2 + 0.42 * i], [3.35], "o", ms=13, color=DIM, alpha=0, zorder=4)[0] for i in range(6)]
    pokretla = []
    for cx in (9.0, 10.0, 11.0):
        p = Ellipse((cx, 3.5), 0.42, 0.42, fc=PANEL, ec=FG, lw=1.8, alpha=0, zorder=3)
        ax.add_patch(p)
        pokretla.append(p)
    linia_d, = ax.plot([4.9, 8.3], [4.05, 4.05], color=DIM, lw=1.5, alpha=0, zorder=3)
    detale.append(linia_d)
    # wymiary (linie wymiarowe jak na rysunku technicznym)
    wym = []
    for (x0, y0, x1, y1, txt, rot) in [(BX0, 2.15, BX1, 2.15, "420", 0), (12.15, BY0, 12.15, BY1, "230", 90)]:
        wym.append(dict(ln=ax.plot([], [], color=GREY, lw=1.5, zorder=2)[0], p0=(x0, y0), p1=(x1, y1),
                        tx=sc.tekst((x0 + x1) / 2 + (0.28 if rot else 0), (y0 + y1) / 2 + (0 if rot else 0.25), txt,
                                    18, GREY, "Inter", alpha=0, rotation=rot)))
        if rot:
            wym[-1]["konce"] = [ax.plot([BX1 + 0.1, 12.3], [y_, y_], color=GREY, lw=1, alpha=0)[0] for y_ in (y0, y1)]
        else:
            wym[-1]["konce"] = [ax.plot([x_, x_], [BY0 - 0.1, 2.0], color=GREY, lw=1, alpha=0)[0] for x_ in (x0, x1)]
    # kalibracja
    KX0, KX1, KY = 4.4, 11.6, 1.32
    kal_tx = sc.tekst(KX0, KY + 0.42, "KALIBRACJA", 20, GREY, "Inter", "semibold", ha="left", alpha=0)
    kal_pct = sc.tekst(KX1, KY + 0.42, "", 20, FG, "Inter", "semibold", ha="right", alpha=0)
    kal_ramka = Rectangle((KX0, KY - 0.12), KX1 - KX0, 0.24, fc="none", ec=GREY, lw=1.5, alpha=0, zorder=3)
    kal_pas = Rectangle((KX0, KY - 0.12), 0, 0.24, color=GREEN, lw=0, zorder=4)
    ax.add_patch(kal_ramka)
    ax.add_patch(kal_pas)
    gotowe = Pieczatka(sc, W / 2, 0.62, "GOTOWE", GREEN, 24)
    T_OBR, T_DET, T_WYM, T_KAL, T_GOT = (0.25, 1.25), (0.9, 1.4), (1.1, 1.7), (1.5, 3.4), 3.5

    def update(t):
        g = gladko(t, 0.0, 0.4)
        for s in siatka:
            s.set_alpha(0.05 * g)
        naglowek.set_alpha(gladko(t, 0.1, 0.5))
        obrys.do(lin(t, *T_OBR))
        d = gladko(t, *T_DET)
        for e in detale + [kal_ramka]:
            e.set_alpha(d * 0.9)
        for p in pokretla:
            p.set_alpha(d)
        kal_tx.set_alpha(d)
        kal_pct.set_alpha(d)
        # przebieg na ekranie przewija się w lewo
        if d > 0:
            k = int(t * 40) % 300
            xs = np.linspace(EX0 + 0.1, EX1 - 0.1, 90)
            amp = 0.25 + 0.4 * (1 - lin(t, T_KAL[1] - 0.6, T_KAL[1]))   # po kalibracji sygnał się uspokaja
            przebieg.set_data(xs, (EY0 + EY1) / 2 + amp * szum[k:k + 90])
            przebieg.set_alpha(d)
        for cx, e, kreski, igla, faza, cel in tarcze:
            e.set_alpha(d)
            for kr in kreski:
                kr.set_alpha(d)
            # igła lata, a po kalibracji staje
            spok = lin(t, T_KAL[0], T_KAL[1])
            pos = cel + (1 - spok) * 0.45 * np.sin(7 * t + faza) * np.sin(3.1 * t + 2 * faza)
            a_ = np.pi * (1 - np.clip(pos, 0.02, 0.98))
            igla.set_data([cx, cx + 0.36 * np.cos(a_)], [5.3, 5.3 + 0.36 * np.sin(a_)]) if d > 0 else igla.set_data([], [])
            igla.set_alpha(d)
        for i, dd in enumerate(diody):
            dd.set_alpha(d)
            if t >= T_GOT:
                dd.set_color(GREEN)
            elif t >= T_KAL[0]:
                dd.set_color(YELLOW if (int(t * 8) + 3 * i) % 5 == 0 else DIM)
            else:
                dd.set_color(DIM)
        w_ = gladko(t, *T_WYM)
        for wd in wym:
            (x0, y0), (x1, y1) = wd["p0"], wd["p1"]
            xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
            wd["ln"].set_data([xm - (xm - x0) * w_, xm + (x1 - xm) * w_], [ym - (ym - y0) * w_, ym + (y1 - ym) * w_])
            wd["tx"].set_alpha(w_)
            for kk in wd["konce"]:
                kk.set_alpha(w_ * 0.8)
        u = gladko(t, *T_KAL)
        kal_pas.set_width((KX1 - KX0) * u)
        kal_pct.set_text(f"{int(round(100 * u))}%" if d > 0 else "")
        gotowe.pokaz(t, T_GOT)

    return sc, update, 4.5


def a_napis(tekst: str, font: str = TITLE_FONT, size: float = 110, kolor=FG, weight="normal"):
    """Słowo-klucz na ciemnym tle (wypełniacz C ze skryptu): wjazd z lekkim zmniejszeniem, potem stoi."""
    def scena(D):
        sc = Scena()
        s = sc.dopasuj(jezyk.tr(tekst), size, 14.0, font, weight)
        tx = sc.tekst(W / 2, H / 2, tekst, s, kolor, font, weight, alpha=0)

        def update(t):
            u = gladko(t, 0.15, 0.6)
            tx.set_alpha(u)
            tx.set_fontsize(s * (1.06 - 0.06 * u + 0.02 * lin(t, 0.6, 3.0)))

        return sc, update, 3.0
    return scena


def a_trzecia_definicja(D):
    """Ostatnia klatka 4_05a_trzy_definicje: ramki 1 i 2 wyszarzone, trzecia z zieloną obwódką (AQR = definicja 3)."""
    sc, upd, sek = a_trzy_definicje(D)
    SZ, ODST, X_START = 4.7, 0.45, 0.4
    zaslony = [zaslon(sc, X_START + k * (SZ + ODST) - 0.1, 0.25, SZ + 0.2, 8.15) for k in range(2)]
    x3 = X_START + 2 * (SZ + ODST)
    ramka = sc.panel(x3, 1.35, SZ, 6.0, "none", ec=GREEN, lw=4, zorder=15)
    ramka.set_alpha(0)

    def update(t):
        upd(sek)
        g = gladko(t, 0.15, 0.6)
        for z in zaslony:
            z.set_alpha(0.72 * g)
        ramka.set_alpha(g)

    return sc, update, 3.0


def a_kapital_puste(D):
    """4_08 zatrzymana na pustych osiach (pod „Sprawdziłem tę samą regułę… Tutaj jedna uwaga…”)."""
    kap = D.kap()
    sc = Scena(dane=True)
    k = Kapital(sc, kap, D.n_ts())
    return sc, lambda t: k.stan(t, ts=0.0), 8.0


def a_kapital_long_bez_pasa(D):
    """Kolejność ze skryptu 16.12: najpierw dochodzi zawsze long (bez pasa monety)…"""
    kap = D.kap()
    sc = Scena(dane=True)
    k = Kapital(sc, kap, D.n_ts())
    return sc, lambda t: k.stan(t, lg=lin(t, 0.5, 6.5), ts_txt=1.0, lg_txt=gladko(t, 6.8, 7.3)), 9.5


def a_kapital_pas_po_long(D):
    """…potem pas monety na kapitale, z linią zawsze long już na wykresie."""
    kap = D.kap()
    sc = Scena(dane=True)
    k = Kapital(sc, kap, D.n_ts())
    return sc, lambda t: k.stan(t, band=gladko(t, 0.5, 1.8), lg=1.0, ts_txt=1.0, lg_txt=1.0), 7.0


def a_tablica_po_kolei(D):
    """4_14 pod „Złoto: remis. 46 rynków: remis. Trzy inne definicje: remis. Reguła funduszy: remis.”:
    wiersze podświetlane po kolei (reszta wyszarzona), pieczątka aktywnego wiersza puka, na końcu baner."""
    rows = rundy_dane(D, 4)
    sc = Scena(dane=True)
    tb = Tablica(sc, rows)
    zas = [zaslon(sc, 0.5, y - Tablica.HR / 2 - 0.06, 15.0, Tablica.HR + 0.12) for y in Tablica.Y]
    obw = [sc.panel(0.6, y - Tablica.HR / 2, 14.8, Tablica.HR, "none", ec=FG, lw=3, r=0.14, zorder=21)
           for y in Tablica.Y]
    T = [4.5, 6.0, 7.6, 9.3]
    T_KON = 11.0
    plan = [(-INF, -INF)] * 4

    def update(t):
        tb.update(t, plan, T_KON + 0.2)
        for i, (z, o) in enumerate(zip(zas, obw)):
            if t < T[0] or t >= T_KON:
                a_z = 0.0 if t < T[0] else 0.65 * (1 - gladko(t, T_KON, T_KON + 0.4))
                a_o = 0.0 if t < T[0] else 1 - gladko(t, T_KON, T_KON + 0.4)
                aktywny = False
            else:
                k = max(j for j in range(4) if t >= T[j])
                aktywny = i == k
                a_z = 0.0 if aktywny else 0.65 * gladko(t, T[0], T[0] + 0.3)
                a_o = 1.0 if aktywny else 0.0
            if t >= T_KON:
                a_o, a_z = 0.0, 0.65 * (1 - gladko(t, T_KON, T_KON + 0.4))
            z.set_alpha(a_z)
            o.set_alpha(a_o * gladko(t, T[i], T[i] + 0.25) if t < T_KON else 0.0)
            st = tb.r[i].get("stamp")
            if st is not None:
                u = lin(t, T[i], T[i] + 0.35)
                st.t.set_fontsize(26 * (1 + 0.35 * np.sin(np.pi * u)))

    return sc, update, T_KON + 2.5


def a_tablica_strata(D):
    """„A remis z monetą w praktyce oznacza stratę…”: baner z remisami przekreślony, obok STRATA."""
    rows = rundy_dane(D, 4)
    if any(r["stan"] != 0 for r in rows):
        raise Brak("przekreślenie remisów ma sens tylko, gdy wszystkie cztery rundy to remis")
    sc = Scena(dane=True)
    tb = Tablica(sc, rows)
    plan = [(-INF, -INF)] * 4
    txt = tb.baner_txt
    with jezyk.surowo():
        s1 = txt.get_text()
        s2 = jezyk.tr("W PRAKTYCE: STRATA")
        w1, w2 = sc.szer(s1, 44), sc.szer(s2, 44)
    gap = 0.7
    x1_kon = W / 2 - (w1 + gap + w2) / 2 + w1 / 2
    strata = sc.tekst(x1_kon + w1 / 2 + gap, 0.8, s2, 44, RED, ha="left", alpha=0, zorder=9)
    kreska, = sc.ax.plot([], [], color=RED, lw=5, solid_capstyle="round", zorder=9)

    def update(t):
        tb.update(t, plan, -INF)
        m = gladko(t, 1.3, 1.8)
        xc = W / 2 + (x1_kon - W / 2) * m
        txt.set_x(xc)
        txt.set_color(mix(FG, GREY, gladko(t, 1.0, 1.4)))
        u = lin(t, 0.5, 1.0)
        kreska.set_data(([xc - w1 / 2 - 0.15, xc - w1 / 2 - 0.15 + (w1 + 0.3) * u], [0.84, 0.84]) if u > 0
                        else ([], []))
        strata.set_alpha(gladko(t, 1.7, 2.1))

    return sc, update, 5.0


def a_trend_w_dol(D):
    """„Gdyby trend istniał, działałby również w dół”: trend wzrostowy A-B-C z przebiciem B i ruchem dalej (✓),
    potem jego lustrzane odbicie pod osią: ten sam trend w dół, ruch dalej w dół i czerwony krzyżyk
    (shorty z trendem przegrywały, 45,5%). Schemat."""
    sc = Scena()
    ax = sc.ax
    YM = H / 2
    # punkty trendu nad osią (x, odległość od osi): A, B, C, przebicie B, ruch dalej
    pts = np.array([(2.2, 0.9), (3.4, 0.45), (5.0, 2.1), (6.5, 1.15), (7.9, 2.1), (8.3, 2.35)])
    grot_od, grot_do = np.array([8.3, 2.35]), np.array([10.6, 3.55])
    DX = 1.8                                                     # cały rysunek na środek kadru
    pts = np.column_stack([pts[:, 0] + DX, 0.6 + 0.85 * pts[:, 1]])   # A z dala od osi, strzałka w kadrze
    grot_od, grot_do = np.array([grot_od[0] + DX, 0.6 + 0.85 * grot_od[1]]), \
        np.array([grot_do[0] + DX, 0.6 + 0.85 * grot_do[1]])
    litery = [("A", 1, -0.38), ("B", 2, 0.38), ("C", 3, -0.38)]
    os_, = ax.plot([1.2, 14.8], [YM, YM], color=DIM, lw=2, ls=(0, (6, 5)), alpha=0, zorder=1)

    def warstwa(kolor, lw=4.5, z=4):
        e = dict(ln=Linia(ax, pts[:, 0], YM + pts[:, 1], color=kolor, lw=lw, zorder=z))
        e["poz"], = ax.plot([], [], color=DIM, lw=2, ls=(0, (4, 4)), zorder=2)
        e["dalej"], = ax.plot([], [], color=kolor, lw=lw, solid_capstyle="butt", zorder=z)
        e["grot"] = Polygon(np.zeros((3, 2)), closed=True, color=kolor, lw=0, zorder=z, visible=False)
        ax.add_patch(e["grot"])
        e["lit"] = [sc.tekst(pts[i, 0], YM + pts[i, 1] + dy, s, 26, GREY, "Inter", "semibold", alpha=0)
                    for s, i, dy in litery]
        return e

    def ustaw(e, s, u_dalej, kolor, alpha=1.0):
        """s = +1: nad osią, −1: odbite pod osią; u_dalej: ile ruchu po przebiciu narysowane."""
        fy = lambda d: YM + s * np.asarray(d)  # noqa: E731
        e["ln"].ys = fy(pts[:, 1])
        e["ln"].do(1.0)
        e["ln"].ln.set_color(kolor)
        e["ln"].ln.set_alpha(alpha)
        e["poz"].set_data([pts[2, 0], pts[4, 0] + 0.5], [fy(pts[2, 1])] * 2)
        e["poz"].set_alpha(0.8 * alpha)
        for (s_, i, dy), tx in zip(litery, e["lit"]):
            tx.set_y(fy(pts[i, 1] + dy))
            tx.set_alpha(alpha)
        _strzalka(e, fy, u_dalej, kolor, alpha)

    def _strzalka(e, fy, u, kolor, alpha):
        if u <= 0:
            e["dalej"].set_data([], [])
            e["grot"].set_visible(False)
            return
        p0 = np.array([grot_od[0], fy(grot_od[1])])
        p1 = np.array([grot_do[0], fy(grot_do[1])])
        k = p0 + (p1 - p0) * u
        d = (p1 - p0) / np.linalg.norm(p1 - p0)
        n = np.array([-d[1], d[0]])
        e["dalej"].set_data([p0[0], k[0] - 0.3 * d[0]], [p0[1], k[1] - 0.3 * d[1]])
        e["dalej"].set_color(kolor)
        e["dalej"].set_alpha(alpha)
        e["grot"].set_xy([k + 0.12 * d, k - 0.42 * d + 0.2 * n, k - 0.42 * d - 0.2 * n])
        e["grot"].set_color(kolor)
        e["grot"].set_alpha(alpha)
        e["grot"].set_visible(True)

    gora = warstwa(GREEN)
    dol = warstwa(GREEN, z=5)
    r_ = 0.42
    xk, yk_g, yk_d = grot_do[0] + 1.1, YM + grot_do[1] - 0.25, YM - grot_do[1] + 0.25
    ptaszek = _ptaszek(ax, xk - 0.45, yk_g - 0.45, 0.95, GREEN, lw=14)
    krz = [ax.plot([], [], color=RED, lw=14, solid_capstyle="round", zorder=8)[0] for _ in range(2)]
    T_RYS, T_DALEJ, T_PT, T_OS, T_FLIP, T_DALEJ2, T_KRZ = (0.2, 1.3), (1.3, 1.8), (1.8, 2.15), 2.2, (2.5, 3.4), \
        (3.4, 3.9), (3.95, 4.35)

    def update(t):
        # trend w górę rysowany od A, potem ruch dalej i ptaszek
        u = lin(t, *T_RYS)
        gora["ln"].do(u)
        for tx in gora["lit"]:
            tx.set_alpha(0)
        if t >= T_RYS[1]:
            ustaw(gora, 1, gladko(t, *T_DALEJ), GREEN, 1 - 0.55 * gladko(t, *T_FLIP))
        else:
            gora["poz"].set_data([], [])
            _strzalka(gora, lambda d: YM + np.asarray(d), 0, GREEN, 1)
            for (s_, i, dy), tx in zip(litery, gora["lit"]):
                tx.set_alpha(gladko(t, T_RYS[0] + (T_RYS[1] - T_RYS[0]) * i / 5, T_RYS[0] + (T_RYS[1] - T_RYS[0]) * i / 5 + 0.25))
        ptaszek(lin(t, *T_PT))
        ptaszek.ln.set_alpha(1 - 0.55 * gladko(t, *T_FLIP))
        os_.set_alpha(0.9 * gladko(t, T_OS, T_OS + 0.3))
        # lustro: kopia składa się przez oś i wychodzi pod nią na czerwono
        if t >= T_FLIP[0]:
            g = gladko(t, *T_FLIP)
            s = 1 - 2 * g
            ustaw(dol, s, 1.0 if s > 0 else gladko(t, *T_DALEJ2), GREEN if s > 0 else RED)
        else:
            ustaw(dol, 1, 0, GREEN, 0)
            dol["ln"].ln.set_data([], [])
        v = lin(t, *T_KRZ)
        a1, a2 = min(v / 0.5, 1), max((v - 0.5) / 0.5, 0)
        krz[0].set_data(([xk - r_, xk - r_ + 2 * r_ * a1], [yk_d + r_, yk_d + r_ - 2 * r_ * a1]) if a1 > 0 else ([], []))
        krz[1].set_data(([xk + r_, xk + r_ - 2 * r_ * a2], [yk_d + r_, yk_d + r_ - 2 * r_ * a2]) if a2 > 0 else ([], []))

    return sc, update, 5.5


def a_tylko_w_gore(D):
    """„Ktoś powie: czyli trend działa, ale tylko w górę. Nie do końca.”: napis pisany jak 0_01_cytaty,
    na „Nie do końca” (ok. 3 s) przekreślony czerwoną kreską i wyszarzony."""
    sc = Scena()
    linie = ["„CZYLI TREND DZIAŁA,", "ALE TYLKO W GÓRĘ”"]
    ys, starts, cps, size = [5.2, 3.35], [0.3, 1.5], 20.0, 110
    napisy = [Napis(sc, W / 2, y, s, size) for s, y in zip(linie, ys)]
    kursor = Kursor(sc, size)
    h = size / PT * 0.74 * 0.42                     # kreska na wysokości środka wielkich liter
    kreski = [sc.ax.plot([], [], color=RED, lw=9, solid_capstyle="round", zorder=6)[0] for _ in linie]
    T_KRESKA = [3.0, 3.35]

    def update(t):
        akt = None
        for n, t0 in zip(napisy, starts):
            k = n.pisz(t, t0, cps)
            if t >= t0:
                akt = (n, k, t < n.koniec(t0, cps))
            n.kolor(mix(FG, GREY, gladko(t, T_KRESKA[0], T_KRESKA[0] + 0.6)))
        kursor.ustaw(t, *(akt or (None,)) if t < T_KRESKA[0] else (None,))
        for n, kr, t0 in zip(napisy, kreski, T_KRESKA):
            u = gladko(t, t0, t0 + 0.4)
            x0 = n.x0 - 0.2
            kr.set_data(([x0, x0 + (n.w + 0.4) * u], [n.y + h, n.y + h]) if u > 0 else ([], []))

    return sc, update, 5.5


def a_trend_dziala(D):
    """„Wygląda na to, że trend działa… możemy się rozejść. / Jest tylko jeden mały problem.”:
    TREND DZIAŁA + rysowany zielony ptaszek, napis znika (cisza po urwanej muzyce),
    wraca z żółtym pytajnikiem w miejscu ptaszka."""
    sc = Scena()
    tekst = jezyk.tr("TREND DZIAŁA")
    with jezyk.surowo():
        size = sc.dopasuj(tekst, 170, 11.5)        # po angielsku dłuższy napis: mniejsza czcionka
        w = sc.szer(tekst, size)
    h = size / PT * 0.74                            # wysokość wielkich liter (jak w Kursor)
    gap, wz = 0.55, 1.05 * h                         # odstęp i szerokość znaku
    x0 = W / 2 - (w + gap + wz) / 2
    y = H / 2 - h / 2
    with jezyk.surowo():
        tx = sc.tekst(x0, y, tekst, size, ha="left", va="baseline", alpha=0)
    xs = x0 + w + gap
    pkt = np.array([[xs + 0.04 * wz, y + 0.50 * h], [xs + 0.38 * wz, y + 0.12 * h], [xs + 0.98 * wz, y + 0.98 * h]])
    ptaszek, = sc.ax.plot([], [], color=GREEN, lw=30 * size / 170, solid_capstyle="round", solid_joinstyle="round", zorder=5)
    pyt_size = size * 1.12
    pyt = sc.tekst(x0 + w + 0.2, y + h / 2, "?", pyt_size, YELLOW, ha="left", alpha=0, zorder=5)   # tuż przy napisie
    T_ZNIKA, T_WRACA, T_PYT, T_KON = 4.3, 6.0, 6.35, 9.0

    def ptaszek_do(u):
        """Ptaszek rysowany jednym pociągnięciem: krótkie ramię (35% czasu), potem długie."""
        if u <= 0:
            return [], []
        if u < 0.35:
            v = u / 0.35
            p = pkt[0] + (pkt[1] - pkt[0]) * v
            return [pkt[0][0], p[0]], [pkt[0][1], p[1]]
        v = (u - 0.35) / 0.65
        p = pkt[1] + (pkt[2] - pkt[1]) * v
        return [pkt[0][0], pkt[1][0], p[0]], [pkt[0][1], pkt[1][1], p[1]]

    def update(t):
        if t < T_WRACA:
            a = gladko(t, 0.2, 0.6) * (1 - gladko(t, T_ZNIKA, T_ZNIKA + 0.5))
            tx.set_alpha(a)
            tx.set_y(y - 0.25 * (1 - gladko(t, 0.2, 0.6)))
            ptaszek.set_data(*ptaszek_do(lin(t, 0.65, 1.0)))
            ptaszek.set_alpha(1 - gladko(t, T_ZNIKA, T_ZNIKA + 0.5))
            pyt.set_alpha(0)
        else:
            ptaszek.set_data([], [])
            tx.set_y(y)
            tx.set_alpha(gladko(t, T_WRACA, T_WRACA + 0.35))
            u = lin(t, T_PYT, T_PYT + 0.28)          # „przybicie” jak pieczątka
            pyt.set_alpha(u)
            pyt.set_fontsize(pyt_size * (1 + 0.6 * (1 - u) ** 2))

    return sc, update, T_KON


# ---------- dodatki 23.12: miejsca w skrypcie bez animacji ----------

def _ptaszek(ax, x, y, h, color=GREEN, lw=22, zorder=8):
    """Ptaszek rysowany jednym pociągnięciem (x, y = lewy dolny róg, h = wysokość). Zwraca funkcję u → rysuj."""
    pkt = np.array([[x + 0.04 * h, y + 0.50 * h], [x + 0.38 * h, y + 0.12 * h], [x + 0.98 * h, y + 0.98 * h]])
    ln, = ax.plot([], [], color=color, lw=lw, solid_capstyle="round", solid_joinstyle="round", zorder=zorder)

    def rysuj(u):
        if u <= 0:
            ln.set_data([], [])
        elif u < 0.35:
            p = pkt[0] + (pkt[1] - pkt[0]) * (u / 0.35)
            ln.set_data([pkt[0][0], p[0]], [pkt[0][1], p[1]])
        else:
            p = pkt[1] + (pkt[2] - pkt[1]) * ((u - 0.35) / 0.65)
            ln.set_data([pkt[0][0], pkt[1][0], p[0]], [pkt[0][1], pkt[1][1], p[1]])
    rysuj.ln = ln
    return rysuj


def a_moneta_zamiast_trendu(D):
    """„Zamiast grać zgodnie z trendem, o wejściu decyduje… rzut monetą. Strategia wchodzi w losowych dniach”:
    wykres A-B-C z 1_02, reguła (A, B, C, wejście nad B) gaśnie, nad wykresem rzuty monetą: orzeł = wejście
    w losowy dzień, reszka = nic. Bez napisów."""
    sc = Scena()
    r = RegulaABC(sc, _prog_zlota(D))
    sc.tekst(W / 2, 0.45, "ilustracja", 18, GREY, "Inter")
    fx, fy, p = r.fx, r.fy, r.p
    regula = [e for _, els in r.pkt for e in els] + [r.ac, r.bpoz, r.bpoz_txt]
    dni, wyniki = [3, 9, 13, 18, 24, 28], "OROORO"
    T_GASNIE, T_RZUT, ODST = (0.3, 1.0), 1.2, 0.75
    monety, wejscia = [], []
    for k, (d, w) in enumerate(zip(dni, wyniki)):
        y = fy(p[d]) + 1.05
        monety.append((Moneta(sc.ax, fx(d), y, 0.34, w, size=24), T_RZUT + ODST * k, w, d))
        wej, = sc.ax.plot([fx(d)], [fy(p[d])], "o", ms=17, color=GREEN, mec=BG, mew=2.5, zorder=7, alpha=0)
        wejscia.append(wej)
    ring, = sc.ax.plot([], [], "o", mfc="none", mec=GREEN, mew=3, zorder=7)

    def update(t):
        r.faza_abc(INF)
        r.top1.set_alpha(0)
        g = gladko(t, *T_GASNIE)
        for e in regula:
            e.set_alpha((e.get_alpha() or 1.0) * (1 - 0.85 * g))
        r.wej.set_alpha(1 - g)                        # wejście z reguły znika
        r.ring.set_data([], [])
        ostatni = None
        for (m, t0, w, d), wej in zip(monety, wejscia):
            pojaw = gladko(t, t0 - 0.35, t0)
            m.e.set_alpha(pojaw)
            m.update(t, t0, dur=0.5, wysokosc=0.35)
            ladowanie = t0 + 0.5
            if w == "O":
                wej.set_alpha(1.0 if t >= ladowanie else 0.0)
                if t >= ladowanie:
                    ostatni = (fx(d), fy(p[d]), ladowanie)
            else:                                     # reszka: moneta gaśnie, wejścia nie ma
                m.e.set_alpha(pojaw * (1 - 0.6 * gladko(t, ladowanie + 0.2, ladowanie + 0.5)))
                m.txt.set_alpha(m.txt.get_alpha() * (1 - 0.6 * gladko(t, ladowanie + 0.2, ladowanie + 0.5)))
        if ostatni:
            RegulaABC._ring(ring, ostatni[0], ostatni[1], t, ostatni[2])

    return sc, update, T_RZUT + ODST * len(dni) + 1.5


def a_zloto_x10(D):
    """„Złoto w długim terminie rośnie. Od 2003 roku podrożało ponad dziesięciokrotnie”: cena złota rysuje się
    od 2003 roku, przy końcu linii jedzie mnożnik ×1 → ×N, na końcu poziom startu i klamra z mnożnikiem."""
    cl = D.zamkniecia(ZLOTO_5, "2003-08-04", "2025-12-31")
    if cl is None or len(cl) < 100:
        raise Brak("brak zamknięć złota (XAUUSD) od 2003 roku")
    v = cl.to_numpy(float)
    N = len(v)
    krok = max(1, N // 900)
    idx = np.r_[np.arange(0, N, krok), N - 1]
    sc = Scena(dane=True)
    ax = sc.ax
    X0, X1, YB, YT = 1.0, 13.2, 1.4, 7.6
    lo, hi = 0.0, v.max() * 1.04
    fx = lambda i: X0 + (X1 - X0) * np.asarray(i) / (N - 1)  # noqa: E731
    fy = lambda x: YB + (YT - YB) * (np.asarray(x) - lo) / (hi - lo)  # noqa: E731
    linia = Linia(ax, fx(idx), fy(v[idx]), color=YELLOW, lw=3.2, zorder=4)
    daty = cl.index
    sc.tekst(X0, YB - 0.45, str(daty[0].year), 26, FG, "Inter", "semibold")
    sc.tekst(X1, YB - 0.45, str(daty[-1].year), 26, FG, "Inter", "semibold")
    ax.plot([X0, X1], [YB, YB], color=DIM, lw=2)
    start, = ax.plot([], [], color=GREY, lw=2, ls=(0, (6, 5)), zorder=2)
    mnoz = sc.tekst(X0, YB, "", 64, YELLOW, ha="left", alpha=0, zorder=6)
    xk = X1 + 0.45
    klamra, = ax.plot([], [], color=FG, lw=3, zorder=5, solid_joinstyle="miter")
    wynik_m = v[-1] / v[0]
    with jezyk.surowo():
        koniec = sc.tekst(xk + 0.25, (fy(v[0]) + fy(v[-1])) / 2, f"×{wynik_m:.0f}", 96, YELLOW, ha="left",
                          alpha=0, zorder=6)
    T_RYS, T_KL = (0.3, 4.3), 4.6

    def update(t):
        u = lin(t, *T_RYS)
        xe, ye = linia.do(u)
        i = int(round(u * (N - 1)))
        m = v[min(i, N - 1)] / v[0]
        a = gladko(t, 0.5, 0.9) * (1 - gladko(t, T_KL, T_KL + 0.4))
        with jezyk.surowo():
            mnoz.set_text(f"×{m:.1f}".replace(".", ","))
        mnoz.set_position((min(xe - 0.6, X1 - 2.6), min(ye + 0.55, YT + 0.2)))
        mnoz.set_alpha(a)
        g = gladko(t, T_KL, T_KL + 0.6)
        start.set_data(([X0, X0 + (xk - X0) * g], [fy(v[0])] * 2) if g > 0 else ([], []))
        k = gladko(t, T_KL + 0.4, T_KL + 1.0)
        if k > 0:
            y0, y1 = fy(v[0]), fy(v[0]) + (fy(v[-1]) - fy(v[0])) * k
            klamra.set_data([xk - 0.15, xk, xk, xk - 0.15], [y0, y0, y1, y1])
        else:
            klamra.set_data([], [])
        koniec.set_alpha(gladko(t, T_KL + 0.9, T_KL + 1.3))

    return sc, update, T_KL + 3.0


def _os_pasa(sc, D):
    """Oś i skala jak w 3_04_pas (te same lo/hi), żeby cięcie na 3_04a było niewidoczne."""
    row = wiersz(D.s5(), ZLOTO_5)
    w = wynik(row)
    lo, hi = zakres_pct(w.dol, w.gora, w.wynik, min_lo=35, min_hi=65, zapas=8)
    X0, X1, YA = 1.0, 15.0, 1.7
    fx = lambda q: X0 + (X1 - X0) * (np.asarray(q) - lo) / (hi - lo)  # noqa: E731
    ax = sc.ax
    ax.plot([X0, X1], [YA, YA], color=DIM, lw=2.5)
    for q in np.arange(lo, hi + 0.1, 5):
        ax.plot([fx(q)] * 2, [YA - 0.08, YA + 0.08], color=DIM, lw=2.5)
        sc.tekst(fx(q), YA - 0.36, f"{q:.0f}%", 18, GREY, "Inter")
    return w, fx, YA


def a_wyniki_wykresow(D):
    """„Na każdym z tych wykresów sprawdzimy… Na jednym wyjdzie 48%, na innym 52%”: mały wykres z monety
    rysuje się nad osią, jego wynik zamienia się w kropkę i spada na oś; dwa pierwsze wolno (48 i 52%),
    potem coraz szybciej. Oś i skala jak w 3_04, więc dalej idzie 3_04a_pas_chmura."""
    sc = Scena(dane=True)
    ax = sc.ax
    w, fx, YA = _os_pasa(sc, D)
    rng = np.random.default_rng(23)
    sd = (w.gora - w.dol) / 3.92
    wart = [48.0, 52.0] + list(np.round(rng.normal(w.srodek, sd, 22)))
    PX0, PX1, PY0, PY1 = 5.6, 10.4, 4.3, 7.4
    ramka = sc.panel(PX0 - 0.25, PY0 - 0.25, PX1 - PX0 + 0.5, PY1 - PY0 + 0.5, PANEL, r=0.2, alpha=0, zorder=1)
    # plan: (t_start, czas rysowania, wartość); pierwsze dwa wolno, potem przyspiesza
    plan, t = [], 0.4
    for k, q in enumerate(wart):
        dur = 1.3 if k < 2 else max(0.18, 0.7 * 0.8 ** (k - 2))
        plan.append((t, dur, q))
        t += dur + (0.9 if k < 2 else 0.12)
    T_KON = t + 1.0
    wykresy = []
    for k in range(len(wart)):
        n = 90
        y = np.cumsum(rng.normal(0.02, 0.35, n))
        y = (y - y.min()) / (y.max() - y.min() + 1e-9)
        wykresy.append(Linia(ax, np.linspace(PX0, PX1, n), PY0 + 0.15 + (PY1 - PY0 - 0.3) * y, color=FG, lw=2.4,
                             zorder=3))
    liczba = sc.tekst(PX1 + 0.6, (PY0 + PY1) / 2, "", 64, FG, ha="left", alpha=0, zorder=6)
    kropka, = ax.plot([], [], "o", ms=16, color=FG, zorder=7)
    lezace = ax.scatter([], [], s=150, color=FG, linewidths=0, zorder=4)
    stos: dict = {}
    pozycje = []
    for t0, dur, q in plan:
        j = stos.get(q, 0)
        stos[q] = j + 1
        pozycje.append((float(fx(q)), YA + 0.2 + 0.25 * j))

    def update(t):
        ramka.set_alpha(gladko(t, 0.1, 0.4) * (1 - gladko(t, T_KON - 0.9, T_KON - 0.4)))   # na końcu sama oś
        lez = []
        aktywny = None
        for k, ((t0, dur, q), (xd, yd)) in enumerate(zip(plan, pozycje)):
            t_wynik, t_spad = t0 + dur, t0 + dur + (0.45 if k < 2 else 0.08)
            t_lad = t_spad + (0.45 if k < 2 else 0.25)
            if t0 <= t < t_lad:
                aktywny = (k, t0, dur, q, xd, yd, t_wynik, t_spad, t_lad)
            if t >= t_lad:
                lez.append((xd, yd))
            if not (t0 <= t < t_lad):
                wykresy[k].do(0)
        lezace.set_offsets(np.array(lez) if lez else np.empty((0, 2)))
        if aktywny is None:
            liczba.set_alpha(0)
            kropka.set_data([], [])
            return
        k, t0, dur, q, xd, yd, t_wynik, t_spad, t_lad = aktywny
        wykresy[k].do(lin(t, t0, t_wynik))
        if t >= t_spad:
            wykresy[k].ln.set_alpha(1 - lin(t, t_spad, t_lad))
        else:
            wykresy[k].ln.set_alpha(1)
        with jezyk.surowo():
            liczba.set_text(f"{q:.0f}%")
        liczba.set_alpha(gladko(t, t_wynik, t_wynik + 0.12) * (1 - lin(t, t_spad, t_spad + 0.1)))
        u = lin(t, t_spad, t_lad)
        if t >= t_spad:
            x0, y0 = PX1 + 1.4, (PY0 + PY1) / 2
            kropka.set_data([x0 + (xd - x0) * u], [y0 + (yd - y0) * u ** 2])
        else:
            kropka.set_data([], [])

    return sc, update, T_KON


def a_gdzie_zloto(D):
    """„Na koniec sprawdzimy, gdzie wypada prawdziwe złoto. Jeśli mieści się w zakresie… Jeśli jest powyżej…”:
    gotowa chmura z pasem (koniec 3_04a), z prawej spoza kadru wjeżdża złota kreska z „?”: najpierw w pas
    (obok niej żółte schody = nic ponad schody), potem nad pas (zielona, ptaszek = trend istnieje).
    Pozycje są przykładowe, prawdziwy wynik złota pokazuje dopiero 3_04b."""
    sc, baza, _ = a_pas(D, "chmura")
    ax = sc.ax
    w = wynik(wiersz(D.s5(), ZLOTO_5))
    lo, hi = zakres_pct(w.dol, w.gora, w.wynik, min_lo=35, min_hi=65, zapas=8)
    fx = lambda q: 1.0 + 14.0 * (np.asarray(q) - lo) / (hi - lo)  # noqa: E731
    x_in, x_out = float(fx((w.dol + w.gora) / 2 + 2)), float(fx(min(w.gora + 5, hi - 1)))
    x_start = W + 1.0
    kreska, = ax.plot([], [], color=YELLOW, lw=6, zorder=8, solid_capstyle="round")
    pyt = sc.tekst(x_start, 6.65, "?", 70, YELLOW, zorder=9)
    # mini schody obok kreski (to tylko schody)
    st_x = np.array([0, 0.35, 0.35, 0.7, 0.7, 1.05, 1.05, 1.4])
    st_y = np.array([0, 0, 0.3, 0.3, 0.6, 0.6, 0.9, 0.9])
    schody, = ax.plot([], [], color=YELLOW, lw=5, zorder=9, solid_joinstyle="miter")
    krawedz, = ax.plot([], [], color=GREEN, lw=3, ls=(0, (6, 4)), zorder=6)
    ptaszek = _ptaszek(ax, 0, 0, 1.0, GREEN, 20, 10)
    T_IN, T_SCH, T_OUT, T_PT = (0.4, 1.6), 2.0, (4.4, 5.4), 5.6
    YT, YD = 6.2, 1.55

    def update(t):
        baza(INF)
        u_in, u_out = gladko(t, *T_IN), gladko(t, *T_OUT)
        x = x_start + (x_in - x_start) * u_in + (x_out - x_in) * u_out
        kol = mix(YELLOW, GREEN, gladko(t, T_OUT[1] - 0.2, T_OUT[1] + 0.2))
        kreska.set_data([x, x], [YT, YD])
        kreska.set_color(kol)
        pyt.set_x(x)
        pyt.set_color(kol)
        pyt.set_alpha(1 - gladko(t, T_PT, T_PT + 0.3))
        a = gladko(t, T_SCH, T_SCH + 0.4) * (1 - gladko(t, T_OUT[0], T_OUT[0] + 0.3))
        schody.set_data(x + 0.45 + st_x, 4.3 + st_y)
        schody.set_alpha(a)
        k = gladko(t, T_OUT[0] + 0.3, T_OUT[0] + 0.8)
        xg = float(fx(w.gora))
        krawedz.set_data(([xg, xg], [YD, YD + (YT - YD) * k]) if k > 0 else ([], []))
        ptaszek.ln.set_data([], [])
        h = 1.0
        ptaszek_x, ptaszek_y = x - h / 2, 6.15
        u = lin(t, T_PT, T_PT + 0.4)
        if u > 0:
            pkt = np.array([[ptaszek_x + 0.04 * h, ptaszek_y + 0.50 * h], [ptaszek_x + 0.38 * h, ptaszek_y + 0.12 * h],
                            [ptaszek_x + 0.98 * h, ptaszek_y + 0.98 * h]])
            if u < 0.35:
                q = pkt[0] + (pkt[1] - pkt[0]) * (u / 0.35)
                ptaszek.ln.set_data([pkt[0][0], q[0]], [pkt[0][1], q[1]])
            else:
                q = pkt[1] + (pkt[2] - pkt[1]) * ((u - 0.35) / 0.65)
                ptaszek.ln.set_data([pkt[0][0], pkt[1][0], q[0]], [pkt[0][1], pkt[1][1], q[1]])

    return sc, update, T_PT + 2.4


# ---------- schody ruchome pod muzykę (2_05a) ----------
# Podkład „drugi drop” (Lyria, 2:56): 115,02 BPM, siatka bitów od 0,0953 s, drop na 32. bicie (0:16,79),
# tuż przed nim ok. 0,8 s ciszy. Klip zaczyna się na 12. bicie utworu (0:06,36) i kończy na 44. (0:23,05).
SCHODY_BPM, SCHODY_FAZA = 115.02, 0.0953
SCHODY_START, SCHODY_DROP, SCHODY_KONIEC = 12, 32, 44     # numery bitów w utworze


def a_schody_bit(D, kulka=False, efekty=True):
    """efekty=False (2_05b, 2_06c): bez błysku i iskier na dropie i przy banknotach, reszta bez zmian.
    kulka=True (2_06b): te same schody i muzyka, ale zamiast dolarów czerwona kulka (short), która co dwa bity
    stacza się o stopień w dół. Przed dropem schody jadą tak samo wolno, więc kulka stoi w miejscu; od dropu
    schody przyspieszają i wywożą ją w górę, choć nadal turla się w dół. Za kulką ślad jej drogi.

    „Wyobraź sobie, że każdy moment wejścia jest potencjalnym schodkiem…”: ruchome schody z dolarami pod
    podkład. Schodki przeskakują na bit (przed dropem co pół schodka, w ostatnim takcie co schodek, na bicie
    ciszy stoją), na dropie błysk, uderzenie kamery i iskry, potem co bit dolar z góry schodów leci banknotem
    do worka. W tle blade złoto, które rośnie. Bez napisów."""
    from matplotlib.transforms import Affine2D
    P = 60.0 / SCHODY_BPM
    T0 = SCHODY_FAZA + SCHODY_START * P                     # czas utworu na początku klipu
    bit = lambda n: SCHODY_FAZA + n * P - T0               # noqa: E731  czas klipu n-tego bitu utworu
    T_DROP, T_KON = bit(SCHODY_DROP), bit(SCHODY_KONIEC)
    T_CISZA = T_DROP - 0.75

    def ruch_bitu(n):                                       # ile schodków na bicie n
        if n < SCHODY_DROP - 4:
            return 0.5
        if n < SCHODY_DROP - 1:
            return 1.0
        if n == SCHODY_DROP - 1:
            return 0.0                                      # cisza przed dropem: schody stają
        return 1.0

    def ease(u):                                            # szybki start, miękkie lądowanie
        return 1 - (1 - u) ** 3

    def s_od(t):
        s = 0.0
        for n in range(SCHODY_START, SCHODY_KONIEC + 1):
            tn = bit(n)
            if t < tn:
                break
            dl = 0.42 * P if n < SCHODY_DROP else 0.3 * P
            s += ruch_bitu(n) * ease(min(1.0, (t - tn) / dl))
        return s

    sc = Scena()
    ax = sc.ax
    rng = np.random.default_rng(115)

    # --- tło: siatka, blade złoto rosnące w tle, zielona poświata, winieta (rysowane raz) ---
    for gx in np.arange(0, W + 0.1, 1.0):
        ax.plot([gx, gx], [0, H], color=DIM, lw=0.8, alpha=0.18, zorder=0)
    for gy in np.arange(0, H + 0.1, 1.0):
        ax.plot([0, W], [gy, gy], color=DIM, lw=0.8, alpha=0.18, zorder=0)
    n_z = 400
    zr = np.cumsum(rng.normal(0.012, 0.09, n_z))
    zr = (zr - zr.min()) / (zr.max() - zr.min())
    zx = np.linspace(-0.2, W + 0.2, n_z)
    zloto = Linia(ax, zx, 2.6 + 6.0 * zr, color=YELLOW, lw=2.5, alpha=0.22, zorder=0)
    yy, xx = np.mgrid[0:270, 0:480]
    cx, cy = 480 * 0.42, 270 * 0.55
    r = np.hypot((xx - cx) / 480, (yy - cy) / 270)
    glow = np.zeros((270, 480, 4))
    glow[..., :3] = to_rgb(GREEN)
    glow[..., 3] = np.exp(-(r / 0.28) ** 2) * 0.22
    poswiata = ax.imshow(glow, extent=(0, W, 0, H), origin="lower", zorder=0, interpolation="bilinear")
    vin = np.zeros((270, 480, 4))
    vin[..., :3] = to_rgb(BG)
    rr = np.hypot((xx - 240) / 480, (yy - 135) / 270)
    vin[..., 3] = np.clip((rr - 0.32) / 0.4, 0, 1) ** 1.6 * 0.85
    ax.imshow(vin, extent=(0, W, 0, H), origin="lower", zorder=30, interpolation="bilinear")

    # drugie, dalsze schody w tle (wolniej, przygaszone): wypełniają górę kadru
    TLO_X0, TLO_XT, TLO_Y0, TLO_DX = -0.6, 9.4, 5.0, 0.55
    TLO_DY = TLO_DX * 0.56
    tlo_obr = Rectangle((TLO_X0, 0), TLO_XT - TLO_X0, H + 2, fc="none", ec="none")
    ax.add_patch(tlo_obr)
    tlo_st = LineCollection([], colors=[DIM], linewidths=2, alpha=0.55, zorder=1)
    tlo_st.set_clip_path(tlo_obr)
    ax.add_collection(tlo_st)
    tlo_hx = np.array([TLO_X0, TLO_XT])
    ax.plot(tlo_hx, TLO_Y0 + (tlo_hx - TLO_X0) * 0.56 + 0.95, color=GREEN, lw=2.5, alpha=0.16, zorder=1)
    tlo_monety = ax.scatter([], [], s=130, color=RED if kulka else GREEN, alpha=0.22, linewidths=0, zorder=1)
    # podłoga pod workiem i snop światła z góry
    ax.plot([11.3, W + 0.5], [0.85, 0.85], color=DIM, lw=2, alpha=0.7, zorder=2)
    snop = np.zeros((200, 120, 4))
    snop[..., :3] = to_rgb(YELLOW)
    sy_, sx_ = np.mgrid[0:200, 0:120]
    szer_ = 0.18 + 0.82 * (1 - sy_ / 199)               # u dołu szeroki, u góry wąski
    snop[..., 3] = np.clip(1 - np.abs(sx_ / 119 - 0.5) / (0.5 * szer_), 0, 1) ** 1.5 * (1 - sy_ / 199) ** 0.7 * 0.09
    swiatlo = ax.imshow(snop, extent=(12.0, 15.5, 0.85, H + 0.5), origin="lower", zorder=1, interpolation="bilinear")

    # --- geometria schodów ---
    X0, XT, Y0 = 1.0, 11.4, 1.35
    TG = 0.56
    DX = 0.86
    DY = DX * TG
    YT = Y0 + (XT - X0) * TG
    diag = lambda x: Y0 + (np.asarray(x) - X0) * TG       # noqa: E731
    obr = Polygon([(X0, diag(X0) - DY - 0.4), (XT, diag(XT) - DY - 0.4), (XT, diag(XT) + 1.6),
                   (X0, diag(X0) + 1.6)],
                  closed=True, fc="none", ec="none")
    ax.add_patch(obr)
    # kratownica pod schodami (bok) i szyba balustrady
    YB0, YBT = Y0 - DY - 0.35, YT - DY - 0.35             # górna krawędź boku tuż pod zębami stopni
    bok = Polygon([(X0 - 0.6, YB0), (X0, YB0), (XT, YBT), (XT + 0.9, YBT),
                   (XT + 0.9, YBT - 0.95), (XT, YBT - 0.95), (X0, YB0 - 0.95), (X0 - 0.6, YB0 - 0.95)],
                  closed=True, fc="#13171D", ec=DIM, lw=2, zorder=2)
    ax.add_patch(bok)
    for k in range(14):                                     # przetłoczenia na boku
        xa = X0 + 0.35 + k * 0.75
        if xa > XT - 0.3:
            break
        ax.plot([xa, xa + 0.35], [diag(xa) - DY - 1.2, diag(xa + 0.35) - DY - 0.6], color=DIM, lw=1.5, alpha=0.5, zorder=2)
    szyba = Polygon([(X0, diag(X0) + 0.25), (XT, diag(XT) + 0.25), (XT, diag(XT) + 1.35), (X0, diag(X0) + 1.35)],
                    closed=True, fc=GREEN, ec="none", alpha=0.035, zorder=2)
    ax.add_patch(szyba)
    # podesty na dole i na górze
    ax.plot([X0 - 0.9, X0], [Y0 - DY, Y0 - DY], color=FG, lw=3, alpha=0.6, zorder=3, solid_capstyle="round")
    ax.plot([XT, XT + 1.1], [YT - DY, YT - DY], color=FG, lw=3, alpha=0.6, zorder=3, solid_capstyle="round")
    # poręcz z poświatą (warstwy od najszerszej)
    hx = np.array([X0 - 0.35, XT + 0.35])
    hy = diag(hx) + 1.45
    porecz_glow = [ax.plot(hx, hy, color=GREEN, lw=lw_, alpha=0.0, zorder=4, solid_capstyle="round")[0]
                   for lw_ in (26, 16, 9)]
    porecz = ax.plot(hx, hy, color=GREEN, lw=4.5, zorder=5, solid_capstyle="round")[0]
    for xs_ in (X0 + 0.5, (X0 + XT) / 2, XT - 0.5):        # słupki balustrady
        ax.plot([xs_, xs_], [diag(xs_) + 0.25, diag(xs_) + 1.45], color=DIM, lw=2, alpha=0.6, zorder=3)
    led = ax.scatter([], [], s=260, color=FG, alpha=0.9, zorder=6, linewidths=0)   # światełka jadące poręczą

    # schodki: sylwetka (jedna łamana) + żółte krawędzie stopni + pionowe podstopnie
    sylw = Polygon([(0, 0)] * 3, closed=True, fc="#1B2027", ec="none", zorder=3)
    ax.add_patch(sylw)
    sylw.set_clip_path(obr)
    krawedzie = LineCollection([], colors=[YELLOW], linewidths=4, zorder=4, capstyle="butt")
    podstopnie = LineCollection([], colors=[DIM], linewidths=2, zorder=4)
    rowki = LineCollection([], colors=["#2A3038"], linewidths=1.2, zorder=4)
    biezniki = LineCollection([], colors=["#3A424D"], linewidths=2.5, zorder=4)
    for lc in (biezniki, krawedzie, podstopnie, rowki):
        lc.set_clip_path(obr)
        ax.add_collection(lc)

    # --- worek (z prawej, rośnie z każdym banknotem) ---
    BX, GRUNT = 13.75, 0.85
    worek = Ellipse((BX, 0), 1.0, 1.0, fc=YELLOW, ec=BG, lw=3, zorder=12)
    blik = Ellipse((BX, 0), 0.3, 0.5, fc="white", ec="none", alpha=0.18, zorder=13, angle=25)
    szyja = Polygon([(0, 0)] * 4, closed=True, fc=YELLOW, ec=BG, lw=3, zorder=11)
    wiazanie, = ax.plot([], [], color=BG, lw=5, solid_capstyle="round", zorder=13)
    for e in (worek, blik, szyja):
        ax.add_patch(e)
    wtxt = sc.tekst(BX, 0, "$", 50, BG, zorder=14)
    cien = Ellipse((BX, GRUNT), 2.0, 0.28, fc="black", ec="none", alpha=0.5, zorder=10)
    ax.add_patch(cien)

    # --- monety na stopniach i banknoty ---
    tt = np.linspace(0, T_KON + 1, 4000)
    ss = np.array([s_od(t) for t in tt])
    S_KON = ss[-1]
    k_min, k_max = -int(S_KON) - 3, int((XT - X0) / DX) + 2
    X_SZCZYT = XT - DX * 0.55                               # tu moneta schodzi ze schodów
    stopnie = []
    widoczne_na_starcie = []
    for k in range(k_min, k_max + 1):
        x_start = X0 + k * DX                               # lewa krawędź stopnia przy s = 0
        # moment pojawienia się monety: stopień wjechał na schody (albo kolejno na starcie)
        if x_start >= X0:
            t_moneta = None                                 # ustalone niżej (kolejno od dołu)
        else:
            dojazd = X0 + 0.25 * DX - x_start
            t_moneta = float(np.interp(dojazd / DX, ss, tt)) if dojazd / DX <= S_KON else INF
        szczyt = (X_SZCZYT - DX / 2 - x_start) / DX
        t_szczyt = float(np.interp(szczyt, ss, tt)) if szczyt <= S_KON else INF
        if szczyt <= 0 or kulka:
            continue
        if t_moneta is None:
            widoczne_na_starcie.append(len(stopnie))
        kolo = Ellipse((0, 0), 0.56, 0.56, fc=GREEN, ec=BG, lw=2.5, zorder=8, visible=False)
        ax.add_patch(kolo)
        txt = sc.tekst(0, 0, "$", 26, BG, zorder=9, alpha=0)
        bank = FancyBboxPatch((0, 0), 0.95, 0.5, boxstyle="round,pad=0,rounding_size=0.06", fc=GREEN, ec=BG,
                              lw=2, zorder=15, visible=False)
        ax.add_patch(bank)
        btxt = sc.tekst(0, 0, "$", 24, BG, zorder=16, alpha=0)
        stopnie.append(dict(x0=x_start, t_moneta=t_moneta, t_szczyt=t_szczyt, kolo=kolo, txt=txt, bank=bank,
                            btxt=btxt))
    for i, j in enumerate(widoczne_na_starcie):             # monety na starcie: kolejno od dołu, co pół bitu
        stopnie[j]["t_moneta"] = 0.15 + i * 0.09
    # lot banknotu trwa jeden bit, więc worek dostaje banknot na bit
    LOT = P
    przyloty = sorted(d["t_szczyt"] + LOT for d in stopnie
                      if d["t_szczyt"] + LOT < T_KON and d["t_moneta"] is not None and d["t_moneta"] < d["t_szczyt"])

    # --- kulka (short): co dwa bity stacza się o stopień, schody i tak wiozą ją w górę ---
    RK = 0.3
    skoki = [bit(n) for n in range(SCHODY_START + 1, SCHODY_KONIEC, 2)]   # na bicie ciszy też (31)
    SKOK = 0.6 * P
    K_START = 2.0                                          # stopień kulki na starcie (liczony od dołu)

    def kulka_poz(t):
        """(x, y, obrót w stopniach) środka kulki w chwili t."""
        s = s_od(t)
        zjazd, faza = 0.0, None
        for tk in skoki:
            if t >= tk + SKOK:
                zjazd += 1
            elif t >= tk:
                faza = (t - tk) / SKOK
        k = K_START - zjazd
        x = X0 + (k + s) * DX + DX * 0.45
        y = Y0 + (k + s) * DY + RK
        if faza is not None:                                # toczy się w lewo do krawędzi, potem spada stopień
            x -= DX * faza
            spad = np.clip((faza - 0.35) / 0.65, 0, 1)
            y -= DY * spad ** 2 - 0.08 * np.sin(np.pi * np.clip((faza - 0.85) / 0.15, 0, 1))
            zjazd += faza
        return x, y, 360 * zjazd * DX / (2 * np.pi * RK)

    if kulka:
        k_glow = [Ellipse((0, 0), RK * 2 * f, RK * 2 * f, fc=RED, ec="none", alpha=a, zorder=9)
                  for f, a in ((3.2, 0.06), (2.2, 0.12))]
        k_kolo = Ellipse((0, 0), 2 * RK, 2 * RK, fc=RED, ec=BG, lw=2.5, zorder=10)
        k_blik = Ellipse((0, 0), 0.5 * RK, 0.32 * RK, fc="white", ec="none", alpha=0.45, zorder=12, angle=30)
        for e in k_glow + [k_kolo, k_blik]:
            ax.add_patch(e)
        k_pasek, = ax.plot([], [], color=BG, lw=3, alpha=0.55, zorder=11, solid_capstyle="round")
        k_cien = Ellipse((0, 0), 2.0 * RK, 0.22 * RK, fc="black", ec="none", alpha=0.45, zorder=7)
        ax.add_patch(k_cien)
        k_slad = LineCollection([], linewidths=4, zorder=6, capstyle="round")
        ax.add_collection(k_slad)
        tt_k = np.linspace(0, T_KON, 1200)
        slad_xy = np.array([kulka_poz(t_)[:2] for t_ in tt_k])
        for e in (worek, blik, szyja, cien):
            e.set_visible(False)
        wiazanie.set_visible(False)
        wtxt.set_visible(False)
        swiatlo.set_visible(False)

    # --- iskry: wybuch na dropie + małe przy każdym banknocie po dropie ---
    isk = []
    for _ in range(140):
        zr_ = rng.choice(["worek", "szczyt", "porecz"])
        if zr_ == "worek":
            x_, y_ = kulka_poz(T_DROP)[:2] if kulka else (BX, GRUNT + 1.4)
        elif zr_ == "szczyt":
            x_, y_ = XT, YT + 0.4
        else:
            xq = rng.uniform(X0, XT)
            x_, y_ = xq, float(diag(xq)) + 1.45
        ang = rng.uniform(0, 2 * np.pi)
        v = rng.uniform(1.5, 6.0)
        isk.append((T_DROP, x_, y_, v * np.cos(ang), v * np.sin(ang) + 2.0, rng.uniform(0.6, 1.3)))
    for tp in przyloty:
        if tp >= T_DROP:
            for _ in range(7):
                ang = rng.uniform(0.2 * np.pi, 0.8 * np.pi)
                v = rng.uniform(1.5, 3.5)
                isk.append((tp, BX, GRUNT + 1.6, v * np.cos(ang), v * np.sin(ang), rng.uniform(0.35, 0.6)))
    isk = np.array(isk)
    iskry = ax.scatter([], [], s=40, color=GREEN, linewidths=0, zorder=20)
    blysk = Rectangle((-1, -1), W + 2, H + 2, color=mix(FG, GREEN, 0.25), alpha=0, zorder=40, lw=0)
    ax.add_patch(blysk)

    def puls(t, od=SCHODY_START):
        """1 tuż po bicie, opada do 0 w ćwierć bitu."""
        n = np.floor((t + T0 - SCHODY_FAZA) / P)
        if n < od:
            return 0.0
        return float(np.exp(-(t - bit(n)) / (0.16 * P)))

    def update(t):
        s = s_od(t)
        cisza = gladko(t, T_CISZA, T_CISZA + 0.15) * (1 - (t >= T_DROP))
        # kamera: powolny najazd w budowie, uderzenie na dropie, potem lekkie pulsy na „raz” taktu
        z = 1.0 + 0.045 * lin(t, 0, T_CISZA) - 0.02 * cisza
        if t >= T_DROP:
            z = 1.0 + 0.09 * np.exp(-(t - T_DROP) / 0.25) + 0.012 * puls(t) * (
                (np.floor((t + T0 - SCHODY_FAZA) / P) % 4) == 0)
        cxk, cyk = W * (0.43 if kulka else 0.48), H * 0.52
        ax.set_xlim(cxk - W / 2 / z, cxk + W / 2 / z)
        ax.set_ylim(cyk - H / 2 / z, cyk + H / 2 / z)
        # tło
        zloto.do(0.35 + 0.65 * lin(t, 0.0, 3.0))
        zloto.ln.set_alpha(0.16 + 0.18 * np.exp(-max(0.0, t - T_DROP) / 0.6) * (t >= T_DROP))
        energia = 0.35 + 0.65 * lin(t, 0, T_CISZA)
        if t >= T_DROP:
            energia = 1.0 + 0.8 * np.exp(-(t - T_DROP) / 0.4)
        energia *= 1 - cisza
        poswiata.set_alpha(min(1.0, 0.5 + 0.5 * energia))
        # poręcz: poświata pulsuje na bit
        p_ = puls(t) * (1 - cisza)
        for g_, a_ in zip(porecz_glow, (0.06, 0.1, 0.18)):
            g_.set_alpha(a_ * energia * (0.6 + 0.9 * p_))
        porecz.set_color(mix(GREEN, FG, 0.35 * p_))
        lx = X0 + np.mod(np.array([0.0, 3.4, 6.8]) + s * DX * 1.0, XT - X0)
        led.set_offsets(np.column_stack([lx, diag(lx) + 1.45]))
        led.set_alpha(0.25 + 0.6 * energia / 1.8)
        # stopnie
        k0 = int(np.floor((X0 - X0) / DX - s)) - 1
        pts, kr, pod, row, bz = [], [], [], [], []
        for k in range(k0, k0 + int((XT - X0) / DX) + 4):
            x = X0 + (k + s) * DX
            y = Y0 + (k + s) * DY
            pts += [(x, y), (x + DX, y)]
            kr.append([(x + DX - 0.22, y), (x + DX, y)])
            bz.append([(x, y), (x + DX - 0.22, y)])
            pod.append([(x + DX, y), (x + DX, y + DY)])
            row.append([(x + 0.1, y - 0.12), (x + DX - 0.1, y - 0.12)])
        xb0, xb1 = pts[0][0], pts[-1][0]
        sylw.set_xy(pts + [(xb1, diag(xb1) - DY - 0.36), (xb0, diag(xb0) - DY - 0.36)])
        krawedzie.set_segments(kr)
        biezniki.set_segments(bz)
        podstopnie.set_segments(pod)
        rowki.set_segments(row)
        # schody w tle: wolniej (paralaksa)
        s2 = 0.6 * s
        segs2, mon2 = [], []
        for k in range(-3, int((TLO_XT - TLO_X0) / TLO_DX) + 3):
            x = TLO_X0 + (k + s2 % 2) * TLO_DX
            y = TLO_Y0 + (k + s2 % 2) * TLO_DY
            segs2 += [[(x, y), (x + TLO_DX, y)], [(x + TLO_DX, y), (x + TLO_DX, y + TLO_DY)]]
            if (k % 2 == 0) and TLO_X0 < x + TLO_DX / 2 < TLO_XT:
                mon2.append((x + TLO_DX / 2, y + 0.2))
        tlo_st.set_segments(segs2)
        tlo_monety.set_offsets(np.array(mon2) if mon2 else np.empty((0, 2)))
        if kulka:
            kx, ky, obr_ = kulka_poz(t)
            pojaw = gladko(t, 0.1, 0.45)
            rr_ = RK * (0.3 + 0.7 * pojaw)
            k_kolo.set_center((kx, ky))
            k_kolo.width = k_kolo.height = 2 * rr_
            for e, f in zip(k_glow, (3.2, 2.2)):
                e.set_center((kx, ky))
                e.width = e.height = 2 * rr_ * f * (1 + 0.25 * puls(t) * (1 - cisza))
                e.set_alpha((0.06 if f > 3 else 0.12) * (0.7 + 0.6 * energia / 1.8) * pojaw)
            k_blik.set_center((kx - 0.35 * rr_, ky + 0.38 * rr_))
            k_blik.width, k_blik.height = 0.5 * rr_, 0.32 * rr_
            a_ = np.deg2rad(obr_)                           # pasek pokazuje obrót (w lewo = przeciwnie do zegara)
            k_pasek.set_data([kx - 0.75 * rr_ * np.cos(a_), kx + 0.75 * rr_ * np.cos(a_)],
                             [ky - 0.75 * rr_ * np.sin(a_), ky + 0.75 * rr_ * np.sin(a_)])
            k_cien.set_center((kx, ky - rr_ + 0.02))
            for e in (k_kolo, k_blik, k_pasek, k_cien):
                e.set_alpha({k_blik: 0.45, k_pasek: 0.55, k_cien: 0.45}.get(e, 1.0) * pojaw)
            i_ = np.searchsorted(tt_k, t)
            if i_ > 2:
                pts_ = slad_xy[max(0, i_ - 600):i_]
                seg_ = np.stack([pts_[:-1], pts_[1:]], axis=1)
                al_ = np.linspace(0, 0.6, len(seg_)) ** 1.5
                cols_ = np.tile(to_rgba(RED), (len(seg_), 1))
                cols_[:, 3] = al_
                k_slad.set_segments(seg_)
                k_slad.set_colors(cols_)
            else:
                k_slad.set_segments([])
        swiatlo.set_alpha(min(1.0, 0.6 + 0.4 * energia))
        # monety i banknoty
        for d in stopnie:
            x = d["x0"] + s * DX + DX / 2
            y = Y0 + (d["x0"] - X0) / DX * DY + s * DY
            na = d["t_moneta"] is not None and t >= d["t_moneta"] and t < d["t_szczyt"]
            if na and X0 <= x - DX / 2 + 0.05:
                u = lin(t, d["t_moneta"], d["t_moneta"] + 0.25)
                sk = 0.2 + 0.8 * u + 0.25 * np.sin(np.pi * u)
                d["kolo"].set_visible(True)
                d["kolo"].set_center((x, y + 0.31))
                d["kolo"].width = d["kolo"].height = 0.56 * sk
                d["txt"].set_position((x, y + 0.29))
                d["txt"].set_fontsize(26 * sk)
                d["txt"].set_alpha(min(1.0, u * 3))
            else:
                d["kolo"].set_visible(False)
                d["txt"].set_alpha(0)
            u = lin(t, d["t_szczyt"], d["t_szczyt"] + LOT)
            if 0 < u < 1 and d["t_moneta"] is not None and d["t_moneta"] < d["t_szczyt"]:
                xa, ya = X_SZCZYT, YT + 0.31
                xb, yb = BX, GRUNT + 1.75 * min(skala_worka(t), 2.3)
                xc = xa + (xb - xa) * u
                yc = ya + (yb - ya) * u + 2.2 * np.sin(np.pi * u)
                sk = 0.6 + 0.4 * np.sin(np.pi * min(1.0, u * 1.4))
                d["bank"].set_visible(True)
                d["bank"].set_bounds(xc - 0.475 * sk, yc - 0.25 * sk, 0.95 * sk, 0.5 * sk)
                d["bank"].set_transform(Affine2D().rotate_deg_around(xc, yc, -400 * u) + ax.transData)
                d["btxt"].set_position((xc, yc - 0.02))
                d["btxt"].set_rotation(-400 * u)
                d["btxt"].set_fontsize(24 * sk)
                d["btxt"].set_alpha(1)
            else:
                d["bank"].set_visible(False)
                d["btxt"].set_alpha(0)
        if not kulka:
            ustaw_worek(t)
        # iskry
        dt_ = t - isk[:, 0]
        m_ = (dt_ >= 0) & (dt_ < isk[:, 5]) & efekty
        if m_.any():
            q = isk[m_]
            dq = dt_[m_]
            px_ = q[:, 1] + q[:, 3] * dq
            py_ = q[:, 2] + q[:, 4] * dq - 4.5 * dq ** 2
            iskry.set_offsets(np.column_stack([px_, py_]))
            al = 1 - dq / q[:, 5]
            cols = np.tile(to_rgba(GREEN), (len(q), 1))
            cols[:, 3] = al
            iskry.set_facecolors(cols)
            iskry.set_sizes(18 + 50 * al)
        else:
            iskry.set_offsets(np.empty((0, 2)))
        blysk.set_alpha(0.42 * np.exp(-(t - T_DROP) / 0.08) if t >= T_DROP and efekty else 0.0)

    def skala_worka(t):
        s_ = 1.0
        for tp in przyloty:
            u = lin(t, tp, tp + 0.3)
            if u > 0:
                s_ += (0.03 if tp < T_DROP else 0.05) * (u + 0.5 * np.sin(np.pi * u))
        return min(s_, 2.0)

    def ustaw_worek(t):
        s_ = skala_worka(t) * (1 + 0.04 * puls(t, SCHODY_DROP))
        a = gladko(t, 0.0, 0.3)
        h = 1.35 * s_
        worek.set_center((BX, GRUNT + h / 2))
        worek.width, worek.height = 1.5 * s_, h
        blik.set_center((BX - 0.38 * s_, GRUNT + h * 0.62))
        blik.width, blik.height = 0.28 * s_, 0.5 * s_
        top = GRUNT + h * 0.96
        szyja.set_xy([(BX - 0.2 * s_, top - 0.25 * s_), (BX + 0.2 * s_, top - 0.25 * s_),
                      (BX + 0.42 * s_, top + 0.48 * s_), (BX - 0.42 * s_, top + 0.48 * s_)])
        wiazanie.set_data([BX - 0.24 * s_, BX + 0.24 * s_], [top + 0.06 * s_] * 2)
        wtxt.set_position((BX, GRUNT + h * 0.46))
        wtxt.set_fontsize(50 * s_)
        cien.width = 2.0 * s_
        for e in (worek, szyja, cien):
            e.set_alpha(a if e is not cien else 0.5 * a)
        blik.set_alpha(0.18 * a)
        wiazanie.set_alpha(a)
        wtxt.set_alpha(a)

    return sc, update, T_KON


RADY_V2 = [   # kolejność i treść jak w skrypcie 16.12
    ("ZANIM ZAGRASZ SHORT, SPRAWDŹ SCHODY",
     "Na rosnącym rynku short jedzie pod prąd ruchomych schodów."),
    ("PORÓWNAJ Z LOSOWYMI WEJŚCIAMI",
     "Ten sam rynek, ten sam stop loss i take profit, tylko dzień wejścia losowy."),
    ("PORÓWNAJ Z KUPNEM I TRZYMANIEM",
     "W TradingView: Buy & hold return. Patrz też na obsunięcie."),
]


def a_rady_razem_v2(tylko_numery: bool = False):
    """Trzy rady ze skryptu 16.12 na jednej planszy. tylko_numery: same karty z numerami 1–2–3 („Trzy rzeczy.”)."""
    def scena(D):
        sc = Scena()
        sc.tekst(W / 2, 8.25, "TRZY RADY", 54)
        karty = []
        for i, (tytul, opis) in enumerate(RADY_V2):
            y = 6.35 - 2.05 * i
            els = [sc.panel(0.8, y - 0.85, 14.4, 1.7, PANEL, r=0.18), sc.tekst(1.75, y, str(i + 1), 90, GREEN)]
            if not tylko_numery:
                els += [sc.tekst(2.75, y + 0.2, tytul, sc.dopasuj(jezyk.tr(tytul), 40, 12.2), ha="left"),
                        sc.tekst(2.77, y - 0.42, opis, 22, GREY, "Inter", ha="left")]
            x0s = [e.get_x() if isinstance(e, FancyBboxPatch) else e.get_position()[0] for e in els]
            karty.append((els, x0s, 0.4 + 0.8 * i))

        def update(t):
            for els, x0s, t0 in karty:
                u = gladko(t, t0, t0 + 0.6)
                for e, x0 in zip(els, x0s):
                    e.set_alpha(u)
                    e.set_x(x0 + (1 - u) * 3.0)

        return sc, update, 5.0 if tylko_numery else 7.0
    return scena


# ---------- najazdy i przewijanie gotowych obrazów (bez klatek kluczowych w DaVinci) ----------

class Obraz:
    """Wideo liczone z jednego obrazu: najazd (powolny zoom na punkt) albo przewijanie w dół (rozpiska)."""

    def __init__(self, img, rodzaj: str, sek: float, cel=(0.5, 0.5), zoom=1.1, rozmycie=0.0):
        self.img, self.rodzaj, self.sek, self.cel, self.zoom = img.convert("RGB"), rodzaj, sek, cel, zoom
        if rozmycie:
            from PIL import ImageFilter
            self.img = self.img.filter(ImageFilter.GaussianBlur(rozmycie))

    def klatka(self, t: float):
        from PIL import Image
        img = self.img
        if self.rodzaj == "najazd":
            z = 1 + (self.zoom - 1) * lin(t, 0, self.sek)          # stałe tempo: łatwo przyciąć w montażu
            fx, fy = self.cel
            w, h = img.width / z, img.height / z
            x0, y0 = fx * img.width * (1 - 1 / z), fy * img.height * (1 - 1 / z)
            return img.resize((1920, 1080), Image.LANCZOS, box=(x0, y0, x0 + w, y0 + h))
        skala = 1920 / img.width
        h = img.height * skala
        y = (h - 1080) * gladko(t, 0.1, self.sek - 0.1) / skala
        return img.resize((1920, 1080), Image.LANCZOS, box=(0, y, img.width, y + 1080 / skala))

    def zapisz(self, nazwa: str) -> None:
        import subprocess
        if VIDEO:
            path = OUT / f"{nazwa}.mp4"
            ff = matplotlib.rcParams["animation.ffmpeg_path"]
            cmd = [ff if shutil.which(ff) or Path(ff).exists() else "ffmpeg", "-y", "-loglevel", "error",
                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1920x1080", "-r", str(FPS), "-i", "-",
                   "-c:v", "libx264", "-b:v", "12000k", *YUV_BT709, str(path)]
            p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
            for k in range(int(round(self.sek * FPS))):
                p.stdin.write(self.klatka(k / FPS).tobytes())
            p.stdin.close()
            if p.wait():
                raise RuntimeError(f"ffmpeg: błąd przy {path}")
            print(f"  {rel(path)}")
        self.klatka(self.sek).save(OUT / f"{nazwa}.png")
        print(f"  {rel(OUT / (nazwa + '.png'))}")


def _klatka_sceny(fn, D, stan=None):
    """Ostatnia klatka sceny w 2× rozdzielczości (ostry najazd)."""
    import io
    from PIL import Image
    sc, update, sek = fn(D)
    update(sek if stan is None else stan)
    buf = io.BytesIO()
    sc.fig.savefig(buf, format="png", dpi=200, facecolor=BG)
    plt.close(sc.fig)
    buf.seek(0)
    return Image.open(buf)


def najazd(fn, cel=(0.5, 0.5), zoom=1.1, sek=8.0):
    """Wolny najazd na ostatnią klatkę animacji (wypełniacz A ze skryptu)."""
    def scena(D):
        return Obraz(_klatka_sceny(fn, D), "najazd", sek, cel, zoom)
    return scena


def _obraz_zewn(*sciezki, jak: str):
    from PIL import Image
    for p in sciezki:
        if p.exists():
            return Image.open(p)
    raise Brak(f"brak {rel(sciezki[0])}: {jak}")


def najazd_quiz(D):
    """Wolny najazd na quiz_A_B.png z moneta_wykres.py (po angielsku: wersja z --lang en)."""
    p = jezyk.sciezka(mw.OUT) / "quiz_A_B.png" if jezyk.EN else mw.OUT / "quiz_A_B.png"
    img = _obraz_zewn(p, jak="python narzedzia/plansze_objasniajace/moneta_wykres.py rzuty"
                      + (" --lang en" if jezyk.EN else "") + " (po rzutach)")
    return Obraz(img, "najazd", 8.0, (0.5, 0.5), 1.08)


def _rozpiska(D):
    folder = TREND / "schody_shorty"
    sciezki = [folder / "rozpiska_schody_shorty.png"]
    if D.sztuczne:
        sciezki.insert(0, folder / "sztuczne" / "rozpiska_schody_shorty.png")
    return _obraz_zewn(*sciezki, jak="python analizy/schody_shorty.py")


def rozpiska_rozmyta(D):
    """1–2 s rozmytej rozpiski 46 rynków przewijanej w dół (cold open: sam „papier” z liczbami)."""
    return Obraz(_rozpiska(D), "przewijanie", 2.0, rozmycie=5)


def rozpiska_przewijanie(D):
    """2 s przewijania rozpiski (rada 1: „Swój rynek znajdziesz w rozpisce…”). Tylko po polsku: rozpiska jest po polsku."""
    if jezyk.EN:
        raise Brak("rozpiska_schody_shorty.png jest tylko po polsku (analizy/schody_shorty.py nie ma --lang en)")
    return Obraz(_rozpiska(D), "przewijanie", 2.5)


# ============================================================
# 5. RADY: WNIOSKI ZE SCHODÓW (27.12)
# ============================================================

class Schodki:
    """Proste ruchome schody (profil z boku) jadące w górę w prawo: stopień szerokości dx przesuwa się
    po przekątnej o off. Kulka stoi na stopniu k (licząc od dołu, względem schodów, może być ułamkiem
    w trakcie staczania)."""

    def __init__(self, sc: Scena, x0, y0, x1, tg=0.56, dx=0.62, zorder=3):
        self.ax, self.x0, self.y0, self.x1, self.tg, self.dx = sc.ax, x0, y0, x1, tg, dx
        self.y1 = y0 + (x1 - x0) * tg
        ax = self.ax
        self.obr = Polygon([(x0, y0 - 1.2), (x1, self.y1 - 1.2), (x1, self.y1 + 2.0), (x0, y0 + 2.0)],
                           closed=True, fc="none", ec="none")
        ax.add_patch(self.obr)
        bok = Polygon([(x0 - 0.5, y0 - 0.15), (x1, self.y1 - 0.15), (x1 + 0.6, self.y1 - 0.15),
                       (x1 + 0.6, self.y1 - 0.85), (x1, self.y1 - 0.85), (x0, y0 - 0.85), (x0 - 0.5, y0 - 0.85)],
                      closed=True, fc="#13171D", ec=DIM, lw=2, zorder=zorder - 1)
        ax.add_patch(bok)
        ax.plot([x0 - 0.8, x0], [y0, y0], color=FG, lw=3, alpha=0.5, zorder=zorder, solid_capstyle="round")
        ax.plot([x1, x1 + 0.9], [self.y1, self.y1], color=FG, lw=3, alpha=0.5, zorder=zorder, solid_capstyle="round")
        hx = np.array([x0 - 0.3, x1 + 0.3])
        self.porecz, = ax.plot(hx, self.diag(hx) + 0.8, color=YELLOW, lw=4, alpha=0.4, zorder=zorder,
                               solid_capstyle="round")
        self.sylw = Polygon([(0, 0)] * 3, closed=True, fc="#1B2027", ec="none", zorder=zorder)
        ax.add_patch(self.sylw)
        self.sylw.set_clip_path(self.obr)
        self.krawedzie = LineCollection([], colors=[YELLOW], linewidths=3.5, zorder=zorder + 1)
        self.krawedzie.set_clip_path(self.obr)
        ax.add_collection(self.krawedzie)
        self.ustaw(0.0)

    def diag(self, x):
        return self.y0 + (np.asarray(x) - self.x0) * self.tg

    def ustaw(self, off: float, alpha: float = 1.0) -> None:
        dx, dy = self.dx, self.dx * self.tg
        o = off % dx
        pts, krawedzie = [], []
        for k in range(-2, int((self.x1 - self.x0) / dx) + 3):
            xl = self.x0 + o + k * dx
            pts += [(xl, self.diag(xl)), (xl, self.diag(xl) + dy)]
            krawedzie.append([(xl, self.diag(xl) + dy), (xl + dx, self.diag(xl) + dy)])
        pts += [(self.x1 + dx, self.diag(self.x1) - 1.2), (self.x0 - dx, self.y0 - 1.2)]
        self.sylw.set_xy(pts)
        self.krawedzie.set_segments(krawedzie)
        for e in (self.sylw, self.krawedzie, self.porecz):
            e.set_alpha(alpha * (0.4 if e is self.porecz else 1.0))

    def kulka(self, off: float, k: float, r: float) -> tuple[float, float]:
        """Środek kulki na stopniu k (k całkowite = stoi; ułamek = w trakcie skoku w dół, z łukiem)."""
        dx, dy = self.dx, self.dx * self.tg
        k0 = np.floor(k)
        u = k - k0
        x = self.x0 + off + (k + 0.5) * dx
        ya = self.diag(self.x0 + off + k0 * dx) + dy
        yb = self.diag(self.x0 + off + (k0 + 1) * dx) + dy
        return x, ya + (yb - ya) * u + r + 0.9 * dy * 4 * u * (1 - u) * (u > 0)


def a_schody_long_short(D):
    """„Na rynku, który latami rósł, short tylko dlatego, że trend jest spadkowy, to gra pod prąd. A long
    z trendem to głównie zarabianie na tym, że rynek i tak rósł.” Ilustracja: dwoje ruchomych schodów.
    Z lewej SHORT: kulka co chwilę stacza się o stopień, a schody i tak wywożą ją ponad wejście (strata).
    Z prawej LONG: kulka stoi i jedzie w górę; napis TREND gaśnie i zostaje przekreślony, pojawia się
    SCHODY (zysk zrobiły schody, nie sygnał)."""
    sc = Scena()
    ax = sc.ax
    R = 0.24
    V = 1.1                                         # ile stopni na sekundę jadą schody
    L = Schodki(sc, 0.9, 1.6, 6.9)
    P = Schodki(sc, 9.0, 1.6, 15.0)
    TL0, TL1, TP0, TP1, T_KON = 0.6, 6.0, 6.3, 11.6, 12.5
    K_L, K_P = 3.0, 0.0                             # stopień startowy kulek
    STOCZ = 1.5                                     # co ile sekund short stacza się o stopień (wolniej niż schody)
    sc.tekst((L.x0 + L.x1) / 2, 8.15, "SHORT", 64, RED)
    sc.tekst((P.x0 + P.x1) / 2, 8.15, "LONG", 64, GREEN)
    tr_trend = sc.tekst((P.x0 + P.x1) / 2 - 1.15, 7.3, "TREND", 34, FG, alpha=0)
    tr_schody = sc.tekst((P.x0 + P.x1) / 2 + 1.25, 7.3, "SCHODY", 34, YELLOW, alpha=0)
    kreska, = ax.plot([], [], color=RED, lw=6, solid_capstyle="round", zorder=9)
    with jezyk.surowo():
        w_trend = sc.szer(jezyk.tr("TREND"), 34)

    def off_L(t):
        return V * L.dx * (min(t, TL1) - TL0) if t > TL0 else 0.0

    def off_P(t):
        return V * P.dx * (min(t, TP1) - TP0) if t > TP0 else 0.0

    def k_short(t):
        dt = min(t, TL1) - TL0 - 0.4
        if dt <= 0:
            return K_L
        n = np.floor(dt / STOCZ)
        u = (dt - n * STOCZ) / (0.45 * STOCZ)       # skok o stopień w dół trwa 45% okresu, potem kulka stoi
        return K_L - n - 1 if u >= 1 else K_L - n - u

    xL0, yL0 = L.kulka(0.0, K_L, R)
    xP0, yP0 = P.kulka(0.0, K_P, R)
    for s_, x0_, y0_ in ((L, xL0, yL0), (P, xP0, yP0)):
        ax.plot([s_.x0 - 0.8, s_.x1 + 0.9], [y0_, y0_], color=GREY, lw=2, ls=(0, (6, 5)), alpha=0.8, zorder=2)
        sc.tekst(s_.x0 - 0.8, y0_ + 0.28, "WEJŚCIE", 18, GREY, "Inter", "semibold", ha="left")
    slad_L, = ax.plot([], [], color=RED, lw=3, alpha=0.7, zorder=6)
    slad_P, = ax.plot([], [], color=GREEN, lw=3, alpha=0.7, zorder=6)
    kul_L = Ellipse((xL0, yL0), 2 * R, 2 * R, fc=RED, ec=BG, lw=2.5, zorder=8)
    kul_P = Ellipse((xP0, yP0), 2 * R, 2 * R, fc=GREEN, ec=BG, lw=2.5, zorder=8, alpha=0)
    for e in (kul_L, kul_P):
        ax.add_patch(e)
    wyn_L = sc.tekst(0, 0, "STRATA", 30, RED, alpha=0, zorder=9)
    wyn_P = sc.tekst(0, 0, "ZYSK", 30, GREEN, alpha=0, zorder=9)
    tt = np.arange(0, T_KON + 1 / FPS, 1 / FPS)
    tor_L = np.array([L.kulka(off_L(t), k_short(t), R) for t in tt])
    tor_P = np.array([P.kulka(off_P(t), K_P, R) for t in tt])

    def update(t):
        i = min(len(tt) - 1, int(round(t * FPS)))
        przyg = 1 - 0.45 * gladko(t, TP0 - 0.3, TP0 + 0.3)     # lewa strona przygasa, gdy rusza prawa
        L.ustaw(off_L(t), przyg)
        P.ustaw(off_P(t), 0.45 + 0.55 * gladko(t, TP0 - 0.6, TP0))
        kul_L.center = tuple(tor_L[i])
        kul_L.set_alpha(przyg)
        slad_L.set_data(tor_L[:i + 1, 0], tor_L[:i + 1, 1] - R)
        slad_L.set_alpha(0.7 * przyg)
        kul_P.center = tuple(tor_P[i])
        kul_P.set_alpha(gladko(t, TP0 - 0.6, TP0))
        j = int(round(TP0 * FPS))
        slad_P.set_data(tor_P[j:i + 1, 0], tor_P[j:i + 1, 1] - R)
        a = gladko(t, TL1 - 0.4, TL1)
        wyn_L.set_position((tor_L[i, 0] + 0.15, tor_L[i, 1] + 0.75))
        wyn_L.set_alpha(a * przyg)
        tr_trend.set_alpha(gladko(t, TP0, TP0 + 0.4) * (1 - 0.55 * gladko(t, TP0 + 2.4, TP0 + 3.0)))
        u = gladko(t, TP0 + 2.4, TP0 + 2.8)
        xa = (P.x0 + P.x1) / 2 - 1.15 - w_trend / 2 - 0.1
        kreska.set_data(([xa, xa + (w_trend + 0.2) * u], [7.3, 7.3]) if u > 0 else ([], []))
        tr_schody.set_alpha(gladko(t, TP0 + 3.0, TP0 + 3.5))
        P.porecz.set_alpha(0.4 + 0.6 * gladko(t, TP0 + 3.0, TP0 + 3.5) * (1 - gladko(t, TP0 + 3.5, TP0 + 4.5)))
        wyn_P.set_position((tor_P[i, 0] - 0.2, tor_P[i, 1] + 0.75))
        wyn_P.set_alpha(gladko(t, TP1 - 0.4, TP1))

    return sc, update, T_KON


def _sila_schodow(close: pd.Series) -> float:
    """Jak w analizy/schody_shorty.py: średni dzienny zwrot (log) podzielony przez błąd średniej."""
    r = np.diff(np.log(close.to_numpy(dtype=float)))
    return float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r))))


def _tys(v: float) -> str:
    return f"{int(round(v)):,}".replace(",", " ")


def a_schody_przeszlosc(D):
    """„Trzeba tylko pamiętać, że schody opisują przeszłość. To, że rynek rósł przez lata, nie znaczy, że dalej
    będzie rósł.”: cena jedzie po żółtych schodach do linii DZIŚ (PRZESZŁOŚĆ), za nią schody biegną dalej
    tylko przerywaną linią ze znakiem „?”, a z punktu DZIŚ rozchodzą się trzy możliwe drogi: w górę, bokiem
    i w dół (PRZYSZŁOŚĆ). Ilustracja, bez danych (przed 5_02b_nikkei_schody_przeszlosc)."""
    sc = Scena()
    ax = sc.ax
    rng = np.random.default_rng(7)
    X0, XD, X1, Y0 = 1.3, 9.6, 15.0, 1.5
    KR, STOPNI = (XD - X0) / 6, 6
    WYS = 0.6
    # schody przeszłości i ich dalszy ciąg
    def stopnie(k0, k1):
        p = []
        for k in range(k0, k1):
            xa, xb, y = X0 + k * KR, X0 + (k + 1) * KR, Y0 + k * WYS
            p += [(xa, y), (xa, y + WYS), (xb, y + WYS)] if k > 0 else [(xa, y + WYS), (xb, y + WYS)]
        return np.array(p)
    sp = stopnie(0, STOPNI)
    sch = Linia(ax, sp[:, 0], sp[:, 1], color=YELLOW, lw=4, zorder=2)
    sd = np.array([(XD, Y0 + STOPNI * WYS)] + [q for k in range(STOPNI, STOPNI + 3)
                  for q in ((X0 + k * KR, Y0 + (k + 1) * WYS), (X0 + (k + 1) * KR, Y0 + (k + 1) * WYS))])
    sd = sd[sd[:, 0] <= X1 + 0.01]
    dalej, = ax.plot(sd[:, 0], sd[:, 1], color=YELLOW, lw=3, ls=(0, (4, 4)), alpha=0, zorder=2)
    pyt = sc.tekst(sd[-1, 0] - 0.55, sd[-1, 1] + 0.85, "?", 80, YELLOW, alpha=0)
    # cena: szum wokół schodów
    n = 240
    x = np.linspace(X0, XD, n)
    trend = Y0 + 0.35 + (x - X0) / (XD - X0) * (STOPNI * WYS)
    szum = np.cumsum(rng.normal(0, 0.09, n))
    szum -= np.linspace(szum[0], szum[-1], n)
    y = trend + szum
    cena = Linia(ax, x, y, color=FG, lw=2.6, zorder=4)
    yD = y[-1]
    kropka, = ax.plot([], [], "o", ms=18, color=FG, mec=BG, mew=3, zorder=6)
    # linia DZIŚ i podpisy
    dzis, = ax.plot([XD, XD], [Y0 - 0.2, 7.9], color=GREY, lw=2, ls=(0, (6, 5)), alpha=0, zorder=1)
    t_dzis = sc.tekst(XD, 8.3, "DZIŚ", 30, FG, alpha=0)
    t_prz = sc.tekst((X0 + XD) / 2, Y0 - 0.55, "PRZESZŁOŚĆ", 34, YELLOW, alpha=0)
    t_fut = sc.tekst((XD + X1) / 2, Y0 - 0.55, "PRZYSZŁOŚĆ", 34, GREY, alpha=0)
    # trzy możliwe drogi
    m = 120
    xf = np.linspace(XD, X1, m)
    u = (xf - XD) / (X1 - XD)
    drogi = []
    for kol, nach, s_ in ((GREEN, 1.8, 1), (GREY, 0.0, 2), (RED, -2.9, 3)):
        sz = np.cumsum(rng.normal(0, 0.07, m))
        sz -= sz[0]
        sz -= u * sz[-1]
        drogi.append(Linia(ax, xf, yD + nach * u + sz, color=kol, lw=2.6, zorder=3))
    opis = sc.tekst(W / 2, 0.35, "ilustracja", 18, GREY, "Inter", alpha=0)
    T_CENA, T_DZIS, T_DALEJ, T_DROGI = (0.2, 2.6), 2.6, 3.3, (4.0, 4.5, 5.0)

    def update(t):
        sch.do(gladko(t, 0.0, 2.6))
        xe, ye = cena.do(lin(t, *T_CENA))
        kropka.set_data(([xe], [ye]) if t >= T_CENA[0] else ([], []))
        a = gladko(t, T_DZIS, T_DZIS + 0.4)
        dzis.set_alpha(a)
        t_dzis.set_alpha(a)
        t_prz.set_alpha(gladko(t, 1.0, 1.5))
        d = gladko(t, T_DALEJ, T_DALEJ + 0.5)
        dalej.set_alpha(0.75 * d)
        pyt.set_alpha(gladko(t, T_DALEJ + 0.4, T_DALEJ + 0.8))
        t_fut.set_alpha(gladko(t, T_DALEJ, T_DALEJ + 0.5))
        for dr, t0 in zip(drogi, T_DROGI):
            dr.do(gladko(t, t0, t0 + 1.0))
        opis.set_alpha(gladko(t, 0.5, 1.0))

    return sc, update, 7.0


def a_jeden_wykres(D):
    """„Skoro na 46 rynkach i 35 latach danych reguła funduszy nie odróżniła się od monety, to na jednym wykresie
    tym bardziej tego nie zobaczysz.”: siatka 46 wykresów, „REGUŁA = MONETA”, potem zostaje jeden wykres
    (powiększony) i znak zapytania. Ilustracja, wykresy wymyślone."""
    n = D.n_ts() or 46
    rng = np.random.default_rng(11)
    sc = Scena()
    ax = sc.ax
    KOL = 8
    RZ = int(np.ceil(n / KOL))
    TW, TH, GX, GY = 1.55, 0.92, 1.78, 1.1
    Y0 = 6.75
    m = 60
    kafle, linie = [], []
    for i in range(n):
        c, r = i % KOL, i // KOL
        w_rz = n - r * KOL if r == RZ - 1 else KOL
        xc = W / 2 - (w_rz - 1) * GX / 2 + c * GX
        yc = Y0 - r * GY
        kafle.append(Rectangle((xc - TW / 2, yc - TH / 2), TW, TH, fc="#151A20", ec="#252B33", lw=1.2, alpha=0, zorder=1))
        ax.add_patch(kafle[-1])
        y = np.cumsum(rng.normal(0.02, 0.1, m))
        y = (y - y.min()) / (np.ptp(y) + 1e-9)
        xs = xc - TW / 2 + 0.1 + (TW - 0.2) * np.linspace(0, 1, m)
        ys = yc - TH / 2 + 0.12 + (TH - 0.24) * y
        linie.append(ax.plot(xs, ys, color=GREY, lw=1.4, alpha=0, zorder=2)[0])
    naglowek = sc.tekst(W / 2, 8.2, f"{n} RYNKÓW · 35 LAT", 50, alpha=0)
    tlo = Rectangle((W / 2 - 4.6, 3.55), 9.2, 1.5, fc=BG, ec=GREY, lw=2, alpha=0, zorder=5)
    ax.add_patch(tlo)
    rowna = sc.tekst(W / 2, 4.3, "REGUŁA = MONETA", 70, FG, alpha=0, zorder=6)
    # jeden wykres na środku
    M = 240
    yb = np.cumsum(rng.normal(0.01, 0.1, M))
    yb = (yb - yb.min()) / np.ptp(yb)
    BX0, BX1, BY0, BY1 = 2.6, 13.4, 1.6, 6.9
    duzy = Linia(ax, BX0 + (BX1 - BX0) * np.linspace(0, 1, M), BY0 + (BY1 - BY0) * yb, color=FG, lw=2.6, zorder=4)
    rama = Rectangle((BX0 - 0.3, BY0 - 0.3), BX1 - BX0 + 0.6, BY1 - BY0 + 0.6, fc="none", ec="#252B33", lw=2,
                     alpha=0, zorder=3)
    ax.add_patch(rama)
    jeden = sc.tekst(W / 2, 8.2, "1 WYKRES", 50, alpha=0)
    pyt = sc.tekst(BX1 + 1.0, BY1 - 0.6, "?", 110, YELLOW, alpha=0, zorder=6)
    opis = sc.tekst(W / 2, 0.3, "ilustracja", 18, GREY, "Inter", alpha=0)
    T_SIATKA, T_ROWNA, T_ZNIK, T_DUZY, T_PYT = 0.0, 1.9, 3.6, 4.0, 5.6

    def update(t):
        z = 1 - gladko(t, T_ZNIK, T_ZNIK + 0.5)
        for i, (k_, l_) in enumerate(zip(kafle, linie)):
            a = gladko(t, T_SIATKA + 0.025 * i, T_SIATKA + 0.025 * i + 0.3) * z * (1 - 0.6 * gladko(t, T_ROWNA, T_ROWNA + 0.4))
            k_.set_alpha(a)
            l_.set_alpha(a)
        naglowek.set_alpha(gladko(t, 0.2, 0.6) * z)
        rowna.set_alpha(gladko(t, T_ROWNA, T_ROWNA + 0.4) * z)
        tlo.set_alpha(0.92 * gladko(t, T_ROWNA, T_ROWNA + 0.4) * z)
        rowna.set_fontsize(70 * (1 + 0.25 * (1 - lin(t, T_ROWNA, T_ROWNA + 0.3)) ** 2))
        rama.set_alpha(gladko(t, T_DUZY, T_DUZY + 0.4))
        jeden.set_alpha(gladko(t, T_DUZY, T_DUZY + 0.4))
        duzy.do(lin(t, T_DUZY, T_DUZY + 1.5))
        pyt.set_alpha(gladko(t, T_PYT, T_PYT + 0.3))
        pyt.set_fontsize(110 * (1 + 0.3 * (1 - lin(t, T_PYT, T_PYT + 0.3)) ** 2))
        opis.set_alpha(gladko(t, 0.5, 1.0))

    return sc, update, 7.5


def a_trzymanie_wiecej(D):
    """„Zwykłe trzymanie longów dawało więcej.”: dwa słupki z tsmom_podsumowanie.csv, % rocznie:
    reguła funduszy i zawsze long (ta sama wielkość pozycji). Słupek longów rośnie wyżej."""
    ts = D.ts()
    reg = float(ts_wiersz(ts, TS_REGULA)["zwrot_roczny_pct"])
    lng = float(ts_wiersz(ts, TS_LONG)["zwrot_roczny_pct"])
    sc = Scena(dane=True)
    ax = sc.ax
    Y0, YMAX = 1.6, 6.4
    top = max(reg, lng, 1.0)
    fy = lambda v: Y0 + (YMAX - Y0) * max(v, 0) / top  # noqa: E731
    ax.plot([3.2, 12.8], [Y0, Y0], color=DIM, lw=2.5, zorder=1)
    sc.tekst(W / 2, 8.2, "ZWROT ROCZNIE", 50)
    BAR = 2.6
    dane = [(5.6, reg, "reguła funduszy", GREY, 0.4), (10.4, lng, "zawsze long", GREEN, 1.6)]
    el = []
    for xc, v, nazwa, kol, t0 in dane:
        r = Rectangle((xc - BAR / 2, Y0), BAR, 0, color=kol, lw=0, zorder=2)
        ax.add_patch(r)
        tv = sc.tekst(xc, Y0, "", 56, kol, alpha=0, zorder=3)
        sc.tekst(xc, Y0 - 0.5, nazwa, 30, FG, "Inter", "semibold")
        el.append((r, tv, v, t0))
    opis = sc.tekst(W / 2, 0.5, "ta sama wielkość pozycji", 20, GREY, "Inter", alpha=0)

    def update(t):
        for r, tv, v, t0 in el:
            u = gladko(t, t0, t0 + 1.2)
            h = fy(v * u) - Y0
            r.set_height(h)
            tv.set_text(f"{pl(v * u)}%")
            tv.set_y(Y0 + h + 0.45)
            tv.set_alpha(gladko(t, t0, t0 + 0.3))
        opis.set_alpha(gladko(t, 0.3, 0.8))

    return sc, update, 5.5


def a_moneta_rozklad(D):
    """„Na wykresach z monety reguła zarabiała średnio 7% rocznie, a prawie wszystkie wyniki mieszczą się między
    0 a 14%. Nasze 10% też jest w tym zakresie, więc mamy kolejny remis.”: chmura wyników reguły na wykresach
    z monety (kropki rozłożone jak pas z tsmom_podsumowanie.csv), linia średniej z podpisem, klamra zakresu
    „prawie wszystkie wyniki”, potem żółta kropka „nasze X%” wjeżdża w zakres i pieczątka werdyktu."""
    w = ts_wynik(ts_wiersz(D.ts(), TS_MONETA))
    real, sr, dol, gora = w.wynik, w.srodek, w.dol, w.gora
    sc = Scena(dane=True)
    ax = sc.ax
    wart = [0.0, real, dol, gora]
    krok = 5 if max(wart) - min(wart) > 12 else 2
    lo = krok * np.floor((min(wart) - 4) / krok)
    hi = krok * np.ceil((max(wart) + 4) / krok)
    Y0, Y1, XA, XB = 1.35, 7.0, 1.9, 14.6
    fy = lambda v: Y0 + (Y1 - Y0) * (np.asarray(v, float) - lo) / (hi - lo)  # noqa: E731
    osie = []
    for v in np.arange(lo, hi + 0.01, krok):
        osie.append(ax.plot([XA, XB], [fy(v)] * 2, color="#1F242B" if v else DIM, lw=1.2 if v else 2, zorder=0)[0])
        osie.append(sc.tekst(XA - 0.15, fy(v), f"{pl(v, 0)}%", 18, GREY, "Inter", ha="right"))
    osie.append(sc.tekst(0.45, (Y0 + Y1) / 2, "zysk roczny", 18, GREY, "Inter", rotation=90))
    sc.tekst(W / 2, 8.3, "TA SAMA REGUŁA NA WYKRESACH Z MONETY", 40)
    podt = sc.tekst(W / 2, 7.6, "każda kropka to jeden zestaw wykresów z monety, po jednym na każdy rynek", 20, GREY,
                    "Inter", alpha=0)
    # chmura: 95% wyników w [dol, gora], ok. 2,5% poza każdą krawędzią
    rng = np.random.default_rng(3)
    N = 260
    sig = max((gora - dol) / 3.92, 0.1)
    vals = np.sort(rng.normal((dol + gora) / 2, sig, N))
    vals += sr - vals.mean()
    XC, SZ = 6.6, 2.3
    gx = XC + rng.uniform(-SZ, SZ, N)
    order = rng.permutation(N)
    chmura = ax.scatter(gx, fy(vals), s=64, c=[(0, 0, 0, 0)] * N, lw=0, zorder=2)
    # średnia
    sr_ln, = ax.plot([XC - SZ - 0.3, XC + SZ + 0.3], [fy(sr)] * 2, color=FG, lw=3, alpha=0, zorder=3)
    sr_t = sc.tekst(XC - SZ - 0.45, fy(sr), f"średnio {pl(sr)}%", 26, FG, "Inter", "semibold", ha="right", alpha=0)
    # klamra zakresu
    XK = XC + SZ + 0.7
    klamra, = ax.plot([], [], color=YELLOW, lw=3.5, zorder=4, solid_capstyle="butt")
    pas = Rectangle((XC - SZ - 0.3, fy(dol)), 2 * SZ + 0.6, fy(gora) - fy(dol), color=YELLOW, alpha=0, lw=0, zorder=1)
    ax.add_patch(pas)
    kl_t1 = sc.tekst(XK + 0.35, (fy(dol) + fy(gora)) / 2 + 0.3, "prawie wszystkie wyniki", 24, YELLOW, "Inter",
                     "semibold", ha="left", alpha=0)
    kl_t2 = sc.tekst(XK + 0.35, (fy(dol) + fy(gora)) / 2 - 0.3, f"{pl(dol, 0)} – {pl(gora, 0)}%", 44, YELLOW,
                     ha="left", alpha=0)
    # nasze X%
    dot, = ax.plot([], [], "o", ms=30, color=YELLOW, mec=BG, mew=3, zorder=7)
    val = sc.tekst(0, 0, f"nasze {pl(real, 0)}%", 34, FG, ha="left", alpha=0, zorder=8)
    s, c = WERDYKT[w.stan]
    st = Pieczatka(sc, W / 2, 0.55, s, c, 30)
    T_CH, T_SR, T_KL, T_DOT, T_ST = (0.4, 2.2), 2.5, 3.9, 5.6, 7.6

    def update(t):
        for e in osie:
            e.set_alpha(gladko(t, 0.1, 0.5))
        k = int(N * lin(t, *T_CH))
        al = np.zeros(N)
        al[order[:k]] = 0.85 * (1 - 0.3 * gladko(t, T_KL, T_KL + 0.5))
        cols = np.tile(np.array(matplotlib.colors.to_rgba(GREY)), (N, 1))
        cols[:, 3] = al
        chmura.set_facecolors(cols)
        podt.set_alpha(gladko(t, 0.4, 0.9))
        a = gladko(t, T_SR, T_SR + 0.4)
        sr_ln.set_alpha(a)
        sr_t.set_alpha(a)
        u = gladko(t, T_KL, T_KL + 0.6)
        if u > 0:
            ym = (fy(dol) + fy(gora)) / 2
            h = (fy(gora) - fy(dol)) / 2 * u
            klamra.set_data([XK - 0.2, XK, XK, XK - 0.2], [ym - h, ym - h, ym + h, ym + h])
        else:
            klamra.set_data([], [])
        pas.set_alpha(0.12 * u)
        kl_t1.set_alpha(gladko(t, T_KL + 0.3, T_KL + 0.7))
        kl_t2.set_alpha(gladko(t, T_KL + 0.3, T_KL + 0.7))
        g = gladko(t, T_DOT, T_DOT + 1.0)
        if t >= T_DOT:
            x = XC + 0.3 * (1 - g) + (-0.0) * g
            y = fy(hi) + (fy(real) - fy(hi)) * g
            dot.set_data([x], [y])
            val.set_position((x + 0.45, y))
            val.set_alpha(g)
        else:
            dot.set_data([], [])
            val.set_alpha(0)
        st.pokaz(t, T_ST)

    return sc, update, 10.0
def a_futures_yahoo(D):
    """„Tutaj jedna uwaga: oni testowali kontrakty futures, ja mam indeksy i ETF-y z Yahoo Finance, więc
    porównanie jest przybliżone.”: dwie karty z podobnym (nie identycznym) wykresem: BADANIE (kontrakty
    futures) i MOJE DANE (indeksy i ETF-y, Yahoo Finance), między nimi żółte „≈”, na końcu wykres z prawej
    nakłada się półprzezroczyście na lewy. Ilustracja."""
    rng = np.random.default_rng(5)
    sc = Scena()
    ax = sc.ax
    CW, CH, CY = 5.6, 4.2, 4.5
    XL, XR = 4.2, 11.8
    m = 160
    baza = np.cumsum(rng.normal(0.02, 0.1, m))
    druga = baza + np.cumsum(rng.normal(0.004, 0.035, m))
    lo, hi = min(baza.min(), druga.min()), max(baza.max(), druga.max())
    def xy(xc, v):
        xs = xc - CW / 2 + 0.35 + (CW - 0.7) * np.linspace(0, 1, m)
        ys = CY - CH / 2 + 0.45 + (CH - 1.5) * (v - lo) / (hi - lo)
        return xs, ys
    karty = []
    for xc, v, tyt, pod, kol in ((XL, baza, "BADANIE", "kontrakty futures", FG),
                                 (XR, druga, "MOJE DANE", "indeksy i ETF-y · Yahoo Finance", YELLOW)):
        r = Rectangle((xc - CW / 2, CY - CH / 2), CW, CH, fc="#151A20", ec="#252B33", lw=2, alpha=0, zorder=1)
        ax.add_patch(r)
        li = Linia(ax, *xy(xc, v), color=kol, lw=2.6, zorder=3)
        t1 = sc.tekst(xc, CY + CH / 2 + 0.55, tyt, 44, alpha=0)
        t2 = sc.tekst(xc, CY - CH / 2 - 0.5, pod, 26, GREY, "Inter", "semibold", alpha=0)
        karty.append((r, li, t1, t2))
    duch, = ax.plot(*xy(XL, druga), color=YELLOW, lw=2.2, alpha=0, zorder=4)
    rowna = sc.tekst(W / 2, CY, "≈", 120, YELLOW, "Inter", "bold", alpha=0)
    dol = sc.tekst(W / 2, 0.9, "porównanie przybliżone", 34, FG, "Inter", "semibold", alpha=0)
    opis = sc.tekst(W / 2, 0.3, "ilustracja", 18, GREY, "Inter", alpha=0)
    T_K = (0.2, 1.3)
    T_ROWNA, T_DUCH, T_DOL = 2.6, 3.4, 4.4

    def update(t):
        for (r, li, t1, t2), t0 in zip(karty, T_K):
            a = gladko(t, t0, t0 + 0.4)
            r.set_alpha(a)
            t1.set_alpha(a)
            t2.set_alpha(gladko(t, t0 + 0.3, t0 + 0.7))
            li.do(lin(t, t0 + 0.2, t0 + 1.2))
        rowna.set_alpha(gladko(t, T_ROWNA, T_ROWNA + 0.3))
        rowna.set_fontsize(120 * (1 + 0.35 * (1 - lin(t, T_ROWNA, T_ROWNA + 0.3)) ** 2))
        duch.set_alpha(0.8 * gladko(t, T_DUCH, T_DUCH + 0.6))
        dol.set_alpha(gladko(t, T_DOL, T_DOL + 0.4))
        opis.set_alpha(gladko(t, 0.5, 1.0))

    return sc, update, 6.5


def a_nikkei(D):
    """„Siła schodów opisuje przeszłość… Nikkei po 1989 roku spadał i stał w miejscu przez dekady, choć
    wcześniej rósł bardzo mocno.” Nikkei 225 od 1965 (skala logarytmiczna): do 1989 cena jedzie po
    żółtych schodach (siła schodów z tych lat), potem schody biegną dalej przerywaną linią, a cena spada
    i dopiero po N latach wraca na szczyt z 1989 (klamra). Na końcu siła schodów z lat po szczycie."""
    s = D.nikkei()
    szczyt_dzien = s.loc[:"1990-01-31"].idxmax()
    szczyt = float(s.loc[szczyt_dzien])
    po = s.loc[szczyt_dzien:]
    nad = po[po > szczyt]
    powrot = nad.index[0] if len(nad) else None
    przed, potem = s.loc[:szczyt_dzien], s.loc[szczyt_dzien:]
    t_przed, t_potem = _sila_schodow(przed), _sila_schodow(potem)
    print(f"  Nikkei: szczyt {szczyt_dzien:%Y-%m-%d} {szczyt:.0f}, powrót {powrot:%Y-%m-%d}" if powrot is not None
          else f"  Nikkei: szczyt {szczyt_dzien:%Y-%m-%d}, bez powrotu w danych")
    print(f"  siła schodów {przed.index[0].year}–{szczyt_dzien.year}: {t_przed:+.1f}, "
          f"{szczyt_dzien.year}–{s.index[-1].year}: {t_potem:+.1f}")
    sc = Scena(dane=True)
    ax = sc.ax
    X0, X1, Y0, Y1 = 1.55, 15.3, 1.2, 7.35
    d0, d1 = s.index[0], s.index[-1]
    fx = lambda d: X0 + (X1 - X0) * (pd.DatetimeIndex(np.atleast_1d(d)) - d0).days / (d1 - d0).days  # noqa: E731
    lo, hi = np.log(s.min() * 0.8), np.log(s.max() * 1.25)
    fy = lambda v: Y0 + (Y1 - Y0) * (np.log(np.asarray(v, float)) - lo) / (hi - lo)  # noqa: E731
    for v in (1000, 3000, 10000, 30000):
        if np.exp(lo) < v < np.exp(hi):
            ax.plot([X0, X1], [fy(v)] * 2, color="#1F242B", lw=1.2, zorder=0)
            sc.tekst(X0 - 0.12, fy(v), _tys(v), 17, GREY, "Inter", ha="right")
    for rok in range((d0.year // 10 + 1) * 10, d1.year + 1, 10):
        sc.tekst(fx(pd.Timestamp(f"{rok}-01-01"))[0], Y0 - 0.32, str(rok), 18, GREY, "Inter")
    sc.tekst(X0, 8.3, "NIKKEI 225", 50, ha="left")
    # schody: dopasowanie wzrostu z lat przed szczytem, stopnie co 2 lata, dalej przerywane
    dni = (przed.index - d0).days.to_numpy()
    a_, b_ = np.polyfit(dni, np.log(przed.to_numpy(dtype=float)), 1)
    stopnie_przed, stopnie_dalej = [], []
    krok = 730
    for k in range(0, int((d1 - d0).days / krok) + 1):
        da, db = k * krok, min((k + 1) * krok, (d1 - d0).days)
        v = np.exp(b_ + a_ * db)
        seg = [[(fx(d0 + pd.Timedelta(days=da))[0], fy(np.exp(b_ + a_ * da))), (fx(d0 + pd.Timedelta(days=da))[0], fy(v)),
                (fx(d0 + pd.Timedelta(days=db))[0], fy(v))]]
        (stopnie_przed if d0 + pd.Timedelta(days=da) < szczyt_dzien else stopnie_dalej).append(seg[0])
    okno = Rectangle((X0, Y0 - 0.1), X1 - X0, Y1 - Y0 + 0.35, fc="none", ec="none")
    ax.add_patch(okno)
    sch_przed = [ax.plot(*zip(*p), color=YELLOW, lw=3.5, alpha=0, zorder=2, solid_joinstyle="miter")[0]
                 for p in stopnie_przed]
    sch_dalej = [ax.plot(*zip(*p), color=YELLOW, lw=2.5, ls=(0, (4, 4)), alpha=0, zorder=2)[0]
                 for p in stopnie_dalej]
    for l_ in sch_przed + sch_dalej:
        l_.set_clip_path(okno)
    tyt_sch = sc.tekst(fx(d0 + (szczyt_dzien - d0) * 0.5)[0] + 0.3, fy(np.exp(b_ + a_ * (szczyt_dzien - d0).days * 0.5)) + 0.9,
                       "SCHODY", 30, YELLOW, alpha=0)
    xs, ys = np.asarray(fx(s.index), float), fy(s.to_numpy())
    i_sz = int(np.searchsorted(s.index, szczyt_dzien))
    lin_przed = Linia(ax, xs[:i_sz + 1], ys[:i_sz + 1], color=FG, lw=2.2, zorder=4)
    i_pw = int(np.searchsorted(s.index, powrot)) if powrot is not None else len(s) - 1
    lin_spad = Linia(ax, xs[i_sz:i_pw + 1], ys[i_sz:i_pw + 1], color=RED, lw=2.2, zorder=4)
    lin_po = Linia(ax, xs[i_pw:], ys[i_pw:], color=FG, lw=2.2, zorder=4)
    kr_sz, = ax.plot([xs[i_sz]], [ys[i_sz]], "o", ms=14, color=YELLOW, mec=BG, mew=2.5, zorder=6, alpha=0)
    t_sz = sc.tekst(xs[i_sz], ys[i_sz] + 0.42, str(szczyt_dzien.year), 30, YELLOW, alpha=0)
    poziom, = ax.plot([], [], color=GREY, lw=2, ls=(0, (6, 5)), zorder=3)
    sila_przed = sc.tekst(X0 + 0.25, 7.65, f"{przed.index[0].year}–{szczyt_dzien.year}: siła schodów {znak(t_przed)}",
                          26, GREEN if t_przed >= 2 else FG, "Inter", "semibold", ha="left", alpha=0)
    sila_potem = sc.tekst(X1, Y0 + 0.35, f"{szczyt_dzien.year}–{d1.year}: siła schodów {znak(t_potem)}",
                          26, GREEN if t_potem >= 2 else GREY, "Inter", "semibold", ha="right", alpha=0)
    if powrot is not None:
        lata_ = int(round((powrot - szczyt_dzien).days / 365.25))
        yk = fy(szczyt) + 0.55
        klamra, = ax.plot([], [], color=FG, lw=2.5, zorder=6)
        t_lata = sc.tekst((xs[i_sz] + xs[i_pw]) / 2, yk + 0.38, count_text(lata_, "rok", "lata", "lat").upper(),
                          34, FG, alpha=0)
    T1, T_SCH, T_SZ, T_DALEJ, T2, T3, T_KL, T_KON = 0.4, 0.9, 4.6, 5.4, 6.4, 10.4, 10.8, 13.0
    lin_spad_kon = T2 + (T3 - T2) * (i_pw - i_sz) / max(1, len(s) - 1 - i_sz)

    def update(t):
        lin_przed.do(lin(t, T1, T_SZ))
        for j, l_ in enumerate(sch_przed):
            l_.set_alpha(0.9 * gladko(t, T_SCH + (T_SZ - T_SCH) * j / max(1, len(sch_przed)),
                                      T_SCH + (T_SZ - T_SCH) * (j + 1) / max(1, len(sch_przed))))
        tyt_sch.set_alpha(gladko(t, 2.6, 3.1))
        a = gladko(t, T_SZ, T_SZ + 0.3)
        kr_sz.set_alpha(a)
        t_sz.set_alpha(a)
        sila_przed.set_alpha(gladko(t, T_SZ + 0.2, T_SZ + 0.7) * (1 - 0.5 * gladko(t, T3, T3 + 0.4)))
        for j, l_ in enumerate(sch_dalej):
            l_.set_alpha(0.6 * gladko(t, T_DALEJ + 0.12 * j, T_DALEJ + 0.12 * j + 0.3))
        lin_spad.do(lin(t, T2, lin_spad_kon))
        lin_po.do(lin(t, lin_spad_kon, T3))
        u = lin(t, T2, lin_spad_kon)
        poziom.set_data(([xs[i_sz], xs[i_sz] + (xs[i_pw] - xs[i_sz]) * u], [fy(szczyt)] * 2) if u > 0 else ([], []))
        if powrot is not None:
            k = gladko(t, T_KL, T_KL + 0.5)
            xa, xb = xs[i_sz], xs[i_pw]
            klamra.set_data(([xa, xa, xb, xb], [yk - 0.18, yk, yk, yk - 0.18]) if k > 0 else ([], []))
            klamra.set_alpha(k)
            t_lata.set_alpha(k)
        sila_potem.set_alpha(gladko(t, T_KL + 0.6, T_KL + 1.1))

    return sc, update, T_KON


def a_swap_ile(D):
    """„…a na CFD za każdą noc płacisz swap.”: ile to jest. Przykład: long 10 000 $ na CFD S&P 500, swap ok.
    6,5% rocznie (stopa procentowa + narzut brokera; stawka zależy od brokera). Licznik nocy i zapłaconego
    swapu: 1 noc, 1 rok, 10 lat, z kreską za każdą noc i udziałem w wielkości pozycji. Ilustracja."""
    POZYCJA, SWAP_ROCZNIE = 10_000, 6.5          # $, % rocznie
    za_noc = POZYCJA * SWAP_ROCZNIE / 100 / 365
    sc = Scena()
    ax = sc.ax
    sc.tekst(W / 2, 8.2, "SWAP: OPŁATA ZA KAŻDĄ NOC", 50)
    sc.tekst(W / 2, 7.3, f"long {tys(POZYCJA)} $ na CFD S&P 500", 30, GREY, "Inter", "semibold")
    t_okres = sc.tekst(4.3, 5.0, "", 80, FG, alpha=0)
    t_noce = sc.tekst(4.3, 3.9, "", 30, GREY, "Inter", "semibold", alpha=0)
    t_kw = sc.tekst(11.5, 5.0, "", 96, RED, alpha=0)
    t_proc = sc.tekst(11.5, 3.9, "", 30, GREY, "Inter", "semibold", alpha=0)
    # pasek nocy: 10 lat = 3650 kresek
    X0, X1, YP = 1.5, 14.5, 2.35
    N_MAX = 3650
    noce = LineCollection([], colors=[RED], lw=1.0, alpha=0.9)
    ax.add_collection(noce)
    ramka, = ax.plot([X0, X1, X1, X0, X0], [YP - 0.3, YP - 0.3, YP + 0.3, YP + 0.3, YP - 0.3], color=DIM, lw=1.5, alpha=0)
    opis = sc.tekst(W / 2, 0.9, f"przykład: swap ok. {pl(SWAP_ROCZNIE)}% rocznie, stawka zależy od brokera",
                    20, GREY, "Inter", alpha=0)
    # etapy: (start, koniec, noce od, noce do, napis)
    ETAPY = [(0.6, 0.9, 0, 1, "1 NOC"), (2.4, 4.0, 1, 365, "1 ROK"), (5.2, 7.2, 365, N_MAX, "10 LAT")]

    def update(t):
        a = gladko(t, 0.6, 0.9)
        for e in (t_okres, t_noce, t_kw, t_proc):
            e.set_alpha(a)
        ramka.set_alpha(a)
        opis.set_alpha(gladko(t, 0.8, 1.3))
        n, napis = 0, ETAPY[0][4]
        for t0, t1, n0, n1, nap in ETAPY:
            if t >= t0:
                n = n0 + (n1 - n0) * gladko(t, t0, t1)
                napis = nap
        n = int(round(n))
        t_okres.set_text(napis)
        t_noce.set_text("" if n <= 1 else f"{tys(n)} nocy")
        kw = n * za_noc
        t_kw.set_text(f"−{pl(kw, 2)} $" if kw < 100 else f"−{tys(round(kw))} $")
        pr = kw / POZYCJA * 100
        t_proc.set_text(f"{pl(pr, 2 if pr < 1 else 1)}% pozycji")
        # pulsowanie kwoty na końcu każdego etapu
        p = max((np.exp(-((t - t1) / 0.15) ** 2) for t0, t1, *_ in ETAPY), default=0)
        t_kw.set_fontsize(96 * (1 + 0.08 * p))
        xs = X0 + (X1 - X0) * (np.arange(n) + 0.5) / N_MAX
        noce.set_segments([[(x, YP - 0.22), (x, YP + 0.22)] for x in xs[::max(1, n // 900)]])

    return sc, update, 9.0


def a_trzymanie_spadki(D):
    """„Tyle że trzymanie też ma swoją cenę: przesiedzisz całe spadki, a na CFD za każdą noc płacisz swap.”
    S&P 500 kup i trzymaj (^GSPC, okres badania): kiedy linia przechodzi przez spadek o ponad 20% od szczytu,
    obszar spadku robi się czerwony z wielkością spadku; pod wykresem co miesiąc mała czerwona kreska SWAP."""
    s = D.spx()
    sc = Scena(dane=True)
    ax = sc.ax
    X0, X1, Y0, Y1 = 1.2, 15.2, 1.75, 7.3
    v = s.to_numpy(dtype=float)
    fx = lambda i: X0 + (X1 - X0) * np.asarray(i) / (len(v) - 1)  # noqa: E731
    lo, hi = v.min() * 0.92, v.max() * 1.04
    fy = lambda x: Y0 + (Y1 - Y0) * (np.asarray(x) - lo) / (hi - lo)  # noqa: E731
    sc.tekst(X0, 8.3, "KUP I TRZYMAJ · S&P 500", 50, ha="left")
    for rok in range(s.index[0].year // 5 * 5 + 5, s.index[-1].year + 1, 5):
        i = int(np.searchsorted(s.index, pd.Timestamp(f"{rok}-01-01")))
        sc.tekst(fx(i), Y0 - 0.32, str(rok), 18, GREY, "Inter")
    szczyt = np.maximum.accumulate(v)
    dd = v / szczyt - 1
    # spadki > 20%: od szczytu do powrotu (albo do końca), dołek = najniższy punkt
    spadki = []
    i = 0
    while i < len(v):
        if dd[i] < -0.2:
            a = int(np.flatnonzero(v[:i + 1] == szczyt[i])[-1])
            b = i
            while b < len(v) and v[b] < szczyt[a]:
                b += 1
            dol = a + int(np.argmin(v[a:b]))
            spadki.append((a, dol, min(b, len(v) - 1), dd[dol]))
            i = b
        i += 1
    linia = Linia(ax, fx(np.arange(len(v))), fy(v), color=FG, lw=2.2, zorder=4)
    plamy = []
    for a, dol, b, d in spadki:
        idx = np.arange(a, b + 1)
        p = ax.fill_between(fx(idx), fy(v[idx]), fy(szczyt[idx]), color=RED, alpha=0, lw=0, zorder=3)
        # nad płaską górą obszaru (tam nie ma linii, bo cena jest pod szczytem)
        tx = sc.tekst(fx((a + b) / 2), fy(szczyt[a]) + 0.32, f"{pl(100 * d, 0)}%", 30, RED, alpha=0, zorder=6)
        plamy.append((p, tx, a, dol))
    Y_SWAP = 0.75
    sc.tekst(X0 - 0.1, Y_SWAP, "SWAP", 18, GREY, "Inter", "semibold", ha="right")
    mies = np.flatnonzero(np.r_[True, s.index.month[1:] != s.index.month[:-1]])
    swap = LineCollection([[(fx(i), Y_SWAP - 0.13), (fx(i), Y_SWAP + 0.13)] for i in mies], colors=[RED],
                          linewidths=1.4, alpha=0.7, zorder=4)
    ax.add_collection(swap)
    T0, T1, T_KON = 0.4, 7.0, 10.0

    def update(t):
        u = lin(t, T0, T1)
        linia.do(u)
        teraz = u * (len(v) - 1)
        for p, tx, a, dol in plamy:
            p.set_alpha(0.32 * (teraz >= a) * min(1.0, max(0.0, (teraz - a) / max(1, dol - a))))
            tx.set_alpha(min(1.0, max(0.0, (teraz - dol) / 40)))
        n = int(np.searchsorted(mies, teraz, side="right"))
        swap.set_segments([[(fx(i), Y_SWAP - 0.13), (fx(i), Y_SWAP + 0.13)] for i in mies[:n]])

    return sc, update, T_KON


# ============================================================
# LISTA ANIMACJI
# ============================================================

Anim = namedtuple("Anim", "nazwa fn gdzie dane alfa", defaults=("", False))
SCENY = [
    Anim("0_00_pojedynek", a_pojedynek, "0. Pierwszy kadr odcinka: podręcznik kontra rzut monetą, liczniki trafień, "
         "moneta kończy wyżej. Procenty z TV: --pojedynek 54.2,55.1 (bez flagi 54 i 55)"),
    Anim("0_01_cytaty", a_cytaty, "0. Pierwsze zdanie: trzy cytaty pisane na czarnym tle"),
    Anim("0_02_tytul", a_tytul, "0. Po zagadce A/B, zamiast tytułu: TREND : MONETA"),
    Anim("1_01_cytat_ksiazki", a_cytat_ksiazki, "1. „Podręcznik ujmuje to tak…”: cytat z Murphy'ego, s. 25"),
    Anim("1_01a_dow", a_dow, "1. „Zgodnie z teorią Dowa trend wzrostowy to coraz wyższe szczyty i dołki…”: "
         "zygzak z rosnącymi szczytami i dołkami, przed 1_02 (ilustracja)"),
    Anim("1_02_regula_abc", a_regula_abc,
         "1. „Trend wzrostowy to coraz wyższe szczyty i dołki…”: A, B, C i zamknięcie nad B (ilustracja)",
         "próg z summary.csv (5 rynków), bez pliku 3,4%"),
    Anim("1_03_tp_sl", a_tp_sl, "1. „Z tego robię strategię…”: wejście, TP i SL po 3,4%, cena dochodzi do TP",
         "próg z summary.csv (5 rynków), bez pliku 3,4%"),
    Anim("1_03a_sl_1_do_1", a_sl_1do1, "1. „Jeśli cena zawróci o tę samą wartość… każda skuteczność powyżej 50%…”: "
         "cena spada do SL (2,6 s), strzałki TP i SL tej samej długości, RYZYKO DO ZYSKU 1 : 1 (4 s), "
         "„powyżej 50% = zysk” (5,2 s)", "próg z summary.csv (5 rynków), bez pliku 3,4%"),
    Anim("1_03d_powyzej_50_zysk", a_powyzej_50, "1. „Take profit i stop loss są więc tak samo daleko… każda "
         "skuteczność powyżej 50% daje teoretycznie zysk”: TP i SL tej samej długości, linia wyniku przecina zero "
         "w 50% (ok. 3,7 s), STRATA / ZYSK"),
    Anim("1_03b_typowy_ruch", a_typowy_ruch, "1. „…typowy ruch z dwóch tygodni. Dla złota to 3,4 procent, dla SPX "
         "3,7 procent.”: dwie karty, liczby odliczane od zera", "prog_pct z summary.csv (5 rynków), bez pliku 3,4 i 3,7%"),
    Anim("2_01_longi_shorty", a_longi_shorty, "2. Zapas, gdyby raporty TV zawiodły: longi i shorty z badania",
         "summary.csv (5 rynków)"),
    Anim("2_02_schody", a_schody, "2. „Wytłumaczenie jest nudne…”: płaski i pochylony rynek, losowe longi (symulacja)"),
    Anim("2_03_trend_czy_schody", a_trend_czy_schody, "2. Na dwóch raportach obok siebie: TREND CZY SCHODY?", "",
         True),
    Anim("2_04_moneta_kontra_abc", a_moneta_kontra_abc, "2. Po losowych wejściach: po lewej 3 rzuty monetą i long, "
         "po prawej 3 trendy A-B-C i long, obie strony 2 z 3 (ilustracja)", "próg z summary.csv (5 rynków), bez pliku 3,4%"),
    Anim("2_05_schody_dolary", a_schody_dolary, "2. „Nazywamy to efektem ruchomych schodów”: dolary w dołkach jadą "
         "w górę i wpadają do worka (ilustracja)"),
    Anim("2_06_shorty_pod_prad", a_shorty_pod_prad, "2. „Widać to też w drugą stronę…”: ten sam wyścig dla longa i "
         "shorta, schody przechylają go w górę (symulacja, 44 wejścia: short 45,5% jak w TV)", "próg z summary.csv (5 rynków), bez pliku 3,4%"),
    Anim("3_01_jeden_dzien", a_jeden_dzien, "3. „Każda moneta to jeden prawdziwy dzień złota…”: jak powstaje dzień "
         "z monety (ilustracja)"),
    Anim("3_02_rzuty", a_rzuty, "3. Obok nagrania rzutów: 50 monet w kolejności rzutów, bez wykresu (nie zdradza "
         "zagadki)", "rzuty.txt", True),
    Anim("3_03_rzuty_wykres", a_rzuty_wykres, "3. Dopiero PO odpowiedz.png: wykres z monety rośnie świeca po "
         "świecy", "rzuty.txt, okres.json, świece złota"),
    Anim("3_04_pas", a_pas, "3. „Szary pas to wyniki 95 ze 100 wykresów z monety…”: 1000 kropek i wynik złota",
         "summary.csv (5 rynków)"),
    Anim("3_05_orzel_reszka", a_orzel_reszka, "3. „Każdy rzut to jeden prawdziwy dzień złota…”: orzeł zostawia "
         "świecę, reszka ją odwraca (ilustracja)"),
    Anim("3_06_us500_monety", a_us500_monety, "3. „Bierzemy więc ponad 20 lat złota i robimy z nich 1000 wykresów…”: złoto na schodach, potem "
         "moneta 1, 2, 3, potem 1000 wykresów z monety z licznikiem i ich średnia, klamra „N LAT” pod osią", "zamknięcia XAUUSD za okres badania (summary.csv, 5 rynków)"),
    Anim("3_06a_zostaja_schody", lambda D: a_us500_monety(D, koniec=True), "3. Zaraz po 3_06: 1000 wykresów z "
         "monety, złoto i ich średnia gasną (trend znika), zostają same schody", "jak 3_06"),
    Anim("4_00b_jedno_aktywo", a_jedno_aktywo, "4. „Jedno aktywo to wciąż za mało… na 46 rynkach: indeksach, walutach, surowcach i obligacjach.”: samo złoto, potem wszystkie rynki z badania (ok. 3 s), grupy zapalają się po kolei od 4,5 s", "summary.csv z --szeroki (lista rynków)"),
    Anim("4_00c_pas_razem", lambda D: a_pas(D, "razem"), "4. „Skuteczność trendu wynosi 51,2%, a monety średnio 50,6%. Zakres monety…”: chmura i pas wyniku wspólnego wszystkich rynków, trend 0,4 s, podkreślenie średniej 2,4 s, zakresu 3,9 s, REMIS 7,6 s", "summary.csv z --szeroki"),
    Anim("5_02c_short_lepszy_powod", a_short_lepszy_powod, "5. „Nie oznacza to, że shorty nie mają sensu… porównaj swoje shorty z losowymi.”: SHORT, „powód: trend spadkowy” przekreślony (2,3 s), „lepszy powód?” (3,1 s), pas losowych shortów (5,3 s), Twoje shorty wychodzą ponad pas, ptaszek (8,2 s)"),
    Anim("4_00_licznik", a_licznik, "4. Na drop pod „robimy to samo na wszystkich aktywach”: liczba rynków × 1000 "
         "wykresów z monety, lata, licznik do sumy. Pierwsze uderzenie w 0,5 s, kolejne co 2 takty przy 115 BPM",
         "summary.csv z --szeroki"),
    Anim("4_01_tablica_start", _tablica(0), "4. „Cztery rundy…”: pusta tablica TREND 0 : 0 MONETA"),
    Anim("4_02_runda1_rynki", a_runda1_rynki, "4. Runda 1: złoto, Bitcoin, EUR/USD na tle pasa monety",
         "summary.csv (5 rynków), świece dzienne"),
    Anim("4_03_tablica_runda1", _tablica(1), "4. Koniec rundy 1", "summary.csv (5 rynków)"),
    Anim("4_04_tablica_runda2", _tablica(2), "4. Koniec rundy 2, po 4_razem.mp4", "+ summary.csv z --szeroki"),
    Anim("4_05_definicje", a_definicje, "4. Runda 3: trzy definicje po kolei",
         "summary.csv z --szeroki (bez niego 5 rynków)"),
    Anim("4_05a_trzy_definicje", a_trzy_definicje, "4. „Trzy inne definicje…”, przed 4_05: wybicie szczytu z 4 tygodni, "
         "przebicie SMA 200, wyżej niż rok temu; każda z pieczątką TREND (ilustracja)"),
    Anim("4_06_tablica_runda3", _tablica(3), "4. Koniec rundy 3", "+ summary.csv z --szeroki"),
    Anim("4_07_regula_funduszy", a_regula_funduszy, "4. Runda 4, „Rynek wyżej niż rok temu, kupujesz…” (ilustracja)"),
    Anim("4_08_kapital_regula", a_kapital_regula, "4. „Reguła zarabia: 10% rocznie”: sama zielona linia",
         "tsmom_kapital.csv"),
    Anim("4_09_dwie_kontrole", a_dwie_kontrole, "4. Lewa kolumna, cisza, potem prawa (wykresy z monety)",
         "tsmom_podsumowanie.csv"),
    Anim("4_10_kapital_moneta", a_kapital_moneta, "4. Opcjonalnie po 4_09: na kapitale pojawia się pas monety",
         "tsmom_kapital.csv"),
    Anim("4_11_kapital_zawsze_long", a_kapital_long, "4. „I ostatnie porównanie…”: dochodzi linia zawsze long",
         "tsmom_kapital.csv"),
    Anim("4_12_kapital_2008", a_kapital_2008, "4. „…w 2008 roku… zarabiała”, potem (opcjonalnie) lata od 2009",
         "tsmom_kapital.csv"),
    Anim("4_12a_okresy", a_okresy, "4. „Do 2009 roku reguła robiła 17% rocznie. Od 2010 tylko 2%…”: reguła, zawsze "
         "long i pas monety w dwóch okresach", "tsmom_okresy.csv"),
    Anim("4_13_tablica_runda4", _tablica(4), "4. Koniec rundy 4 (wariant A albo B wychodzi z danych)",
         "+ tsmom_podsumowanie.csv"),
    Anim("4_14_tablica_koniec", _tablica(5), "4. „Cztery rundy, cztery remisy…”: tablica z podsumowaniem",
         "jak 4_13"),
    Anim("5_01_rada_1", _rada(1), "5. „Po pierwsze: porównaj swoją strategię z losowymi wejściami…”"),
    Anim("5_02_rada_2", _rada(2), "5. „Po drugie: sprawdź drugą stronę…”"),
    Anim("5_03_rada_3", _rada(3), "5. „Po trzecie: nie opieraj analizy na samym kierunku trendu…”"),
    Anim("5_04_rady_razem", a_rady_razem, "5. Trzy rady na jednej planszy (na koniec segmentu albo zamiast trzech)"),
    Anim("6_01_pytanie", a_pytanie, "6. „…zapytaj: a ile zarobiłyby losowe wejścia?” (na rząd monet)", "", True),
    Anim("6_02_nastepny_rsi", a_nastepny_rsi, "6. „W następnym odcinku… RSI”"),
    Anim("6_02a_nastepny_swiece", a_nastepny_swiece, "6. „W następnym odcinku biorę na warsztat formacje świecowe. Czy młot…?”: młot na dnie spadków, dwie drogi i znak zapytania (bez wyniku odcinka)"),
    # ---- efekty pod skrypt 16.12 (nowe pliki; starych nazw nie ruszamy) ----
    Anim("0_01_cytaty_najazd", najazd(a_cytaty, (0.5, 0.5)), "0. „Dzisiaj sprawdzam…”: wolny najazd na ostatnią "
         "klatkę 0_01_cytaty (A)"),
    Anim("0_01a_rozpiska_rozmyta", rozpiska_rozmyta, "0. „Na końcu dostaniesz też rozpiskę…”: 2 s rozmytej rozpiski "
         "przewijanej w dół", "nagrania/Trend/schody_shorty/rozpiska_schody_shorty.png (analizy/schody_shorty.py)"),
    Anim("0_02a_tytul_pytania", lambda D: a_tytul_pytania(D, 0), "0. „Dlaczego rzut monetą dorównał podręcznikowi? I czy "
         "trend w ogóle istnieje?”: TREND : MONETA, pod spodem dwa pytania po kolei"),
    Anim("0_02b_pytanie_1", lambda D: a_tytul_pytania(D, 1), "1. „Odpowiedzmy na pierwsze pytanie.”: pierwsze "
         "pytanie podkreślone, drugie wyszarzone"),
    Anim("0_02c_pytanie_2", lambda D: a_tytul_pytania(D, 2), "3. „Teraz drugie pytanie…”: drugie pytanie "
         "podkreślone, pierwsze wyszarzone"),
    Anim("0_02d_tylko_pytanie_1", lambda D: a_tytul_pytania(D, 3), "1. „Odpowiedzmy na pierwsze pytanie.”: z końca "
         "0_02a znika tytuł i pytanie 2, pytanie 1 jedzie na środek"),
    Anim("0_02e_pytanie_1_przekreslone", lambda D: a_tytul_pytania(D, 4), "3. „Teraz drugie pytanie…”: pytanie 1 "
         "przekreślone (0,4 s), znika, na środku zostaje pytanie 2 (ok. 2,1 s)"),
    Anim("1_02_regula_abc_najazd", najazd(a_regula_abc, (0.55, 0.5)), "1. „Strategia sprawdza, czy po przebiciu "
         "szczytu B…”: wolny najazd na ostatnią klatkę 1_02 (A)", "próg z summary.csv (5 rynków), bez pliku 3,4%"),
    Anim("2_03_trend_czy_schody_najazd", najazd(a_trend_czy_schody, (0.5, 0.5)), "3. „A dokładniej: czy daje coś "
         "ponad schody?”: wolny najazd na TREND CZY SCHODY? (A)"),
    Anim("1_02a_trend_dziala", a_trend_dziala, "1. „Wygląda na to, że trend działa…”: TREND DZIAŁA + zielony "
         "ptaszek, znika ok. 4,3 s (cisza), wraca z żółtym pytajnikiem ok. 6 s na „Jest tylko jeden mały problem”"),
    Anim("1_03c_moneta_zamiast_trendu", a_moneta_zamiast_trendu, "0. „Zamiast grać zgodnie z trendem, o wejściu "
         "decyduje… rzut monetą”: reguła A-B-C gaśnie, rzuty monetą nad wykresem, orzeł = wejście w losowy dzień"),
    Anim("2_04a_zloto_x10", a_zloto_x10, "2. „Od 2003 roku podrożało ponad dziesięciokrotnie”: cena złota z mnożnikiem "
         "przy końcu linii, klamra ×N", "zamknięcia XAUUSD od 2003 (jak 4_02)"),
    Anim("3_04c_wyniki_wykresow", a_wyniki_wykresow, "3. „Na każdym z tych wykresów… Na jednym wyjdzie 48%, na innym "
         "52%”: wynik wykresu spada kropką na oś, potem coraz szybciej (dalej 3_04a_pas_chmura)", "summary.csv (5 rynków)"),
    Anim("3_04d_gdzie_zloto", a_gdzie_zloto, "3. „Na koniec sprawdzimy, gdzie wypada prawdziwe złoto. Jeśli mieści się "
         "w zakresie… Jeśli jest powyżej…”: złota kreska z „?” wjeżdża w pas (schody), potem nad pas (ptaszek)",
         "summary.csv (5 rynków)"),
    Anim("2_05a_schody_dolary_bit", a_schody_bit, "2. „Wyobraź sobie, że każdy moment wejścia jest potencjalnym "
         "schodkiem…”: ruchome schody z dolarami pod podkład „drugi drop” (115 BPM). Początek klipu = 0:06,36 "
         "utworu, drop w 10,43 s klipu (0:16,79 utworu)"),
    Anim("2_06b_kulka_pod_prad", lambda D: a_schody_bit(D, kulka=True), "2. „Short zarabia, kiedy cena spada, czyli "
         "idzie pod prąd ruchomych schodów”: te same schody i muzyka co 2_05a, zamiast dolarów czerwona kulka, która "
         "stacza się w dół, a schody i tak wiozą ją w górę. Początek klipu = 0:06,36 utworu, drop w 10,43 s klipu"),
    Anim("2_05b_schody_dolary_bit_bez_blyskow", lambda D: a_schody_bit(D, efekty=False), "2. Jak 2_05a, ale bez "
         "błysku i iskier. Początek klipu = 0:06,36 utworu"),
    Anim("2_06c_kulka_pod_prad_bez_blyskow", lambda D: a_schody_bit(D, kulka=True, efekty=False), "2. Jak 2_06b, "
         "ale bez błysku i iskier. Początek klipu = 0:06,36 utworu"),
    Anim("2_06d_trend_w_dol_lustro", a_trend_w_dol, "2. „Gdyby trend istniał, działałby również w dół.”: trend A-B-C w górę z ptaszkiem, lustrzane odbicie pod osią w dół (2,5–3,4 s), czerwony krzyżyk (4 s)"),
    Anim("2_06a_trend_tylko_w_gore", a_tylko_w_gore, "2. „Ktoś powie: czyli trend działa, ale tylko w górę. Nie "
         "do końca.”: napis pisany literka po literce, na „Nie do końca” (ok. 3 s) przekreślony"),
    Anim("3_00a_narzedzie_uruchamianie", a_narzedzie_start, "3. „Żeby to sprawdzić, potrzebujemy specjalistycznego narzędzia statystycznego:”: rysunek techniczny urządzenia, które się uruchamia, kalibracja do 100%, GOTOWE ok. 3,5 s (bez monety, cięcie na nagranie monety)"),
    Anim("3_00_narzedzie_statystyczne", a_napis("narzędzie statystyczne:", "Inter", 96), "3. „…potrzebujemy "
         "specjalistycznego narzędzia statystycznego…”: ciemny kadr z napisem (C)"),
    Anim("3_02a_quiz_najazd", najazd_quiz, "3. „Na wykresie z monety trendu już nie ma…”: wolny najazd na "
         "quiz_A_B.png (A)", "nagrania/Trend/moneta/quiz_A_B.png (moneta_wykres.py rzuty)"),
    Anim("3_04a_pas_chmura", lambda D: a_pas(D, "chmura"), "3. „Na każdym z tych wykresów…”: sama chmura kropek i "
         "szary pas, bez złota", "summary.csv (5 rynków)"),
    Anim("3_04a_pas_chmura_najazd", najazd(lambda D: a_pas(D, "chmura"), (0.5, 0.55), 1.15), "3. „Tak dostaniemy "
         "zakres…” do końca: wolny najazd na szary pas (A)", "summary.csv (5 rynków)"),
    Anim("3_04b_pas_zloto", lambda D: a_pas(D, "zloto"), "3. „A wynik?…”: kropka złota, pas podkreślony na „Na "
         "wykresach z monety…”, złoto mrugnie na „mieści się w zakresie”, pieczątka REMIS ok. 11 s",
         "summary.csv (5 rynków)"),
    Anim("4_00_licznik_najazd", najazd(a_licznik, (0.5, 0.6)), "4. „Sprawdźmy każdą z nich na naszych 46 tysiącach "
         "wykresów”: wolny najazd na ostatnią klatkę 4_00 (A)", "summary.csv z --szeroki"),
    Anim("4_05b_napis_3_definicje", a_napis("3 DEFINICJE", size=150), "4. „Może to nasza definicja trendu jest "
         "zła?…”: napis (C)"),
    Anim("4_05c_trzecia_definicja", a_trzecia_definicja, "4. „Czyli nasza definicja numer trzy.”: 4_05a, ramki 1 i 2 "
         "wyszarzone, trzecia obwiedziona"),
    Anim("4_07a_napis_67_rynkow", a_napis("67 RYNKÓW · OD 1880", size=130), "4. „Co na to nauka? Badacze z funduszu "
         "AQR…”: napis (C)"),
    Anim("4_07_regula_funduszy_najazd", najazd(a_regula_funduszy, (0.5, 0.5)), "4. „W ich symulacji trend zarabiał "
         "w każdej dekadzie.”: wolny najazd na ostatnią klatkę 4_07 (A)"),
    Anim("4_08a_puste_osie", a_kapital_puste, "4. „Sprawdziłem tę samą regułę… Tutaj jedna uwaga…”: 4_08 zatrzymana "
         "na pustych osiach, potem 4_08_kapital_regula", "tsmom_kapital.csv"),
    Anim("4_09a_tylko_moneta", lambda D: a_dwie_kontrole(D, True), "4. „Na wykresach z monety reguła zarabiała "
         "średnio…”: tylko kolumna z monetą, kropka na „Prawdziwe 10%…”, pieczątka ok. 9 s", "tsmom_podsumowanie.csv"),
    Anim("4_11a_zawsze_long", a_kapital_long_bez_pasa, "4. „Ale znowu jest jeden problem…”: dochodzi zawsze long "
         "(kolejność ze skryptu: jeszcze bez pasa monety)", "tsmom_kapital.csv"),
    Anim("4_10a_pas_monety", a_kapital_pas_po_long, "4. „Sprawdzamy więc… na wykresach z monety”: pas monety, "
         "zawsze long już jest", "tsmom_kapital.csv"),
    Anim("4_11_kapital_zawsze_long_najazd", najazd(a_kapital_long, (0.85, 0.35)), "5. „Reguła funduszy zarabiała "
         "10%… 17%.”: wolny najazd na koniec linii (A)", "tsmom_kapital.csv"),
    Anim("4_14a_tablica_po_kolei", a_tablica_po_kolei, "5. „To jak, czy trend istnieje?…”: tablica, od ok. 4,5 s "
         "wiersze podświetlane po kolei (reszta wyszarzona), baner na końcu", "jak 4_13"),
    Anim("4_14b_tablica_strata", a_tablica_strata, "5. „A remis z monetą w praktyce oznacza stratę…”: remisy "
         "przekreślone, obok STRATA", "jak 4_13"),
    Anim("4_14_tablica_koniec_najazd", najazd(_tablica(5), (0.5, 0.5)), "5. zapas: wolny najazd na tablicę (A)",
         "jak 4_13"),
    Anim("5_01a_rozpiska_przewijanie", rozpiska_przewijanie, "5. „Swój rynek znajdziesz w rozpisce…”: 2,5 s "
         "przewijania rozpiski", "nagrania/Trend/schody_shorty/rozpiska_schody_shorty.png"),
    Anim("5_05_rada_1_schody", _rada(1, RADY_V2), "5. „Po pierwsze: zanim zagrasz short…” (rady w kolejności 16.12)"),
    Anim("5_06_rada_2_losowe", _rada(2, RADY_V2), "5. „Po drugie: każdą strategię porównaj z losowymi wejściami.”"),
    Anim("5_07_rada_3_kup_i_trzymaj", _rada(3, RADY_V2), "5. „Po trzecie: porównaj ją z kupnem i trzymaniem.”"),
    Anim("5_08_rady_razem", a_rady_razem_v2(), "5. Trzy rady 16.12 na jednej planszy (po „…trzymanie potrafi spaść "
         "mocniej”)"),
    Anim("5_08a_rady_numery", a_rady_razem_v2(True), "5. „Co z tego masz Ty? Trzy rzeczy.”: same numery 1–2–3"),
    Anim("5_02a_short_pod_prad_long_na_schodach", a_schody_long_short, "5. Rada 2 (27.12): „Na rynku, który latami "
         "rósł, short tylko dlatego, że trend jest spadkowy, to gra pod prąd. A long z trendem to głównie zarabianie "
         "na tym, że rynek i tak rósł.” Short stacza się, schody i tak go wywożą; long jedzie, TREND przekreślony, "
         "SCHODY (ilustracja)"),
    Anim("5_02b0_schody_tylko_przeszlosc", a_schody_przeszlosc, "5. „Trzeba tylko pamiętać, że schody opisują przeszłość… nie znaczy, że dalej będzie rósł.”: cena po schodach do DZIŚ, dalej schody przerywane z „?” (3,3 s), trzy drogi: w górę, bokiem, w dół (4,0–6,0 s)"),
    Anim("5_02b_nikkei_schody_przeszlosc", a_nikkei, "5. Rada 2 (27.12): „…siła schodów opisuje przeszłość… Nikkei "
         "po 1989 roku spadał i stał w miejscu przez dekady”: Nikkei od 1965, schody do 1989, potem spadek "
         "i lata do powrotu na szczyt", "świece N225 (Yahoo ^N225 od 1965, pobierane same)"),
    Anim("4_09b_moneta_rozklad", a_moneta_rozklad, "4. „Na wykresach z monety reguła zarabiała średnio 7%… między 0 a 14%. Nasze 10%… kolejny remis.”: chmura wyników z monety, średnia (2,5 s), zakres (3,9 s), nasze X% (5,6 s), pieczątka (7,6 s)", "tsmom_podsumowanie.csv"),
    Anim("4_08b_futures_yahoo", a_futures_yahoo, "4. „Tutaj jedna uwaga: oni testowali kontrakty futures, ja mam indeksy i ETF-y z Yahoo Finance…”: BADANIE vs MOJE DANE, „≈” (2,6 s), nałożenie wykresów, „porównanie przybliżone” (4,4 s)"),
    Anim("5_03a1_swap_ile", a_swap_ile, "5. „…a na CFD za każdą noc płacisz swap.” (po 5_03a): ile to jest na przykładzie long 10 000 $, swap 6,5% rocznie: 1 noc, 1 rok (2,4–4 s), 10 lat (5,2–7,2 s)"),
    Anim("5_03b_jeden_wykres", a_jeden_wykres, "5. „Skoro na 46 rynkach i 35 latach… na jednym wykresie tym bardziej tego nie zobaczysz.”: siatka rynków, „REGUŁA = MONETA” (1,9 s), zostaje jeden wykres i „?” (5,6 s)"),
    Anim("5_03c_trzymanie_wiecej", a_trzymanie_wiecej, "5. „Zwykłe trzymanie longów dawało więcej.”: słupki % rocznie, reguła funduszy i zawsze long", "tsmom_podsumowanie.csv"),
    Anim("5_03a_trzymanie_spadki", a_trzymanie_spadki, "5. Rada 3 (27.12): „Tyle że trzymanie też ma swoją cenę: "
         "przesiedzisz całe spadki, a na CFD za każdą noc płacisz swap.” S&P 500 z czerwonymi spadkami >20% "
         "i kreskami swapu", "świece S&P 500 (yahoo:^GSPC)"),
]


# ============================================================
# ZAPIS
# ============================================================

def ffmpeg_ok() -> bool:
    try:
        import imageio_ffmpeg
        matplotlib.rcParams["animation.ffmpeg_path"] = imageio_ffmpeg.get_ffmpeg_exe()
        return True
    except ImportError:
        return shutil.which("ffmpeg") is not None


def _wideo(fig, update, n, path, codec, args, bitrate, alfa) -> None:
    writer = FFMpegWriter(fps=FPS, codec=codec, bitrate=bitrate, extra_args=args)
    with writer.saving(fig, str(path), dpi=100):
        for k in range(n):
            update(k / FPS)
            if alfa:
                writer.grab_frame(transparent=True)
            else:
                writer.grab_frame(facecolor=BG)
    print(f"  {rel(path)}")


def render(sc: Scena, update, sekundy: float, nazwa: str, alfa: bool = False) -> None:
    n = int(round(sekundy * FPS))
    if VIDEO:
        _wideo(sc.fig, update, n, OUT / f"{nazwa}.mp4", "libx264", YUV_BT709, 12000, False)
        if alfa:
            _wideo(sc.fig, update, n, OUT / f"{nazwa}_alfa.mov", "prores_ks", ALFA_PRORES, -1, True)
    update(sekundy)
    sc.fig.savefig(OUT / f"{nazwa}.png", facecolor=BG)
    print(f"  {rel(OUT / (nazwa + '.png'))}")
    if alfa:
        sc.fig.savefig(OUT / f"{nazwa}_alfa.png", transparent=True)
        print(f"  {rel(OUT / (nazwa + '_alfa.png'))}")
    plt.close(sc.fig)


def lista() -> None:
    print(__doc__.split("\n\n")[0])
    print()
    for a in SCENY:
        dop = " [alfa]" if a.alfa else ""
        print(f"{a.nazwa:28s} {a.gdzie}{dop}")
        if a.dane:
            print(f"{'':28s} dane: {a.dane}")


def main():
    global SZTUCZNE, VIDEO, OUT
    flagi = {a for a in ARGV if a.startswith("--")}
    wybor = [a for a in ARGV if not a.startswith("--")]
    if "--lista" in flagi:
        lista()
        return
    SZTUCZNE = "--sztuczne" in flagi
    global POJEDYNEK
    for f in flagi:
        if f.startswith("--pojedynek="):
            POJEDYNEK = tuple(float(x.replace(",", ".")) for x in f.split("=", 1)[1].split(";" if ";" in f else ","))
    VIDEO = "--png" not in flagi
    if VIDEO and not ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")
    sceny = [a for a in SCENY if not wybor or any(a.nazwa.startswith(w) for w in wybor)]
    if not sceny:
        sys.exit("Nie ma takiej animacji. Lista: --lista")
    if SZTUCZNE:
        OUT = OUT / "sztuczne"
    OUT.mkdir(parents=True, exist_ok=True)
    D = Dane(SZTUCZNE)
    print(f"Zapis do {rel(OUT)}:")
    pominiete = []
    for a in sceny:
        print(a.nazwa)
        try:
            wynik_ = a.fn(D)
        except Brak as e:
            plt.close("all")
            print(f"  POMINIĘTO: {e}")
            pominiete.append((a.nazwa, str(e)))
            continue
        if isinstance(wynik_, Obraz):
            wynik_.zapisz(a.nazwa)
        else:
            render(*wynik_, a.nazwa, a.alfa)
    print(f"\nGotowe: {len(sceny) - len(pominiete)} z {len(sceny)}.")
    if pominiete:
        print("Pominięte (brak danych):")
        for nazwa, powod in pominiete:
            print(f"  {nazwa}: {powod}")


if __name__ == "__main__":
    main()
