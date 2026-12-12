"""Animacje do wniosków na końcu odcinka TikTok (Kamil, 2026-12-10) — liczone z wyników TickTestera.

Sceny (nowe pliki obok tiktok_zakonczenie.py; nic nie jest kasowane ani przenoszone,
ponowne uruchomienie nadpisuje te same nazwy):
    nagrania/TikTok/zakonczenie/6_seria_strat.mp4  — licznik najdłuższej serii strat + strategia, rynek, interwał
    nagrania/TikTok/zakonczenie/7_koszty.mp4       — krzywa kapitału przed kosztami i po kosztach (niski interwał)
    nagrania/TikTok/zakonczenie/8_cloud_ma.mp4     — Cloud MA: 6 kombinacji, na plusie podświetlone
    nagrania/TikTok/zakonczenie/9_checklista.mp4   — liczba transakcji, Risk to Reward, koszty
    + PNG ostatniej klatki (ta sama nazwa).

Dane: nagrania/TikTok/<Strategia>/wyniki/ (podsumowanie_*.csv i *_transakcje.csv z run_all_assets.py).
Najdłuższa seria = kolumna seria_strat (po kosztach) ze wszystkich podsumowań TikToka.
„Przed kosztami” = te same transakcje bez prowizji i bez poślizgu 1 tick (kapitalizacja liczona od nowa).
Spread zostaje w cenach Bid/Ask, dlatego domyślnie bierzemy BTCUSDT (spread ~1 tick, koszt = prowizja 0,05%).

Użycie (z głównego folderu repo):
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py                    # wszystkie 4 sceny
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --tylko 7_koszty
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --kandydaci        # lista kombinacji do sceny kosztów
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --koszty EMA9_VWAP BTCUSDT 5min
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --png              # tylko PNG
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --testowe          # podgląd na wymyślonych danych
                                                                               # (nazwy z dopiskiem _dane_testowe)
"""
from __future__ import annotations

import math
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jezyk  # noqa: E402  (--lang en: napisy po angielsku, zapis do nagrania/TikTok_ENG/)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))
import tiktok_zakonczenie as tz  # noqa: E402
from tiktok_zakonczenie import (BG, DIM, EDGE, FPS, GR, GREY, H, RD, TILE, W, WH, YE, anton, cl, ease,  # noqa: E402
                                inter, mix, napis, najazd, nowa, tytul)

TIKTOK = ROOT / "nagrania" / "TikTok"
OUT = jezyk.sciezka(TIKTOK / "zakonczenie")   # wyniki z TikTok/, zapis po angielsku do TikTok_ENG/

NAZWY = {
    "LuxAlgo_SR_Breaks_MSTS": "LuxAlgo S/R Breaks + MSTS",
    "EMA9": "EMA 9",
    "SR_Retest": "SR Retest",
    "CloudMA_EMA30_74": "Cloud MA EMA 30/74",
    "RSI6_80_20": "RSI 6 (80/20) RR 2:1",
    "SFP_Volume": "SFP + Volume",
    "SSL_IFVG": "SSL + IFVG",
    "EMA9_VWAP": "EMA 9 × VWAP",
    "BigBeluga_Stoch_80percent": "BigBeluga Two-Pole + Stoch",
}
SYMBOL = {"Bitcoin": "BTCUSD", "BTCUSDT": "BTCUSDT", "XAUUSD": "XAUUSD", "EURUSD": "EURUSD",
          "Brent": "BRENT", "US500": "US500"}
CLOUD = "CloudMA_EMA30_74"


def tf_label(tf: str) -> str:
    if tf.endswith("min"):
        return f"{tf[:-3]} min"
    if tf.endswith("h"):
        return f"{tf[:-1]} h"
    return tf


def liczba(x: float, miejsca=0) -> str:
    s = f"{x:,.{miejsca}f}".replace(",", " ").replace(".", ",")
    return s.replace("-", "−")


# ================================================================ dane
def _csv(path):
    return pd.read_csv(path, sep=";", decimal=",")


