"""Animacje do wniosków na końcu odcinka TikTok (Kamil, 2026-12-10) — liczone z wyników TickTestera.

Sceny (nowe pliki obok tiktok_zakonczenie.py; nic nie jest kasowane ani przenoszone,
ponowne uruchomienie nadpisuje te same nazwy):
    nagrania/TikTok/zakonczenie/6_seria_strat.mp4  — licznik najdłuższej serii strat + strategia, rynek, interwał
    nagrania/TikTok/zakonczenie/7_koszty.mp4       — krzywa kapitału przed kosztami i po kosztach (niski interwał)
    nagrania/TikTok/zakonczenie/8_cloud_ma.mp4     — Cloud MA: 6 kombinacji, na plusie podświetlone
    nagrania/TikTok/zakonczenie/9_checklista.mp4   — liczba transakcji, Risk to Reward, koszty
    + PNG ostatniej klatki (ta sama nazwa).

Dane: nagrania/TikTok/<Strategia>/wyniki/ — najnowsze podsumowanie_<Strategia>_<start>_<koniec>.csv
(jak wyniki_animacja.py, czyli to samo, z czego są karty wyników w filmie) i *_transakcje.csv z tego testu.
Przy każdym uruchomieniu skrypt porównuje dane z liczbami w filmie (tiktok_zakonczenie.STRATEGIE:
X/N na plusie, mediana Win Rate i Profit Factor, razem 3/86) i z narracją (seria 84) — różnice wypisuje.
  - Najdłuższa seria = kolumna seria_strat (po kosztach) ze wszystkich kombinacji TikToka.
  - „Przed kosztami” = te same transakcje i te same pozycje (względem kapitału) bez prowizji,
    poślizgu 1 tick i spreadu. Spread da się odjąć dokładnie tylko w BTCUSDT (Ask = Bid + 0,10 USD
    z binance_ticks.SPREAD), dlatego scena bierze BTCUSDT z PF < 1 i co najmniej 1000 transakcji.
    Kapitał po kosztach to kolumna capital z TickTestera, PF i liczba transakcji — z podsumowania.
  - Cloud MA: zwrot i PF każdej kombinacji; na plusie = wynik netto > 0, jak X/N na kartach.

Użycie (z głównego folderu repo):
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py                    # wszystkie 4 sceny
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --sprawdz          # tylko kontrola liczb, bez renderu
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --tylko 7_koszty
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --kandydaci        # lista kombinacji do sceny kosztów
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --koszty EMA9_VWAP BTCUSDT 5min
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --png              # tylko PNG
    python narzedzia/plansze_objasniajace/tiktok_wnioski.py --testowe          # podgląd na wymyślonych danych
                                                                               # (nazwy z dopiskiem _dane_testowe)
"""
from __future__ import annotations

