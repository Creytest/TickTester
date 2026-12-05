"""Oprawa animacji: tło, karta z treścią, znak kanału i pasek postępu wokół gotowej klatki.

Treść (plansza zasad, scena dodatkowa…) rysuje się jak dotąd na własnej figurze 1920×1080, ale renderowana
jest w dpi 88, czyli dokładnie 1690×950 px, i wklejana piksel w piksel (bez skalowania) w kartę
kadru 1920×1080. Wokół zostaje miejsce na ramkę, a na dole na stopkę ze znakiem kanału.

Style (STYLE): karta, terminal, swiatlo.
Podgląd: python narzedzia/plansze_objasniajace/oprawa.py   (warianty na klatce Second Entry)
"""
from __future__ import annotations

import numpy as np
import matplotlib.pyplot as plt
import matplotlib.patheffects as pe
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.patches import FancyBboxPatch, Rectangle

import tiktok_plansze as T

BG, FG, GREEN, RED, GREY, DIM, PANEL = T.BG, T.FG, T.GREEN, T.RED, T.GREY, T.DIM, T.PANEL
PW, PH = 1920, 1080
DPI_TRESCI = 88                      # 19,2×10,8 cala × 88 = 1690×950 px
CW, CH = 1690, 950
CX, CY = (PW - CW) // 2, 84          # lewy dolny róg treści w px (na dole miejsce na stopkę)
STYLE = ("karta", "terminal", "swiatlo")   # + "premium" (OprawaPremium, domyślny od 2026-12-05)
MARKA = "BACKTEST INTERNETU"


def _rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])


def _tlo(styl):
    """Tło całego kadru jako obraz RGB (PH×PW×3)."""
    y, x = np.mgrid[0:PH, 0:PW]
    u, v = x / PW, y / PH
    bg = _rgb(BG)
    if styl == "karta":
        # pionowy gradient + winieta
        g = 0.55 + 0.45 * (1 - v)
        img = bg[None, None, :] * (0.75 + 0.35 * g[..., None])
        r = np.hypot(u - 0.5, (v - 0.5) * 0.8)
        img *= (1.08 - 0.35 * r)[..., None]
    elif styl == "terminal":
        img = np.broadcast_to(bg * 0.85, (PH, PW, 3)).copy()
    else:  # swiatlo: zielona poświata z lewego dołu, czerwona z prawej góry
        img = np.broadcast_to(bg, (PH, PW, 3)).copy()
        for (cx, cy, rad, col, siła) in [(0.08, 0.95, 0.7, GREEN, 0.30), (0.95, 0.0, 0.55, RED, 0.16)]:
            d = np.hypot((u - cx) * 1.6, v - cy)
            w = np.clip(1 - d / rad, 0, 1) ** 2 * siła
            img = img * (1 - w[..., None]) + _rgb(col)[None, None, :] * w[..., None]
    return np.clip(img, 0, 1)