def podsumowania() -> pd.DataFrame:
    """Wszystkie wiersze OK z podsumowań TikToka + kolumna strategia (folder)."""
    rows = []
    for folder in sorted(p for p in TIKTOK.iterdir() if p.is_dir() and p.name in NAZWY):
        for f in sorted((folder / "wyniki").glob("podsumowanie_*.csv")):
            df = _csv(f)
            df = df[df.get("status", "OK") == "OK"].copy()
            df["strategia"] = folder.name
            df["plik"] = str(f)
            rows.append(df)
    if not rows:
        sys.exit("Brak nagrania/TikTok/*/wyniki/podsumowanie_*.csv — odpal u siebie, gdzie są wyniki, "
                 "albo dodaj --testowe.")
    return pd.concat(rows, ignore_index=True)


def transakcje(strategia: str, asset: str, tf: str) -> pd.DataFrame:
    pliki = sorted((TIKTOK / strategia / "wyniki").glob(f"*_{asset.replace(' ', '_')}_{tf}_*_transakcje.csv"))
    if not pliki:
        raise FileNotFoundError(f"brak *_{asset}_{tf}_*_transakcje.csv w {strategia}/wyniki/")
    df = _csv(pliki[0])
    df["exit_time"] = pd.to_datetime(df["exit_time"], utc=True, errors="coerce")
    return df.sort_values("exit_time", kind="stable").reset_index(drop=True)


def krzywe(tr: pd.DataFrame, asset: str, start=10_000.0):
    """(czasy, kapitał po kosztach, kapitał przed kosztami). Przed = bez prowizji i bez poślizgu,
    przy tej samej wielkości pozycji względem kapitału (kapitalizacja od nowa)."""
    from narzedzia.tick_config import SLIPPAGE_TICKS, TICK_SIZE
    tick = TICK_SIZE.get(asset, 0.0) * SLIPPAGE_TICKS
    net = tr["net_pnl"].to_numpy(float)
    po = tr["capital"].to_numpy(float)
    przed_trans = po - net  # kapitał przed transakcją
    brutto = tr["gross_pnl"].to_numpy(float) + 2 * tick * tr["quantity"].abs().to_numpy(float)
    r = brutto / przed_trans
    przed = start * np.cumprod(1 + r)
    t = tr["exit_time"]
    return t, np.concatenate([[start], po]), np.concatenate([[start], przed])


def kandydaci(df: pd.DataFrame) -> pd.DataFrame:
    """Kombinacje do sceny kosztów: PF < 1, dużo transakcji; ocena = przepaść przed/po kosztach."""
    out = []
    for _, w in df.iterrows():
        if w["trades"] < 500:
            continue
        try:
            tr = transakcje(w["strategia"], w["asset"], w["timeframe"])
        except FileNotFoundError:
            continue
        _, po, przed = krzywe(tr, w["asset"])
        out.append({"strategia": w["strategia"], "asset": w["asset"], "timeframe": w["timeframe"],
                    "trades": int(w["trades"]), "profit_factor": w["profit_factor"],
                    "po_kosztach_%": round((po[-1] / po[0] - 1) * 100, 1),
                    "przed_kosztami_%": round((przed[-1] / przed[0] - 1) * 100, 1)})
    k = pd.DataFrame(out)
    if k.empty:
        sys.exit("Brak kombinacji z ≥500 transakcjami i plikiem *_transakcje.csv.")
    k["przepasc"] = np.log((100 + k["przed_kosztami_%"]) / (100 + k["po_kosztach_%"]).clip(lower=0.01))
    return k.sort_values(["przepasc"], ascending=False).reset_index(drop=True)


def wybierz_koszty(df, wybor):
    if wybor:
        s, a, tf = wybor
        return s, a, tf
    k = kandydaci(df)
    btc = k[(k["asset"] == "BTCUSDT") & (k["profit_factor"] < 1)]
    w = (btc if not btc.empty else k).iloc[0]
    print(f"scena kosztów: {w['strategia']} {w['asset']} {w['timeframe']} "
          f"({w['trades']} transakcji; inne: --kandydaci / --koszty)")
    return w["strategia"], w["asset"], w["timeframe"]


