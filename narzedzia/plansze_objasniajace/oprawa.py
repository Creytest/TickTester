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
STYLE = ("karta", "terminal", "swiatlo")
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

    def postep(self, p: float, krok: int | None = None) -> None:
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


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.argv = sys.argv[:1]
    import zasady_animacja as Z
    out = Path("/tmp/oprawa")
    out.mkdir(exist_ok=True)
    for styl in STYLE:
        wszystkie = Z.plansze()
        for path, (fig, segs) in wszystkie.items():
            if path.parent.name != "SecondEntry":
                plt.close(fig)
                continue
            Z.przypisz(fig, segs)
            Z.pokaz_krok(fig, segs, 2)
            Z.odslon(segs[2], 1.0, *segs[2].seg.ax.get_xlim())
            o = Oprawa(styl, "SECOND ENTRY  ·  ZASADY")
            o.postep(0.8, 2)
            o.wstaw(fig)
            o.fig.savefig(out / f"{styl}.png", facecolor=BG)
            print(out / f"{styl}.png")
