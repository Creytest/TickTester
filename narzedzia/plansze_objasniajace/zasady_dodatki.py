"""Sceny dopinane na końcu animacji zasad (zasady_animacja.py), osobno dla wybranych strategii.

  prog_50  TP 1:1: każda wygrana daje tyle, ile zabiera przegrana, więc 5 z 10 to zero,
           6 z 10 to już zysk; na osi Win Rate próg 50% i pas „koszty” tuż nad nim.
  schody   Ruchome schody psują shorty: ten sam wyścig do ±TP/SL oglądany przez longa i shorta
           na rynku, który średnio rośnie (symulacja jak 2_06_shorty_pod_prad z odcinka o trendzie).

Każda scena: (Scena, update(t), czas w s), kadr 1920×1080 jak plansze.
Podgląd jednej sceny: python narzedzia/plansze_objasniajace/zasady_dodatki.py prog_50 [--png]
"""
from __future__ import annotations

import sys
from pathlib import Path

ARGV = sys.argv[1:]
sys.argv = sys.argv[:1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import numpy as np  # noqa: E402
import matplotlib.patheffects as pe  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Rectangle  # noqa: E402

import trend_animacje as TA  # noqa: E402
from trend_animacje import (BG, FG, GREEN, RED, GREY, DIM, YELLOW, W, Scena, Linia, lin, gladko, pl,  # noqa: E402
                            proc0)


def _ease(u: float) -> float:
    return u * u * (3 - 2 * u)


# ============================================================
# TP 1:1 → PRÓG 50%
# ============================================================

def prog_50():
    sc = Scena()
    ax = sc.ax
    sc.tekst(W / 2, 8.05, "TP 1:1: WYSTARCZY WYGRYWAĆ PONAD 50%", 56)
    sc.tekst(W / 2, 7.3, "wygrana daje tyle samo, ile zabiera przegrana", 24, GREY, "Inter")

    wyniki = [1, -1, 1, 1, -1, -1, 1, -1, 1, -1]          # 5 z 10
    FLIP = 9                                              # ta przegrana zamienia się w wygraną
    CW, CH, GAP, Y = 1.0, 1.25, 0.18, 5.05
    x0 = W / 2 - (10 * CW + 9 * GAP) / 2
    T0, ODST = 0.7, 0.32
    zetony = []
    for i, w in enumerate(wyniki):
        x = x0 + i * (CW + GAP)
        col = GREEN if w > 0 else RED
        p = FancyBboxPatch((x, Y), CW, CH, boxstyle="round,pad=0,rounding_size=0.12", fc=col, ec=col, lw=3,
                           zorder=3, visible=False)
        ax.add_patch(p)
        t = sc.tekst(x + CW / 2, Y + CH / 2, "+1%" if w > 0 else "−1%", 28, col, "Inter", "bold", alpha=0, zorder=4)
        zetony.append((p, t, x, T0 + ODST * i))
    T_ROW = T0 + ODST * 10

    wzor = sc.tekst(W / 2, 3.85, "", 34, FG, "Inter", "semibold")
    duzy = sc.tekst(W / 2, 2.85, "", 86, GREY, alpha=0)
    T_ZERO, T_FLIP, T_OS = T_ROW + 0.3, T_ROW + 2.4, T_ROW + 4.6

    # oś Win Rate
    OX0, OX1, OY = 2.5, 13.5, 1.15
    fx = lambda p: OX0 + (OX1 - OX0) * p / 100  # noqa: E731
    os_el = []
    os_el.append(ax.add_patch(Rectangle((fx(0), OY - 0.09), fx(50) - fx(0), 0.18, fc=RED, lw=0, alpha=0, zorder=2)))
    os_el.append(ax.add_patch(Rectangle((fx(50), OY - 0.09), fx(100) - fx(50), 0.18, fc=GREEN, lw=0, alpha=0,
                                        zorder=2)))
    pas = ax.add_patch(Rectangle((fx(50), OY - 0.09), fx(56) - fx(50), 0.18, fc=YELLOW, lw=0, alpha=0, zorder=3))
    kreska, = ax.plot([fx(50)] * 2, [OY - 0.42, OY + 0.42], color=FG, lw=4, alpha=0, zorder=4,
                      solid_capstyle="round")
    os_txt = [sc.tekst(fx(0), OY - 0.5, "0%", 20, GREY, "Inter", alpha=0),
              sc.tekst(fx(100), OY - 0.5, "100%", 20, GREY, "Inter", alpha=0),
              sc.tekst(fx(25), OY + 0.42, "strata", 24, RED, "Inter", "semibold", alpha=0),
              sc.tekst(fx(78), OY + 0.42, "zysk", 24, GREEN, "Inter", "semibold", alpha=0),
              sc.tekst(fx(50), OY - 0.62, "50%", 30, FG, alpha=0)]
    koszty = sc.tekst(fx(53), OY + 0.42, "koszty", 20, YELLOW, "Inter", "semibold", ha="left", alpha=0)
    sc.tekst(W - 0.25, 0.2, "ilustracja: ryzyko 1% kapitału na transakcję, bez kosztów", 16, GREY, "Inter",
             ha="right")

    def update(t):
        flip = _ease(lin(t, T_FLIP, T_FLIP + 0.45))
        for i, (p, tx, x, ts) in enumerate(zetony):
            u = _ease(lin(t, ts, ts + 0.3))
            dy = (1 - u) * 0.35
            p.set_y(Y + dy)
            tx.set_position((x + CW / 2, Y + dy + CH / 2))
            w = wyniki[i]
            col = GREEN if w > 0 else RED
            if i == FLIP and flip > 0:
                col = TA.mix(RED, GREEN, flip)
                tx.set_text("+1%" if flip > 0.5 else "−1%")
                s = 1 + 0.12 * np.sin(np.pi * flip)
                p.set_bounds(x - CW * (s - 1) / 2, Y - CH * (s - 1) / 2, CW * s, CH * s)
            p.set_visible(u > 0)
            p.set_edgecolor((*TA.to_rgb(col), u))
            p.set_facecolor((*TA.to_rgb(col), 0.16 * u))
            tx.set_color(col)
            tx.set_alpha(u)
        # licznik na żywo
        n = sum(t >= ts + 0.15 for *_, ts in zetony)
        w_ = [wyniki[i] if not (i == FLIP and flip > 0.5) else 1 for i in range(n)]
        g, s_ = sum(v > 0 for v in w_), sum(v < 0 for v in w_)
        if n:
            wzor.set_text(f"{g} × (+1%) + {s_} × (−1%)")
            tot = g - s_
            duzy.set_text(f"{'+' if tot > 0 else '−' if tot < 0 else ''}{abs(tot)}%")
            duzy.set_color(GREEN if t >= T_FLIP and tot > 0 else GREY)
            duzy.set_alpha(1.0)
            duzy.set_fontsize(86 * (1 + 0.25 * np.sin(np.pi * lin(t, T_FLIP + 0.2, T_FLIP + 0.6))))
        else:
            wzor.set_text("")
            duzy.set_alpha(0)
        a = _ease(lin(t, T_OS, T_OS + 0.6))
        for e in os_el:
            e.set_alpha(a)
        for e in os_txt:
            e.set_alpha(a)
        kreska.set_alpha(_ease(lin(t, T_OS + 0.4, T_OS + 0.8)))
        b = _ease(lin(t, T_OS + 1.3, T_OS + 1.8))
        pas.set_alpha(b)
        koszty.set_alpha(b)

    return sc, update, T_OS + 3.8


# ============================================================
# RUCHOME SCHODY PSUJĄ SHORTY
# ============================================================

def _schodki(x0, y0, x1, y1, krok, faza):
    """Schodki wzdłuż odcinka (x0,y0)–(x1,y1): stopień co `krok` w x, przesunięte o fazę 0..1 (ruch schodów)."""
    a = (y1 - y0) / (x1 - x0)
    xs, ys = [x0], [y0]
    x = x0 + krok * (1 - faza)
    prev_y = y0
    while x < x1:
        xs += [x, x]
        ys += [prev_y, y0 + a * (x - x0)]
        prev_y = y0 + a * (x - x0)
        x += krok
    xs.append(x1)
    ys.append(prev_y)
    return xs, ys


def schody():
    """Ten sam wyścig do ±a oglądany przez longa i shorta. Średni wzrost (schody) przechyla wyścig w górę:
    long częściej trafia TP, short częściej SL. Parametry dzienne jak złoto, TP = SL = 3,4%."""
    a_pct = 3.4
    a = a_pct / 100
    MU, SIG, NDNI, ILE = 0.00044, 0.011, 90, 40
    sciezki = TA._wyscigi(MU, SIG, a, NDNI, ILE, gora=22)
    sc = Scena()
    ax = sc.ax
    sc.tekst(W / 2, 8.25, "RUCHOME SCHODY PSUJĄ SHORTY", 56)
    X0, X1, YM = 2.2, 11.0, 4.3
    SY = 1.95 / a
    fx = lambda d: X0 + (X1 - X0) * np.asarray(d) / NDNI  # noqa: E731
    fy = lambda v: YM + SY * np.asarray(v)  # noqa: E731
    elem_poz = []
    for v, kol_l, kol_s, t_l, t_s in [(a, GREEN, RED, "LONG: TAKE PROFIT", "SHORT: STOP LOSS"),
                                      (-a, RED, GREEN, "LONG: STOP LOSS", "SHORT: TAKE PROFIT")]:
        l, = ax.plot([X0, X1], [fy(v)] * 2, color=GREY, lw=2.5, alpha=0, zorder=2)
        s = 1 if v > 0 else -1
        e1 = sc.tekst(X0 + 0.1, fy(v) + s * 0.32, t_l, 22, kol_l, "Inter", "semibold", ha="left", alpha=0)
        e2 = sc.tekst(X0 + 0.1, fy(v) + s * 0.72, t_s, 22, kol_s, "Inter", "semibold", ha="left", alpha=0)
        e3 = sc.tekst(X1 + 0.1, fy(v), f"{'+' if v > 0 else '−'}{pl(a_pct)}%", 22, GREY, "Inter", ha="left",
                      alpha=0)
        elem_poz += [l, e1, e2, e3]
    wej, = ax.plot([X0], [YM], "o", ms=16, color=FG, mec=BG, mew=2.5, zorder=8, alpha=0)
    twej = sc.tekst(X0 - 0.15, YM, "WEJŚCIE", 20, FG, "Inter", "semibold", ha="right", alpha=0)
    # schody: średni wzrost od wejścia; stopnie jadą w górę jak ruchome schody
    D_SCH = 75                                         # schody kończą się tuż pod TP longa
    SX1, SY1 = fx(D_SCH), fy(MU * D_SCH)
    sch_ln, = ax.plot([], [], color=YELLOW, lw=3, alpha=0.9, zorder=3, solid_joinstyle="miter")
    D_TXT = 0.62 * NDNI
    stxt = sc.tekst(fx(D_TXT) + 0.15, fy(MU * D_TXT) - 0.45, "ruchome schody", 26, YELLOW, ha="left", alpha=0,
                    zorder=9, path_effects=[pe.withStroke(linewidth=8, foreground=BG)])
    linie = []
    T0, ODST, TEMPO = 3.4, 0.19, 75.0
    for i, p in enumerate(sciezki):
        kol = GREEN if p[-1] > 0 else RED
        lnk = Linia(ax, fx(np.arange(len(p))), fy(p), color=kol, lw=2.2, zorder=4)
        kr, = ax.plot([fx(len(p) - 1)], [fy(p[-1])], "o", ms=9, color=kol, mec=BG, mew=1.5, zorder=5, alpha=0)
        ts = T0 + ODST * i
        linie.append((lnk, kr, ts, ts + (len(p) - 1) / TEMPO, p[-1] > 0))
    T_KON = max(l[3] for l in linie)
    PX0 = 12.3
    sc.tekst(PX0, 6.35, "LONG", 40, GREEN, ha="left")
    sc.tekst(PX0, 3.75, "SHORT", 40, RED, ha="left")
    lt = sc.tekst(PX0, 5.65, "", 24, GREY, "Inter", ha="left")
    st = sc.tekst(PX0, 3.05, "", 24, GREY, "Inter", ha="left")
    lp = sc.tekst(PX0, 4.85, "", 54, GREEN, ha="left", alpha=0)
    sp = sc.tekst(PX0, 2.25, "", 54, RED, ha="left", alpha=0)
    sc.tekst(W / 2, 0.3, f"symulacja: dzienne wahania i średni wzrost jak złoto · TP = SL = {pl(a_pct)}% · "
             f"{ILE} losowych wejść", 16, GREY, "Inter")

    def update(t):
        a1 = gladko(t, 0.3, 0.8)
        for e in elem_poz:
            e.set_alpha(a1 * (0.9 if hasattr(e, "get_xydata") else 1))
        wej.set_alpha(a1)
        twej.set_alpha(a1)
        # schody wysuwają się od wejścia, potem stopnie płyną w górę (pełny stopień na 1,2 s)
        u = lin(t, 1.4, 2.8)
        if u > 0:
            xe = X0 + (SX1 - X0) * u
            ye = YM + (SY1 - YM) * u
            xs, ys = _schodki(X0, YM, xe, ye, 0.55, (t / 1.2) % 1)
            sch_ln.set_data(xs, ys)
        else:
            sch_ln.set_data([], [])
        stxt.set_alpha(gladko(t, 2.6, 3.0))
        n = g = 0
        for lnk, kr, ts, te, up in linie:
            lnk.do(lin(t, ts, te))
            if t >= te:
                n += 1
                g += up
                lnk.ln.set_alpha(1 - 0.72 * lin(t, te, te + 0.6))
                kr.set_alpha(1 - 0.6 * lin(t, te, te + 0.6))
            else:
                lnk.ln.set_alpha(1)
                kr.set_alpha(0)
        lt.set_text(f"trafia TP: {g} z {n}" if n else "")
        st.set_text(f"trafia TP: {n - g} z {n}" if n else "")
        b = gladko(t, T_KON + 0.3, T_KON + 0.7)
        lp.set_text(proc0(100 * g / max(n, 1)))
        sp.set_text(proc0(100 * (n - g) / max(n, 1)))
        lp.set_alpha(b)
        sp.set_alpha(b)

    return sc, update, T_KON + 2.5


SCENY = {"prog_50": prog_50, "schody": schody}


if __name__ == "__main__":
    import matplotlib.pyplot as plt
    from matplotlib.animation import FFMpegWriter
    out = Path(__file__).resolve().parents[2] / "nagrania" / "_podglad_dodatki"
    out.mkdir(parents=True, exist_ok=True)
    for nazwa in [a for a in ARGV if not a.startswith("--")] or list(SCENY):
        sc, update, czas = SCENY[nazwa]()
        if "--png" in ARGV:
            update(czas)
            sc.fig.savefig(out / f"{nazwa}.png", facecolor=BG)
        else:
            import zasady_animacja as Z
            Z.ffmpeg_ok()
            w = FFMpegWriter(fps=30, codec="libx264", bitrate=12000, extra_args=Z.YUV_BT709)
            with w.saving(sc.fig, str(out / f"{nazwa}.mp4"), dpi=100):
                for k in range(int(round(czas * 30))):
                    update(k / 30)
                    w.grab_frame(facecolor=BG)
        plt.close(sc.fig)
        print(out / nazwa)