# ---------------------------------------------------------------- dane testowe (podgląd)
def dane_testowe():
    rnd = np.random.default_rng(3)
    rows = []
    for s in NAZWY:
        assets = ["BTCUSDT", "EURUSD"] if s == CLOUD else ["XAUUSD", "BTCUSDT", "EURUSD", "Brent", "US500"]
        for a in assets:
            for tf in (["15min", "1h", "4h"] if s == CLOUD else ["5min"]):
                rows.append({"strategia": s, "asset": a, "timeframe": tf, "trades": 3000,
                             "profit_factor": 0.8, "return_%": -40.0, "seria_strat": int(rnd.integers(10, 40))})
    df = pd.DataFrame(rows)
    df.loc[(df.strategia == "EMA9_VWAP") & (df.asset == "XAUUSD"), "seria_strat"] = 84
    cm = df.strategia == CLOUD
    df.loc[cm, ["return_%", "profit_factor"]] = [[-18.4, 0.88], [31.7, 1.24], [3.2, 1.03],
                                                [-22.0, 0.84], [-9.5, 0.93], [-4.1, 0.97]]
    # transakcje: lekki plus przed kosztami, prowizja zjada
    n = 4200
    r_przed = rnd.normal(0.00012, 0.006, n)
    r_po = r_przed - 0.0004
    cap = 10_000 * np.cumprod(1 + r_po)
    before = np.concatenate([[10_000], cap[:-1]])
    tr = pd.DataFrame({"exit_time": pd.date_range("2021-01-02", "2025-12-30", periods=n, tz="UTC"),
                       "net_pnl": before * r_po, "gross_pnl": before * r_przed, "capital": cap,
                       "quantity": 0.0})
    return df, ("EMA9_VWAP", "BTCUSDT", "5min"), tr


