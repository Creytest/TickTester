"""Jak powstaje pas losowy w badaniu formacji świecowych (3 MP4 + PNG, 1920×1080, 30 kl./s).

Ilustracja metody z analizy/event_study_rsi.py (null_band, band_test), której używa
analizy/event_study_candles.py. Świece są ilustracyjne (losowy spacer), nie z rynku.

Lewa połowa: świece i miejsca losowych wejść. Prawa: zmiana ceny od wejścia przez 20 świec.
    a) pas_a_losowe_wejscie — jedno losowe wejście krok po kroku (wzrost zielony, spadek
       czerwony), potem jeszcze trzy wejścia,
    b) pas_b_srednia        — dużo wejść naraz (tyle, ile było formacji), z nich jedna biała
       średnia; oś przybliża się do skali średniej,
    c) pas_c_pas            — losowanie powtarzane wiele razy: kolejne średnie zbierają się
       w pas, w którym mieści się 95% losowych średnich (dla całej ścieżki, jak w badaniu).

Użycie:
    python narzedzia/plansze_objasniajace/formacje_pas_animacja.py
    python narzedzia/plansze_objasniajace/formacje_pas_animacja.py --tylko b
Opcje: --wejscia (wejść w jednym losowaniu, domyślnie 60), --trzymaj (stopklatka na końcu,
       domyślnie 2,0 s), --png (tylko PNG ostatnich klatek), --wyjscie (inny folder).
Wyniki (poza gitem): nagrania/FormacjeSwiecowe/pas/pas_a_losowe_wejscie.mp4/.png,
    pas_b_srednia.mp4/.png, pas_c_pas.mp4/.png.
Ponowne uruchomienie nadpisuje pliki pod tymi samymi nazwami (montaż w DaVinci się nie rozjedzie).
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from narzedzia import plansze as P  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.collections import LineCollection, PolyCollection  # noqa: E402

for _f in (Path(__file__).resolve().parent / "fonts").glob("*.[ot]tf"):
    font_manager.fontManager.addfont(str(_f))

from narzedzia.odcinki import folder_badania  # noqa: E402

FPS = 30
YUV_BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
HORIZON = 20
N_SWIEC = 220          # świece na lewym wykresie
N_SIM = 10_000         # losowań do pasa (jak N_SIM w badaniu)
N_POKAZ = 400          # tyle średnich rysujemy w części c
BAND = 0.95
DIM = "#2A2E35"
SEED = 124          # ziarno z bocznym rynkiem (średnia ścieżka ≈ 0), żeby pas nie uciekał w dół


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def lin(t: float, a: float, b: float) -> float:
    return min(max((t - a) / (b - a), 0.0), 1.0)


def swiece(rng) -> np.ndarray:
    """Świece OHLC z losowego spaceru (ok. 0,3% na świecę, jak złoto 1h)."""
    n = N_SWIEC + HORIZON
    ret = rng.normal(0, 0.003, n)
    c = 2000 * np.exp(np.cumsum(ret))
    o = np.r_[2000, c[:-1]]
    h = np.maximum(o, c) * (1 + np.abs(rng.normal(0, 0.0012, n)))
    l = np.minimum(o, c) * (1 - np.abs(rng.normal(0, 0.0012, n)))
    return np.c_[o, h, l, c]


class Scena:
    def __init__(self, ohlc: np.ndarray, n_wejsc: int, rng):
        self.ohlc = ohlc
        self.n = n_wejsc
        c = ohlc[:, 3]
        # Ścieżki z każdej świecy, z której widać 20 kolejnych: zmiana ceny w % od zamknięcia.
        idx = np.arange(N_SWIEC)
        self.paths = (c[idx[:, None] + np.arange(HORIZON + 1)] / c[idx, None] - 1) * 100
        self.pierwsze = [62, 141, 27, 180]                 # wejścia z części a
        self.wejscia_b = rng.choice(N_SWIEC, size=n_wejsc, replace=False)
        sims_idx = rng.integers(0, N_SWIEC, size=(N_SIM, n_wejsc))
        self.sims_idx = sims_idx
        self.sims = self.paths[sims_idx].mean(axis=1)      # [N_SIM, HORIZON+1]
        self.sims_idx[0] = self.wejscia_b                  # 1. losowanie = to z części b
        self.sims[0] = self.paths[self.wejscia_b].mean(axis=0)
        mu = self.sims.mean(axis=0)
        sd = self.sims.std(axis=0, ddof=1)
        sd_ok = np.where(sd > 0, sd, np.nan)
        z = np.nanmax(np.abs((self.sims - mu) / sd_ok), axis=1)
        crit = float(np.quantile(z, BAND))
        self.dol, self.gora = mu - crit * sd, mu + crit * sd
        self.dol[0] = self.gora[0] = 0.0
        wide = np.abs(self.paths[self.pierwsze + list(self.wejscia_b)]).max()
        self.y_szeroko = np.ceil(wide * 1.15 * 2) / 2
        self.y_blisko = np.ceil(max(np.abs(self.dol).max(), np.abs(self.gora).max()) * 1.5 * 10) / 10

        fig = plt.figure(figsize=P.SIZE, dpi=P.DPI, facecolor=P.BLACK)
        self.fig = fig
        self.head, self.body = P._heading_font(), P._body_font()
        self.tytul = fig.text(0.04, 0.92, "", ha="left", va="center", color=P.WHITE,
                              fontsize=46, fontfamily=self.head, fontweight=P._heading_weight())
        self.podpis = fig.text(0.04, 0.855, "", ha="left", va="center", color=P.GRAY,
                               fontsize=22, fontfamily=self.body)

        # Lewy wykres: świece.
        ax = fig.add_axes([0.04, 0.10, 0.50, 0.70], facecolor=P.BLACK)
        self.ax_c = ax
        o, h, l, cl = ohlc[:N_SWIEC + HORIZON].T
        x = np.arange(len(o))
        self.kolory = np.where(cl >= o, P.GREEN, P.RED)
        self.knoty = LineCollection([[(i, l[i]), (i, h[i])] for i in x], colors=self.kolory, linewidths=1.1)
        ax.add_collection(self.knoty)
        w = 0.32
        self.korpusy = PolyCollection(
            [[(i - w, o[i]), (i + w, o[i]), (i + w, cl[i]), (i - w, cl[i])] for i in x],
            facecolors=self.kolory, edgecolors=self.kolory, linewidths=0.6)
        ax.add_collection(self.korpusy)
        ax.set_xlim(-2, N_SWIEC + HORIZON + 1)
        ax.set_ylim(l.min() * 0.997, h.max() * 1.003)
        ax.axis("off")
        self.ramka = ax.axvspan(0, 0, color=P.YELLOW, alpha=0.0, lw=0)
        self.znacznik, = ax.plot([], [], "o", color=P.YELLOW, ms=12, zorder=5)
        self.znaczniki = ax.scatter([], [], s=40, color=P.YELLOW, zorder=5)

        # Prawy wykres: ścieżki.
        ax2 = fig.add_axes([0.62, 0.14, 0.35, 0.64], facecolor=P.BLACK)
        self.ax_p = ax2
        for s in ("top", "right"):
            ax2.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax2.spines[s].set_color(DIM)
        ax2.tick_params(colors=P.GRAY, labelsize=16, length=0, pad=8)
        for lab in ax2.get_xticklabels() + ax2.get_yticklabels():
            lab.set_fontfamily(self.body)
        ax2.set_xlim(0, HORIZON + 0.3)
        ax2.set_xticks([0, 5, 10, 15, 20])
        ax2.set_xlabel("świece po wejściu", color=P.GRAY, fontsize=18, fontfamily=self.body, labelpad=10)
        ax2.axhline(0, color=DIM, lw=1.2)
        self.tlo = LineCollection([], colors=P.GRAY, linewidths=1.2)
        ax2.add_collection(self.tlo)
        self.krok = LineCollection([], linewidths=4)
        ax2.add_collection(self.krok)
        self.kropki = ax2.scatter([], [], s=70, zorder=6)
        self.pas = None
        self.krawedzie = [ax2.plot([], [], color=P.WHITE, lw=2.2, zorder=7)[0] for _ in range(2)]
        self.srednia, = ax2.plot([], [], color=P.WHITE, lw=4, zorder=8)
        self.licznik = fig.text(0.97, 0.835, "", ha="right", va="center", color=P.WHITE,
                                fontsize=30, fontfamily=self.head, fontweight=P._heading_weight())
        self.pas_txt = ax2.text(HORIZON, 0, "", ha="right", va="bottom", color=P.WHITE,
                                fontsize=20, fontfamily=self.body, zorder=9)
        self.os_y(self.y_szeroko)

    # --- pomocnicze ---
    def os_y(self, lim: float) -> None:
        self.ax_p.set_ylim(-lim, lim)
        krok = 0.5 if lim > 1.5 else (0.2 if lim > 0.6 else 0.1)
        t = np.arange(-np.floor(lim / krok) * krok, lim + 1e-9, krok)
        self.ax_p.set_yticks(t)
        self.ax_p.set_yticklabels([f"{v:+.1f}%".replace(".", ",").replace("+0,0", "0") for v in t],
                                  fontfamily=self.body)

    def przyciemnij(self, alfa: float) -> None:
        """Świece poza ramką wejścia gasną (alfa 1 = wszystkie jasne)."""
        self.korpusy.set_alpha(alfa)
        self.knoty.set_alpha(alfa)

    def ramka_wejscia(self, i: int | None, k: float) -> None:
        if i is None:
            self.ramka.set_alpha(0)
            self.znacznik.set_data([], [])
            return
        self.ramka.set_x(i + 0.5)
        self.ramka.set_width(max(k, 0.001))
        self.ramka.set_alpha(0.16)
        self.znacznik.set_data([i], [self.ohlc[i, 3]])

    def sciezka_krokowa(self, i: int, k: float) -> None:
        """k kroków ścieżki wejścia i: każdy odcinek zielony (wzrost) albo czerwony (spadek)."""
        p = self.paths[i]
        n = int(np.floor(k))
        segs, cols = [], []
        for j in range(min(n, HORIZON)):
            segs.append([(j, p[j]), (j + 1, p[j + 1])])
            cols.append(P.GREEN if p[j + 1] >= p[j] else P.RED)
        frac = k - n
        if n < HORIZON and frac > 0:
            y = p[n] + (p[n + 1] - p[n]) * frac
            segs.append([(n, p[n]), (n + frac, y)])
            cols.append(P.GREEN if p[n + 1] >= p[n] else P.RED)
        self.krok.set_segments(segs)
        self.krok.set_color(cols)
        pts = [(j, p[j]) for j in range(1, min(n, HORIZON) + 1)]
        self.kropki.set_offsets(pts if pts else np.empty((0, 2)))
        self.kropki.set_color([cols[j - 1] for j in range(1, len(pts) + 1)])

    def tlo_linie(self, paths: list, alfa: float, lw: float = 1.2) -> None:
        x = np.arange(HORIZON + 1)
        self.tlo.set_segments([np.c_[x, p] for p in paths])
        self.tlo.set_alpha(alfa)
        self.tlo.set_linewidth(lw)

    def zeruj(self) -> None:
        self.krok.set_segments([])
        self.kropki.set_offsets(np.empty((0, 2)))
        self.srednia.set_data([], [])
        self.znaczniki.set_offsets(np.empty((0, 2)))
        for e in self.krawedzie:
            e.set_data([], [])
        if self.pas is not None:
            self.pas.remove()
            self.pas = None
        self.pas_txt.set_text("")
        self.licznik.set_text("")
        self.ramka_wejscia(None, 0)

    def punkty_wejsc(self, idx, alfa=1.0) -> None:
        idx = np.asarray(idx)
        self.znaczniki.set_offsets(np.c_[idx, self.ohlc[idx, 3]] if len(idx) else np.empty((0, 2)))
        self.znaczniki.set_alpha(alfa)

    # --- części ---
    def czesc_a(self, t: float) -> float:
        """Jedno wejście krok po kroku (0,25 s na świecę), potem trzy szybkie. Zwraca czas trwania."""
        self.zeruj()
        self.tytul.set_text("LOSOWE WEJŚCIE")
        self.podpis.set_text("co dzieje się z ceną przez 20 kolejnych świec")
        self.os_y(self.y_szeroko)
        start, krok, szybko = 0.6, 0.25, 0.9
        t1 = start + HORIZON * krok + 0.6
        if t < start:
            self.przyciemnij(1.0)
            self.tlo_linie([], 1)
            self.ramka_wejscia(self.pierwsze[0], 0)
            return t1 + 3 * szybko
        if t < t1:
            k = min((t - start) / krok, HORIZON)
            self.przyciemnij(1.0 - 0.5 * ease(lin(t, start, start + 0.4)))
            self.ramka_wejscia(self.pierwsze[0], k)
            self.sciezka_krokowa(self.pierwsze[0], k)
            self.tlo_linie([], 1)
            return t1 + 3 * szybko
        j = min(int((t - t1) // szybko), 2)
        k = min((t - t1 - j * szybko) / (szybko * 0.7) * HORIZON, HORIZON)
        self.przyciemnij(0.5)
        self.tlo_linie([self.paths[i] for i in self.pierwsze[:j + 1]], 0.55, 1.6)
        self.ramka_wejscia(self.pierwsze[j + 1], k)
        self.sciezka_krokowa(self.pierwsze[j + 1], k)
        return t1 + 3 * szybko

    def czesc_b(self, t: float) -> float:
        """Wejść przybywa (tyle, ile formacji), potem biała średnia i przybliżenie osi."""
        self.zeruj()
        self.tytul.set_text(f"{self.n} LOSOWYCH WEJŚĆ")
        self.podpis.set_text("tyle samo, ile było formacji")
        t_wejscia, t_sr, t_zoom, koniec = 4.0, 5.2, 6.8, 7.0
        poprzednie = [self.paths[i] for i in self.pierwsze]
        if t < t_wejscia:
            m = int(round(self.n * lin(t, 0.3, t_wejscia) ** 1.6))
        else:
            m = self.n
        idx = self.wejscia_b[:m]
        self.przyciemnij(0.5)
        self.punkty_wejsc(idx)
        alfa_tla = 0.55 if m < 8 else max(0.22, 0.55 - 0.33 * lin(m, 8, self.n))
        self.tlo_linie(poprzednie * (m == 0) + [self.paths[i] for i in idx], alfa_tla)
        self.licznik.set_text(f"wejścia: {max(m, 0)}" if m else "")
        self.os_y(self.y_szeroko)
        if t >= t_wejscia:
            mean = self.paths[self.wejscia_b].mean(axis=0)
            k = HORIZON * ease(lin(t, t_wejscia, t_sr))
            xs = np.linspace(0, k, max(2, int(k * 6)))
            self.srednia.set_data(xs, np.interp(xs, np.arange(HORIZON + 1), mean))
            z = ease(lin(t, t_sr, t_zoom))
            self.os_y(self.y_szeroko + (self.y_blisko - self.y_szeroko) * z)
            self.tlo_linie([self.paths[i] for i in idx], alfa_tla * (1 - 0.7 * z))
            self.licznik.set_text("średnia z " + f"{self.n} wejść")
        return koniec

    def czesc_c(self, t: float) -> float:
        """Kolejne losowania: każda średnia zostaje szarą linią, aż powstaje pas."""
        self.zeruj()
        self.tytul.set_text("LOSUJĘ JESZCZE RAZ")
        self.podpis.set_text(f"za każdym razem {self.n} wejść i ich średnia")
        self.os_y(self.y_blisko)
        self.przyciemnij(0.5)
        wolno, t_szybko, t_pas, koniec = 5, 3.2, 7.4, 9.0
        if t < t_szybko:
            m = 1 + min(int(t / (t_szybko / wolno)), wolno - 1)
            faza = (t % (t_szybko / wolno)) / (t_szybko / wolno)
        else:
            m = wolno + int((N_POKAZ - wolno) * lin(t, t_szybko, t_pas - 0.6) ** 1.8)
            faza = 1.0
        pokaz = min(m, N_POKAZ)
        self.punkty_wejsc(self.sims_idx[pokaz - 1], 1.0 if t < t_szybko else 0.5)
        self.tlo_linie(list(self.sims[:pokaz - 1]), 0.5 if pokaz < 30 else max(0.12, 0.5 - 0.38 * lin(pokaz, 30, N_POKAZ)),
                       1.6 if pokaz < 30 else 1.0)
        xs = np.linspace(0, HORIZON * ease(min(faza * 1.6, 1.0)), 40)
        self.srednia.set_data(xs, np.interp(xs, np.arange(HORIZON + 1), self.sims[pokaz - 1]))
        if t < t_szybko:
            licz = m
        else:
            licz = int(round(wolno + (N_SIM - wolno) * lin(t, t_szybko, t_pas - 0.6) ** 2.2))
        self.licznik.set_text(f"losowania: {licz:,}".replace(",", " "))
        if t >= t_pas - 0.6:
            a = ease(lin(t, t_pas - 0.6, t_pas + 0.4))
            x = np.arange(HORIZON + 1)
            self.pas = self.ax_p.fill_between(x, self.dol, self.gora, color=P.GRAY, alpha=0.35 * a, lw=0, zorder=6)
            for e, y in zip(self.krawedzie, (self.dol, self.gora)):
                e.set_data(x, y)
                e.set_alpha(a)
            self.srednia.set_alpha(1 - a)
            self.tlo.set_alpha(self.tlo.get_alpha() * (1 - 0.6 * a))
            self.pas_txt.set_position((HORIZON, self.gora.max() + 0.06 * self.y_blisko))
            self.pas_txt.set_text("pas: 95% losowych średnich")
            self.pas_txt.set_alpha(ease(lin(t, t_pas, t_pas + 0.5)))
            self.tytul.set_text("PAS LOSOWY")
            self.podpis.set_text("tu ląduje średnia, gdy wejścia są przypadkowe")
        else:
            self.srednia.set_alpha(1)
        return koniec


FFMPEG = "ffmpeg"


def ffmpeg_ok() -> bool:
    global FFMPEG
    try:
        import imageio_ffmpeg
        FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
        return True
    except ImportError:
        return shutil.which("ffmpeg") is not None


CZESCI = {"a": ("pas_a_losowe_wejscie", "czesc_a"),
          "b": ("pas_b_srednia", "czesc_b"),
          "c": ("pas_c_pas", "czesc_c")}


def zapisz(sc: Scena, czesc: str, out: Path, trzymaj: float, video: bool) -> None:
    name, metoda = CZESCI[czesc]
    rysuj = getattr(sc, metoda)
    dlugosc = rysuj(0.0)
    path = out / name
    if video:
        matplotlib.rcParams["animation.ffmpeg_path"] = FFMPEG
        writer = FFMpegWriter(fps=FPS, codec="libx264", bitrate=12000, extra_args=YUV_BT709)
        with writer.saving(sc.fig, str(path.with_suffix(".mp4")), dpi=P.DPI):
            for f in range(int(round((dlugosc + trzymaj) * FPS))):
                rysuj(min(f / FPS, dlugosc))
                writer.grab_frame(facecolor=P.BLACK)
        print(f"  {path.with_suffix('.mp4')}")
    rysuj(dlugosc)
    sc.fig.savefig(path.with_suffix(".png"), dpi=P.DPI, facecolor=P.BLACK)
    print(f"  {path.with_suffix('.png')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--wejscia", type=int, default=60)
    ap.add_argument("--trzymaj", type=float, default=2.0)
    ap.add_argument("--tylko", choices=sorted(CZESCI), nargs="+")
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--wyjscie", type=Path, help="inny folder wyników (np. do podglądu)")
    args = ap.parse_args()
    video = not args.png
    if video and not ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")
    out = args.wyjscie or folder_badania("FormacjeSwiecowe", "pas")
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    with plt.style.context("default"):
        sc = Scena(swiece(rng), args.wejscia, rng)
        for cz in args.tylko or sorted(CZESCI):
            zapisz(sc, cz, out, args.trzymaj, video)
        plt.close(sc.fig)


if __name__ == "__main__":
    main()
