"""Oprawa animacji (2026-12-05): tło z lekkim gradientem, szklana karta z treścią, nagłówek i stopka.

Treść (plansza zasad, scena dodatkowa…) rysuje się jak dotąd na własnej figurze 1920×1080, ale renderowana
jest w dpi 85, czyli dokładnie 1632×918 px, i wklejana piksel w piksel w kartę na środku kadru.

Elementy (każdy można wyłączyć w ELEMENTY):
  ramka       krawędź karty z gradientem (zieleń w lewym górnym rogu, czerwień w prawym dolnym),
              na starcie rysuje się dookoła, potem co kilka sekund przebiega po niej połysk
  narozniki   cienkie narożniki „celownika” wokół karty, wjeżdżają na starcie
  linijki     podziałka po bokach karty (jak oś wykresu)
  numer       duży konturowy numer kroku (01, 02, 03) w prawym dolnym rogu karty
  kropka      pulsująca zielona kropka za nazwą strategii
  logo        logo kanału (logo/logo_backtest_internetu.png, bez motta) w lewym dolnym rogu
  zrodlo      źródło strategii w prawym dolnym rogu (REDDIT, STRATEGIE OD AI…)
  kroki       „KROK x Z n” i paski kroków w nagłówku; pasek bieżącego kroku zapala się od razu cały
              (LADOWANIE_PASKA = False), bo przy cięciu pod lektora ładujący się pasek zdradzałby cięcia

Klatki składa numpy (tło liczone raz, ruchome elementy jako gotowe obrazki), a nie matplotlib,
bo zapis całego kadru 1080p przez matplotlib trwał ~0,3 s na klatkę. Zapis MP4: klasa Wideo (ffmpeg).
Podgląd: python narzedzia/plansze_objasniajace/oprawa.py   (klatka Second Entry → /tmp/oprawa/)
"""
from __future__ import annotations

import subprocess
from math import pi, sin
from pathlib import Path

import numpy as np
import matplotlib
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.patches import Circle, FancyBboxPatch

import tiktok_plansze as T

BG, FG, GREEN, RED, GREY = T.BG, T.FG, T.GREEN, T.RED, T.GREY
PW, PH = 1920, 1080
MARKA = "BACKTEST INTERNETU"
ELEMENTY = {"ramka": True, "narozniki": True, "linijki": True, "numer": True, "kropka": True, "logo": True,
            "zrodlo": True,
            "kroki": True}
# Kamil 05.12: tnie animacje pod voiceover, więc pasek kroku nie może się „ładować” — zapala się od razu cały
LADOWANIE_PASKA = False
ZRODLA = {"Reddit": "REDDIT", "AI": "STRATEGIE OD AI", "Ksiazki": "Z KSIĄŻKI", "YouTube": "YOUTUBE",
          "TradingView": "TRADINGVIEW", "TradingViewPorownawcze": "TRADINGVIEW"}
LOGO = Path(__file__).with_name("logo") / "logo_backtest_internetu.png"   # logo Kamila, bez motta
LOGO_H = 32                           # wysokość logo w stopce (px)
POLYSK_CO, POLYSK_CZAS = 9.0, 1.8     # s między przebiegami połysku po ramce, s jednego okrążenia


def _rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], dtype=np.float32)


def _logo(h: int):
    """Logo kanału przeskalowane do wysokości h px: (obraz RGBA 0–1, szerokość w px)."""
    from PIL import Image
    im = Image.open(LOGO).convert("RGBA")
    w = round(im.width * h / im.height)
    return np.asarray(im.resize((w, h), Image.LANCZOS), dtype=np.float32) / 255, w


def _gladko(u):
    u = min(1.0, max(0.0, u))
    return u * u * (3 - 2 * u)


