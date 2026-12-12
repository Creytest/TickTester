"""Animowane zasady strategii: wersja MP4 każdej planszy 1-2-3 na jednym kadrze (1920×1080, 30 kl./s + PNG).

Skrypt nie rysuje niczego od nowa. Uruchamia istniejące plansze (tiktok_plansze.py, reddit_plansze.py,
ibs_plansza.py), przechwytuje gotową figurę zamiast zapisu PNG i pokazuje ją krok po kroku:
  - jeden wykres na całą szerokość; kroki 1., 2., 3. dorysowują się na nim po kolei i zostają
    na ekranie (tytuły kroków u góry jak na planszy, opis bieżącego kroku pod nimi),
  - wykres odsłania się od lewej do prawej (świece pojawiają się po kolei, napisy, gdy kursor do nich dojdzie),
  - krok 2. i 3. zaczyna odsłanianie od miejsca, w którym skończył poprzedni,
  - świece i znaczniki rosną od środka i się rozjaśniają, napisy się rozjaśniają, tytuł kroku wjeżdża
    przezroczystością, a cały kadr powoli się przybliża (ZOOM),
  - dla strategii z DODATKI po kroku 3. plansza gaśnie i w tym samym MP4 lecą sceny z zasady_dodatki.py
    (np. Second Entry: próg 50% przy TP 1:1 i ruchome schody psujące shorty),
  - całość w oprawie z oprawa.py (gradient, karta, nagłówek z krokami, znak kanału); odcinki ze STARY_STYL
    (TikTok, film już zmontowany) zostają bez oprawy i bez nowych efektów, MP4 bajt w bajt jak wcześniej.
Każda zmiana planszy 1-2-3 przechodzi więc od razu do animacji.

Użycie:
    python narzedzia/plansze_objasniajace/zasady_animacja.py                 # wszystkie strategie
    python narzedzia/plansze_objasniajace/zasady_animacja.py LuxAlgo_SR_Breaks_MSTS IBS_MeanReversion
    python narzedzia/plansze_objasniajace/zasady_animacja.py --lista
Zapis: obok planszy, pod tą samą nazwą: nagrania/<Odcinek>/<Strategia>/plansza_zasady.png → plansza_zasady.mp4
(z --png tylko ostatnia klatka: zasady_animacja.png, żeby nie nadpisać planszy).
Wideo wymaga ffmpeg (w PATH albo `pip install imageio-ffmpeg`); same PNG: --png.
"""
from __future__ import annotations

import shutil
import sys
from math import pi, sin
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jezyk  # noqa: E402  (--lang en: angielska wersja TikToka w nagrania/TikTok_ENG/)

ARGV = sys.argv[1:]
sys.argv = sys.argv[:1]      # skrypty plansz czytają sys.argv przy imporcie (folder zapisu)
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402
from matplotlib.text import Text  # noqa: E402

import tiktok_plansze as T  # noqa: E402
import reddit_plansze as R  # noqa: E402
import ibs_plansza as I  # noqa: E402
import zasady_dodatki as DOD  # noqa: E402
import oprawa  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Polygon  # noqa: E402

FPS = 30
# RGB → YUV wg BT.709 i oznaczenie pliku jako BT.709. Bez tego ffmpeg liczy BT.601,
# a DaVinci/odtwarzacze czytają HD jako BT.709 — czerwony #FF3B30 robi się pomarańczowy.
YUV_BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
NA_SWIECE = 0.11      # s odsłaniania na jedną jednostkę osi x (≈ jedną świecę)
MIN_KROK, MAX_KROK = 1.5, 5.5
PAUZA = 2.2           # s stop-klatki po każdym kroku
POJAW = 1.6           # jednostek osi x (≈ świec) na wjazd przezroczystości elementu z atrybutem pojaw_od
X_L, X_W = 0.06, 0.88
ROSNIE = 2.5          # jednostek osi x (≈ świec, ok. 0,3 s), przez które świeca/znacznik rośnie i się rozjaśnia
NAPIS = 0.8           # jednostek osi x na rozjaśnienie napisu na wykresie
ZOOM = 0.03           # powolny najazd kamery przez całą animację (3% bliżej na końcu)
WEJSCIE_TYT = 0.35    # s rozjaśniania tytułu i opisu nowego kroku
SCIEMNIJ = 0.45       # s wygaszenia planszy przed sceną dodatkową
# Nazwy w stopce oprawy; bez wpisu: nazwa folderu wielkimi literami, _ jako spacja.
TYTULY = {"SecondEntry": "SECOND ENTRY", "IBS_MeanReversion": "IBS MEAN REVERSION", "Renko_EMA9_20": "RENKO EMA 9/20",
          "EMA9_19_Scalping": "EMA 9/19 SCALPING", "RSI_90": "RSI 90%", "MOC_MOO": "MOC → MOO",
          "Gold_ThuFri": "ZŁOTO: CZWARTEK–PIĄTEK", "ATH_ATR": "NOWY ATH + ATR", "IBS_GoldFutures": "IBS: ZŁOTO",
          "HolyGrail": "HOLY GRAIL"}
