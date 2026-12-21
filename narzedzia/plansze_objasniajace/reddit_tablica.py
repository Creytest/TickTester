"""Tablica 10 strategii z Reddita — kafelki zapalają się po każdym werdykcie (MP4 + PNG, 1920×1080, 30 kl./s).

Po każdej strategii w odcinku wraca ta sama tablica: 10 kafelków (2 × 5), już ocenione mają kolor,
kolejny zapala się na oczach widza (X/N na plusie i mediana Profit Factor odliczają się od zera).
Ostatnia klatka kroku 10 to tablica końcowa — zastępuje tabelę na końcu odcinka.

Kolor kafelka = gorszy z dwóch kolorów z plansz wyników (narzedzia/plansze.py):
    X/N kombinacji na plusie  — < 50% czerwony, 50–80% żółty, ≥ 80% zielony (profitable_color),
    mediana Profit Factor     — < 1 czerwony, 1–1,2 żółty, ≥ 1,2 zielony (profit_factor_color).
Ręczna zmiana: --kolor RSI_90=zolty (zielony/zolty/czerwony).

Użycie:
    python narzedzia/plansze_objasniajace/reddit_tablica.py              # wszystkie kroki 00–10
    python narzedzia/plansze_objasniajace/reddit_tablica.py --krok 3 4   # tylko wybrane kroki
    python narzedzia/plansze_objasniajace/reddit_tablica.py --testowe    # bez wyników, napis DANE TESTOWE
Opcje: --sekundy (czas zapalania kafelka, domyślnie 1,5), --trzymaj (stopklatka, domyślnie 1,5),
       --png (tylko PNG), --kolor STRATEGIA=kolor.
Wyniki (poza gitem, jak wyniki*/): nagrania/Reddit/wyniki_tablica/
    00_start.png                    — pusta tablica (same nazwy),
    01_RSI_90.mp4 + 01_RSI_90.png   — krok 1: zapala się RSI 90%, PNG = ostatnia klatka,
    …
    10_IBS_GoldFutures.mp4 + .png   — krok 10 = tablica końcowa.
Ponowne uruchomienie nadpisuje pliki pod tymi samymi nazwami (montaż w DaVinci się nie rozjedzie).
Dane: najnowsze podsumowanie_<Strategia>_*.csv z nagrania/Reddit/<Strategia>/wyniki/
(IBS Mean Reversion: wyniki_dzienne/ z test_dzienny.py), z MIN_TRADES strategii.
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import argparse
import importlib
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from narzedzia import plansze as P  # noqa: E402  (ładuje też fonty i kolory)
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

for _f in (Path(__file__).resolve().parent / "fonts").glob("*.[ot]tf"):
    font_manager.fontManager.addfont(str(_f))

from narzedzia.odcinki import folder_badania, folder_strategii  # noqa: E402

FPS = 30
YUV_BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
TILE_BG = "#15181D"      # kafelek: odrobinę jaśniejszy od tła
DIM = "#3A3F47"          # ramka i tekst kafelka jeszcze nieocenionego

# Kolejność jak w układzie odcinka (uklad_odcinka.md v3): blok A, blok B, finał.
# (strategia, nazwa na kafelku, obietnica autora — jedna krótka linijka)
STRATEGIE = [
    ("RSI_90", "RSI 90%", "obiecane: 90% Win Rate"),
    ("SecondEntry", "Second Entry", "obiecane: 75% Win Rate"),
    ("IBS_MeanReversion", "IBS Mean Reversion", "autor: PF 2,02 na SPY"),
    ("Renko_EMA9_20", "Renko EMA 9/20", "obiecane: 70–80% Win Rate"),
    ("EMA9_19_Scalping", "EMA 9/19 Scalping", "„działa na wszystkim”"),
    ("MOC_MOO", "MOC to MOO", "„codziennie, każdego dnia”"),
    ("EMA_SMA_Pullback", "EMA/SMA Pullback", "„działa całkiem dobrze”"),
    ("Gold_ThuFri", "Gold Thu–Fri", "„test na 20 latach”"),
    ("ATH_ATR", "New ATH + ATR", "„kupuj nowe szczyty”"),
    ("IBS_GoldFutures", "IBS gold", "110R w 19 miesięcy"),
]
# Strategie liczone test_dzienny.py (świece dzienne) — wyniki w innym folderze.
FOLDER_WYNIKOW = {"IBS_MeanReversion": "wyniki_dzienne"}

KOLORY = {"zielony": P.GREEN, "zolty": P.YELLOW, "żółty": P.YELLOW, "czerwony": P.RED}
RANGA = {P.RED: 0, P.YELLOW: 1, P.GREEN: 2}


@dataclass
class Wynik:
    profitable: int
    total: int
    pf: float          # mediana Profit Factor
    kolor: str         # kolor kafelka


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ============================================================
# DANE
# ============================================================

def _min_trades(strategy: str):
    path = ROOT / "strategies" / "reddit" / f"{strategy}.py"
    if not path.exists():
        return None
    module = importlib.import_module(f"strategies.reddit.{strategy}")
    return getattr(module, "MIN_TRADES", None)


def _podsumowanie(strategy: str) -> Path | None:
    base = folder_strategii(strategy)
    first = FOLDER_WYNIKOW.get(strategy, "wyniki")
    for name in dict.fromkeys([first, "wyniki", "wyniki_dzienne"]):
        files = sorted((base / name).glob(f"podsumowanie_{strategy}_*.csv"), key=lambda p: p.stat().st_mtime)
        if files:
            return files[-1]
    return None


def wynik(data: pd.DataFrame, min_trades=None) -> Wynik:
    data = data[data["status"] == "OK"] if "status" in data.columns else data
    counted, _ = P.split_by_trades(data, min_trades)
    returns = counted["return_%"].astype(float)
    profitable, total = int((returns > 0).sum()), len(counted)
    pf = float(counted["profit_factor"].astype(float).median()) if total else float("nan")
    kolory = [P.profitable_color(profitable, total), P.profit_factor_color(pf)]
    kolor = min((k for k in kolory if k in RANGA), key=RANGA.get, default=P.GRAY)
    return Wynik(profitable, total, pf, kolor)


def wczytaj() -> dict[str, Wynik | None]:
    out = {}
    for strategy, _, _ in STRATEGIE:
        table = _podsumowanie(strategy)
        if table is None:
            print(f"{strategy}: brak podsumowania — kafelek bez wyniku")
            out[strategy] = None
            continue
        print(f"{strategy}: {table.relative_to(ROOT)}")
        out[strategy] = wynik(pd.read_csv(table, sep=";", decimal=","), _min_trades(strategy))
    return out


# Dane testowe: wymyślone, tylko do podglądu układu (na planszy napis DANE TESTOWE).
TESTOWE = {
    "RSI_90": (6, 15, 1.03), "SecondEntry": (3, 10, 0.91), "IBS_MeanReversion": (4, 4, 1.45),
    "Renko_EMA9_20": (2, 5, 0.97), "EMA9_19_Scalping": (0, 5, 0.62), "MOC_MOO": (0, 1, 0.84),
    "EMA_SMA_Pullback": (5, 15, 0.98), "Gold_ThuFri": (1, 1, 1.08), "ATH_ATR": (12, 15, 1.31),
    "IBS_GoldFutures": (1, 1, 1.12),
}


def testowe() -> dict[str, Wynik]:
    out = {}
    for strategy, (profitable, total, pf) in TESTOWE.items():
        rows = pd.DataFrame({"return_%": [1.0] * profitable + [-1.0] * (total - profitable),
                             "profit_factor": [pf] * total})
        out[strategy] = wynik(rows)
    return out


# ============================================================
# RYSOWANIE
# ============================================================

class Tablica:
    """Figura tablicy; kafelki ustawia stan(krok, postęp zapalania kafelka `krok`)."""

    def __init__(self, wyniki: dict[str, Wynik | None], testowe: bool):
        self.wyniki = wyniki
        fig = plt.figure(figsize=P.SIZE, dpi=P.DPI, facecolor=P.BLACK)
        self.fig = fig
        head, body = P._heading_font(), P._body_font()
        fig.text(0.04, 0.92, "10 STRATEGII Z REDDITA", ha="left", va="center", color=P.WHITE,
                 fontsize=48, fontfamily=head, fontweight=P._heading_weight())
        fig.text(0.04, 0.855, "X/N — kombinacje na plusie po kosztach  |  PF — mediana Profit Factor",
                 ha="left", va="center", color=P.GRAY, fontsize=22, fontfamily=body)
        # Licznik kolorów w prawym górnym rogu: ● zielone ● żółte ● czerwone.
        self.licznik = {}
        for i, kolor in enumerate((P.GREEN, P.YELLOW, P.RED)):
            x = 0.80 + i * 0.06
            fig.text(x, 0.92, "●", ha="right", va="center", color=kolor, fontsize=30, fontfamily="DejaVu Sans")
            self.licznik[kolor] = fig.text(x + 0.004, 0.918, "0", ha="left", va="center", color=P.WHITE,
                                           fontsize=40, fontfamily=head, fontweight=P._heading_weight())
        if testowe:
            fig.text(0.96, 0.855, "DANE TESTOWE", ha="right", va="center", color=P.RED,
                     fontsize=22, fontfamily=body, fontweight="bold")

        self.kafelki = []
        cols, w, h, gap_x, gap_y = 5, 0.172, 0.33, 0.018, 0.04
        x0 = (1 - cols * w - (cols - 1) * gap_x) / 2
        tops = (0.78, 0.78 - h - gap_y)
        for i, (strategy, nazwa, claim) in enumerate(STRATEGIE):
            x = x0 + (i % cols) * (w + gap_x)
            y = tops[i // cols] - h
            box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.012",
                                 transform=fig.transFigure, facecolor=TILE_BG, edgecolor=DIM,
                                 linewidth=3, mutation_aspect=1920 / 1080)
            fig.add_artist(box)
            cx = x + w / 2
            k = {
                "box": box,
                "nr": fig.text(x + 0.012, y + h - 0.03, f"{i + 1}", ha="left", va="center", color=P.GRAY,
                               fontsize=18, fontfamily=body),
                "nazwa": fig.text(cx, y + h - 0.085, nazwa.upper(), ha="center", va="center", color=P.WHITE,
                                  fontsize=30, fontfamily=head, fontweight=P._heading_weight()),
                "claim": fig.text(cx, y + h - 0.135, claim, ha="center", va="center", color=P.GRAY,
                                  fontsize=17, fontfamily=body),
                "xn": fig.text(cx, y + 0.115, "?", ha="center", va="center", color=DIM,
                               fontsize=72, fontfamily=head, fontweight=P._heading_weight()),
                "pf": fig.text(cx, y + 0.035, "", ha="center", va="center", color=DIM,
                               fontsize=24, fontfamily=body),
            }
            P._fit_width(fig, [k["nazwa"]], w * 0.9, min_size=18)
            P._fit_width(fig, [k["claim"]], w * 0.92, min_size=12)
            self.kafelki.append(k)

    def stan(self, krok: int, postep: float = 1.0) -> None:
        """Kafelki 1..krok-1 ocenione, kafelek `krok` zapalony w `postep` (0–1), reszta czeka."""
        liczby = {P.GREEN: 0, P.YELLOW: 0, P.RED: 0}
        for i, ((strategy, _, _), k) in enumerate(zip(STRATEGIE, self.kafelki)):
            nr = i + 1
            a = 1.0 if nr < krok else (ease(postep) if nr == krok else 0.0)
            w = self.wyniki.get(strategy)
            if a == 0 or w is None:
                k["box"].set_edgecolor(DIM)
                k["box"].set_linewidth(3)
                k["xn"].set_text("?" if w is not None or nr > krok else "–")
                k["xn"].set_color(DIM)
                k["pf"].set_text("")
                for key in ("nazwa", "claim"):
                    k[key].set_alpha(0.45 if nr > krok else 1.0)
                continue
            for key in ("nazwa", "claim"):
                k[key].set_alpha(1.0)
            kolor = w.kolor
            k["box"].set_edgecolor(_mix(DIM, kolor, a))
            k["box"].set_linewidth(3 + 3 * a)
            k["box"].set_facecolor(_mix(TILE_BG, kolor, 0.10 * a))
            k["xn"].set_text(f"{int(round(w.profitable * a))}/{w.total}")
            k["xn"].set_color(_mix(DIM, P.profitable_color(w.profitable, w.total), a))
            pf = w.pf * a if np.isfinite(w.pf) else w.pf
            k["pf"].set_text(f"PF {P._num(pf, 2)}")
            k["pf"].set_color(_mix(DIM, P.profit_factor_color(w.pf), a))
            if a >= 1 and kolor in liczby:
                liczby[kolor] += 1
        for kolor, text in self.licznik.items():
            text.set_text(str(liczby[kolor]))


def _mix(c1: str, c2: str, t: float) -> tuple:
    a, b = np.array(matplotlib.colors.to_rgb(c1)), np.array(matplotlib.colors.to_rgb(c2))
    return tuple(a + (b - a) * min(max(t, 0.0), 1.0))


FFMPEG = "ffmpeg"


def ffmpeg_ok() -> bool:
    global FFMPEG
    try:
        import imageio_ffmpeg
        FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
        return True
    except ImportError:
        return shutil.which("ffmpeg") is not None


def zapisz_krok(tab: Tablica, krok: int, path: Path, sekundy: float, trzymaj: float, video: bool) -> None:
    if video and krok > 0:
        matplotlib.rcParams["animation.ffmpeg_path"] = FFMPEG
        writer = FFMpegWriter(fps=FPS, codec="libx264", bitrate=12000, extra_args=YUV_BT709)
        with writer.saving(tab.fig, str(path.with_suffix(".mp4")), dpi=P.DPI):
            for f in range(int(round((0.3 + sekundy + trzymaj) * FPS))):   # 0,3 s spokoju przed zapaleniem
                tab.stan(krok, (f / FPS - 0.3) / sekundy)
                writer.grab_frame(facecolor=P.BLACK)
        print(f"  {path.with_suffix('.mp4')}")
    tab.stan(krok, 1.0)
    tab.fig.savefig(path.with_suffix(".png"), dpi=P.DPI, facecolor=P.BLACK)
    print(f"  {path.with_suffix('.png')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--krok", type=int, nargs="+", help="tylko te kroki (0 = pusta tablica, 1–10)")
    ap.add_argument("--sekundy", type=float, default=1.5)
    ap.add_argument("--trzymaj", type=float, default=1.5)
    ap.add_argument("--kolor", nargs="+", default=[], metavar="STRATEGIA=kolor")
    ap.add_argument("--testowe", action="store_true")
    ap.add_argument("--png", action="store_true")
    args = ap.parse_args()

    video = not args.png
    if video and not ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")
    wyniki = testowe() if args.testowe else wczytaj()
    for item in args.kolor:
        strategy, _, name = item.partition("=")
        if strategy not in wyniki or name not in KOLORY or wyniki[strategy] is None:
            sys.exit(f"--kolor {item}: podaj STRATEGIA=zielony/zolty/czerwony dla strategii z wynikami")
        wyniki[strategy].kolor = KOLORY[name]

    out = folder_badania("Reddit", "wyniki_tablica")
    if args.testowe:
        out = out / "dane_testowe"
    out.mkdir(parents=True, exist_ok=True)
    kroki = args.krok if args.krok else range(len(STRATEGIE) + 1)
    with plt.style.context("default"):
        tab = Tablica(wyniki, args.testowe)
        for krok in kroki:
            name = "00_start" if krok == 0 else f"{krok:02d}_{STRATEGIE[krok - 1][0]}"
            zapisz_krok(tab, krok, out / name, args.sekundy, args.trzymaj, video)
        plt.close(tab.fig)


if __name__ == "__main__":
    main()
