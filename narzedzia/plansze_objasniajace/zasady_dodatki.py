"""Sceny dopinane na końcu animacji zasad (zasady_animacja.py), osobno dla wybranych strategii.

  prog_50  TP 1:1: każda wygrana daje tyle, ile zabiera przegrana, więc 5 z 10 to zero,
           6 z 10 to już zysk; na osi Win Rate próg 50% i pas „koszty” tuż nad nim.
  schody   Ruchome schody psują shorty: 30 shortów na losowym wykresie bez schodów (połowa trafia TP),
           potem ten sam losowy ruch dostaje stały wzrost: wachlarz ścieżek przechyla się w górę, część
           shortów zamiast TP łapie SL (obok ich droga bez schodów), Win Rate shorta spada pod 50% (symulacja).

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
from trend_animacje import BG, FG, GREEN, RED, GREY, YELLOW, W, Scena, lin, gladko, pl, proc0  # noqa: E402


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
    T_FLIP, T_OS = T_ROW + 2.4, T_ROW + 4.6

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


# parametry symulacji: dzienne wahania jak indeks akcji, schody = stały wzrost, TP = SL
SCH_SIG, SCH_MU, SCH_A = 0.011, 0.0006, 0.05      # 1,1% dziennie, +0,06% dziennie (ok. 15% rocznie), ±5%
SCH_N, SCH_DNI = 30, 100                           # wejść short, dni na osi


def _sciezki_schodow(dol0=15, dol1=11, seed0=0):
    """Skumulowany szum (bez dryfu) dla SCH_N wejść. Ziarno dobrane tak, że bez schodów dokładnie dol0 z SCH_N
    ścieżek najpierw dochodzi do −a (TP shorta), a ze schodami dokładnie dol1 (teoria: 1 / (1 + exp(2μa/σ²))
    ≈ 38%), i każda ścieżka rozstrzyga się w SCH_DNI dniach przy każdej sile schodów 0–1."""
    ks = np.linspace(0, 1, 41)
    t = np.arange(SCH_DNI + 1)
    for seed in range(seed0, seed0 + 50000):
        rng = np.random.default_rng(seed)
        z = np.c_[np.zeros(SCH_N), np.cumsum(rng.normal(0, SCH_SIG, (SCH_N, SCH_DNI)), axis=1)]
        dol = []
        for k in ks:
            x = z + SCH_MU * k * t
            hit = np.abs(x) >= SCH_A
            if not hit.any(axis=1).all():
                break
            first = hit.argmax(axis=1)
            dol.append(int((x[np.arange(SCH_N), first] < 0).sum()))
        if len(dol) == len(ks) and dol[0] == dol0 and dol[-1] == dol1:
            return z
    raise ValueError("nie znaleziono ziarna")


def _do_dotkniecia(z, k):
    """Ścieżka z dryfem k·μ ucięta na pierwszym dotknięciu ±a (ostatni punkt dokładnie na ±a)."""
    t = np.arange(len(z))
    x = z + SCH_MU * k * t
    i = int(np.argmax(np.abs(x) >= SCH_A))
    x = x[:i + 1].copy()
    x[-1] = SCH_A if x[-1] > 0 else -SCH_A
    return x


def schody():
    """Ruchome schody psują shorty. Najpierw 30 shortów na wykresie bez schodów (połowa trafia TP),
    potem ten sam losowy ruch dostaje schody: cały wachlarz ścieżek przechyla się w górę, część shortów
    zamiast TP łapie SL (błysk), Win Rate shorta zjeżdża pod 50%. Symulacja, parametry w stopce."""
    Z = _sciezki_schodow()
    sc = Scena()
    ax = sc.ax
    sc.tekst(W / 2, 8.3, "RUCHOME SCHODY PSUJĄ SHORTY", 56)
    X0, X1, YM = 1.75, 9.95, 4.15
    SY = 2.05 / SCH_A
    fx = lambda d: X0 + (X1 - X0) * np.asarray(d, float) / SCH_DNI  # noqa: E731
    fy = lambda v: YM + SY * np.asarray(v, float)  # noqa: E731
    Y_SL, Y_TP = fy(SCH_A), fy(-SCH_A)

    # poziomy SL i TP shorta
    stale = []
    for y, kol, napis in [(Y_SL, RED, "SL SHORTA"), (Y_TP, GREEN, "TP SHORTA")]:
        stale.append(ax.plot([X0, X1], [y, y], color=kol, lw=2.4, alpha=0, zorder=2)[0])
        stale.append(sc.tekst(X1 + 0.12, y + 0.02, napis, 20, kol, "Inter", "bold", ha="left", alpha=0))
        stale.append(sc.tekst(X1 + 0.12, y - 0.36, f"{'+' if y > YM else '−'}{pl(100 * SCH_A, 0)}%", 18, GREY,
                              "Inter", ha="left", alpha=0))
    wej, = ax.plot([X0], [YM], "o", ms=15, color=FG, mec=BG, mew=2.5, zorder=9, alpha=0)
    twej = sc.tekst(X0 - 0.2, YM, "SHORT", 22, RED, ha="right", alpha=0)

    # podłoga (bez schodów) i ruchome schody
    podloga, = ax.plot([X0, X1], [YM, YM], color=GREY, lw=2, ls=(0, (5, 5)), alpha=0, zorder=1)
    sch_ln, = ax.plot([], [], color=YELLOW, lw=3.2, zorder=3, solid_joinstyle="miter", solid_capstyle="butt")
    sch_fill = ax.fill([X0], [YM], color=YELLOW, alpha=0, lw=0, zorder=1)[0]
    sch_txt = sc.tekst(0, 0, "ruchome schody", 26, YELLOW, alpha=0, zorder=10,
                       path_effects=[pe.withStroke(linewidth=8, foreground=BG)])

    # etykieta fazy
    faza = [sc.tekst(X0, 7.25, s, 22, col, "Inter", "bold", ha="left", alpha=0,
                     bbox=dict(boxstyle="round,pad=0.45,rounding_size=0.6", fc="none", ec=col, lw=2))
            for s, col in [("BEZ SCHODÓW", GREY), ("ZE SCHODAMI", YELLOW)]]

    # ścieżki: rysowanie bez schodów, potem przechył
    T_SC0, ODST, TEMPO = 0.9, 0.11, 95.0
    sciezki = []
    for i, z in enumerate(Z):
        x0 = _do_dotkniecia(z, 0.0)
        ln, = ax.plot([], [], lw=2.0, zorder=4, solid_capstyle="round", solid_joinstyle="round")
        kr, = ax.plot([], [], "o", ms=8, mec=BG, mew=1.4, zorder=6)
        duch, = ax.plot(fx(np.arange(len(x0))), fy(x0), color=GREEN, lw=1.8, ls=(0, (4, 3)), alpha=0, zorder=3)
        ts = T_SC0 + ODST * i
        # przy jakiej sile schodów ten short zmienia wynik (TP → SL); schody tylko podnoszą ścieżkę,
        # więc zmiana jest najwyżej jedna i zawsze w tę stronę
        k_flip = None
        if x0[-1] < 0:
            for k in np.linspace(0, 1, 401):
                if _do_dotkniecia(z, k)[-1] > 0:
                    k_flip = k
                    break
        sciezki.append(dict(z=z, x0=x0, ln=ln, kr=kr, duch=duch, ts=ts, te=ts + (len(x0) - 1) / TEMPO,
                            k_flip=k_flip))
    T_RYS = max(s["te"] for s in sciezki)
    T_FAZA = T_RYS + 0.5            # zmiana etykiety
    TM0, TM1 = T_FAZA + 0.6, T_FAZA + 3.6
    T_KON = TM1 + 3.6
    tt = np.linspace(TM0, TM1, 3001)
    kk = np.array([gladko(t, TM0, TM1) for t in tt])
    for s in sciezki:
        s["t_flip"] = float(tt[np.argmax(kk >= s["k_flip"])]) if s["k_flip"] is not None else None

    # prawa kolumna: liczniki
    PX = 12.0
    sc.tekst(PX, 6.75, "SHORT", 46, RED, ha="left")
    s_licz = sc.tekst(PX, 6.05, "", 22, GREY, "Inter", ha="left")
    s_duzy = sc.tekst(PX - 0.04, 4.95, "", 100, FG, ha="left", alpha=0)
    s_przed = sc.tekst(PX, 4.0, "bez schodów: 50%", 20, GREY, "Inter", ha="left", alpha=0)
    s_flip = sc.tekst(PX, 3.55, "", 20, RED, "Inter", "semibold", ha="left", alpha=0)
    l_txt = sc.tekst(PX, 2.85, "", 22, GREEN, "Inter", "semibold", ha="left", alpha=0)
    # oś Win Rate (jak w scenie z progiem 50%)
    AX0, AX1, AY = PX, 15.6, 1.3
    fwr = lambda p: AX0 + (AX1 - AX0) * p / 100  # noqa: E731
    os_el = [ax.add_patch(Rectangle((fwr(0), AY - 0.06), fwr(50) - fwr(0), 0.12, fc=RED, lw=0, alpha=0, zorder=2)),
             ax.add_patch(Rectangle((fwr(50), AY - 0.06), fwr(100) - fwr(50), 0.12, fc=GREEN, lw=0, alpha=0,
                                    zorder=2)),
             ax.plot([fwr(50)] * 2, [AY - 0.3, AY + 0.3], color=FG, lw=3, alpha=0, zorder=3)[0],
             sc.tekst(fwr(50), AY - 0.55, "50%", 22, FG, alpha=0),
             sc.tekst(AX0, AY + 0.42, "WIN RATE SHORTA", 15, GREY, "Inter", "semibold", ha="left", alpha=0)]
    wr_dot, = ax.plot([fwr(50)], [AY], "o", ms=17, color=FG, mec=BG, mew=2.5, zorder=5, alpha=0)

    sc.tekst(W / 2, 0.32, f"symulacja: te same losowe wahania (1,1% dziennie), schody = stały wzrost ok. 15% rocznie"
             f" · TP = SL = {pl(100 * SCH_A, 0)}% · {SCH_N} shortów", 16, GREY, "Inter")

    def update(t):
        a1 = gladko(t, 0.2, 0.7)
        for e in stale:
            e.set_alpha(a1 * (0.85 if hasattr(e, "get_xydata") else 1))
        wej.set_alpha(a1)
        twej.set_alpha(a1)
        podloga.set_alpha(0.8 * gladko(t, 0.4, 0.9))
        # etykieta fazy
        f2 = gladko(t, T_FAZA, T_FAZA + 0.4)
        for e, al in zip(faza, (gladko(t, 0.3, 0.8) * (1 - f2), f2)):
            e.set_alpha(al)
            e.get_bbox_patch().set_alpha(al)
        k = gladko(t, TM0, TM1)
        # schody: rosną z podłogi, stopnie jadą w górę; kończą się na poziomie SL shorta
        if k > 0.002:
            d_end = min(SCH_DNI, SCH_A / (SCH_MU * k))
            xe, ye = fx(d_end), fy(SCH_MU * k * d_end)
            xs, ys = _schodki(X0, YM, xe, ye, 0.5, (t / 1.1) % 1)
            sch_ln.set_data(xs, ys)
            sch_ln.set_alpha(min(1.0, k * 4))
            sch_fill.set_xy(np.c_[np.r_[xs, xe, X0], np.r_[ys, YM, YM]])
            sch_fill.set_alpha(0.10 * min(1.0, k * 4))
            sch_txt.set_position((fx(0.55 * d_end) + 0.35, fy(SCH_MU * k * 0.55 * d_end) + 0.55))
            sch_txt.set_alpha(gladko(t, TM0 + 0.8, TM0 + 1.4))
        else:
            sch_ln.set_data([], [])
            sch_fill.set_alpha(0)
            sch_txt.set_alpha(0)
        n = dol = flipy = 0
        for s in sciezki:
            if t < s["ts"]:
                s["ln"].set_data([], [])
                s["kr"].set_data([], [])
                continue
            if k > 0:
                x = _do_dotkniecia(s["z"], k)
                u = 1.0
            else:
                x = s["x0"]
                u = lin(t, s["ts"], s["te"])
            m = max(1, int(np.ceil(u * (len(x) - 1))))
            xs = fx(np.arange(m + 1))
            ys = fy(x[:m + 1])
            if u < 1:                                   # część odcinka do bieżącego dnia
                f = u * (len(x) - 1) - (m - 1)
                xs[-1] = xs[-2] + (xs[-1] - xs[-2]) * f
                ys[-1] = ys[-2] + (ys[-1] - ys[-2]) * f
            s["ln"].set_data(xs, ys)
            gotowa = u >= 1
            gora = x[-1] > 0
            kol = RED if gora else GREEN
            blysk = 0.0
            if s["t_flip"] is not None and t >= s["t_flip"]:
                blysk = 1 - lin(t, s["t_flip"], s["t_flip"] + 0.7)
                flipy += 1
            zepsuty = s["t_flip"] is not None and t >= s["t_flip"]
            s["ln"].set_color(TA.mix(kol, FG, 0.8 * blysk))
            s["ln"].set_linewidth((3.0 if zepsuty else 2.0) + 3.0 * blysk)
            dim = 0.0 if not gotowa else lin(t, s["te"], s["te"] + 0.5)
            # po przechyle: shorty zepsute przez schody zostają wyraźne (obok ich droga bez schodów),
            # reszta przygasa
            s["ln"].set_alpha(1.0 if zepsuty else 1 - 0.55 * dim - 0.25 * gladko(t, TM1, TM1 + 0.8))
            s["ln"].set_zorder(5 if zepsuty else 4)
            s["duch"].set_alpha(0.75 * lin(t, s["t_flip"], s["t_flip"] + 0.5) if zepsuty else 0.0)
            if gotowa:
                s["kr"].set_data([xs[-1]], [ys[-1]])
                s["kr"].set_color(kol)
                s["kr"].set_markeredgecolor(BG)
                s["kr"].set_markersize(8 + 9 * blysk)
                n += 1
                dol += not gora
            else:
                s["kr"].set_data([], [])
        if n:
            s_licz.set_text(f"trafia TP: {dol} z {n}")
            pr = 100 * dol / n
            s_duzy.set_text(proc0(pr))
            s_duzy.set_color(RED if pr < 49.5 else FG)
            s_duzy.set_alpha(1.0)
            l_txt.set_text(f"long: TP w {n - dol} z {n} ({proc0(100 * (n - dol) / n)})")
            l_txt.set_alpha(gladko(t, TM0, TM0 + 0.5))
        else:
            s_licz.set_text("")
            s_duzy.set_alpha(0)
        s_przed.set_alpha(gladko(t, TM0, TM0 + 0.5))
        s_flip.set_text(f"{flipy} {'short' if flipy == 1 else 'shorty' if 2 <= flipy % 10 <= 4 and not 12 <= flipy % 100 <= 14 else 'shortów'}: z TP na SL"
                        if flipy else "")
        s_flip.set_alpha(1.0 if flipy else 0.0)
        b = gladko(t, T_RYS - 0.2, T_RYS + 0.4)
        for e in os_el:
            e.set_alpha(b)
        wr_dot.set_alpha(b)
        if n:
            wr = 100 * dol / n if t >= T_RYS else 50.0
            wr_dot.set_xdata([fwr(wr)])
            wr_dot.set_color(RED if wr < 49.5 else FG)

    return sc, update, T_KON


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