STARY_STYL = {"TikTok", "TikTok_ENG"}   # odcinki (foldery w nagrania/) bez nowego wyglądu: film zmontowany, MP4 bez zmian
# Sceny dopinane na końcu animacji wybranych strategii (zasady_dodatki.py), po kroku 3.
DODATKI = {
    "SecondEntry": ("prog_50", "schody"),
}


# ============================================================
# PRZECHWYTYWANIE PLANSZ
# ============================================================

_segs: dict = {}        # figura → lista segmentów
_zlapane: list = []     # (figura, ścieżka planszy)


class SegInfo:
    def __init__(self, seg, n_texts, n_axes):
        self.seg, self.koniec_swiec = seg, None
        self.t0, self.a0 = n_texts, n_axes       # od których elementów figury zaczyna się segment
        self.texts, self.axes = [], []


_init, _candles, _orig_save = T.Seg.__init__, T.Seg.candles, Figure.savefig


def _seg_init(self, fig, *a, **k):
    t0, a0 = len(fig.texts), len(fig.axes)
    _init(self, fig, *a, **k)
    _segs.setdefault(fig, []).append(SegInfo(self, t0, a0))


def _seg_candles(self, B, upto, *a, **k):
    _candles(self, B, upto, *a, **k)
    for info in _segs.get(self.ax.figure, []):
        if info.seg is self:
            info.koniec_swiec = max(info.koniec_swiec or 0, upto)


def _savefig(self, path, *a, **k):
    _zlapane.append((self, Path(path)))


def plansze():
    """{ścieżka PNG planszy: (figura, segmenty)} ze wszystkich skryptów plansz."""
    T.Seg.__init__, T.Seg.candles, Figure.savefig = _seg_init, _seg_candles, _savefig
    T.SSL_FVG_ZBLIZENIE = False   # SSL + IFVG: FVG na wykresie zamiast cięcia do powiększenia (PNG bez zmian)
    try:
        # po angielsku na razie tylko TikTok (reszta nie ma słownika)
        for fn in (T.ALL if jezyk.EN else T.ALL + R.ALL + [I.main]):
            fn()
    finally:
        T.Seg.__init__, T.Seg.candles, Figure.savefig = _init, _candles, _orig_save
    return {path: (fig, _segs.get(fig, [])) for fig, path in _zlapane}


# ============================================================
# ANIMACJA JEDNEJ PLANSZY
# ============================================================

def tytul_oprawy(folder: str) -> str:
    return TYTULY.get(folder, folder.replace("_", " ").upper())


def ffmpeg_ok() -> bool:
    try:
        import imageio_ffmpeg
        matplotlib.rcParams["animation.ffmpeg_path"] = imageio_ffmpeg.get_ffmpeg_exe()
        return True
    except ImportError:
        return shutil.which("ffmpeg") is not None


def przypisz(fig, segs):
    """Segment = wszystko, co dodano do figury od jego utworzenia do następnego segmentu
    (także napisy i osie dodane później ręcznie, np. wzór IBS pod wykresem)."""
    for k, info in enumerate(segs):
        nxt = segs[k + 1] if k + 1 < len(segs) else None
        info.texts = fig.texts[info.t0: nxt.t0 if nxt else None]
        info.axes = fig.axes[info.a0: nxt.a0 if nxt else None]
        info.x0, info.w = info.seg.x0, T.W
        info.poz_t = [t.get_position() for t in info.texts]
        info.poz_a = [ax.get_position().bounds for ax in info.axes]
        info.lim = {ax: (ax.get_xlim(), ax.get_ylim()) for ax in info.axes}


def osie(info):
    return [a for a in (info.seg.ax, info.seg.sx) if a is not None]


def _x(info, x):
    """x w figurze z kolumny segmentu → x na całej szerokości."""
    return X_L + (x - info.x0) / info.w * X_W


def _lim(ax):
    return getattr(ax, "lim0", None) or (ax.get_xlim(), ax.get_ylim())