def _rozmyj(a, r):
    """Szybkie rozmycie (3× pudełkowe ≈ gauss) tablicy 2D, r w pikselach."""
    r = max(1, int(r))
    for _ in range(3):
        for os_ in (0, 1):
            c = np.cumsum(np.pad(a, [(r + 1, r) if k == os_ else (0, 0) for k in (0, 1)], mode="edge"), axis=os_)
            a = (np.take(c, range(2 * r + 1, c.shape[os_]), axis=os_)
                 - np.take(c, range(0, c.shape[os_] - 2 * r - 1), axis=os_)) / (2 * r + 1)
    return a


def _plama(col, n=256, miekkosc=2.2):
    """Okrągła poświata RGBA (n×n): kolor stały, przezroczystość opada od środka."""
    y, x = np.mgrid[-1:1:n * 1j, -1:1:n * 1j]
    img = np.zeros((n, n, 4))
    img[..., :3] = _rgb(col)
    img[..., 3] = np.clip(1 - np.hypot(x, y), 0, 1) ** miekkosc
    return img


def _plotno(tlo=None):
    """Figura 1920×1080 z osiami w pikselach (x 0..PW, y 0..PH od dołu); tlo=None: przezroczysta."""
    fig = plt.figure(figsize=(PW / 100, PH / 100), dpi=100)
    FigureCanvasAgg(fig)
    if tlo is None:
        fig.patch.set_alpha(0.0)
    else:
        fig.patch.set_facecolor(tlo)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, PW)
    ax.set_ylim(0, PH)
    ax.axis("off")
    return fig, ax


def _render(fig):
    """RGBA float32 (PH×PW×4, alfa prosta) i zamknięcie figury."""
    fig.canvas.draw()
    a = np.asarray(fig.canvas.buffer_rgba()).astype(np.float32) / 255
    plt.close(fig)
    return a