import math
import re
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
from tiktok_zakonczenie import (BG, DIM, EDGE, FPS, GR, GREY, H, RD, TILE, W, WH, anton, cl, ease,  # noqa: E402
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
SERIA_Z_NARRACJI = 84    # „Najdłuższa seria to aż 84 stratne pozycje z rzędu”
TYSIACE = 1000           # „na niskich interwałach strategia robi tysiące wejść”
PLIK_PODSUMOWANIA = re.compile(r"podsumowanie_(?P<s>.+)_(?P<start>\d{4}-\d{2}-\d{2})_(?P<koniec>\d{4}-\d{2}-\d{2})")


def tf_label(tf: str) -> str:
    if tf.endswith("min"):
        return f"{tf[:-3]} min"
    if tf.endswith("h"):
        return f"{tf[:-1]} h"
    return tf


def odmiana(n: int, jeden: str, kilka: str, wiele: str) -> str:
    """1 pozycja, 84 pozycje, 85 pozycji (jak plansze.count_text)."""
    n = int(n)
    if n == 1:
        return jeden
    return kilka if n % 10 in (2, 3, 4) and n % 100 not in (12, 13, 14) else wiele


def liczba(x: float, miejsca=0) -> str:
    s = f"{x:,.{miejsca}f}".replace(",", " ").replace(".", ",")
    return s.replace("-", "−")


def procent(x: float) -> str:
    return f"{x:+.1f}%".replace(".", ",").replace("-", "−")


def pf_tekst(pf: float) -> str:
    return f"{pf:.2f}".replace(".", ",")


# ================================================================ dane
def _csv(path):
    return pd.read_csv(path, sep=";", decimal=",")


def podsumowania() -> pd.DataFrame:
    """Wiersze OK z najnowszego podsumowania każdej strategii TikToka (+ strategia, start, koniec)."""
    rows = []
    for strategia in NAZWY:
        folder = TIKTOK / strategia / "wyniki"
        pliki = [p for p in folder.glob(f"podsumowanie_{strategia}_*.csv")
                 if (m := PLIK_PODSUMOWANIA.fullmatch(p.stem)) and m["s"] == strategia]
        if not pliki:
            print(f"UWAGA: brak podsumowania {strategia} w {folder.relative_to(ROOT)}")
            continue
        plik = max(pliki, key=lambda p: p.stat().st_mtime)   # jak wyniki_animacja.wczytaj
        if len(pliki) > 1:
            print(f"{strategia}: {len(pliki)} {odmiana(len(pliki), 'podsumowanie', 'podsumowania', 'podsumowań')}"
                  f", biorę najnowsze {plik.name}")
        m = PLIK_PODSUMOWANIA.fullmatch(plik.stem)
        df = _csv(plik)
        if "status" in df.columns:
            df = df[df["status"] == "OK"]
        df = df.copy()
        df["strategia"], df["start"], df["koniec"] = strategia, m["start"], m["koniec"]
        rows.append(df)
    if not rows:
        sys.exit("Brak nagrania/TikTok/*/wyniki/podsumowanie_*.csv — odpal u siebie, gdzie są wyniki, "
                 "albo dodaj --testowe.")
    df = pd.concat(rows, ignore_index=True)
    for k in ("trades", "win_rate_%", "profit_factor", "return_%", "seria_strat"):
        if k not in df.columns:
            sys.exit(f"W podsumowaniach brak kolumny {k} — przelicz strategie run_all_assets.py.")
        df[k] = pd.to_numeric(df[k], errors="coerce")
    return df


def plik_transakcji(w) -> Path:
    asset = str(w["asset"]).replace(" ", "_")
    return TIKTOK / w["strategia"] / "wyniki" / \
        f"{w['strategia']}_{asset}_{w['timeframe']}_{w['start']}_{w['koniec']}_transakcje.csv"


def transakcje(w) -> pd.DataFrame:
    path = plik_transakcji(w)
    if not path.exists():
        raise FileNotFoundError(f"brak {path.relative_to(ROOT)}")
    df = _csv(path)
    df["exit_time"] = pd.to_datetime(df["exit_time"], utc=True, format="mixed")
    return df.sort_values("exit_time", kind="stable").reset_index(drop=True)


def zwrot_kosztow_na_jednostke(asset: str) -> float:
    """Spread + poślizg na wejściu i wyjściu, w USD na jednostkę (prowizja jest osobno w CSV)."""
    from narzedzia.binance_ticks import SPREAD
    from narzedzia.tick_config import SLIPPAGE_TICKS, TICK_SIZE
    return 2 * SLIPPAGE_TICKS * TICK_SIZE.get(asset, 0.0) + SPREAD.get(asset, 0.0)


def krzywe(tr: pd.DataFrame, asset: str):
    """(kapitał po kosztach, kapitał przed kosztami), oba od kapitału startowego, punkt na transakcję.
    Po kosztach = kolumna capital z TickTestera. Przed kosztami = te same transakcje o tej samej wielkości
    względem kapitału, bez prowizji (entry/exit_commission), poślizgu i spreadu (BTCUSDT): zwrot transakcji
    (gross_pnl + spread i poślizg) / kapitał przed nią, składany od kapitału startowego."""
    net = tr["net_pnl"].to_numpy(float)
    po = tr["capital"].to_numpy(float)
    przed_trans = po - net                                  # kapitał przed transakcją
    brutto = tr["gross_pnl"].to_numpy(float) + zwrot_kosztow_na_jednostke(asset) * tr["quantity"].abs().to_numpy(float)
    r = np.divide(brutto, przed_trans, out=np.zeros_like(brutto), where=przed_trans > 0)
    start = przed_trans[0]
    return np.concatenate([[start], po]), np.concatenate([[start], start * np.cumprod(1 + r)])


def kandydaci(df: pd.DataFrame, min_tr=500) -> pd.DataFrame:
    """Kombinacje do sceny kosztów (co najmniej min_tr transakcji): wynik przed i po kosztach."""
    out, brak = [], []
    for i, w in df[df["trades"] >= min_tr].iterrows():
        try:
            tr = transakcje(w)
        except FileNotFoundError:
            brak.append(f"{w['strategia']} {w['asset']} {w['timeframe']}")
            continue
        po, przed = krzywe(tr, w["asset"])
        out.append({"wiersz": i, "strategia": w["strategia"], "asset": w["asset"], "timeframe": w["timeframe"],
                    "trades": int(w["trades"]), "profit_factor": w["profit_factor"],
                    "po_kosztach_%": round((po[-1] / po[0] - 1) * 100, 1),
                    "przed_kosztami_%": round((przed[-1] / przed[0] - 1) * 100, 1)})
    if brak:
        print(f"bez pliku *_transakcje.csv (pominięte): {len(brak)} "
              f"{odmiana(len(brak), 'kombinacja', 'kombinacje', 'kombinacji')}, np. {brak[0]}")
    k = pd.DataFrame(out)
    if k.empty:
        sys.exit(f"Brak kombinacji z co najmniej {min_tr} transakcjami i plikiem *_transakcje.csv.")
    k["przepasc"] = np.log((100 + k["przed_kosztami_%"]).clip(lower=0.01)
                           / (100 + k["po_kosztach_%"]).clip(lower=0.01))
    return k.sort_values("przepasc", ascending=False).reset_index(drop=True)


def wybierz_koszty(df, wybor):
    """Wiersz podsumowania do sceny kosztów: --koszty S A TF albo BTCUSDT z PF < 1 i co najmniej
    1000 transakcji, z największą różnicą przed/po kosztach."""
    if wybor:
        if len(wybor) != 3:
            sys.exit("--koszty STRATEGIA AKTYWO INTERWAŁ, np. --koszty EMA9_VWAP BTCUSDT 5min")
        s, a, tf = wybor
        m = df[(df["strategia"] == s) & (df["asset"] == a) & (df["timeframe"] == tf)]
        if m.empty:
            sys.exit(f"Nie ma {s} {a} {tf} w podsumowaniach (lista: --kandydaci).")
        w = m.iloc[0]
    else:
        k = kandydaci(df)
        dobre = k[(k["asset"] == "BTCUSDT") & (k["profit_factor"] < 1) & (k["trades"] >= TYSIACE)]
        if dobre.empty:
            print(f"UWAGA: brak BTCUSDT z PF < 1 i co najmniej {TYSIACE} transakcjami — biorę największą różnicę.")
            dobre = k
        w = df.loc[dobre.iloc[0]["wiersz"]]
    print(f"scena kosztów: {w['strategia']} {w['asset']} {w['timeframe']} (inne: --kandydaci / --koszty)")
    if w["asset"] != "BTCUSDT":
        print("UWAGA: poza BTCUSDT krzywa „przed kosztami” ma jeszcze spread z danych "
              "(odjęte są tylko prowizja i poślizg).")
    if not (w["profit_factor"] < 1 and w["trades"] >= TYSIACE):
        print(f"UWAGA: narracja mówi o tysiącach wejść i PF < 1, a tu {int(w['trades'])} transakcji, "
              f"PF {pf_tekst(w['profit_factor'])}.")
    return w


# ---------------------------------------------------------------- kontrola zgodności
def sprawdz(df: pd.DataFrame) -> bool:
    """Wyniki z podsumowań kontra liczby w filmie (tiktok_zakonczenie.STRATEGIE, karty 1_mediany)."""
    film = {s[0]: s for s in tz.STRATEGIE}
    print("Kontrola z liczbami w filmie (na plusie, mediana Win Rate, mediana PF):")
    ok = True
    for strategia, nazwa in NAZWY.items():
        d = df[df["strategia"] == strategia]
        _, f_plus, f_n, f_wr, f_pf, _ = film[nazwa]
        w_filmie = f"{f_plus}/{f_n}  WR {f_wr}%  PF {f_pf:.2f}"
        if d.empty:
            print(f"  INACZEJ  {nazwa:<28} brak wyników  | w filmie: {w_filmie}")
            ok = False
            continue
        plus, n = int((d["return_%"] > 0).sum()), len(d)
        wr, pf = f"{d['win_rate_%'].median():.0f}", f"{d['profit_factor'].median():.2f}"
        w_danych = f"{plus}/{n}  WR {wr}%  PF {pf}"
        zgodne = (plus, n, wr, pf) == (f_plus, f_n, str(f_wr), f"{f_pf:.2f}")
        ok &= zgodne
        print(f"  {'OK      ' if zgodne else 'INACZEJ '} {nazwa:<28} {w_danych:<24}"
              + ("" if zgodne else f"| w filmie: {w_filmie}"))
    plus, n = int((df["return_%"] > 0).sum()), len(df)
    f_plus, f_n = sum(s[1] for s in tz.STRATEGIE), sum(s[2] for s in tz.STRATEGIE)
    zgodne = (plus, n) == (f_plus, f_n)
    ok &= zgodne
    print(f"  {'OK      ' if zgodne else 'INACZEJ '} {'Razem':<28} {plus}/{n} na plusie"
          + ("" if zgodne else f"  | w filmie: {f_plus}/{f_n}"))
    print("Wszystko zgadza się z filmem." if ok else "UWAGA: dane różnią się od liczb w filmie (wyżej).")
    return ok


# ---------------------------------------------------------------- dane testowe (podgląd)
def dane_testowe():
    rnd = np.random.default_rng(3)
    rows = []
    for s in NAZWY:
        assets = ["BTCUSDT", "EURUSD"] if s == CLOUD else ["XAUUSD", "BTCUSDT", "EURUSD", "Brent", "US500"]
        for a in assets:
            for tf in (["15min", "1h", "4h"] if s == CLOUD else ["5min"]):
                rows.append({"strategia": s, "asset": a, "timeframe": tf, "trades": 3000, "win_rate_%": 30.0,
                             "profit_factor": 0.8, "return_%": -40.0, "seria_strat": int(rnd.integers(10, 40)),
                             "start": "2021-01-01", "koniec": "2025-12-31"})
    df = pd.DataFrame(rows)
    df.loc[(df.strategia == "EMA9_VWAP") & (df.asset == "XAUUSD"), "seria_strat"] = 84
    cm = df.strategia == CLOUD
    df.loc[cm, ["return_%", "profit_factor"]] = [[-18.4, 0.88], [31.7, 1.24], [3.2, 1.03],
                                                [-22.0, 0.84], [-9.5, 0.93], [-4.1, 0.97]]
    # transakcje: lekki plus przed kosztami, koszty zjadają; gęściej na początku (oś czasu ≠ numer transakcji)
    n = 4200
    r_przed = rnd.normal(0.00012, 0.006, n)
    r_po = r_przed - 0.0004
    cap = 10_000 * np.cumprod(1 + r_po)
    before = np.concatenate([[10_000], cap[:-1]])
    t0, t1 = pd.Timestamp("2021-01-02", tz="UTC"), pd.Timestamp("2025-12-30", tz="UTC")
    czas = t0 + (t1 - t0) * (np.sort(rnd.random(n)) ** 1.25)
    tr = pd.DataFrame({"exit_time": czas, "net_pnl": before * r_po, "gross_pnl": before * r_przed,
                       "capital": cap, "quantity": 0.0})
    i = df.index[(df.strategia == "EMA9_VWAP") & (df.asset == "BTCUSDT")][0]
    zyski, straty = tr.net_pnl[tr.net_pnl > 0].sum(), -tr.net_pnl[tr.net_pnl < 0].sum()
    df.loc[i, ["trades", "profit_factor", "return_%"]] = [n, round(zyski / straty, 2), (cap[-1] / 10_000 - 1) * 100]
    return df, df.loc[i], tr


# ================================================================ 6. seria strat
class Seria:
    T0, LICZENIE = 0.5, 2.8   # kafelki i licznik: stałe tempo od 0,5 do 3,3 s

    def __init__(self, df):
        s = df["seria_strat"]
        w = df.loc[s.idxmax()]
        self.n = int(w["seria_strat"])
        self.podpis = (NAZWY[w["strategia"]], SYMBOL.get(w["asset"], w["asset"]), tf_label(w["timeframe"]))
        self.slowa = odmiana(self.n, "stratna pozycja z rzędu", "stratne pozycje z rzędu", "stratnych pozycji z rzędu")
        okres = f" (od {w['seria_od']} do {w['seria_do']})" if {"seria_od", "seria_do"} <= set(w.index) else ""
        print(f"najdłuższa seria: {self.n} — {' | '.join(self.podpis)}{okres}")
        remis = df[s == self.n].drop(index=w.name)
        if len(remis):
            print("UWAGA: tyle samo strat z rzędu też w: " + ", ".join(
                f"{NAZWY[r.strategia]} {SYMBOL.get(r.asset, r.asset)} {tf_label(r.timeframe)}"
                for r in remis.itertuples()))
        if self.n != SERIA_Z_NARRACJI:
            print(f"UWAGA: w danych najdłuższa seria to {self.n}, a w narracji {SERIA_Z_NARRACJI}.")
        # siatka: jeden kafelek = jedna stratna pozycja; największe kafelki, które mieszczą się nad licznikiem
        best = None
        for cols in range(1, self.n + 1):
            rows = math.ceil(self.n / cols)
            bok = min(46.0, 1500 / (cols * 1.26), 390 / (rows * 1.26))
            if best is None or bok > best[0] + 1e-9:
                best = (bok, cols, rows)
        bok, self.cols, self.rows = best
        self.s, self.gap = int(bok), int(round(bok * 0.26))
        self.x0 = (W - (self.cols * self.s + (self.cols - 1) * self.gap)) / 2
        self.y0 = 230

    def __call__(self, t, dur):
        im, d = nowa()
        tytul(d, "NAJDŁUŻSZA SERIA STRAT", t)
        n, s, gap = self.n, self.s, self.gap
        krok = self.LICZENIE / n
        k = 0 if t < self.T0 else min(n, int((t - self.T0) / krok) + 1)
        a0 = ease(t / 0.5)
        for i in range(n):
            x, y = self.x0 + (i % self.cols) * (s + gap), self.y0 + (i // self.cols) * (s + gap)
            if i < k:
                b = cl((t - self.T0 - i * krok) / 0.12)
                d.rounded_rectangle([x, y, x + s, y + s], radius=s // 6, fill=mix(TILE, RD, b))
            else:
                d.rounded_rectangle([x, y, x + s, y + s], radius=s // 6, outline=mix(BG, TILE, a0), width=2)
        yb = self.y0 + self.rows * (s + gap) + 30
        napis(d, (W / 2, yb), str(k), anton(200), RD, ease((t - self.T0 + 0.1) / 0.3), "mt")
        koniec = self.T0 + self.LICZENIE
        napis(d, (W / 2, yb + 255), self.slowa, inter(46, "Regular"), WH, ease((t - koniec - 0.1) / 0.5), "mt")
        napis(d, (W / 2, yb + 335), "   |   ".join(self.podpis), inter(38, "SemiBold"), GREY,
              ease((t - koniec - 0.6) / 0.5), "mt")
        return najazd(im, t, dur, 0.02)


# ================================================================ 7. przed / po kosztach
class Koszty:
    X0, X1, Y0, Y1 = 260, 1450, 250, 840
    RYSOWANIE = (0.6, 4.6)   # krzywe rysują się w stałym tempie po osi czasu

    def __init__(self, w, tr):
        po, przed = krzywe(tr, w["asset"])
        self.n_tr, self.pf = int(w["trades"]), float(w["profit_factor"])
        self.podpis = (NAZWY.get(w["strategia"], w["strategia"]), SYMBOL.get(w["asset"], w["asset"]),
                       tf_label(w["timeframe"]))
        # kontrola: CSV transakcji kontra podsumowanie (na planszy liczby z podsumowania, jak na kartach)
        zyski = tr.loc[tr["net_pnl"] > 0, "net_pnl"].sum()
        straty = -tr.loc[tr["net_pnl"] < 0, "net_pnl"].sum()
        pf_csv = zyski / straty if straty else float("inf")
        if len(tr) != self.n_tr or abs(pf_csv - self.pf) > 0.006:
            print(f"UWAGA: CSV transakcji ({len(tr)} transakcji, PF {pf_csv:.2f}) różni się od podsumowania "
                  f"({self.n_tr}, PF {self.pf:.2f}).")
        ret = (po[-1] / po[0] - 1) * 100
        if pd.notna(w.get("return_%")) and abs(ret - w["return_%"]) > 0.15:
            print(f"UWAGA: kapitał z CSV transakcji {procent(ret)}, a wynik netto w podsumowaniu "
                  f"{procent(w['return_%'])}.")
        # oś X = czas testu (start i koniec z nazwy pliku), nie numer transakcji
        t_start = pd.Timestamp(w["start"], tz="UTC")
        t_kon = pd.Timestamp(w["koniec"], tz="UTC") + pd.Timedelta(days=1)
        okres = t_kon - t_start
        frac = np.concatenate([[0.0], ((tr["exit_time"] - t_start) / okres).to_numpy(float)]).clip(0, 1)
        idx = np.unique(np.linspace(0, len(po) - 1, min(1500, len(po))).astype(int))
        self.x = self.X0 + (self.X1 - self.X0) * frac[idx]
        self.po, self.przed = po[idx], przed[idx]
        self.start = po[0]
        lo = min(self.po.min(), self.przed.min(), self.start)
        hi = max(self.po.max(), self.przed.max(), self.start)
        pad = (hi - lo) * 0.08
        self.lo, self.hi = lo - pad, hi + pad
        self.lata = []
        for rok in range(t_start.year, t_kon.year + 1):
            a = max(pd.Timestamp(f"{rok}-01-01", tz="UTC"), t_start)
            b = min(pd.Timestamp(f"{rok + 1}-01-01", tz="UTC"), t_kon)
            if (b - a) / okres > 0.04:   # podpis roku na środku jego odcinka osi
                self.lata.append((rok, self.X0 + (self.X1 - self.X0) * ((a + (b - a) / 2 - t_start) / okres)))
        print(f"koszty: {' | '.join(self.podpis)}: {self.n_tr} transakcji, PF {self.pf:.2f}, "
              f"przed kosztami {przed[-1]:.0f} USD, po kosztach {po[-1]:.0f} USD")

    def y(self, v):
        return self.Y1 - (self.Y1 - self.Y0) * (np.asarray(v) - self.lo) / (self.hi - self.lo)

    def __call__(self, t, dur):
        im, d = nowa()
        tytul(d, "PRZED KOSZTAMI I PO KOSZTACH", t, y=50, px=72)
        a0 = ease((t - 0.2) / 0.5)
        napis(d, (W / 2, 150), "   |   ".join(self.podpis), inter(34, "SemiBold"), GREY, a0, "mt")
        fs = inter(24, "Regular")
        y0 = float(self.y(self.start))
        for x in range(self.X0, self.X1, 24):
            d.line([x, y0, x + 12, y0], fill=mix(BG, DIM, a0), width=2)
        napis(d, (self.X0 - 20, y0), f"{liczba(self.start)} USD", fs, GREY, a0, "rm")
        for rok, x in self.lata:
            napis(d, (x, self.Y1 + 24), str(rok), fs, GREY, a0, "mt")
        g = cl((t - self.RYSOWANIE[0]) / (self.RYSOWANIE[1] - self.RYSOWANIE[0]))
        n = int(np.searchsorted(self.x, self.X0 + (self.X1 - self.X0) * g, side="right"))
        if g > 0 and n >= 2:
            xs = self.x[:n].tolist()
            pp = list(zip(xs, self.y(self.przed[:n]).tolist()))
            pk = list(zip(xs, self.y(self.po[:n]).tolist()))
            d.line(pp, fill=WH, width=5, joint="curve")
            d.line(pk, fill=RD, width=5, joint="curve")
            for (x, y), k in ((pp[-1], WH), (pk[-1], RD)):
                d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=k)
            a = ease((t - self.RYSOWANIE[1]) / 0.4)
            fl, fz = inter(32, "SemiBold"), anton(48)
            yp, yk = pp[-1][1], pk[-1][1]
            if abs(yp - yk) < 110:  # podpisy nie nachodzą
                m = (yp + yk) / 2
                yp, yk = (m - 55, m + 55) if yp <= yk else (m + 55, m - 55)
            for yy, opis, v, k in ((yp, "przed kosztami", self.przed[-1], WH), (yk, "po kosztach", self.po[-1], RD)):
                napis(d, (self.X1 + 34, yy - 4), opis, fl, k, a, "ls")
                napis(d, (self.X1 + 34, yy + 4), f"{liczba(v)} USD", fz, k, a, "lt")
        a = ease((t - self.RYSOWANIE[1] - 0.4) / 0.5)
        f = anton(64)
        lewy = f"{liczba(self.n_tr)} {odmiana(self.n_tr, 'transakcja', 'transakcje', 'transakcji')}"
        prawy = f"Profit Factor {pf_tekst(self.pf)}"
        sep = "     |     "
        wl, ws, wp = (d.textlength(s, font=f) for s in (lewy, sep, prawy))
        xs = (W - wl - ws - wp) / 2
        napis(d, (xs, H - 55), lewy, f, WH, a, "ls")
        napis(d, (xs + wl, H - 55), sep, f, DIM, a, "ls")
        napis(d, (xs + wl + ws, H - 55), prawy, f, tz.pf_kolor(self.pf), a, "ls")
        return im


# ================================================================ 8. Cloud MA
class Cloud:
    PODSWIETLENIE = 2.4   # od tej chwili kombinacje na plusie się podświetlają, reszta przygasa
    PULS = 2.0            # s, jeden puls poświaty najlepszej kombinacji

    def __init__(self, df):
        c = df[df["strategia"] == CLOUD]
        if c.empty:
            sys.exit("Brak podsumowania Cloud MA (nagrania/TikTok/CloudMA_EMA30_74/wyniki/).")
        self.assets = list(dict.fromkeys(c["asset"]))
        self.tfs = sorted(dict.fromkeys(c["timeframe"]), key=pd.to_timedelta)
        self.w = {(r["asset"], r["timeframe"]): (float(r["return_%"]), float(r["profit_factor"]))
                  for _, r in c.iterrows()}
        plus = sorted((k for k, v in self.w.items() if v[0] > 0), key=lambda k: -self.w[k][0])
        self.plus = len(plus)
        self.naj = plus[0] if plus else None
        print(f"Cloud MA: {self.plus}/{len(self.w)} na plusie: " + (", ".join(
            f"{SYMBOL.get(a, a)} {tf_label(tf)} {procent(self.w[(a, tf)][0])} (PF {self.w[(a, tf)][1]:.2f})"
            for a, tf in plus) or "żadna"))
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
        T = self.PODSWIETLENIE
        glow = None
        for i, tf in enumerate(self.tfs):
            y = Y0 + i * (CH + G)
            napis(d, (L + LW / 2, y + CH / 2), tf_label(tf), anton(54), WH, a, "mm")
            for j, asset in enumerate(self.assets):
                if (asset, tf) not in self.w:
                    continue
                x = X0 + j * (CW + G)
                b = ease((t - 0.6 - (i * n + j) * 0.2) / 0.4)
                ret, pf = self.w[(asset, tf)]
                kol = tz.pf_kolor(pf)
                plus = ret > 0
                naj = (asset, tf) == self.naj
                p = ease((t - T) / 0.6) if plus else 0
                fc = mix(BG, TILE, b) if not plus else mix(mix(BG, TILE, b), mix(BG, kol, 0.22 if naj else 0.10), p)
                ec = mix(BG, EDGE, b) if not plus else mix(mix(BG, EDGE, b), kol, p)
                d.rounded_rectangle([x, y, x + CW, y + CH], radius=18, fill=fc, outline=ec,
                                    width=2 if not plus else (6 if naj else 3))
                dim = 1.0 if plus or t < T else 1 - 0.55 * ease((t - T) / 0.6)
                napis(d, (x + CW / 2, y + CH / 2 - 14), procent(ret), fv, mix(BG, kol, dim), b, "mm")
                napis(d, (x + CW / 2, y + CH / 2 + 46), f"PF {pf_tekst(pf)}", fp, mix(BG, GREY, dim), b, "mm")
                if naj and p > 0:
                    glow = (x, y, kol, p)
        if glow:
            x, y, kol, p = glow
            if self._glow is None:
                m = Image.new("L", (W, H), 0)
                ImageDraw.Draw(m).rounded_rectangle([x, y, x + CW, y + CH], radius=18, outline=255, width=14)
                self._glow = m.filter(ImageFilter.GaussianBlur(18))
            # puls bez skoku: pełna poświata do T+0,6 s, potem łagodnie 100% → 55% → 100% co PULS s
            puls = 1.0 if t < T + 0.6 else 0.55 + 0.45 * math.cos(math.pi * (t - T - 0.6) / self.PULS) ** 2
            warstwa = Image.new("RGB", (W, H), kol)
            im = Image.composite(warstwa, im, self._glow.point(lambda v: int(v * 0.6 * p * puls)))
            d = ImageDraw.Draw(im)
            ret, pf = self.w[self.naj]
            napis(d, (x + CW / 2, y + CH / 2 - 14), procent(ret), fv, kol, 1, "mm")
            napis(d, (x + CW / 2, y + CH / 2 + 46), f"PF {pf_tekst(pf)}", fp, GREY, 1, "mm")
        a = ease((t - 3.0) / 0.5)
        f, fz = anton(110), inter(44, "Regular")
        yb = Y0 + len(self.tfs) * (CH + G) + 60
        lewy, prawy, slowa = f"{self.plus}", f" / {len(self.w)}", "na plusie"
        wl, wp = d.textlength(lewy, font=f), d.textlength(prawy, font=f)
        xs = (W - wl - wp - 30 - d.textlength(slowa, font=fz)) / 2
        napis(d, (xs, yb), lewy, f, tz.plus_kolor(self.plus, len(self.w)), a, "lt")
        napis(d, (xs + wl, yb), prawy, f, WH, a, "lt")
        napis(d, (xs + wl + wp + 30, yb + 68), slowa, fz, WH, a, "lm")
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
             "-color_trc", "bt709", "-color_range", "tv", str(mp4)], stdin=subprocess.PIPE)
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
        wybor = tuple(a for a in argv[i + 1:i + 4] if not a.startswith("--"))
    if testowe:
        df, wiersz_test, tr_test = dane_testowe()
    else:
        df = podsumowania()
        sprawdz(df)
    if "--kandydaci" in argv:
        with pd.option_context("display.width", 200, "display.max_rows", 200):
            print(kandydaci(df).drop(columns=["wiersz", "przepasc"]))
        return

    def koszty():
        w = wiersz_test if testowe else wybierz_koszty(df, wybor)
        return Koszty(w, tr_test if testowe else transakcje(w))

    if "--sprawdz" in argv:   # same liczby i wybory, bez renderu
        Seria(df)
        Cloud(df)
        koszty()
        return
    sceny = {
        "6_seria_strat": (lambda: Seria(df), 6.0),
        "7_koszty": (koszty, 8.0),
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
