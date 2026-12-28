"""Animacje wyników badania formacji świecowych (MP4 + PNG, 1920×1080, 30 kl./s).

Dane: analizy/event_study_candles.py → summary.csv i ranking.csv
(nagrania/FormacjeSwiecowe/wyniki_event_study/, z --plansza: wyniki_event_study_plansza/).

Trzy rodzaje scen:
  1. wyniki_formacji/NN_<Formacja>  — rysunek formacji i 20 kropek (5 rynków × 4 interwały)
     dla obu wariantów (wszystkie / po trendzie); kropki zapalają się po kolei:
        zielona = zgodnie z planszą, czerwona = odwrotnie, szara = jak przypadek,
        ciemna = za mało sygnałów. Na końcu werdykt jak na tablicy (formacje_tablica.py).
  2. zwrot/zwrot_1_ropa, zwrot_2_bitcoin, zwrot_3_zielony_mlot — zmiana ceny po 10 świecach:
     młot po spadku na ropie 1h, ten sam na Bitcoinie 1h, zielony młot (wersja „kolory jak na
     planszy”) na ropie 1h; każdy kolejny plik zaczyna się od poprzednich rzędów.
  3. final/final_licznik, final_korekta — ile testów, ile zgodnie / odwrotnie, ile daje
     przypadek; potem ile przechodzi korektę Holma liczoną na wszystkich testach.

Użycie:
    python narzedzia/plansze_objasniajace/formacje_wyniki_animacja.py            # wszystko
    python narzedzia/plansze_objasniajace/formacje_wyniki_animacja.py --tylko formacje
    python narzedzia/plansze_objasniajace/formacje_wyniki_animacja.py --plansza  # sceny 1 i 3 z wersji „kolory jak na planszy”
Opcje: --tylko formacje|zwrot|final, --trzymaj (stopklatka, domyślnie 2,0 s), --png, --wyjscie.
Wyniki (poza gitem): nagrania/FormacjeSwiecowe/wyniki_formacji/ (z --plansza: wyniki_formacji_plansza/),
    nagrania/FormacjeSwiecowe/zwrot/, nagrania/FormacjeSwiecowe/final/ (z --plansza: final_plansza/).
Scena zwrotu zawsze bierze oba summary.csv (zielony młot jest tylko w wersji z planszy).
Ponowne uruchomienie nadpisuje pliki pod tymi samymi nazwami (montaż w DaVinci się nie rozjedzie).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parents[1]))
import formacje_tablica as T  # noqa: E402  (fonty, rysunki formacji, werdykty)
from formacje_tablica import P, plt, matplotlib, FFMpegWriter, FPS, YUV_BT709, ease, _mix  # noqa: E402
from matplotlib.patches import Ellipse  # noqa: E402

ASPEKT = 1920 / 1080


def kolko(fig, x, y, r, kolor):
    """Okrągła kropka w układzie figury (promień w jednostkach szerokości)."""
    e = Ellipse((x, y), 2 * r, 2 * r * ASPEKT, transform=fig.transFigure, facecolor=kolor, edgecolor="none")
    fig.add_artist(e)
    return e
from narzedzia.odcinki import folder_badania  # noqa: E402

ODCINEK = "FormacjeSwiecowe"
RYNKI = [("XAUUSD", "ZŁOTO"), ("Bitcoin", "BITCOIN"), ("EURUSD", "EURUSD"), ("Brent", "ROPA"),
         ("US500", "US500")]
INTERWALY = [("15min", "15 MIN"), ("1h", "1 H"), ("4h", "4 H"), ("1D", "1 D")]
WARIANTY = [("bez_kontekstu", "WSZYSTKIE"), ("z_kontekstem", "PO TRENDZIE")]
DIM = "#2A2E35"
KOLOR_WYNIKU = {
    "zgodnie z planszą": P.GREEN,
    "odwrotnie niż plansza": P.RED,
    "jak przypadek": P.GRAY,
    "brak wniosku": DIM,
}
OBIETNICA = {"w górę": ("PLANSZA: CENA W GÓRĘ", P.GREEN), "w dół": ("PLANSZA: CENA W DÓŁ", P.RED)}

# Zwrot akcji: (plik wyników, rynek, interwał, formacja, wariant, podpis).
ZWROT = [
    ("zwykly", "Brent", "1h", "Hammer", "z_kontekstem", "ROPA 1H · MŁOT PO SPADKU"),
    ("zwykly", "Bitcoin", "1h", "Hammer", "z_kontekstem", "BITCOIN 1H · MŁOT PO SPADKU"),
    ("plansza", "Brent", "1h", "Hammer", "z_kontekstem", "ROPA 1H · ZIELONY MŁOT PO SPADKU"),
]
ZWROT_PLIKI = ["zwrot_1_ropa", "zwrot_2_bitcoin", "zwrot_3_zielony_mlot"]
ALFA_TESTU = 0.05


def pl(x: float, dz: int = 2) -> str:
    s = f"{x:+.{dz}f}".replace(".", ",").replace("-", "−")
    return s.replace("+0,00", "0,00").replace("−0,00", "0,00")


def head_kw(size):
    return dict(fontsize=size, fontfamily=P._heading_font(), fontweight=P._heading_weight())


def body_kw(size):
    return dict(fontsize=size, fontfamily=P._body_font())


def nowa_figura():
    return plt.figure(figsize=P.SIZE, dpi=P.DPI, facecolor=P.BLACK)


def nazwa_pliku(i: int, name: str) -> str:
    return f"{i:02d}_{name.replace(' ', '_')}"


# ============================================================
# 1. WYNIKI JEDNEJ FORMACJI
# ============================================================

class ScenaFormacji:
    def __init__(self, summary: pd.DataFrame, wynik: T.Wynik | None, name: str, plansza: bool):
        rows = summary[summary["formacja"] == name]
        kierunek = rows["kierunek_plansza"].iloc[0] if len(rows) else "w górę"
        self.fig = fig = nowa_figura()
        fig.text(0.04, 0.91, name.upper(), ha="left", va="center", color=P.WHITE, **head_kw(64))
        txt, kol = OBIETNICA.get(kierunek, ("", P.WHITE))
        fig.text(0.04, 0.835, txt + ("  ·  KOLORY JAK NA PLANSZY" if plansza else ""), ha="left",
                 va="center", color=kol, **body_kw(24))
        T._swiece(fig, [0.07, 0.24, 0.19, 0.48], name)
        self.werdykt = fig.text(0.165, 0.14, "", ha="center", va="center", color=DIM, **head_kw(46))
        self.wynik = wynik

        self.kropki = []        # (kolejność, Circle, kolor docelowy)
        self.liczniki = []
        x0s = (0.36, 0.68)
        cw, rh = 0.054, 0.105
        for (war, etykieta), x0 in zip(WARIANTY, x0s):
            fig.text(x0 + 2 * cw, 0.74, etykieta, ha="center", va="center", color=P.WHITE, **head_kw(30))
            for j, (_, rn) in enumerate(RYNKI):
                fig.text(x0 + j * cw, 0.68, rn, ha="center", va="center", color=P.GRAY, **body_kw(14))
            sub = rows[rows["wariant"] == war]
            licz = {k: 0 for k in KOLOR_WYNIKU}
            for i, (tf, tn) in enumerate(INTERWALY):
                y = 0.60 - i * rh
                if x0 == x0s[0]:
                    fig.text(x0 - 0.045, y, tn, ha="right", va="center", color=P.GRAY, **body_kw(16))
                for j, (asset, _) in enumerate(RYNKI):
                    r = sub[(sub["asset"] == asset) & (sub["timeframe"] == tf)]
                    w = r["wynik"].iloc[0] if len(r) else "brak wniosku"
                    licz[w] = licz.get(w, 0) + 1
                    c = kolko(fig, x0 + j * cw, y, 0.019, DIM)
                    self.kropki.append((i * len(RYNKI) + j, c, KOLOR_WYNIKU.get(w, DIM)))
            self.liczniki.append(fig.text(
                x0 + 2 * cw, 0.13,
                f"zgodnie {licz['zgodnie z planszą']}  ·  odwrotnie {licz['odwrotnie niż plansza']}\n"
                f"przypadek {licz['jak przypadek']}  ·  za mało sygnałów {licz['brak wniosku']}",
                ha="center", va="center", color=P.GRAY, linespacing=1.5, **body_kw(18)))
        # Legenda.
        for k, (tekst, kol) in enumerate([("zgodnie z planszą", P.GREEN), ("odwrotnie", P.RED),
                                          ("jak przypadek", P.GRAY), ("za mało sygnałów", DIM)]):
            x = 0.36 + k * 0.155
            kolko(fig, x, 0.06, 0.008, kol)
            fig.text(x + 0.014, 0.06, tekst, ha="left", va="center", color=P.GRAY, **body_kw(16))

    def stan(self, t: float, zapal: float) -> None:
        n = len(RYNKI) * len(INTERWALY)
        for k, c, kol in self.kropki:
            a = ease((t - 0.3 - k * zapal / n) / 0.25)
            c.set_facecolor(_mix(DIM, kol, a) if kol != DIM else DIM)
            r = 0.019 * (1 + 0.25 * np.sin(np.pi * a))
            c.width, c.height = 2 * r, 2 * r * ASPEKT
        t_l = 0.3 + zapal
        for tx in self.liczniki:
            tx.set_alpha(ease((t - t_l) / 0.4))
        if self.wynik is not None:
            a = ease((t - t_l - 0.3) / 0.4)
            self.werdykt.set_text(self.wynik.werdykt)
            self.werdykt.set_fontsize(34 if "\n" in self.wynik.werdykt else 46)
            self.werdykt.set_color(_mix(P.BLACK, self.wynik.kolor, a))

    def dlugosc(self, zapal: float) -> float:
        return 0.3 + zapal + 0.7


# ============================================================
# 2. ZWROT: MŁOT
# ============================================================

def dane_zwrotu(summaries: dict) -> list:
    out = []
    for zrodlo, asset, tf, name, war, podpis in ZWROT:
        s = summaries.get(zrodlo)
        if s is None:
            continue
        r = s[(s["asset"] == asset) & (s["timeframe"] == tf) & (s["formacja"] == name) & (s["wariant"] == war)]
        if r.empty:
            continue
        r = r.iloc[0]
        out.append(dict(podpis=podpis, f=float(r["10_pct"]), los=float(r["10_losowe_pct"]),
                        up=float(r["10_w_gore_pct"]), up_los=float(r["10_losowe_w_gore_pct"]),
                        n=int(r["n"])))
    return out


class ScenaZwrotu:
    def __init__(self, rzedy: list):
        self.rzedy = rzedy
        self.fig = fig = nowa_figura()
        fig.text(0.04, 0.91, "MŁOT", ha="left", va="center", color=P.WHITE, **head_kw(64))
        fig.text(0.04, 0.835, "zmiana ceny po 10 świecach: po młocie (kolor) i po losowym wejściu (szary)",
                 ha="left", va="center", color=P.GRAY, **body_kw(24))
        lim = max(max(abs(r["f"]), abs(r["los"])) for r in rzedy) * 2.0
        self.ax = ax = fig.add_axes([0.42, 0.12, 0.54, 0.62], facecolor=P.BLACK)
        ax.set_xlim(-lim, lim)
        ax.set_ylim(len(rzedy) - 0.4, -0.6)
        ax.axvline(0, color=P.GRAY, lw=1.4)
        ax.axis("off")
        self.paski = []
        for i, r in enumerate(rzedy):
            kol = P.GREEN if r["f"] > r["los"] else P.RED
            bf = ax.barh(i - 0.17, 0, height=0.3, color=kol)[0]
            bl = ax.barh(i + 0.17, 0, height=0.3, color=P.GRAY)[0]
            tf = ax.text(0, i - 0.17, "", va="center", color=kol, **head_kw(30))
            tl = ax.text(0, i + 0.17, "", va="center", color=P.GRAY, **body_kw(20))
            etyk = fig.text(0.04, 0.74 - (i + 0.5) * 0.62 / len(rzedy) + 0.03, r["podpis"], ha="left",
                            va="center", color=P.WHITE, **head_kw(30))
            pod = fig.text(0.04, 0.74 - (i + 0.5) * 0.62 / len(rzedy) - 0.03,
                           f"{r['n']} formacji · w górę {r['up']:.0f}% (losowo {r['up_los']:.0f}%)",
                           ha="left", va="center", color=P.GRAY, **body_kw(18))
            self.paski.append((r, bf, bl, tf, tl, etyk, pod, lim))

    def stan(self, t: float, aktywny: int) -> None:
        for i, (r, bf, bl, tf, tl, etyk, pod, lim) in enumerate(self.paski):
            if i < aktywny:
                a = 1.0
            elif i == aktywny:
                a = ease((t - 0.3) / 1.2)
            else:
                a = 0.0
            for art in (etyk, pod):
                art.set_alpha(a if i == aktywny else (1.0 if i < aktywny else 0.0))
            bf.set_width(r["f"] * a)
            bl.set_width(r["los"] * a)
            off = 0.02 * lim
            tf.set_text(f"{pl(r['f'])}%" if a > 0 else "")
            tf.set_position((r["f"] * a + (off if r["f"] >= 0 else -off), i - 0.17))
            tf.set_ha("left" if r["f"] >= 0 else "right")
            tl.set_text(f"{pl(r['los'])}%  losowo" if a > 0 else "")
            tl.set_position((r["los"] * a + (off if r["los"] >= 0 else -off), i + 0.17))
            tl.set_ha("left" if r["los"] >= 0 else "right")
            tf.set_alpha(min(1, a * 1.5))
            tl.set_alpha(min(1, a * 1.5))


# ============================================================
# 3. FINAŁ
# ============================================================

class ScenaLicznik:
    def __init__(self, summary: pd.DataFrame, korekta: bool):
        tested = summary[summary["wynik"] != "brak wniosku"]
        self.n = len(tested)
        self.z = int((tested["wynik"] == "zgodnie z planszą").sum())
        self.o = int((tested["wynik"] == "odwrotnie niż plansza").sum())
        self.p = int(round(ALFA_TESTU * self.n))
        holm = summary.get("p_A_holm_wszystko")
        self.h = int(((summary["wynik"] == "zgodnie z planszą") & (holm < ALFA_TESTU)).sum()) if holm is not None else 0
        self.wszystkie = len(summary)
        self.korekta = korekta
        self.fig = fig = nowa_figura()
        if not korekta:
            fig.text(0.5, 0.86, "12 FORMACJI · 2 WARIANTY · 20 KOMBINACJI", ha="center", va="center",
                     color=P.GRAY, **body_kw(26))
            self.duza = fig.text(0.5, 0.66, "", ha="center", va="center", color=P.WHITE, **head_kw(150))
            fig.text(0.5, 0.52, "TESTÓW Z WYNIKIEM", ha="center", va="center", color=P.WHITE, **head_kw(36))
            self.trzy = []
            for x, kol, opis in ((0.22, P.GREEN, "ZGODNIE Z PLANSZĄ"), (0.5, P.RED, "ODWROTNIE"),
                                 (0.78, P.GRAY, "TYLE DAJE SAM PRZYPADEK")):
                a = fig.text(x, 0.30, "", ha="center", va="center", color=kol, **head_kw(110))
                b = fig.text(x, 0.17, opis, ha="center", va="center", color=kol, **head_kw(28))
                self.trzy.append((a, b))
        else:
            fig.text(0.5, 0.80, f"PO UWZGLĘDNIENIU, ŻE TESTÓW BYŁO {self.wszystkie}", ha="center",
                     va="center", color=P.WHITE, **head_kw(44))
            self.duza = fig.text(0.5, 0.48, "", ha="center", va="center", color=P.RED, **head_kw(240))
            self.pod = fig.text(0.5, 0.22, "formacji odróżnia się od przypadku" if self.h != 1
                                else "formacja odróżnia się od przypadku",
                                ha="center", va="center", color=P.GRAY, **body_kw(34))

    def dlugosc(self) -> float:
        return 4.2 if not self.korekta else 2.6

    def stan(self, t: float) -> None:
        if not self.korekta:
            a = ease((t - 0.2) / 1.0)
            self.duza.set_text(f"{int(round(self.n * a))}")
            for k, ((tx, op), val) in enumerate(zip(self.trzy, (self.z, self.o, self.p))):
                b = ease((t - 1.6 - 0.7 * k) / 0.6)
                tx.set_text(("≈ " if k == 2 else "") + f"{int(round(val * b))}" if b > 0 else "")
                op.set_alpha(b)
        else:
            a = ease((t - 0.6) / 0.6)
            self.duza.set_text(f"{self.h}")
            self.duza.set_alpha(a)
            self.pod.set_alpha(ease((t - 1.0) / 0.6))


# ============================================================
# ZAPIS
# ============================================================

def zapisz(fig, stan, dlugosc: float, path: Path, trzymaj: float, video: bool) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if video:
        matplotlib.rcParams["animation.ffmpeg_path"] = T.FFMPEG
        writer = FFMpegWriter(fps=FPS, codec="libx264", bitrate=12000, extra_args=YUV_BT709)
        with writer.saving(fig, str(path.with_suffix(".mp4")), dpi=P.DPI):
            for f in range(int(round((dlugosc + trzymaj) * FPS))):
                stan(min(f / FPS, dlugosc))
                writer.grab_frame(facecolor=P.BLACK)
        print(f"  {path.with_suffix('.mp4')}")
    stan(dlugosc)
    fig.savefig(path.with_suffix(".png"), dpi=P.DPI, facecolor=P.BLACK)
    print(f"  {path.with_suffix('.png')}")
    plt.close(fig)


def czytaj(folder: str, plik: str) -> pd.DataFrame | None:
    p = folder_badania(ODCINEK, folder) / plik
    if not p.exists():
        print(f"Brak {p} — najpierw uruchom analizy/event_study_candles.py"
              + (" --plansza" if folder.endswith("_plansza") else ""))
        return None
    return pd.read_csv(p)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--plansza", action="store_true", help="sceny formacji i finału z wersji „kolory jak na planszy”")
    ap.add_argument("--tylko", nargs="+", choices=["formacje", "zwrot", "final"])
    ap.add_argument("--zapal", type=float, default=2.0, help="czas zapalania 20 kropek (s)")
    ap.add_argument("--trzymaj", type=float, default=2.0)
    ap.add_argument("--png", action="store_true")
    ap.add_argument("--wyjscie", type=Path, help="inny folder główny wyników (np. do podglądu)")
    args = ap.parse_args()
    video = not args.png
    if video and not T.ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")
    co = set(args.tylko or ["formacje", "zwrot", "final"])
    sufiks = "_plansza" if args.plansza else ""
    baza = args.wyjscie or folder_badania(ODCINEK)

    with plt.style.context("default"):
        if co & {"formacje", "final"}:
            summary = czytaj("wyniki_event_study" + sufiks, "summary.csv")
            if summary is not None and "formacje" in co:
                rank = folder_badania(ODCINEK, "wyniki_event_study" + sufiks) / "ranking.csv"
                werdykty = T.wczytaj(rank) if rank.exists() else {}
                nazwy = [n for pair in T.RZEDY for n in pair]
                for i, name in enumerate(nazwy, 1):
                    sc = ScenaFormacji(summary, werdykty.get(name), name, args.plansza)
                    zapisz(sc.fig, lambda t, sc=sc: sc.stan(t, args.zapal), sc.dlugosc(args.zapal),
                           baza / ("wyniki_formacji" + sufiks) / nazwa_pliku(i, name), args.trzymaj, video)
            if summary is not None and "final" in co:
                for korekta, plik in ((False, "final_licznik"), (True, "final_korekta")):
                    sc = ScenaLicznik(summary, korekta)
                    zapisz(sc.fig, sc.stan, sc.dlugosc(), baza / ("final" + sufiks) / plik, args.trzymaj, video)
        if "zwrot" in co:
            summaries = {"zwykly": czytaj("wyniki_event_study", "summary.csv"),
                         "plansza": czytaj("wyniki_event_study_plansza", "summary.csv")}
            rzedy = dane_zwrotu({k: v for k, v in summaries.items() if v is not None})
            for k in range(len(rzedy)):
                sc = ScenaZwrotu(rzedy)
                zapisz(sc.fig, lambda t, sc=sc, k=k: sc.stan(t, k), 1.6,
                       baza / "zwrot" / ZWROT_PLIKI[k], args.trzymaj, video)


if __name__ == "__main__":
    main()