def _te_same_osie(a, b) -> bool:
    (ax0, ay0), (bx0, by0) = _lim(a), _lim(b)
    return all(abs(u - v) < 1e-9 for u, v in zip(ax0 + ay0, bx0 + by0))


def najazd(segs, z):
    """Powolny najazd: osie ceny/wskaźnika wszystkich kroków przybliżone o z wokół środka (te same dla
    wszystkich, więc nakładające się kroki dalej się pokrywają)."""
    for info in segs:
        for ax in osie(info):
            if not hasattr(ax, "lim0"):
                ax.lim0 = (ax.get_xlim(), ax.get_ylim())
            (x0, x1), (y0, y1) = ax.lim0
            cx, cy, hx, hy = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 / z, (y1 - y0) / 2 / z
            ax.set_xlim(cx - hx, cx + hx)
            ax.set_ylim(cy - hy, cy + hy)


def pokaz_krok(fig, segs, j):
    """Jeden kadr: wykres kroku j na całą szerokość, a pod nim wykresy kroków 1..j−1 (te same świece,
    więc ich napisy i linie zostają na ekranie). Tytuły kroków u góry jak na planszy: przeszłe szare,
    bieżący biały, przyszłe ukryte. Opis tylko bieżącego kroku."""
    cur = segs[j]
    for k, info in enumerate(segs):
        on = k == j or (k < j and _te_same_osie(info.seg.ax, cur.seg.ax))
        for ax in info.axes:
            # z wcześniejszych kroków zostaje tylko wykres ceny; ich panele wskaźników
            # (z nieprzezroczystym tłem) zakryłyby panel bieżącego kroku
            ax.set_visible(k == j or (on and ax is info.seg.ax))
        for n, (t, (x, y)) in enumerate(zip(info.texts, info.poz_t)):
            if n == 0:                                    # tytuł: zostaje w swojej kolumnie
                t.set_visible(k <= j)
                t.set_color(T.FG if k == j else T.GREY)
            elif n == 1:                                  # opis: tylko bieżący, na środku
                t.set_visible(k == j)
                t.set_position((0.5, 0.83))
                t.set_fontsize(24)
            else:
                t.set_visible(on)
                t.set_position((_x(info, x), y))
    # Napisy na wykresie, które bieżący krok rysuje jeszcze raz (np. „EMA 74” na końcu linii),
    # chowamy w starszych krokach; starsze osie na wierzch, żeby ich napisy nie znikały pod świecami.
    biezace = {t.get_text() for ax in cur.axes for t in ax.texts}
    for k, info in enumerate(segs):
        for ax, (x0, y0, w, h) in zip(info.axes, info.poz_a):
            ax.set_position([_x(info, x0), y0, w / info.w * X_W, h])
            ax.set_zorder(len(segs) - k)
            ax.patch.set_alpha(0.0)
            if k < j:
                for t in ax.texts:
                    t.set_alpha(0.0 if t.get_text() in biezace else 1.0)


def _punkt(art):
    """x środka elementu, jeśli to „punkt” na osi x (knot, korpus świecy, znacznik, trójkąt), inaczej None."""
    if isinstance(art, Line2D):
        xs = art.get_xdata(orig=True)
        if len(xs) and max(xs) - min(xs) < 1e-9:
            return float(xs[0])
    elif isinstance(art, Rectangle) and art.get_width() <= 1.0:
        return art.get_x() + art.get_width() / 2
    elif isinstance(art, Polygon):
        xy = art.get_xy()
        if xy[:, 0].max() - xy[:, 0].min() <= 1.2:
            return float(xy[:, 0].mean())
    return None


def _rosnij(art, f):
    """Świeca rośnie od środka, znacznik się powiększa, wszystko się rozjaśnia (f 0–1)."""
    if not hasattr(art, "alfa0"):
        art.alfa0 = art.get_alpha() if art.get_alpha() is not None else 1.0
        if isinstance(art, Line2D):
            art.dane0 = (list(art.get_xdata(orig=True)), list(art.get_ydata(orig=True)), art.get_markersize())
        elif isinstance(art, Rectangle):
            art.dane0 = (art.get_y(), art.get_height())
    e = f * f * (3 - 2 * f)
    art.set_visible(f > 0)
    art.set_alpha(art.alfa0 * min(1.0, f * 1.6))
    if isinstance(art, Line2D):
        xs, ys, ms = art.dane0
        if len(ys) == 2:
            c, h = (ys[0] + ys[1]) / 2, (ys[1] - ys[0]) / 2 * e
            art.set_data(xs, [c - h, c + h])
        else:
            art.set_markersize(ms * (0.4 + 0.6 * e + 0.25 * sin(pi * f)))
    elif isinstance(art, Rectangle):
        y, h = art.dane0
        art.set_y(y + h / 2 * (1 - e))
        art.set_height(h * e)