# ================================================================ 6. seria strat
class Seria:
    def __init__(self, df):
        w = df.loc[df["seria_strat"].astype(float).idxmax()]
        self.n = int(w["seria_strat"])
        self.podpis = (NAZWY[w["strategia"]], SYMBOL.get(w["asset"], w["asset"]), tf_label(w["timeframe"]))
        print(f"najdłuższa seria: {self.n} — {' | '.join(self.podpis)}")

    def __call__(self, t, dur):
        im, d = nowa()
        tytul(d, "NAJDŁUŻSZA SERIA STRAT", t)
        n = self.n
        g = ease((t - 0.5) / 3.0)  # licznik 0,5–3,5 s
        k = round(n * g)
        # kafelki: jeden = jedna stratna pozycja
        cols = 14 if n > 40 else 10
        rows = math.ceil(n / cols)
        s, gap = 46, 12
        bw = cols * s + (cols - 1) * gap
        x0, y0 = (W - bw) / 2, 230
        for i in range(n):
            x, y = x0 + (i % cols) * (s + gap), y0 + (i // cols) * (s + gap)
            if i < k:
                d.rounded_rectangle([x, y, x + s, y + s], radius=8, fill=RD)
            else:
                d.rounded_rectangle([x, y, x + s, y + s], radius=8, outline=mix(BG, TILE, ease(t / 0.5)), width=2)
        yb = y0 + rows * (s + gap) + 30
        f = anton(200)
        napis(d, (W / 2, yb), str(k), f, RD, ease((t - 0.4) / 0.3), "mt")
        a = ease((t - 3.4) / 0.5)
        napis(d, (W / 2, yb + 255), "stratnych pozycji z rzędu", inter(46, "Regular"), WH, a, "mt")
        a = ease((t - 3.9) / 0.5)
        napis(d, (W / 2, yb + 335), "   |   ".join(self.podpis), inter(38, "SemiBold"), GREY, a, "mt")
        return najazd(im, t, dur, 0.02)


# ================================================================ 7. przed / po kosztach
class Koszty:
    def __init__(self, df, wybor, tr=None):
        s, a, tf = wybor
        if tr is None:
            tr = transakcje(s, a, tf)
        t, po, przed = krzywe(tr, a)
        self.n_tr = len(tr)
        wins = tr.loc[tr["net_pnl"] > 0, "net_pnl"].sum()
        loss = -tr.loc[tr["net_pnl"] < 0, "net_pnl"].sum()
        self.pf = wins / loss if loss else float("inf")
        self.podpis = (NAZWY.get(s, s), SYMBOL.get(a, a), tf_label(tf))
        # do ≤ 1200 punktów
        idx = np.unique(np.linspace(0, len(po) - 1, min(1200, len(po))).astype(int))
        self.po, self.przed = po[idx], przed[idx]
        czasy = pd.concat([pd.Series([t.iloc[0]]), t], ignore_index=True).iloc[idx]
        self.lata = czasy.dt.year.to_numpy()
        lo = min(self.po.min(), self.przed.min(), 10_000)
        hi = max(self.po.max(), self.przed.max(), 10_000)
        pad = (hi - lo) * 0.08
        self.lo, self.hi = lo - pad, hi + pad
        self.X0, self.X1, self.Y0, self.Y1 = 260, 1450, 250, 840
        print(f"koszty: {' | '.join(self.podpis)}: {self.n_tr} transakcji, PF {self.pf:.2f}, "
              f"przed {przed[-1]:.0f} / po {po[-1]:.0f} USD")

    def xy(self, i, v):
        x = self.X0 + (self.X1 - self.X0) * i / (len(self.po) - 1)
        y = self.Y1 - (self.Y1 - self.Y0) * (v - self.lo) / (self.hi - self.lo)
        return x, y

    def __call__(self, t, dur):
        im, d = nowa()
        tytul(d, "PRZED KOSZTAMI I PO KOSZTACH", t, y=50, px=72)
        a0 = ease((t - 0.2) / 0.5)
        napis(d, (W / 2, 150), "   |   ".join(self.podpis), inter(34, "SemiBold"), GREY, a0, "mt")
        fs = inter(24, "Regular")
        # siatka: poziom startowy i lata
        y10 = self.xy(0, 10_000)[1]
        for x in range(self.X0, self.X1, 24):
            d.line([x, y10, x + 12, y10], fill=mix(BG, DIM, a0), width=2)
        napis(d, (self.X0 - 20, y10), "10 000 USD", fs, GREY, a0, "rm")
        for j in range(1, len(self.lata)):
            if self.lata[j] != self.lata[j - 1] or j == 1:
                x = self.xy(j, 0)[0]
                napis(d, (x, self.Y1 + 24), str(self.lata[j]), fs, GREY, a0, "mt")
        # krzywe rysują się w stałym tempie 0,6–4,6 s
        g = cl((t - 0.6) / 4.0)
        n = max(2, int(len(self.po) * g))
        if g > 0:
            pp = [self.xy(i, v) for i, v in enumerate(self.przed[:n])]
            pk = [self.xy(i, v) for i, v in enumerate(self.po[:n])]
            d.line(pp, fill=WH, width=5, joint="curve")
            d.line(pk, fill=RD, width=5, joint="curve")
            for (x, y), k in ((pp[-1], WH), (pk[-1], RD)):
                d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=k)
            a = ease((t - 4.6) / 0.4)
            fl = inter(32, "SemiBold")
            yp, yk = pp[-1][1], pk[-1][1]
            if abs(yp - yk) < 110:  # podpisy nie nachodzą
                m = (yp + yk) / 2
                yp, yk = (m - 55, m + 55) if yp <= yk else (m + 55, m - 55)
            fz = anton(48)
            for yy, opis, v, k in ((yp, "przed kosztami", self.przed[-1], WH), (yk, "po kosztach", self.po[-1], RD)):
                napis(d, (self.X1 + 34, yy - 4), opis, fl, k, a, "ls")
                napis(d, (self.X1 + 34, yy + 4), f"{liczba(v)} USD", fz, k, a, "lt")
        a = ease((t - 5.0) / 0.5)
        f = anton(64)
        lewy = f"{liczba(self.n_tr)} transakcji"
        prawy = f"Profit Factor {self.pf:.2f}".replace(".", ",")
        sep = "     |     "
        wl, ws, wp = (d.textlength(s, font=f) for s in (lewy, sep, prawy))
        xs = (W - wl - ws - wp) / 2
        napis(d, (xs, H - 55), lewy, f, WH, a, "ls")
        napis(d, (xs + wl, H - 55), sep, f, DIM, a, "ls")
        napis(d, (xs + wl + ws, H - 55), prawy, f, tz.pf_kolor(self.pf), a, "ls")
        return im


