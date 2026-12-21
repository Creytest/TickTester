"""Finał odcinka Reddit: wynik poza oknem, które widział autor (MP4 + PNG, 1920×1080, 30 kl./s).

Dwie animacje z dziennych krzywych kapitału run_all_assets (*_kapital.csv):

    okno  — IBS gold: krzywa rysuje się najpierw tylko w oknie autora (19 miesięcy backtestu w TradingView),
            potem kadr odjeżdża na całą historię i krzywa rysuje się dalej. Na końcu: wynik w oknie,
            wynik całej historii i najdłuższy okres bez nowego szczytu kapitału (autor pisał o ~200 dniach).
    lata  — wynik rok po roku (słupki rosną po kolei, licznik „lata na plusie”), np. Gold Thu–Fri,
            który autor „testował 20 lat”. Działa dla każdej strategii z jedną kombinacją aktywo × interwał.

Użycie:
    python narzedzia/plansze_objasniajace/reddit_final.py okno
    python narzedzia/plansze_objasniajace/reddit_final.py okno --od 2020-03-01 --do 2021-10-15
    python narzedzia/plansze_objasniajace/reddit_final.py lata                       # Gold_ThuFri
    python narzedzia/plansze_objasniajace/reddit_final.py lata MOC_MOO
    python narzedzia/plansze_objasniajace/reddit_final.py okno --testowe             # bez wyników
Opcje: --sekundy (czas animacji; okno 6 s, lata 4 s), --trzymaj (stopklatka, 1,5 s), --png (tylko PNG),
       --aktywo / --interwal (gdy strategia ma kilka krzywych kapitału).

Okno autora: post r/Daytrading q8bgk3 z października 2021, „19 months” wstecz → domyślnie
2020-03-01 – 2021-10-15 (przybliżone; zmień --od/--do, jeśli znasz dokładne daty). Okno musi leżeć
w danych testu: przy START_DATE 2021-01-01 pokryta jest tylko jego część — puść IBS_GoldFutures
w run_all_assets od 2020-01-01 albo wcześniej.

Wyniki (poza gitem): obok krzywej kapitału w nagrania/Reddit/<Strategia>/wyniki/
    okno_autora_<aktywo>_<interwał>.mp4 + .png,   lata_<aktywo>_<interwał>.mp4 + .png
(z --testowe: wyniki/animacja_dane_testowe/). Ponowne uruchomienie nadpisuje te same nazwy.
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from narzedzia import plansze as P  # noqa: E402  (ładuje też fonty i kolory)
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib import font_manager  # noqa: E402
from matplotlib.animation import FFMpegWriter  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

for _f in (Path(__file__).resolve().parent / "fonts").glob("*.[ot]tf"):
    font_manager.fontManager.addfont(str(_f))

from narzedzia.odcinki import folder_strategii  # noqa: E402

FPS = 30
YUV_BT709 = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p",
             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
OKNO_OD, OKNO_DO = "2020-03-01", "2021-10-15"
NAZWY = {"IBS_GoldFutures": "IBS gold", "Gold_ThuFri": "Gold Thursday–Friday", "MOC_MOO": "MOC to MOO"}


def ease(t: float) -> float:
    t = min(max(t, 0.0), 1.0)
    return t * t * (3 - 2 * t)


def faza(t: float, start: float, end: float) -> float:
    """Postęp 0–1 fazy [start, end] (ułamki czasu animacji), liniowo."""
    return min(max((t - start) / (end - start), 0.0), 1.0)


# ============================================================
# DANE
# ============================================================

def krzywa(strategy: str, aktywo: str | None, interwal: str | None) -> tuple[pd.Series, str, str, Path]:
    """(kapitał dzienny, aktywo, interwał, folder) — najnowszy *_kapital.csv strategii."""
    base = folder_strategii(strategy)
    files = sorted(base.glob(f"wyniki*/{strategy}_*_kapital.csv"), key=lambda p: p.stat().st_mtime)
    files = [f for f in files if "_Control" not in f.parent.name and "_Standard" not in f.parent.name]
    picked = []
    for f in files:
        # <Strategia>_<aktywo>_<interwał>_<start>_<koniec>_kapital.csv (spacje w aktywie → _)
        asset, tf = f.name.removeprefix(f"{strategy}_").rsplit("_", 4)[0].rsplit("_", 1)
        if (aktywo is None or asset == aktywo.replace(" ", "_")) and (interwal is None or tf == interwal):
            picked.append((f, asset, tf))
    if not picked:
        sys.exit(f"Brak krzywej kapitału {strategy} w {base}/wyniki*/ — najpierw run_all_assets (albo --testowe).")
    kombinacje = {(a, t) for _, a, t in picked}
    if len(kombinacje) > 1:
        sys.exit(f"{strategy}: kilka krzywych ({', '.join(f'{a} {t}' for a, t in sorted(kombinacje))}) — "
                 f"wybierz --aktywo i --interwal.")
    path, asset, tf = picked[-1]
    print(f"{strategy}: {path.relative_to(ROOT)}")
    data = pd.read_csv(path, sep=";", decimal=",", parse_dates=["timestamp"])
    equity = data.set_index("timestamp")["equity"].astype(float)
    return equity[~equity.index.duplicated(keep="last")].sort_index(), asset.replace("_", " "), tf, path.parent


def testowa_okno() -> pd.Series:
    """Wymyślona krzywa: równy wzrost w oknie autora, potem długie płaskie i spadkowe okresy."""
    rng = np.random.default_rng(3)
    idx = pd.bdate_range("2019-01-01", "2025-12-31")
    drift = np.where((idx >= OKNO_OD) & (idx <= OKNO_DO), 0.0022, np.where(idx.year % 2, -0.0006, 0.0004))
    return pd.Series(10_000 * np.exp(np.cumsum(drift + rng.normal(0, 0.006, len(idx)))), idx)


def testowa_lata() -> pd.Series:
    rng = np.random.default_rng(11)
    idx = pd.bdate_range("2005-01-03", "2025-12-31")
    yearly = rng.normal(0.01, 0.09, idx.year.nunique())
    drift = yearly[idx.year - idx.year[0]] / 252
    return pd.Series(10_000 * np.exp(np.cumsum(drift + rng.normal(0, 0.004, len(idx)))), idx)


def najdluzej_bez_szczytu(equity: pd.Series) -> tuple[int, pd.Timestamp, pd.Timestamp]:
    """Najdłuższy okres (dni kalendarzowe) od szczytu kapitału do jego pobicia (albo do końca danych)."""
    peak = equity.cummax()
    new_high = equity.index[equity >= peak]
    ends = list(new_high[1:]) + [equity.index[-1]]
    best = (0, equity.index[0], equity.index[0])
    for start, end in zip(new_high, ends):
        days = (end - start).days
        if days > best[0]:
            best = (days, start, end)
    return best


def wynik_pct(equity: pd.Series) -> float:
    return (equity.iloc[-1] / equity.iloc[0] - 1) * 100 if len(equity) > 1 else float("nan")


# ============================================================
# WSPÓLNE
# ============================================================

FFMPEG = "ffmpeg"


def ffmpeg_ok() -> bool:
    global FFMPEG
    try:
        import imageio_ffmpeg
        FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
        return True
    except ImportError:
        return shutil.which("ffmpeg") is not None


def render(fig, update, sekundy: float, trzymaj: float, path: Path, video: bool) -> None:
    if video:
        matplotlib.rcParams["animation.ffmpeg_path"] = FFMPEG
        writer = FFMpegWriter(fps=FPS, codec="libx264", bitrate=12000, extra_args=YUV_BT709)
        with writer.saving(fig, str(path.with_suffix(".mp4")), dpi=P.DPI):
            for k in range(int(round((sekundy + trzymaj) * FPS))):
                update(min(k / FPS / sekundy, 1.0))
                writer.grab_frame(facecolor=P.BLACK)
        print(f"  {path.with_suffix('.mp4')}")
    update(1.0)
    fig.savefig(path.with_suffix(".png"), dpi=P.DPI, facecolor=P.BLACK)
    print(f"  {path.with_suffix('.png')}")
    plt.close(fig)


def figura(title: str, subtitle: str, testowe: bool):
    fig = plt.figure(figsize=P.SIZE, dpi=P.DPI, facecolor=P.BLACK)
    P._header(fig, title, subtitle)
    if testowe:
        fig.text(0.96, 0.855, "DANE TESTOWE", ha="right", va="center", color=P.RED,
                 fontsize=22, fontfamily=P._body_font(), fontweight="bold")
    return fig


def os_wykresu(fig, rect):
    ax = fig.add_axes(rect, facecolor=P.BLACK)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(P.GRAY)
    ax.tick_params(colors=P.GRAY, labelsize=18)
    for label in ax.get_xticklabels() + ax.get_yticklabels():
        label.set_fontfamily(P._body_font())
    ax.grid(axis="y", color="#22262C", linewidth=1)
    ax.set_axisbelow(True)
    return ax


def liczba(fig, x, y, value: str, label: str, color: str, ha="left"):
    big = fig.text(x, y, value, ha=ha, va="baseline", color=color, fontsize=64,
                   fontfamily=P._heading_font(), fontweight=P._heading_weight())
    small = fig.text(x, y - 0.03, label, ha=ha, va="top", color=P.GRAY, fontsize=22, fontfamily=P._body_font())
    return big, small


def tysiace(v, _pos=None) -> str:
    return f"{v:,.0f}".replace(",", " ")


# ============================================================
# OKNO AUTORA (IBS gold)
# ============================================================

def anim_okno(equity: pd.Series, od: str, do: str, title: str, subtitle: str, testowe: bool):
    w0, w1 = max(pd.Timestamp(od), equity.index[0]), min(pd.Timestamp(do), equity.index[-1])
    if w0 >= w1:
        sys.exit(f"Okno autora {od} – {do} leży poza danymi ({equity.index[0]:%Y-%m-%d} – "
                 f"{equity.index[-1]:%Y-%m-%d}). Puść IBS_GoldFutures od 2020-01-01 albo wcześniej.")
    okno = equity[w0:w1]
    pre, post = equity[:w0], equity[w1:]
    miesiace = round((w1 - w0).days / 30.44)
    note = ""
    if pd.Timestamp(od) < equity.index[0] or pd.Timestamp(do) > equity.index[-1]:
        note = (f"Okno autora ({od} – {do}) tylko częściowo w danych: pokazane {w0:%m.%Y} – {w1:%m.%Y}. "
                f"Pełne okno: test od 2020-01-01.")
        print("UWAGA: " + note)

    fig = figura(title, subtitle, testowe)
    ax = os_wykresu(fig, [0.07, 0.10, 0.89, 0.52])
    ax.yaxis.set_major_formatter(FuncFormatter(tysiace))
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.axvspan(w0, w1, color=P.YELLOW, alpha=0.10, linewidth=0)
    band = ax.text(w0 + (w1 - w0) / 2, 1.0, f"okno autora: {miesiace} mies.", transform=ax.get_xaxis_transform(),
                   ha="center", va="bottom", color=P.YELLOW, fontsize=20, fontfamily=P._body_font())
    ln_okno, = ax.plot([], [], color=P.WHITE, linewidth=3)
    ln_pre, = ax.plot([], [], color=P.WHITE, linewidth=2.2)
    ln_post, = ax.plot([], [], color=P.WHITE, linewidth=2.2)
    ax.axhline(equity.iloc[0], color=P.GRAY, linewidth=1, linestyle=(0, (4, 4)))

    r_okno, r_all = wynik_pct(okno), wynik_pct(equity)
    dni, d0, d1 = najdluzej_bez_szczytu(equity)
    od_rok, do_rok = equity.index[0].year, equity.index[-1].year
    n1 = liczba(fig, 0.07, 0.72, P._pct(r_okno, 0), f"w oknie autora ({w0:%m.%Y} – {w1:%m.%Y})", P._sign_color(r_okno))
    n2 = liczba(fig, 0.40, 0.72, P._pct(r_all, 0), f"cała historia ({od_rok}–{do_rok})", P._sign_color(r_all))
    n3 = liczba(fig, 0.70, 0.72, f"{dni} dni", f"najdłużej bez nowego szczytu\n({d0:%m.%Y} – {d1:%m.%Y})", P.WHITE)
    P._note(fig, note)

    def lim(series, pad=0.06):
        lo, hi = series.min(), series.max()
        return lo - (hi - lo) * pad, hi + (hi - lo) * pad

    x_okno, y_okno = (w0, w1), lim(okno)
    x_all, y_all = (equity.index[0], equity.index[-1]), lim(equity)
    # Fazy (ułamki czasu): okno 0–0,35 | liczba okna 0,3–0,42 | odjazd 0,42–0,62 | reszta 0,62–0,9 | liczby 0,9–1.
    def update(t):
        a = faza(t, 0.0, 0.35)
        k = max(1, int(round(a * (len(okno) - 1))) + 1)
        ln_okno.set_data(okno.index[:k], okno.values[:k])
        z = ease(faza(t, 0.42, 0.62))
        x0 = x_okno[0] + (x_all[0] - x_okno[0]) * z
        x1 = x_okno[1] + (x_all[1] - x_okno[1]) * z
        ax.set_xlim(x0, x1)
        ax.set_ylim(y_okno[0] + (y_all[0] - y_okno[0]) * z, y_okno[1] + (y_all[1] - y_okno[1]) * z)
        b = faza(t, 0.62, 0.90)
        kp = int(round(b * len(post)))
        ln_post.set_data(post.index[:kp], post.values[:kp])
        kq = int(round(b * len(pre)))
        ln_pre.set_data(pre.index[len(pre) - kq:], pre.values[len(pre) - kq:])
        for txt in n1:
            txt.set_alpha(ease(faza(t, 0.30, 0.42)))
        for txt in (*n2, *n3):
            txt.set_alpha(ease(faza(t, 0.90, 1.0)))
        band.set_alpha(1.0)
    return fig, update


# ============================================================
# ROK PO ROKU
# ============================================================

def roczne(equity: pd.Series) -> pd.Series:
    """Wynik każdego roku kalendarzowego w %, od ostatniego kapitału roku poprzedniego."""
    last = equity.groupby(equity.index.year).last()
    prev = last.shift(1)
    prev.iloc[0] = equity.iloc[0]
    return (last / prev - 1) * 100


def anim_lata(equity: pd.Series, title: str, subtitle: str, testowe: bool):
    years = roczne(equity)
    n = len(years)
    plus = int((years > 0).sum())
    notes = []
    if equity.index[0].month > 1 or equity.index[0].day > 7:
        notes.append(f"{years.index[0]}: od {equity.index[0]:%d.%m}")
    if equity.index[-1].month < 12 or equity.index[-1].day < 24:
        notes.append(f"{years.index[-1]}: do {equity.index[-1]:%d.%m}")

    fig = figura(title, subtitle, testowe)
    ax = os_wykresu(fig, [0.07, 0.10, 0.89, 0.52])
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _p: P._pct(v, 0)))
    ax.axhline(0, color=P.GRAY, linewidth=1.2)
    xs = np.arange(n)
    colors = [P.GREEN if v > 0 else P.RED for v in years.values]
    bars = ax.bar(xs, np.zeros(n), width=0.7, color=colors)
    ax.set_xticks(xs, [str(y) if (n <= 12 or i % 2 == 0) else "" for i, y in enumerate(years.index)])
    ax.set_xlim(-0.7, n - 0.3)
    span = years.max() - min(years.min(), 0)
    ax.set_ylim(min(years.min(), 0) - span * 0.12, max(years.max(), 0) + span * 0.12)
    size = 18 if n <= 12 else (14 if n <= 22 else 11)
    labels = [ax.text(x, 0, "", ha="center", va="bottom" if v > 0 else "top", color=c, fontsize=size,
                      fontfamily=P._body_font()) for x, v, c in zip(xs, years.values, colors)]

    licz, licz_label = liczba(fig, 0.07, 0.72, f"0/{n}", "lat na plusie", P.profitable_color(plus, n))
    med = float(years.median())
    m_big, m_small = liczba(fig, 0.40, 0.72, P._pct(med, 1), "mediana roku", P._sign_color(med))
    total = wynik_pct(equity)
    t_big, t_small = liczba(fig, 0.70, 0.72, P._pct(total, 0), "razem", P._sign_color(total))
    P._note(fig, "  |  ".join(notes) + ("  (lata niepełne)" if notes else ""))

    step = 0.85 / n            # kolejne słupki startują co `step`, każdy rośnie przez 2 × step
    pad = span * 0.02

    def update(t):
        shown = 0
        for i, (bar, label, v) in enumerate(zip(bars, labels, years.values)):
            a = ease(faza(t, i * step, i * step + 2 * step))
            bar.set_height(v * a)
            label.set_alpha(a)
            label.set_text((P._pct(v, 0) if abs(v) >= 0.5 else P._pct(v, 1)) if a > 0 else "")
            label.set_y(v * a + (pad if v > 0 else -pad))
            if a >= 1 and v > 0:
                shown += 1
        licz.set_text(f"{shown}/{n}")
        for txt in (m_big, m_small, t_big, t_small):
            txt.set_alpha(ease(faza(t, 0.92, 1.0)))
    return fig, update


# ============================================================

def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("tryb", choices=["okno", "lata"])
    ap.add_argument("strategia", nargs="?")
    ap.add_argument("--aktywo")
    ap.add_argument("--interwal")
    ap.add_argument("--od", default=OKNO_OD, help="początek okna autora (okno)")
    ap.add_argument("--do", default=OKNO_DO, help="koniec okna autora (okno)")
    ap.add_argument("--sekundy", type=float)
    ap.add_argument("--trzymaj", type=float, default=1.5)
    ap.add_argument("--testowe", action="store_true")
    ap.add_argument("--png", action="store_true")
    args = ap.parse_args()

    strategy = args.strategia or ("IBS_GoldFutures" if args.tryb == "okno" else "Gold_ThuFri")
    video = not args.png
    if video and not ffmpeg_ok():
        sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg (albo dopisz --png).")
    if args.testowe:
        equity = testowa_okno() if args.tryb == "okno" else testowa_lata()
        asset, tf = "XAUUSD", "1min" if args.tryb == "okno" else "5min"
        out = folder_strategii(strategy) / "wyniki" / "animacja_dane_testowe"
    else:
        equity, asset, tf, out = krzywa(strategy, args.aktywo, args.interwal)
    out.mkdir(parents=True, exist_ok=True)

    name = NAZWY.get(strategy, strategy)
    period = f"{equity.index[0].year}–{equity.index[-1].year}"
    subtitle = f"{asset} {P._timeframe(tf)}  |  {period}  |  po kosztach"
    with plt.style.context("default"):
        if args.tryb == "okno":
            fig, update = anim_okno(equity, args.od, args.do, f"{name} — okno autora i cała historia",
                                    subtitle, args.testowe)
            path, sekundy = out / f"okno_autora_{asset.replace(' ', '_')}_{tf}", args.sekundy or 6.0
        else:
            fig, update = anim_lata(equity, f"{name} — rok po roku", subtitle, args.testowe)
            path, sekundy = out / f"lata_{asset.replace(' ', '_')}_{tf}", args.sekundy or 4.0
        render(fig, update, sekundy, args.trzymaj, path, video)


if __name__ == "__main__":
    main()