class Oprawa:
    def __init__(self, styl: str, tytul: str, kroki: int = 3):
        self.styl, self.kroki = styl, kroki
        self.fig = plt.figure(figsize=(PW / 100, PH / 100), dpi=100, facecolor=BG)
        ax = self.ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, PW)
        ax.set_ylim(0, PH)
        ax.axis("off")
        ax.imshow(_tlo(styl), extent=(0, PW, 0, PH), origin="upper", interpolation="none", zorder=0)
        x0, y0, x1, y1 = CX, CY, CX + CW, CY + CH
        siatka = "#151A21" if styl == "terminal" else "#12161C"
        if styl in ("terminal", "karta"):
            krok = 48
            for gx in np.arange(0, PW + 1, krok):
                ax.plot([gx, gx], [0, PH], color=siatka, lw=1, zorder=1)
            for gy in np.arange(0, PH + 1, krok):
                ax.plot([0, PW], [gy, gy], color=siatka, lw=1, zorder=1)
        m = 14
        if styl == "karta":
            ax.add_patch(FancyBboxPatch((x0 - m, y0 - m), CW + 2 * m, CH + 2 * m,
                                        boxstyle="round,pad=0,rounding_size=22", fc="#0F1318", ec="#262C35",
                                        lw=1.6, zorder=2,
                                        path_effects=[pe.SimplePatchShadow(offset=(0, -6), alpha=0.5, rho=0.3),
                                                      pe.Normal()]))
            ax.plot([x0 + 10, x0 + 150], [y1 + m - 1, y1 + m - 1], color=GREEN, lw=3, zorder=3,
                    solid_capstyle="round")
        elif styl == "terminal":
            ax.add_patch(Rectangle((x0 - m, y0 - m), CW + 2 * m, CH + 2 * m, fc=BG, ec="#1E242C", lw=1.2,
                                   zorder=2))
            d = 46
            for (cx, cy, sx, sy) in [(x0 - m, y0 - m, 1, 1), (x1 + m, y0 - m, -1, 1),
                                     (x0 - m, y1 + m, 1, -1), (x1 + m, y1 + m, -1, -1)]:
                ax.plot([cx + sx * d, cx, cx], [cy, cy, cy + sy * d], color=GREEN, lw=3.2, zorder=3,
                        solid_joinstyle="miter")
        else:
            ax.add_patch(FancyBboxPatch((x0 - m, y0 - m), CW + 2 * m, CH + 2 * m,
                                        boxstyle="round,pad=0,rounding_size=26", fc=BG, ec=(1, 1, 1, 0.10),
                                        lw=1.4, alpha=0.78, zorder=2))
        # treść
        self.im = ax.imshow(np.zeros((CH, CW, 4)), extent=(x0, x1, y0, y1), origin="upper",
                            interpolation="none", zorder=4)
        # stopka: znak kanału i tytuł
        ys = (y0 - m) / 2 + 2
        kol = GREEN
        ax.add_patch(Rectangle((x0 - m, ys - 7), 14, 14, fc=kol, lw=0, zorder=5))
        ax.text(x0 - m + 24, ys, MARKA, fontsize=17, color=FG, fontfamily=T.TITLE_FONT, va="center", zorder=5)
        ax.text(x1 + m, ys, tytul, fontsize=15, color=GREY, va="center", ha="right", zorder=5)
        # pasek postępu (karta, światło) albo kropki kroków (terminal)
        self.pasek = None
        self.kropki = []
        if styl == "terminal":
            for k in range(kroki):
                p, = ax.plot([PW / 2 + (k - (kroki - 1) / 2) * 34], [ys], "o", ms=9, color=DIM, zorder=5)
                self.kropki.append(p)
        else:
            ax.add_patch(Rectangle((PW / 2 - 160, ys - 2), 320, 4, fc=DIM, lw=0, zorder=5))
            self.pasek = ax.add_patch(Rectangle((PW / 2 - 160, ys - 2), 0, 4, fc=GREEN, lw=0, zorder=6))

    def postep(self, p: float, krok: int | None = None, w_kroku: float = 1.0) -> None:
        if self.pasek is not None:
            self.pasek.set_width(320 * max(0.0, min(1.0, p)))
        for k, kr in enumerate(self.kropki):
            kr.set_color(GREEN if krok is not None and k <= krok else DIM)
            kr.set_markersize(12 if k == krok else 9)

    def wstaw(self, tresc) -> None:
        """Renderuje figurę treści w 1728×972 px (przezroczyste tło) i wkleja ją w kartę."""
        dpi = tresc.dpi
        tresc.set_dpi(DPI_TRESCI)
        tresc.patch.set_alpha(0.0)
        if not hasattr(tresc.canvas, "buffer_rgba"):
            FigureCanvasAgg(tresc)
        tresc.canvas.draw()
        buf = np.asarray(tresc.canvas.buffer_rgba())
        self.im.set_data(buf)
        tresc.set_dpi(dpi)


# ============================================================
# STYL „PREMIUM” (2026-12-05): lekki gradient, szklana karta, nagłówek z krokami, poświata w ruchu
# ============================================================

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
    a = np.clip(1 - np.hypot(x, y), 0, 1) ** miekkosc
    img = np.zeros((n, n, 4))
    img[..., :3] = _rgb(col)
    img[..., 3] = a
    return img