# ================================================================ 8. Cloud MA
class Cloud:
    def __init__(self, df):
        c = df[df["strategia"] == CLOUD]
        if c.empty:
            sys.exit("Brak podsumowania Cloud MA (nagrania/TikTok/CloudMA_EMA30_74/wyniki/).")
        self.assets = list(dict.fromkeys(c["asset"]))
        self.tfs = list(dict.fromkeys(c["timeframe"]))
        self.w = {(r["asset"], r["timeframe"]): (float(r["return_%"]), float(r["profit_factor"]))
                  for _, r in c.iterrows()}
        plus = [k for k, v in self.w.items() if v[0] > 0]
        self.plus = len(plus)
        self.naj = max(plus, key=lambda k: self.w[k][0]) if plus else None
        print(f"Cloud MA: {self.plus}/{len(self.w)} na plusie, najlepsza {self.naj}")
        self._glow = None

    def __call__(self, t, dur):
        im, d = nowa()
        tytul(d, NAZWY[CLOUD].upper(), t, y=50)
        CW, CH, G, LW = 420, 150, 24, 220
        n = len(self.assets)
        L = (W - (LW + G + n * (CW + G) - G)) / 2
        X0, Y0 = L + LW + G, 330
        a = ease((t - 0.2) / 0.5)
        for j, asset in enumerate(self.assets):
            x = X0 + j * (CW + G)
            napis(d, (x + CW / 2, Y0 - 40), SYMBOL.get(asset, asset), anton(60), WH, a, "ms")
        fv, fp = anton(64), inter(28, "Regular")
        glow = None
        for i, tf in enumerate(self.tfs):
            y = Y0 + i * (CH + G)
            napis(d, (L + LW / 2, y + CH / 2), tf_label(tf), anton(54), WH, a, "mm")
            for j, asset in enumerate(self.assets):
                x = X0 + j * (CW + G)
                k = i * n + j
                b = ease((t - 0.6 - k * 0.2) / 0.4)
                if (asset, tf) not in self.w:
                    continue
                ret, pf = self.w[(asset, tf)]
                kol = tz.pf_kolor(pf)
                plus = ret > 0
                # podświetlenie kombinacji na plusie od 2,4 s, najlepsza mocniej
                p = ease((t - 2.4) / 0.6) if plus else 0
                naj = (asset, tf) == self.naj
                fc = mix(BG, TILE, b) if not plus else mix(mix(BG, TILE, b), mix(BG, kol, 0.22 if naj else 0.10), p)
                ec = mix(BG, EDGE, b) if not plus else mix(mix(BG, EDGE, b), kol, p)
                d.rounded_rectangle([x, y, x + CW, y + CH], radius=18, fill=fc, outline=ec,
                                    width=2 if not plus else (6 if naj else 3))
                dim = 1.0 if plus or t < 2.4 else 1 - 0.55 * ease((t - 2.4) / 0.6)
                s = f"{'+' if ret > 0 else ''}{ret:.1f}%".replace(".", ",").replace("-", "−")
                napis(d, (x + CW / 2, y + CH / 2 - 14), s, fv, mix(BG, kol, dim), b, "mm")
                napis(d, (x + CW / 2, y + CH / 2 + 46), f"PF {pf:.2f}".replace(".", ","), fp,
                      mix(BG, GREY, dim), b, "mm")
                if naj and p > 0:
                    glow = (x, y, kol, p)
        if glow:
            x, y, kol, p = glow
            if self._glow is None:
                m = Image.new("L", (W, H), 0)
                ImageDraw.Draw(m).rounded_rectangle([x, y, x + CW, y + CH], radius=18, outline=255, width=14)
                self._glow = m.filter(ImageFilter.GaussianBlur(18))
            puls = 0.55 + 0.45 * math.sin(max(0.0, t - 2.4) * 2 * math.pi / 2.0 - math.pi / 2) ** 2 \
                if t > 3.0 else 1.0
            warstwa = Image.new("RGB", (W, H), kol)
            im = Image.composite(warstwa, im, self._glow.point(lambda v: int(v * 0.6 * p * puls)))
            d = ImageDraw.Draw(im)
            ret, pf = self.w[self.naj]
            s = f"{'+' if ret > 0 else ''}{ret:.1f}%".replace(".", ",")
            napis(d, (x + CW / 2, y + CH / 2 - 14), s, fv, tz.pf_kolor(pf), 1, "mm")
            napis(d, (x + CW / 2, y + CH / 2 + 46), f"PF {pf:.2f}".replace(".", ","), fp, GREY, 1, "mm")
        a = ease((t - 3.0) / 0.5)
        f = anton(110)
        yb = Y0 + len(self.tfs) * (CH + G) + 60
        lewy, prawy = f"{self.plus}", f" / {len(self.w)}"
        wl, wp = d.textlength(lewy, font=f), d.textlength(prawy, font=f)
        xs = (W - wl - wp - 30 - d.textlength("na plusie", font=inter(44, "Regular"))) / 2
        napis(d, (xs, yb), lewy, f, tz.plus_kolor(self.plus, len(self.w)), a, "lt")
        napis(d, (xs + wl, yb), prawy, f, WH, a, "lt")
        napis(d, (xs + wl + wp + 30, yb + 68), "na plusie", inter(44, "Regular"), WH, a, "lm")
        return im