class Duszek:
    """Gotowy obrazek RGBA wycięty z kadru, nakładany na klatkę (z przesunięciem i przezroczystością)."""

    def __init__(self, rgba):
        ys, xs = np.nonzero(rgba[..., 3] > 0.002)
        self.r0, self.c0 = int(ys.min()), int(xs.min())
        self.a = rgba[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy()

    def nałóż(self, img, alfa=1.0, dx=0, dy=0, szer=None):
        a = self.a if szer is None else self.a[:, :max(0, int(round(szer)))]
        if alfa <= 0.001 or a.size == 0:
            return
        r0, c0 = self.r0 + int(round(dy)), self.c0 + int(round(dx))
        reg = img[r0:r0 + a.shape[0], c0:c0 + a.shape[1]]
        a = a[:reg.shape[0], :reg.shape[1]]
        A = a[..., 3:4] * alfa
        reg *= 1 - A
        reg += a[..., :3] * A


def _duszek(rysuj):
    fig, ax = _plotno()
    rysuj(ax)
    return Duszek(_render(fig))


class OprawaPremium:
    """Kadr 1920×1080: tło (gradient granat → grafit, poświaty, siatka kropek, ziarno), szklana karta
    z cieniem, nagłówek (znacznik, nazwa strategii, kropka, „KROK x Z n” z paskami), stopka (logo
    kanału, źródło). Treść 1632×918 px w karcie."""

    DPI = 85                                   # 19,2×10,8 cala × 85 = 1632×918 px
    W_, H_ = 1632, 918

    def __init__(self, tytul: str, kroki: int = 3, zrodlo: str | None = None, etykieta: str = "ZASADY"):
        self.kroki = kroki
        x0 = (PW - self.W_) // 2
        y0 = 72                                # dół: miejsce na logo pod narożnikami
        x1, y1 = x0 + self.W_, y0 + self.H_
        m, R = 16, 26                          # margines karty wokół treści, promień rogów
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        bx0, by0, bx1, by1 = x0 - m, y0 - m, x1 + m, y1 + m     # krawędź karty
        self.yh = yh = (by1 + PH) / 2 + 2                         # środek nagłówka
        ly1 = by0 - 15                                            # logo pod ramieniem narożnika (by0 - 12)
        ly0 = ly1 - LOGO_H
        ys = (ly0 + ly1) / 2                                      # środek stopki

        # ---------- tło i wszystko, co stałe ----------
        fig, ax = _plotno(BG)
        yy, xx = np.mgrid[0:PH, 0:PW]
        u, v = xx / PW, yy / PH
        gora, dol = _rgb("#121821"), _rgb("#08090C")
        t = np.clip(0.55 * v + 0.45 * u, 0, 1)[..., None]
        img = gora * (1 - t) + dol * t
        r = np.hypot(u - 0.5, (v - 0.45) * 0.9)
        img *= (1.06 - 0.32 * r ** 1.5)[..., None]
        maska = np.zeros((PH // 4, PW // 4))
        maska[(PH - by1 + 24) // 4:(PH - by0 + 24) // 4, bx0 // 4:bx1 // 4] = 1
        cien = np.repeat(np.repeat(_rozmyj(maska, 14), 4, 0), 4, 1)[:PH, :PW]
        img *= (1 - 0.55 * cien)[..., None]
        img += np.random.default_rng(7).normal(0, 1.1 / 255, img.shape[:2])[..., None]
        ax.imshow(np.clip(img, 0, 1), extent=(0, PW, 0, PH), origin="upper", interpolation="none", zorder=0)
        kx, ky = np.meshgrid(np.arange(24, PW, 40), np.arange(20, PH, 40))
        al = np.clip(0.22 - 0.3 * np.hypot((kx / PW - 0.5) * 1.2, ky / PH - 0.5), 0, None)
        ax.scatter(kx.ravel(), ky.ravel(), s=2.2, c=[(1, 1, 1, a) for a in al.ravel()], lw=0, zorder=1)
        for col, (cx, cy), rr, alfa in [(GREEN, (x0 + 140, y0 + 70), 760, 0.30), (RED, (x1 - 100, y1), 600, 0.16),
                                        ("#4C8DFF", (PW / 2 + 100, y1 + 60), 820, 0.10)]:
            ax.imshow(_plama(col), extent=(cx - rr, cx + rr, cy - rr, cy + rr), interpolation="bilinear",
                      alpha=alfa, zorder=1)
        ax.add_patch(FancyBboxPatch((bx0, by0), bx1 - bx0, by1 - by0, boxstyle=f"round,pad=0,rounding_size={R}",
                                    fc=(0.045, 0.055, 0.07, 0.80), ec="none", zorder=2))
        if ELEMENTY["linijki"]:
            for xa, kier in [(bx0 - 22, -1), (bx1 + 22, 1)]:
                for k, yv in enumerate(np.arange(by0 + 10, by1 - 9, 24)):
                    dl = 12 if k % 5 == 0 else 6
                    ax.plot([xa, xa + kier * dl], [yv, yv], color=(1, 1, 1, 0.16 if dl > 6 else 0.10), lw=1.2,
                            zorder=2, solid_capstyle="butt")
        # nagłówek: znacznik i nazwa strategii, tory pasków kroków
        pill = ax.text(bx0, yh, f" {etykieta} ", fontsize=15, color=BG, fontfamily="Inter", fontweight="bold",
                       va="center", zorder=6,
                       bbox=dict(boxstyle="round,pad=0.42,rounding_size=0.8", fc=GREEN, ec="none"))
        fig.canvas.draw()
        bb = pill.get_window_extent()
        tyt = ax.text(bb.x1 + 18, yh, tytul, fontsize=30, color=FG, fontfamily=T.TITLE_FONT, va="center", zorder=6)
        fig.canvas.draw()
        self.x_kropki = tyt.get_window_extent().x1 + 20
        self.sw, self.sg = 54, 10
        self.sx = bx1 - kroki * self.sw - (kroki - 1) * self.sg
        for k in range(kroki if ELEMENTY["kroki"] else 0):
            ax.add_patch(FancyBboxPatch((self.sx + k * (self.sw + self.sg), yh - 3), self.sw, 6,
                                        boxstyle="round,pad=0,rounding_size=3", fc=(1, 1, 1, 0.10), ec="none",
                                        zorder=6))
        # stopka: logo kanału (bez motta), źródło
        if ELEMENTY["logo"] and LOGO.exists():
            logo, szer = _logo(LOGO_H)
            ax.imshow(logo, extent=(bx0, bx0 + szer, ly0, ly0 + LOGO_H), interpolation="none", zorder=6)
        else:
            ax.add_patch(FancyBboxPatch((bx0, ys - 7), 14, 14, boxstyle="round,pad=0,rounding_size=3", fc=GREEN,
                                        ec="none", zorder=6))
            ax.text(bx0 + 24, ys, MARKA, fontsize=16, color=(0.95, 0.95, 0.95, 0.85), fontfamily=T.TITLE_FONT,
                    va="center", zorder=6)
        if ELEMENTY["zrodlo"] and zrodlo:
            ax.text(bx1, ys, zrodlo, fontsize=13, color=GREY, fontfamily="Inter", fontweight="semibold",
                    ha="right", va="center", zorder=6)
        self.tlo = _render(fig)[..., :3].copy()

        # ---------- ruchome elementy jako gotowe obrazki ----------
        self.krok_txt = [_duszek(lambda ax, k=k: ax.text(
            self.sx - 16, yh, f"KROK {k + 1} Z {kroki}", fontsize=15, color=GREY, ha="right", va="center",
            fontfamily="Inter", fontweight="semibold")) for k in range(kroki)]
        self.pasek = _duszek(lambda ax: ax.add_patch(FancyBboxPatch(
            (self.sx, yh - 3), self.sw, 6, boxstyle="round,pad=0,rounding_size=3", fc=GREEN, ec="none")))
        self.kropka = _duszek(lambda ax: (ax.add_patch(Circle((self.x_kropki, yh), 12, fc=GREEN, ec="none",
                                                              alpha=0.22)),
                                          ax.add_patch(Circle((self.x_kropki, yh), 5.5, fc=GREEN, ec="none"))))
        self.numery = [_duszek(lambda ax, k=k: ax.text(
            x1 - 34, y0 + 10, f"{k + 1:02d}", fontsize=200, color=(1, 1, 1, 0.0), fontfamily=T.TITLE_FONT,
            ha="right", va="bottom",
            path_effects=[pe.Stroke(linewidth=2.0, foreground=(1, 1, 1, 0.11)), pe.Normal()]))
            for k in range(kroki)]
        d, o = 34, 12
        self.narozniki = []
        for cx, cy, sx, sy in [(bx0 - o, by0 - o, 1, 1), (bx1 + o, by0 - o, -1, 1), (bx0 - o, by1 + o, 1, -1),
                               (bx1 + o, by1 + o, -1, -1)]:
            dz = _duszek(lambda ax, cx=cx, cy=cy, sx=sx, sy=sy: ax.plot(
                [cx + sx * d, cx, cx], [cy, cy, cy + sy * d], color=(1, 1, 1, 0.55), lw=2.4,
                solid_joinstyle="miter", solid_capstyle="butt"))
            self.narozniki.append((dz, sx, sy))         # sx, sy: kierunek do środka karty (y w górę)
        # ramka: piksele krawędzi, ich położenie na obwodzie (0–1 od lewego górnego rogu zgodnie z zegarem)
        rama = _duszek(lambda ax: ax.add_patch(FancyBboxPatch(
            (bx0, by0), bx1 - bx0, by1 - by0, boxstyle=f"round,pad=0,rounding_size={R}", fc="none", ec="white",
            lw=1.6)))
        rr, cc = np.nonzero(rama.a[..., 3] > 0.01)
        self.ram_m = rama.a[rr, cc, 3]
        self.ram_r, self.ram_c = rr + rama.r0, cc + rama.c0
        X, Y = self.ram_c.astype(float), PH - self.ram_r.astype(float)
        w, h = bx1 - bx0, by1 - by0
        P = 2 * (w + h)
        dist = np.stack([np.abs(Y - by1), np.abs(X - bx1), np.abs(Y - by0), np.abs(X - bx0)])
        strona = dist.argmin(axis=0)
        s = np.select([strona == 0, strona == 1, strona == 2],
                      [X - bx0, w + (by1 - Y), w + h + (bx1 - X)], 2 * w + h + (Y - by0)) / P
        self.ram_s = s
        g = np.exp(-(self._cd(s, 0.0) / 0.10) ** 2) * 0.65
        rd = np.exp(-(self._cd(s, (w + h) / P) / 0.10) ** 2) * 0.45
        top = np.where(strona == 0, 0.14 * np.sin(np.pi * np.clip((X - bx0) / w, 0, 1)) ** 1.5, 0.0)
        A = 0.09 + g + rd + top
        kol = (0.09 * np.ones(3) + g[:, None] * _rgb(GREEN) + rd[:, None] * _rgb(RED)
               + top[:, None] * np.ones(3)) / A[:, None]
        self.ram_kol, self.ram_A = kol.astype(np.float32), np.minimum(0.9, A).astype(np.float32)
        # okno treści w pikselach klatki
        self.r_top, self.r_bot = PH - y1, PH - y0
        self._numer = None
        self.ustaw(0.0, 0, 0.0)

    @staticmethod
    def _cd(s, s0):
        """Odległość na obwodzie (zawija się w 1)."""
        d = np.abs(s - s0)
        return np.minimum(d, 1 - d)

    def ustaw(self, t: float, krok: int | None = None, w_kroku: float = 1.0, alfa_tresci: float = 1.0,
              numer: bool = True) -> None:
        """Stan klatki: czas od początku MP4 (s), bieżący krok i jego postęp 0–1, przezroczystość treści,
        numer=False chowa duży numer kroku (sceny dodatkowe)."""
        k = 0 if krok is None else krok
        if self._numer is None:
            self._numer = {"k": k, "od": t, "stary": None, "widac": 1.0 if numer else 0.0}
        n = self._numer
        if k != n["k"]:
            n["stary"], n["k"], n["od"] = n["k"], k, t
        n["widac"] = min(1.0, n["widac"] + 1 / 12) if numer else max(0.0, n["widac"] - 1 / 12)
        self.t, self.krok, self.w_kroku, self.alfa_tresci = t, k, w_kroku, alfa_tresci

    def _ramka(self, img):
        t = self.t
        A, kol = self.ram_A.copy(), self.ram_kol
        s = self.ram_s
        p = _gladko(t / 1.1)                               # rysowanie ramki na starcie
        if p < 1:
            A *= np.clip((p - s) / 0.015, 0, 1)
            s0, sila = p, 0.9
        else:
            faza = (t - 4.0) % POLYSK_CO if t >= 4.0 else POLYSK_CO
            s0, sila = (faza / POLYSK_CZAS, 0.55) if faza < POLYSK_CZAS else (0.0, 0.0)
        if sila > 0:
            I = sila * np.exp(-(self._cd(s, s0) / 0.022) ** 2)
            kol = kol + (1 - kol) * (I / (A + I + 1e-6))[:, None]
            A = np.minimum(1.0, A + I)
        A = (A * self.ram_m)[:, None]
        img[self.ram_r, self.ram_c] = img[self.ram_r, self.ram_c] * (1 - A) + kol * A

    def klatka(self, tresc) -> np.ndarray:
        """Gotowa klatka RGB uint8 (PH×PW×3): oprawa + figura treści."""
        img = self.tlo.copy()
        t = self.t
        n = self._numer
        if ELEMENTY["numer"] and n["widac"] > 0:
            f = _gladko((t - n["od"]) / 0.45) if n["stary"] is not None else 1.0
            if f < 1:
                self.numery[n["stary"]].nałóż(img, (1 - f) * n["widac"], dy=-30 * f)
            self.numery[n["k"]].nałóż(img, f * n["widac"], dy=30 * (1 - f))
        if ELEMENTY["ramka"]:
            self._ramka(img)
        # treść
        dpi = tresc.dpi
        tresc.set_dpi(self.DPI)
        tresc.patch.set_alpha(0.0)
        if not hasattr(tresc.canvas, "buffer_rgba"):
            FigureCanvasAgg(tresc)
        tresc.canvas.draw()
        b = np.asarray(tresc.canvas.buffer_rgba())
        tresc.set_dpi(dpi)
        if self.alfa_tresci > 0.001:
            reg = img[self.r_top:self.r_bot, self.x0:self.x1]
            A = b[..., 3:4].astype(np.float32) * (self.alfa_tresci / 255)
            reg *= 1 - A
            reg += b[..., :3].astype(np.float32) * (A / 255)
        # nagłówek: paski kroków, licznik, kropka
        for i in range(self.kroki if ELEMENTY["kroki"] else 0):
            f = 1.0 if i < self.krok else ((self.w_kroku if LADOWANIE_PASKA else 1.0) if i == self.krok else 0.0)
            if f > 0.01:
                self.pasek.nałóż(img, dx=i * (self.sw + self.sg), szer=self.sw * f + 0.5)
        if ELEMENTY["kroki"]:
            self.krok_txt[min(self.krok, self.kroki - 1)].nałóż(img)
        if ELEMENTY["kropka"]:
            self.kropka.nałóż(img, 0.45 + 0.55 * (0.5 + 0.5 * sin(2 * pi * t / 1.6)))
        if ELEMENTY["narozniki"]:
            u = _gladko((t - 0.15) / 0.6)
            for dz, sx, sy in self.narozniki:          # wjazd z zewnątrz, po przekątnej
                dz.nałóż(img, u, dx=-sx * 26 * (1 - u), dy=sy * 26 * (1 - u))
        return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)


class Wideo:
    """MP4 z gotowych klatek RGB uint8 (PH×PW×3) przez ffmpeg (ścieżka jak w matplotlib)."""

    def __init__(self, sciezka, fps=30, bitrate=12000, extra=()):
        exe = matplotlib.rcParams["animation.ffmpeg_path"]
        cmd = [exe, "-y", "-loglevel", "error", "-f", "rawvideo", "-vcodec", "rawvideo", "-s", f"{PW}x{PH}",
               "-pix_fmt", "rgb24", "-framerate", str(fps), "-i", "pipe:", "-vcodec", "libx264",
               "-b:v", f"{bitrate}k", *extra, str(sciezka)]
        self.p = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def zapisz(self, klatka: np.ndarray) -> None:
        self.p.stdin.write(np.ascontiguousarray(klatka).tobytes())

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.p.stdin.close()
        if self.p.wait() and exc[0] is None:
            raise RuntimeError("ffmpeg zakończył się błędem")


if __name__ == "__main__":
    import sys
    sys.argv = sys.argv[:1]
    import zasady_animacja as Z
    out = Path("/tmp/oprawa")
    out.mkdir(exist_ok=True)
    for path, (fig, segs) in Z.plansze().items():
        if path.parent.name != "SecondEntry":
            plt.close(fig)
            continue
        Z.przypisz(fig, segs)
        Z.pokaz_krok(fig, segs, 2)
        Z.odslon(segs[2], 1.0, *segs[2].seg.ax.get_xlim())
        o = OprawaPremium("SECOND ENTRY", 3, "REDDIT")
        o.ustaw(5.0, 1, 1.0)
        o.ustaw(6.0, 2, 0.6)
        o.ustaw(7.0, 2, 0.6)
        plt.imsave(out / "premium.png", o.klatka(fig))
        print(out / "premium.png")