class OprawaPremium:
    """Kadr 1920×1080: tło z lekkim gradientem i ziarnem, poświaty (zielona, czerwona, niebieska),
    szklana karta z miękkim cieniem i jasną krawędzią u góry (wszystko stałe, liczone raz), nad nią nagłówek (znacznik ZASADY, nazwa
    strategii, paski kroków), na dole znak kanału. Treść 1632×918 px wklejana piksel w piksel."""

    DPI = 85                                   # 19,2×10,8 cala × 85 = 1632×918 px
    W_, H_ = 1632, 918

    def __init__(self, tytul: str, kroki: int = 3, etykieta: str = "ZASADY"):
        self.kroki = kroki
        self.fig = plt.figure(figsize=(PW / 100, PH / 100), dpi=100, facecolor=BG)
        ax = self.ax = self.fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, PW)
        ax.set_ylim(0, PH)
        ax.axis("off")
        x0 = (PW - self.W_) // 2
        y0 = 58
        x1, y1 = x0 + self.W_, y0 + self.H_
        self.karta = (x0, y0, x1, y1)
        m, R = 16, 26                          # margines karty wokół treści, promień rogów

        # tło: lekki gradient po przekątnej (granat → grafit) + winieta + ziarno (bez pasów w H.264)
        yy, xx = np.mgrid[0:PH, 0:PW]
        u, v = xx / PW, yy / PH
        gora, dol = _rgb("#121821"), _rgb("#08090C")
        t = np.clip(0.55 * v + 0.45 * u, 0, 1)[..., None]
        img = gora * (1 - t) + dol * t
        r = np.hypot(u - 0.5, (v - 0.45) * 0.9)
        img *= (1.06 - 0.32 * r ** 1.5)[..., None]
        # miękki cień karty
        maska = np.zeros((PH // 4, PW // 4))
        maska[(PH - y1 - m + 24) // 4:(PH - y0 + m + 24) // 4, (x0 - m) // 4:(x1 + m) // 4] = 1
        cien = np.repeat(np.repeat(_rozmyj(maska, 14), 4, 0), 4, 1)[:PH, :PW]
        img *= (1 - 0.55 * cien)[..., None]
        rng = np.random.default_rng(7)
        img += rng.normal(0, 1.1 / 255, img.shape[:2])[..., None]
        ax.imshow(np.clip(img, 0, 1), extent=(0, PW, 0, PH), origin="upper", interpolation="none", zorder=0)

        # siatka kropek, wygaszana do brzegów
        kx, ky = np.meshgrid(np.arange(24, PW, 40), np.arange(20, PH, 40))
        d = np.hypot((kx / PW - 0.5) * 1.2, ky / PH - 0.5)
        al = np.clip(0.22 - 0.3 * d, 0, None)
        ax.scatter(kx.ravel(), ky.ravel(), s=2.2, c=[(1, 1, 1, a) for a in al.ravel()], lw=0, zorder=1)

        # poświaty (stałe)
        plamy = [
            (ax.imshow(_plama(GREEN), extent=(0, 1, 0, 1), interpolation="bilinear", alpha=0.30, zorder=1),
             (x0 + 60, y0 + 40), 760, (160, 60)),
            (ax.imshow(_plama(RED), extent=(0, 1, 0, 1), interpolation="bilinear", alpha=0.16, zorder=1),
             (x1 - 40, y1 + 20), 600, (-120, -40)),
            (ax.imshow(_plama("#4C8DFF"), extent=(0, 1, 0, 1), interpolation="bilinear", alpha=0.10, zorder=1),
             (PW / 2, y1 + 60), 820, (200, 0)),
        ]
        for im, (cx, cy), rr, (dx, dy) in plamy:
            im.set_extent((cx + dx / 2 - rr, cx + dx / 2 + rr, cy + dy / 2 - rr, cy + dy / 2 + rr))

        # szklana karta
        ax.add_patch(FancyBboxPatch((x0 - m, y0 - m), self.W_ + 2 * m, self.H_ + 2 * m,
                                    boxstyle=f"round,pad=0,rounding_size={R}", fc=(0.045, 0.055, 0.07, 0.80),
                                    ec=(1, 1, 1, 0.075), lw=1.4, zorder=2))
        # jasna krawędź u góry (odblask) i zielony akcent
        gx = np.linspace(x0 + R, x1 - R, 200)
        for k in range(len(gx) - 1):
            a = 0.16 * np.sin(np.pi * k / (len(gx) - 1)) ** 1.5
            ax.plot(gx[k:k + 2], [y1 + m - 0.7] * 2, color=(1, 1, 1, a), lw=1.2, zorder=3,
                    solid_capstyle="butt")
        # nagłówek nad kartą
        yh = (y1 + m + PH) / 2 + 2
        pill = ax.text(x0 - m, yh, f" {etykieta} ", fontsize=15, color=BG, fontfamily="Inter", fontweight="bold",
                       va="center", zorder=6,
                       bbox=dict(boxstyle="round,pad=0.42,rounding_size=0.8", fc=GREEN, ec="none"))
        self.fig.canvas.draw()
        bb = pill.get_window_extent()
        ax.text(bb.x1 + 18, yh, tytul, fontsize=30, color=FG, fontfamily=T.TITLE_FONT, va="center", zorder=6)
        sw, sg = 54, 10
        sx = x1 + m - kroki * sw - (kroki - 1) * sg
        for k in range(kroki):
            ax.add_patch(FancyBboxPatch((sx + k * (sw + sg), yh - 3), sw, 6,
                                        boxstyle="round,pad=0,rounding_size=3", fc=(1, 1, 1, 0.10), ec="none",
                                        zorder=6))
        # stopka: znak kanału
        ys = (y0 - m) / 2 + 1
        ax.add_patch(FancyBboxPatch((x0 - m, ys - 7), 14, 14, boxstyle="round,pad=0,rounding_size=3", fc=GREEN,
                                    ec="none", zorder=6))
        ax.text(x0 - m + 24, ys, MARKA, fontsize=16, color=(0.95, 0.95, 0.95, 0.85), fontfamily=T.TITLE_FONT,
                va="center", zorder=6)

        # wszystko powyżej jest stałe: renderujemy raz do jednego obrazu (szybki zapis klatek)
        self.fig.canvas.draw()
        stale = np.asarray(self.fig.canvas.buffer_rgba())[..., :3].copy()
        ax.cla()
        ax.set_xlim(0, PW)
        ax.set_ylim(0, PH)
        ax.axis("off")
        ax.imshow(stale, extent=(0, PW, 0, PH), origin="upper", interpolation="none", zorder=0)

        # elementy zmienne: treść, paski kroków, licznik
        self.im = ax.imshow(np.zeros((self.H_, self.W_, 4)), extent=(x0, x1, y0, y1), origin="upper",
                            interpolation="none", zorder=4)
        self.seg = []
        self.krok_txt = ax.text(sx - 16, yh, "", fontsize=15, color=GREY, ha="right", va="center", zorder=6,
                                fontfamily="Inter", fontweight="semibold")
        for k in range(kroki):
            p = FancyBboxPatch((sx + k * (sw + sg), yh - 3), 0, 6, boxstyle="round,pad=0,rounding_size=3",
                               fc=GREEN, ec="none", zorder=7)
            ax.add_patch(p)
            self.seg.append(p)
        self.postep(0.0, 0, 0.0)

    def postep(self, p: float, krok: int | None = None, w_kroku: float = 1.0) -> None:
        """krok: bieżący krok, w_kroku: jego postęp 0–1 (p: postęp całej animacji, tu nieużywany)."""
        k = 0 if krok is None else krok
        for i, pt in enumerate(self.seg):
            f = 1.0 if i < k else (w_kroku if i == k else 0.0)
            pt.set_width(54 * f)
            pt.set_visible(f > 0.01)
        self.krok_txt.set_text(f"KROK {k + 1} Z {self.kroki}")

    def wstaw(self, tresc) -> None:
        dpi = tresc.dpi
        tresc.set_dpi(self.DPI)
        tresc.patch.set_alpha(0.0)
        if not hasattr(tresc.canvas, "buffer_rgba"):
            FigureCanvasAgg(tresc)
        tresc.canvas.draw()
        self.im.set_data(np.asarray(tresc.canvas.buffer_rgba()))
        tresc.set_dpi(dpi)


def utworz(styl: str, nazwa: str, kroki: int = 3):
    """Oprawa w danym stylu; nazwa = nazwa strategii wielkimi literami."""
    if styl == "premium":
        return OprawaPremium(nazwa, kroki)
    return Oprawa(styl, f"{nazwa}  ·  ZASADY", kroki)


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.argv = sys.argv[:1]
    import zasady_animacja as Z
    out = Path("/tmp/oprawa")
    out.mkdir(exist_ok=True)
    for styl in STYLE + ("premium",):
        wszystkie = Z.plansze()
        for path, (fig, segs) in wszystkie.items():
            if path.parent.name != "SecondEntry":
                plt.close(fig)
                continue
            Z.przypisz(fig, segs)
            Z.pokaz_krok(fig, segs, 2)
            Z.odslon(segs[2], 1.0, *segs[2].seg.ax.get_xlim())
            if styl == "premium":
                o = OprawaPremium("SECOND ENTRY")
                o.postep(0.8, 2, 0.6)
            else:
                o = Oprawa(styl, "SECOND ENTRY  ·  ZASADY")
                o.postep(0.8, 2)
            o.wstaw(fig)
            o.fig.savefig(out / f"{styl}.png", facecolor=BG)
            print(out / f"{styl}.png")