def odslon(info, p, a, b, nowy=True):
    """Postęp p (0–1): na osiach ceny/wskaźnika odsłonięte x ≤ a + (b − a)·p, na innych osiach
    segmentu (np. własne rysunki) ten sam ułamek ich szerokości. Reszta ukryta.
    Świece i znaczniki nie wyjeżdżają spod kurtyny, tylko rosną od środka i się rozjaśniają,
    napisy się rozjaśniają."""
    for ax in info.axes:
        x0, x1 = _lim(ax)[0]
        na_osi = ax in osie(info)
        x = a + (b - a) * p if na_osi else x0 + (x1 - x0) * p
        y0, y1 = _lim(ax)[1]
        clip = Rectangle((x0 - 1, y0 - (y1 - y0)), x - x0 + 1, 3 * (y1 - y0), transform=ax.transData)
        for art in ax.get_children():
            if art in (ax.patch, ax.xaxis, ax.yaxis) or art in ax.spines.values():
                continue
            if isinstance(art, Text):
                if art.get_transform() == ax.transData and art.get_text():
                    if not hasattr(art, "alfa_t"):
                        art.alfa_t = art.get_alpha() if art.get_alpha() is not None else 1.0
                    if not nowy:                          # styl sprzed 2026-12-05 (TikTok)
                        art.set_visible(art.get_position()[0] <= x + 0.3)
                        continue
                    f = min(1.0, max(0.0, (x + 0.3 - art.get_position()[0]) / NAPIS + 0.15))
                    art.set_visible(f > 0)
                    art.set_alpha(art.alfa_t * f * f * (3 - 2 * f))
                continue
            if isinstance(art, Rectangle) and art.get_zorder() <= 1 and art.get_x() <= x0 + 0.5:
                continue                                  # tło panelu wskaźnika: widoczne od razu w całości
            if hasattr(art, "pojaw_od"):                  # płynne pojawienie (np. luka FVG po 3. świecy)
                if not hasattr(art, "alfa0"):
                    art.alfa0 = art.get_alpha() if art.get_alpha() is not None else 1.0
                f = min(1.0, max(0.0, (x - art.pojaw_od) / POJAW))
                art.set_alpha(art.alfa0 * f * f * (3 - 2 * f))
            elif nowy and na_osi and (xc := _punkt(art)) is not None:
                _rosnij(art, min(1.0, max(0.0, (x - xc + 0.5) / ROSNIE)))
                continue
            try:
                art.set_clip_path(clip)
            except (AttributeError, TypeError):
                pass


def _tempo(p: float) -> float:
    """Odsłanianie prawie w stałym tempie, z lekkim rozpędzeniem i hamowaniem."""
    return 0.7 * p + 0.3 * p * p * (3 - 2 * p)


