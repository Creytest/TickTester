"""Tablica 12 formacji świecowych: co działa, a co nie (MP4 + PNG, 1920×1080, 30 kl./s).

Układ jak plansza autora (TredWithRahul): lewa kolumna BULLISH, prawa BEARISH, 6 rzędów.
Każdy kafelek: rysunek formacji, nazwa, dwa wyniki z rankingu badania zdarzeń
(analizy/event_study_candles.py) i werdykt. Rzędy zapalają się po kolei.

Liczby na kafelku (X/N): w ilu kombinacjach rynek × interwał ścieżka ceny wyszła z pasu
losowego W KIERUNKU OBIECANYM NA PLANSZY (kolumna zgodnie_z_plansza), N = przetestowane
(bez „brak wniosku”):
    wszystkie    — każda formacja (wariant bez_kontekstu),
    po trendzie  — bullish po spadku, bearish po wzroście (wariant z_kontekstem).

Werdykt (oba warianty razem):
    ZA MAŁO SYGNAŁÓW — ponad połowa kombinacji to „brak wniosku” (szary),
    DZIAŁA           — zgodnie ≥ 80% przetestowanych (zielony),
    CZĘŚCIOWO        — 50–80% (żółty),
    NIE DZIAŁA       — poniżej 50% (czerwony).
Progi jak X/N na planszach wyników (narzedzia/plansze.py, profitable_color).

Użycie:
    python narzedzia/plansze_objasniajace/formacje_tablica.py             # ranking wersji podręcznikowej
    python narzedzia/plansze_objasniajace/formacje_tablica.py --plansza   # wersja „kolory jak na planszy”
    python narzedzia/plansze_objasniajace/formacje_tablica.py --csv sciezka/ranking.csv
Opcje: --sekundy (zapalanie jednego rzędu, domyślnie 1,0), --trzymaj (stopklatka, domyślnie 2,0),
       --png (tylko PNG).
Dane: nagrania/FormacjeSwiecowe/wyniki_event_study/ranking.csv (z --plansza: wyniki_event_study_plansza/).
Wyniki (poza gitem): nagrania/FormacjeSwiecowe/tablica/
    tablica_formacji.mp4 + .png            (PNG = ostatnia klatka),
    tablica_formacji_plansza.mp4 + .png    (z --plansza).
Ponowne uruchomienie nadpisuje pliki pod tymi samymi nazwami (montaż w DaVinci się nie rozjedzie).
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import argparse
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
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

for _f in (Path(__file__).resolve().parent / "fonts").glob("*.[ot]tf"):
    font_manager.fontManager.addfont(str(_f))

from narzedzia.odcinki import folder_badania  # noqa: E402

FPS = 30
YUV_BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
TILE_BG = "#15181D"
DIM = "#3A3F47"

# Rzędy jak na planszy autora: (bullish, bearish).
RZEDY = [
    ("Dragonfly Doji", "Gravestone Doji"),
    ("Hammer", "Inverted Hammer"),
    ("Tweezer Bottom", "Tweezer Top"),
    ("Morning Star", "Evening Star"),
    ("Bullish Engulfing", "Bearish Engulfing"),
    ("Three White Soldiers", "Three Black Crows"),
]

# Rysunki formacji (open, high, low, close) w umownych jednostkach — kolory wynikają z open/close.
# Tweezer Top: zielona, potem czerwona (rysunek autora ma odwrotnie — błąd, decyzja Kamila 2026-11-10).
SWIECE = {
    "Dragonfly Doji": [(9.6, 9.8, 4.0, 9.7)],
    "Gravestone Doji": [(4.3, 10.0, 4.2, 4.2)],
    "Hammer": [(8.0, 9.3, 3.5, 9.0)],
    "Inverted Hammer": [(6.0, 10.0, 4.6, 5.0)],
    "Tweezer Bottom": [(8.5, 9.5, 4.0, 5.5), (5.5, 9.0, 4.0, 8.0)],
    "Tweezer Top": [(5.5, 9.5, 4.5, 8.5), (8.5, 9.5, 4.0, 5.5)],
    "Morning Star": [(9.5, 10.0, 6.0, 6.5), (5.4, 5.8, 4.6, 5.0), (5.5, 9.8, 5.2, 9.3)],
    "Evening Star": [(5.0, 8.8, 4.6, 8.3), (8.9, 9.8, 8.6, 9.3), (8.8, 9.0, 4.2, 4.8)],
    "Bullish Engulfing": [(7.0, 7.4, 5.0, 5.6), (5.0, 9.5, 4.6, 8.8)],
    "Bearish Engulfing": [(7.0, 8.6, 6.6, 8.2), (8.8, 9.2, 4.2, 4.8)],
    "Three White Soldiers": [(4.0, 6.3, 3.6, 6.0), (5.6, 8.2, 5.2, 7.9), (7.4, 10.0, 7.0, 9.7)],
    "Three Black Crows": [(9.7, 10.0, 7.5, 7.9), (8.0, 8.3, 5.6, 6.0), (6.2, 6.5, 3.8, 4.1)],
}


@dataclass
class Wynik:
    wszystkie: tuple[int, int]      # (zgodnie, przetestowane) bez kontekstu
    po_trendzie: tuple[int, int]    # (zgodnie, przetestowane) z kontekstem
    werdykt: str
    kolor: str


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


# ============================================================
# DANE
# ============================================================

def wczytaj(path: Path) -> dict[str, Wynik]:
    data = pd.read_csv(path)
    out = {}
    for name in [n for pair in RZEDY for n in pair]:
        rows = data[data["formacja"] == name].set_index("wariant")
        if rows.empty:
            print(f"{name}: brak w {path.name}")
            continue

        def para(wariant):
            if wariant not in rows.index:
                return (0, 0)
            r = rows.loc[wariant]
            return int(r["zgodnie_z_plansza"]), int(r["przetestowane"])

        brak = int(rows["brak_wniosku"].sum())
        kombinacje = int(rows["kombinacje"].sum())
        zgodnie = int(rows["zgodnie_z_plansza"].sum())
        tested = int(rows["przetestowane"].sum())
        if tested == 0 or brak > kombinacje / 2:
            werdykt, kolor = "ZA MAŁO\nSYGNAŁÓW", P.GRAY
        else:
            kolor = P.profitable_color(zgodnie, tested)
            werdykt = {P.GREEN: "DZIAŁA", P.YELLOW: "CZĘŚCIOWO"}.get(kolor, "NIE DZIAŁA")
        out[name] = Wynik(para("bez_kontekstu"), para("z_kontekstem"), werdykt, kolor)
    return out


# ============================================================
# RYSOWANIE
# ============================================================

def _mix(c1: str, c2: str, t: float) -> tuple:
    a, b = np.array(matplotlib.colors.to_rgb(c1)), np.array(matplotlib.colors.to_rgb(c2))
    return tuple(a + (b - a) * min(max(t, 0.0), 1.0))


def _swiece(fig, rect, name: str) -> None:
    ax = fig.add_axes(rect)
    ax.set_axis_off()
    ax.set_facecolor("none")
    candles = SWIECE[name]
    for i, (o, h, l, c) in enumerate(candles):
        color = P.GREEN if c >= o else P.RED
        ax.plot([i, i], [l, h], color=color, linewidth=2.2, solid_capstyle="butt")
        ax.add_patch(Rectangle((i - 0.28, min(o, c)), 0.56, max(abs(c - o), 0.15),
                               facecolor=color, edgecolor=color, linewidth=0))
    shift = (3 - len(candles)) / 2          # 1–2 świece na środku pola na 3
    ax.set_xlim(-0.8 - shift, 2.8 - shift)
    ax.set_ylim(3.2, 10.6)


class Tablica:
    def __init__(self, wyniki: dict[str, Wynik], plansza: bool):
        self.wyniki = wyniki
        fig = plt.figure(figsize=P.SIZE, dpi=P.DPI, facecolor=P.BLACK)
        self.fig = fig
        head, body = P._heading_font(), P._body_font()
        tytul = "12 FORMACJI ŚWIECOWYCH" + (" · KOLORY JAK NA PLANSZY" if plansza else "")
        fig.text(0.04, 0.93, tytul, ha="left", va="center", color=P.WHITE,
                 fontsize=46, fontfamily=head, fontweight=P._heading_weight())
        fig.text(0.04, 0.875, "X/N — kombinacje (rynek × interwał), w których cena poszła w obiecanym "
                 "kierunku mocniej niż po losowej świecy", ha="left", va="center", color=P.GRAY,
                 fontsize=20, fontfamily=body)

        w, x_cols = 0.445, (0.04, 0.515)
        for x, label, color in zip(x_cols, ("BULLISH", "BEARISH"), (P.GREEN, P.RED)):
            fig.text(x + w / 2, 0.81, label, ha="center", va="center", color=color,
                     fontsize=34, fontfamily=head, fontweight=P._heading_weight())

        self.kafelki = []      # (rząd, słownik artystów, nazwa)
        h, gap, top = 0.108, 0.014, 0.77
        for r, pair in enumerate(RZEDY):
            y = top - (r + 1) * h - r * gap
            for x, name in zip(x_cols, pair):
                box = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.01",
                                     transform=fig.transFigure, facecolor=TILE_BG, edgecolor=DIM,
                                     linewidth=2.5, mutation_aspect=1920 / 1080, zorder=-1)
                fig.add_artist(box)
                _swiece(fig, [x + 0.008, y + 0.008, 0.065, h - 0.016], name)
                k = {
                    "box": box,
                    "nazwa": fig.text(x + 0.085, y + h * 0.66, name.upper(), ha="left", va="center",
                                      color=P.WHITE, fontsize=26, fontfamily=head,
                                      fontweight=P._heading_weight()),
                    "liczby": fig.text(x + 0.085, y + h * 0.27, "", ha="left", va="center",
                                       color=P.GRAY, fontsize=19, fontfamily=body),
                    "werdykt": fig.text(x + w - 0.015, y + h / 2, "", ha="right", va="center",
                                        color=DIM, fontsize=30, fontfamily=head,
                                        fontweight=P._heading_weight()),
                }
                self.kafelki.append((r, k, name))

    def stan(self, t_rzedy: float) -> None:
        """t_rzedy = ile rzędów już zapalonych (ułamek = rząd w trakcie zapalania)."""
        for r, k, name in self.kafelki:
            a = ease(t_rzedy - r)
            wyn = self.wyniki.get(name)
            k["nazwa"].set_alpha(0.45 + 0.55 * a)
            if wyn is None or a <= 0:
                k["box"].set_edgecolor(DIM)
                k["box"].set_facecolor(TILE_BG)
                k["liczby"].set_text("")
                k["werdykt"].set_text("")
                continue
            (z1, n1), (z2, n2) = wyn.wszystkie, wyn.po_trendzie
            k["box"].set_edgecolor(_mix(DIM, wyn.kolor, a))
            k["box"].set_facecolor(_mix(TILE_BG, wyn.kolor, 0.08 * a))
            k["liczby"].set_text(f"wszystkie {z1}/{n1}   ·   po trendzie {z2}/{n2}")
            k["liczby"].set_alpha(a)
            k["werdykt"].set_text(wyn.werdykt)
            k["werdykt"].set_fontsize(24 if "\n" in wyn.werdykt else 30)
            k["werdykt"].set_linespacing(0.95)
            k["werdykt"].set_color(_mix(DIM, wyn.kolor, a))


FFMPEG = "ffmpeg"


def ffmpeg_ok() -> bool:
    global FFMPEG
    try:
        import imageio_ffmpeg
        FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
        return True
    except ImportError:
        return shutil.which("ffmpeg") is not None


def zapisz(tab: Tablica, path: Path, sekundy: float, trzymaj: float, video: bool) -> None:
    if video:
        matplotlib.rcParams["animation.ffmpeg_path"] = FFMPEG
        writer = FFMpegWriter(fps=FPS, codec="libx264", bitrate=12000, extra_args=YUV_BT709)
        start = 0.3                                  # 0,3 s pustej tablicy
        total = start + len(RZEDY) * sekundy + trzymaj
        with writer.saving(tab.fig, str(path.with_suffix(".mp4")), dpi=P.DPI):
            for f in range(int(round(total * FPS))):
                tab.stan((f / FPS - start) / sekundy)
                writer.grab_frame(facecolor=P.BLACK)
        print(f"  {path.with_suffix('.mp4')}")
    tab.stan(len(RZEDY) + 1)
    tab.fig.savefig(path.with_suffix(".png"), dpi=P.DPI, facecolor=P.BLACK)
    print(f"  {path.with_suffix('.png')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plansza", action="store_true", help="ranking wersji „kolory jak na planszy”")
    ap.add_argument("--csv", type=Path, help="inny plik ranking.csv")
    ap.add_argument("--sekundy", type=float, default=1.0)
    ap.add_argument("--trzymaj", type=float, default=2.0)
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--wyjscie", type=Path, help="inny folder wyników (np. do podglądu)")
    args = ap.parse_args()

    # Ten sam folder, do którego zapisuje analizy/event_study_candles.py.
    folder = "wyniki_event_study_plansza" if args.plansza else "wyniki_event_study"
    csv = args.csv or folder_badania("FormacjeSwiecowe", folder) / "ranking.csv"
    if not csv.exists():
        sys.exit(f"Brak {csv} — najpierw uruchom analizy/event_study_candles.py"
                 + (" --plansza" if args.plansza else ""))
    video = not args.png
    if video and not ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")

    print(f"Dane: {csv}")
    wyniki = wczytaj(csv)
    out = args.wyjscie or folder_badania("FormacjeSwiecowe", "tablica")
    out.mkdir(parents=True, exist_ok=True)
    name = "tablica_formacji_plansza" if args.plansza else "tablica_formacji"
    with plt.style.context("default"):
        tab = Tablica(wyniki, args.plansza)
        zapisz(tab, out / name, args.sekundy, args.trzymaj, video)
        plt.close(tab.fig)


if __name__ == "__main__":
    main()