# ================================================================ 9. checklista
PUNKTY = ["Liczba transakcji", "Risk to Reward", "Koszty"]


def checklista(t, dur):
    im, d = nowa()
    tytul(d, "ZANIM UWIERZYSZ W 90%", t, y=110, px=110)
    f = inter(64, "SemiBold")
    y0, rh = 420, 170
    szer = max(d.textlength(p, font=f) for p in PUNKTY) + 140
    x0 = (W - szer) / 2
    for i, p in enumerate(PUNKTY):
        t0 = 0.8 + i * 1.2
        a = ease((t - t0) / 0.4)
        if a <= 0:
            continue
        y = y0 + i * rh + 16 * (1 - a)
        s = 84
        d.rounded_rectangle([x0, y - s / 2, x0 + s, y + s / 2], radius=16, outline=mix(BG, GREY, a), width=5)
        napis(d, (x0 + s + 50, y), p, f, WH, a, "lm")
        c = ease((t - t0 - 0.4) / 0.35)
        if c > 0:  # ptaszek rysuje się kreską
            pts = [(x0 + 20, y + 2), (x0 + 37, y + 20), (x0 + 66, y - 20)]
            l1 = math.dist(pts[0], pts[1])
            l2 = math.dist(pts[1], pts[2])
            dl = (l1 + l2) * c
            if dl <= l1:
                q = dl / l1
                line = [pts[0], (pts[0][0] + (pts[1][0] - pts[0][0]) * q, pts[0][1] + (pts[1][1] - pts[0][1]) * q)]
            else:
                q = (dl - l1) / l2
                line = [pts[0], pts[1], (pts[1][0] + (pts[2][0] - pts[1][0]) * q,
                                         pts[1][1] + (pts[2][1] - pts[1][1]) * q)]
            d.line(line, fill=GR, width=10, joint="curve")
    return najazd(im, t, dur, 0.02)


# ================================================================ zapis
def zapisz(path_base: Path, fn, dur, tylko_png):
    mp4, png = path_base.with_suffix(".mp4"), path_base.with_suffix(".png")
    if not tylko_png:
        p = subprocess.Popen(
            [tz.ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "16",
             "-preset", "medium", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", str(mp4)], stdin=subprocess.PIPE)
        for k in range(int(dur * FPS)):
            p.stdin.write(fn(k / FPS, dur).convert("RGB").tobytes())
            if k % FPS == 0:
                print(f"\r{mp4.name}: {k // FPS}/{int(dur)} s", end="", flush=True)
        p.stdin.close()
        p.wait()
        print(f"\rok {mp4.relative_to(ROOT)} ({dur:.0f} s)        ")
    fn(dur, dur).convert("RGB").save(png)
    print("ok", png.relative_to(ROOT))


def main():
    argv = sys.argv[1:]
    testowe = "--testowe" in argv
    tylko_png = "--png" in argv
    wybor = None
    if "--koszty" in argv:
        i = argv.index("--koszty")
        wybor = tuple(argv[i + 1:i + 4])
    if testowe:
        df, wybor_t, tr = dane_testowe()
    else:
        df, tr = podsumowania(), None
    if "--kandydaci" in argv:
        with pd.option_context("display.width", 200, "display.max_rows", 200):
            print(kandydaci(df).drop(columns="przepasc"))
        return
    sceny = {
        "6_seria_strat": (lambda: Seria(df), 6.0),
        "7_koszty": (lambda: Koszty(df, wybor_t if testowe else wybierz_koszty(df, wybor), tr), 8.0),
        "8_cloud_ma": (lambda: Cloud(df), 7.0),
        "9_checklista": (lambda: checklista, 6.0),
    }
    wybrane = [a for a in argv[argv.index("--tylko") + 1:] if a in sceny] if "--tylko" in argv else list(sceny)
    OUT.mkdir(parents=True, exist_ok=True)
    for nazwa in wybrane:
        make, dur = sceny[nazwa]
        testowa = testowe and nazwa != "9_checklista"  # checklista nie ma danych
        zapisz(OUT / (nazwa + ("_dane_testowe" if testowa else "")), make(), dur, tylko_png)


if __name__ == "__main__":
    main()
