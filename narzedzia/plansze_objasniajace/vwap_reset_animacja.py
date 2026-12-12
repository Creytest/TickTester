"""Animacja „VWAP resetuje się co sesję” do strategii EMA 9 × VWAP (odcinek TikTok).

Pokazuje to, co liczy strategies/tiktok/EMA9_VWAP.py przy VWAP_ANCHOR = "session":
VWAP = średnia hlc3 ważona wolumenem od początku sesji (doba w czasie danych = od 17:00 w Nowym Jorku).
Na pierwszej świecy nowej sesji VWAP startuje od nowa (= hlc3 tej świecy), linia jest przerwana jak w TV.
EMA 9 liczy się ciągle, bez resetu.

Świece są ilustracyjne (nie dane rynkowe), ale EMA 9 i VWAP są liczone z nich tym samym wzorem co w strategii
(vwap() i ema() z EMA9_VWAP.py / CloudMA_EMA30_74.py).

Wyjście (nowe pliki obok planszy, nic nie jest kasowane ani przenoszone):
    nagrania/TikTok/EMA9_VWAP/vwap_reset.mp4  — 1920×1080, 30 kl./s, BT.709
    nagrania/TikTok/EMA9_VWAP/vwap_reset.png  — ostatnia klatka
Użycie:
    python narzedzia/plansze_objasniajace/vwap_reset_animacja.py [folder_wyjściowy] [--png]
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import shutil
import sys
from math import cos, sin
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jezyk  # noqa: E402  (--lang en: napisy po angielsku, zapis do nagrania/TikTok_ENG/)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
from tiktok_plansze import BG, FG, GREEN, RED, GREY, DIM, YELLOW, TITLE_FONT  # noqa: E402
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.collections import LineCollection, PatchCollection  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from strategies.tiktok.EMA9_VWAP import vwap  # noqa: E402
from strategies.tiktok.CloudMA_EMA30_74 import ema  # noqa: E402

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
TYLKO_PNG = "--png" in sys.argv
OUT = Path(ARGS[0]) if ARGS else jezyk.sciezka(ROOT / "nagrania" / "TikTok" / "EMA9_VWAP")
NAZWA = "vwap_reset"
FPS = 30
YUV_BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]

N_SES = 26                       # świec na sesję
T_START = 0.4                    # s przed pierwszą świecą
T_SWIECA = 0.095                 # s na świecę (stałe tempo)
T_RESET = 0.55                   # pauza na resecie (puls + napis)
T_KONIEC = 1.6                   # zatrzymanie na końcu


# ============================================================
# DANE ILUSTRACYJNE
# ============================================================

def sciezka(knots, n, noise):
    out = []
    for i in range(n):
        for (a, va), (b, vb) in zip(knots, knots[1:]):
            if a <= i <= b:
                v = va + (vb - va) * (i - a) / (b - a)
                break
        else:
            v = knots[-1][1]
        out.append(v + noise * sin(i * 2.3) * cos(i * 0.7))
    return out


def dane() -> pd.DataFrame:
    """3 sesje: mocny wzrost (VWAP zostaje w tyle), spadek, odbicie. Sesje łączą się bez luk."""
    n = 3 * N_SES
    knots = [(0, 100), (4, 100.6), (12, 104.5), (18, 107.5), (25, 109.5),      # sesja 1: w górę
             (26, 109.6), (30, 108.8), (38, 104.5), (44, 102.8), (51, 101.8),   # sesja 2: w dół
             (52, 101.9), (57, 102.2), (64, 105.2), (70, 105.8), (77, 107.4)]   # sesja 3: w górę
    cl = sciezka(knots, n, 0.45)
    rows, prev = [], 99.8
    for i, c in enumerate(cl):
        o = prev
        w1 = 0.32 * (0.6 + 0.5 * abs(sin(i * 1.7)))
        w2 = 0.32 * (0.6 + 0.5 * abs(cos(i * 1.3)))
        k = i % N_SES
        vol = 900 + 700 * np.exp(-k / 4) + 300 * abs(sin(i * 0.9))   # większy wolumen na otwarciu
        rows.append((o, max(o, c) + w1, min(o, c) - w2, c, vol))
        prev = c
    # Sesja = doba w czasie danych: każda zaczyna się o 00:00 (= 17:00 NY), świece 30 min.
    idx = []
    for s in range(3):
        start = pd.Timestamp("2024-03-05") + pd.Timedelta(days=s)
        idx += list(pd.date_range(start, periods=N_SES, freq="30min"))
    return pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume"], index=pd.DatetimeIndex(idx))


# ============================================================
# SCENA
# ============================================================

def czasy():
    """Czas pojawienia się każdej świecy (pauza po każdym resecie)."""
    t, out = T_START, []
    for i in range(3 * N_SES):
        if i and i % N_SES == 0:
            t += T_RESET
        out.append(t)
        t += T_SWIECA
    return np.array(out), t + T_KONIEC


def main() -> None:
    df = dane()
    n = len(df)
    # EMA 9 jest ciągła (bez resetu): rozgrzewka z 9 świec poprzedniej sesji, niewidocznych na kadrze.
    rozgrzewka = pd.Series(np.linspace(99.3, 99.8, 9))
    e9 = ema(pd.concat([rozgrzewka, df["close"]], ignore_index=True), 9).to_numpy()[9:]
    vw = vwap(df, "session").to_numpy()
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    t_sw, T = czasy()
    resety = [N_SES, 2 * N_SES]

    fig = plt.figure(figsize=(19.2, 10.8), dpi=100, facecolor=BG)
    ax = fig.add_axes([0.04, 0.08, 0.86, 0.74], facecolor=BG)
    lo, hi = l.min(), h.max()
    r = hi - lo
    ax.set_xlim(-1.5, n + 0.5)
    ax.set_ylim(lo - r * 0.08, hi + r * 0.10)
    ax.axis("off")
    fig.text(0.04, 0.90, "VWAP RESETUJE SIĘ CO SESJĘ", color=FG, fontsize=64, fontfamily=TITLE_FONT, va="center")

    # Granice sesji (pojawiają się na resecie).
    granice = []
    for j in resety:
        ln = ax.axvline(j - 0.5, color=GREY, lw=2.2, ls=(0, (6, 5)), alpha=0, zorder=1)
        tx = ax.text(j - 0.5, hi + r * 0.075, "nowa sesja · 17:00 NY", color=GREY, fontsize=22,
                     ha="center", va="center", alpha=0, zorder=6,
                     bbox=dict(boxstyle="round,pad=0.35", fc=BG, ec="none"))
        granice.append((ln, tx))
    sesja_tx = [ax.text(s * N_SES + (N_SES - 1) / 2, lo - r * 0.05, f"SESJA {s + 1}", color=DIM, fontsize=24,
                        fontfamily=TITLE_FONT, ha="center", va="center", alpha=0) for s in range(3)]

    # Świece: knot + korpus, widoczność przez alpha.
    knoty, korpusy = [], []
    for i in range(n):
        col = GREEN if c[i] >= o[i] else RED
        knoty.append(ax.plot([i, i], [l[i], h[i]], color=col, lw=2.0, solid_capstyle="round", zorder=3, alpha=0)[0])
        b0, b1 = min(o[i], c[i]), max(o[i], c[i])
        p = Rectangle((i - 0.32, b0), 0.64, max(b1 - b0, r * 0.004), fc=col, ec=col, lw=1.5, zorder=4, alpha=0)
        ax.add_patch(p)
        korpusy.append(p)

    ema_ln, = ax.plot([], [], color=FG, lw=3.2, zorder=5, solid_capstyle="round")
    vw_ln = [ax.plot([], [], color=YELLOW, lw=3.6, zorder=5, solid_capstyle="round")[0] for _ in range(3)]
    ema_tx = ax.text(0, 0, "EMA 9", color=FG, fontsize=24, fontweight="bold", va="center", alpha=0)
    vw_tx = ax.text(0, 0, "VWAP", color=YELLOW, fontsize=24, fontweight="bold", va="center", alpha=0)
    # Puls na starcie VWAP w nowej sesji + ślad przeskoku (stary VWAP → nowy).
    puls = [ax.plot([], [], "o", ms=14, color=YELLOW, mec=BG, mew=2, zorder=7)[0] for _ in resety]
    ring = [ax.plot([], [], "o", ms=14, mfc="none", mec=YELLOW, mew=3, zorder=7)[0] for _ in resety]
    skok = [ax.plot([], [], color=YELLOW, lw=2.4, ls=(0, (2, 4)), zorder=6, alpha=0)[0] for _ in resety]

    def ile(t: float) -> float:
        """Liczba widocznych świec (ułamek = właśnie się pojawia)."""
        k = int(np.searchsorted(t_sw, t, side="right"))
        if k == 0:
            return 0.0
        frac = min((t - t_sw[k - 1]) / T_SWIECA, 1.0)
        return k - 1 + frac

    def klatka(t: float) -> None:
        v = ile(t)
        k = int(np.ceil(v)) if v > 0 else 0
        for i in range(n):
            a = 1.0 if i < int(v) else (v - int(v) if i == int(v) else 0.0)
            knoty[i].set_alpha(a)
            korpusy[i].set_alpha(a)
        if k:
            xs = np.arange(k)
            ema_ln.set_data(xs, e9[:k])
            for s in range(3):
                a, b = s * N_SES, min((s + 1) * N_SES, k)
                vw_ln[s].set_data(np.arange(a, b), vw[a:b]) if b > a else vw_ln[s].set_data([], [])
            last = k - 1
            ema_tx.set_position((last + 0.9, e9[last]))
            vw_tx.set_position((last + 0.9, vw[last]))
            gap = abs(e9[last] - vw[last])
            if gap < r * 0.05:                 # podpisy się nie nakładają
                d = (r * 0.05 - gap) / 2 * (1 if e9[last] >= vw[last] else -1)
                ema_tx.set_y(e9[last] + d)
                vw_tx.set_y(vw[last] - d)
            ema_tx.set_alpha(1)
            vw_tx.set_alpha(1)
        for s in range(3):
            sesja_tx[s].set_alpha(min(max((v - s * N_SES) / 3, 0), 1) * 0.9)
        for m, j in enumerate(resety):
            tj = t_sw[j]
            u = (t - (tj - T_RESET)) / 0.25          # granica pojawia się na początku pauzy
            a = min(max(u, 0), 1)
            granice[m][0].set_alpha(a * 0.8)
            granice[m][1].set_alpha(a)
            if t >= tj:
                puls[m].set_data([j], [vw[j]])
                g = (t - tj) / 0.7
                if g < 1:
                    ring[m].set_data([j], [vw[j]])
                    ring[m].set_markersize(14 + 46 * g)
                    ring[m].set_alpha(1 - g)
                else:
                    ring[m].set_data([], [])
                skok[m].set_data([j - 1, j], [vw[j - 1], vw[j]])
                skok[m].set_alpha(min((t - tj) / 0.2, 1) * 0.8)

    klatki = int(round(T * FPS))
    OUT.mkdir(parents=True, exist_ok=True)
    mp4, png = OUT / f"{NAZWA}.mp4", OUT / f"{NAZWA}.png"
    if not TYLKO_PNG:
        ff = shutil.which("ffmpeg")
        if not ff:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        plt.rcParams["animation.ffmpeg_path"] = ff
        writer = FFMpegWriter(fps=FPS, codec="libx264", bitrate=12000, extra_args=YUV_BT709)
        with writer.saving(fig, str(mp4), dpi=100):
            for f in range(klatki):
                klatka(f / FPS)
                writer.grab_frame(facecolor=BG)
        print("ok", mp4, f"({klatki / FPS:.1f} s)")
    klatka(T)
    fig.savefig(png, facecolor=BG)
    print("ok", png)


if __name__ == "__main__":
    main()