def animuj(fig, segs, cel: Path, video: bool, dodatki=(), nowy=True):
    przypisz(fig, segs)
    # plan: (krok, start x, koniec x, czas)
    plan, start = [], None
    for j, info in enumerate(segs):
        x0, x1 = info.seg.ax.get_xlim()
        a = x0 if start is None else max(x0, start - 0.5)
        plan.append((j, a, x1, min(MAX_KROK, max(MIN_KROK, (x1 - a) * NA_SWIECE))))
        start = info.koniec_swiec
    czas = sum(d + PAUZA for *_, d in plan)
    granice = []
    t0 = 0.0
    for j, a, b, d in plan:
        granice.append((t0, j, a, b, d))
        t0 += d + PAUZA
    stan = {"krok": None}

    def update(t):
        for t_start, j, a, b, d in reversed(granice):
            if t >= t_start:
                break
        if stan["krok"] != j:
            pokaz_krok(fig, segs, j)
            stan["krok"] = j
        wej = min(1.0, (t - t_start) / WEJSCIE_TYT) if nowy else 1.0
        for tx in segs[j].texts[:2]:
            tx.set_alpha(wej * wej * (3 - 2 * wej))
        if nowy:
            najazd(segs, 1 + ZOOM * min(1.0, t / czas))
        p = min(1.0, (t - t_start) / d)
        stan["w"] = p
        odslon(segs[j], _tempo(p) if nowy else p, a, b, nowy)

    sceny = [DOD.SCENY[n]() for n in dodatki]
    o = (oprawa.OprawaPremium(tytul_oprawy(cel.parent.name), len(segs), oprawa.ZRODLA.get(cel.parent.parent.name))
         if nowy else None)
    ost = len(segs) - 1

    if video and o is None:                               # stary styl (TikTok): klatki prosto z matplotlib
        writer = FFMpegWriter(fps=FPS, codec="libx264", bitrate=12000, extra_args=YUV_BT709)
        with writer.saving(fig, str(cel.with_suffix(".mp4")), dpi=100):
            for k in range(int(round(czas * FPS))):
                update(k / FPS)
                writer.grab_frame(facecolor=T.BG)
            if sceny:                                     # wygaszenie planszy przed sceną dodatkową
                zaslona = fig.add_artist(Rectangle((0, 0), 1, 1, transform=fig.transFigure, fc=T.BG, lw=0,
                                                   zorder=100, alpha=0))
                n = int(round(SCIEMNIJ * FPS))
                for k in range(n):
                    zaslona.set_alpha(min(1.0, (k + 1) / n))
                    writer.grab_frame(facecolor=T.BG)
                czas += n / FPS
            for sc, upd, dl in sceny:
                writer.fig = sc.fig
                for k in range(int(round(dl * FPS))):
                    upd(k / FPS)
                    writer.grab_frame(facecolor=T.BG)
                plt.close(sc.fig)
                czas += dl
            writer.fig = fig
    elif video:                                           # oprawa: klatki składa numpy (oprawa.py)
        with oprawa.Wideo(cel.with_suffix(".mp4"), FPS, 12000, YUV_BT709) as w:
            for k in range(int(round(czas * FPS))):
                update(k / FPS)
                o.ustaw(k / FPS, stan["krok"], stan["w"])
                w.zapisz(o.klatka(fig))
            if sceny:                                     # wygaszenie planszy przed sceną dodatkową
                n = int(round(SCIEMNIJ * FPS))
                for k in range(n):
                    o.ustaw(czas + k / FPS, ost, 1.0, alfa_tresci=1 - min(1.0, (k + 1) / n), numer=False)
                    w.zapisz(o.klatka(fig))
                czas += n / FPS
            for sc, upd, dl in sceny:
                for k in range(int(round(dl * FPS))):
                    upd(k / FPS)
                    o.ustaw(czas + k / FPS, ost, 1.0, numer=False)
                    w.zapisz(o.klatka(sc.fig))
                plt.close(sc.fig)
                czas += dl
    if video:
        print(f"  {cel.with_suffix('.mp4')}  ({czas:.0f} s)")
        # Stara nazwa sprzed 2026-11-26 bywa w timeline DaVinci: jeśli jest, nadpisujemy ją tą samą treścią.
        stary = cel.parent / "zasady_animacja.mp4"
        if stary.exists():
            shutil.copyfile(cel.with_suffix(".mp4"), stary)
            print(f"  {stary}  (stara nazwa, nadpisana)")
    else:
        update(czas)
        for sc, _, _ in sceny:
            plt.close(sc.fig)
        if o is None:
            fig.savefig(cel.parent / "zasady_animacja.png", facecolor=T.BG)
        else:
            o.ustaw(czas, ost, 1.0)
            o.ustaw(czas + 1.0, ost, 1.0)
            plt.imsave(cel.parent / "zasady_animacja.png", o.klatka(fig))
        print(f"  {cel.parent / 'zasady_animacja.png'}")
    plt.close(fig)


def main():
    wszystkie = plansze()
    if "--lista" in ARGV:
        for path in wszystkie:
            print(path.parent.name)
        return
    wybrane = [a for a in ARGV if not a.startswith("--")]
    video = "--png" not in ARGV
    if video and not ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")
    for path, (fig, segs) in wszystkie.items():
        folder = path.parent
        if wybrane and folder.name not in wybrane:
            plt.close(fig)
            continue
        if not segs:
            print(f"POMINIĘTO {folder.name}: plansza bez segmentów")
            continue
        print(folder.name)
        # Do 2026-11-26 MP4 nazywało się zasady_animacja.mp4 — nie kasujemy go (może być w montażu).
        # TikTok: film już zmontowany, więc jego animacje zostają w starym stylu (1:1 jak przed 2026-12-05)
        nowy = folder.parent.name not in STARY_STYL
        animuj(fig, segs, path.with_suffix(""), video, DODATKI.get(folder.name, ()), nowy)


if __name__ == "__main__":
    main()
