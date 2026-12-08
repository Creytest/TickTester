"""Replikacja badań akademickich o trendzie: time series momentum (TSMOM) na ~47 rynkach.

Moskowitz, Ooi, Pedersen (2012) „Time series momentum”, JFE 104(2); Hurst, Ooi, Pedersen (2017)
„A Century of Evidence on Trend-Following Investing”. Reguła z artykułu (wariant 12/1):
  - na koniec każdego miesiąca: czy rynek jest wyżej niż 12 miesięcy temu?
    tak → long na następny miesiąc, nie → short,
  - wielkość pozycji = 40% / zmienność roczna rynku (zmienność z dziennych zwrotów, EWMA,
    środek masy 60 dni, liczona tylko z przeszłości),
  - portfel = średnia ze wszystkich rynków dostępnych w danym miesiącu.
Uproszczenia: brak stopy wolnej od ryzyka (indeksy i ETF-y mają ją w cenie, kontrakty nie),
ciągłe kontrakty Yahoo bez korekty rolowania, bez kosztów transakcyjnych (jak w artykule, brutto).

Porównania (ten sam portfel, ta sama wielkość pozycji, inny kierunek):
  - zawsze long:          sam dryf rynków („rynki średnio rosną”),
  - losowy kierunek:      co miesiąc moneta zamiast reguły, na prawdziwych wykresach (N_SIM razy),
  - wykresy z monety:     reguła TSMOM na wykresach, w których każdy dzień ma prawdziwą wielkość
                          ruchu, a kierunek z monety (dryf zostaje). Jeden rzut na dzień kalendarzowy,
                          wspólny dla wszystkich rynków: zostają korelacje między rynkami (np. indeksy
                          spadają razem), znika tylko pamięć cen. Odpowiada na pytanie: czy na wykresach
                          bez pamięci, z tym samym dryfem, reguła zarobiłaby tyle samo?
                          (Do 29.11.2026 rzut był osobny dla każdego rynku. To rozbijało korelacje:
                          portfel z monety był sztucznie zdywersyfikowany, a jego Sharpe zawyżony,
                          na sztucznych skorelowanych rynkach bez trendu mniej więcej dwukrotnie.)

Uruchomienie (po event_study_trend.py --szeroki pliki z Yahoo są już na dysku):
    python analizy/tsmom.py
    python analizy/tsmom.py --sztuczne      # test bez danych
Wyniki: nagrania/Trend/wyniki_tsmom/ (tsmom_podsumowanie.csv, tsmom_rynki.csv, tsmom_kapital.png,
tsmom_kapital.csv: te same linie miesiąc po miesiącu, do animacji w trend_animacje.py,
tsmom_dwie_kontrole.png: wynik na tle obu kontroli, tsmom_grupy.png: grupy rynków na tle monety,
tsmom_okresy.csv: reguła, zawsze long i kontrola monetą osobno do 2009 (koniec próby w artykule) i od 2010).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from analizy import event_study_trend as ets  # noqa: E402

N_SIM = int(os.environ.get("N_SIM_TSMOM", 1000))
LOOKBACK = 12           # miesięcy
VOL_TARGET = 0.40       # jak w artykule
COM = 60                # środek masy EWMA zmienności (dni)
MIN_MIESIECY = 24
# Wspólne rzuty monetą: jeden na dzień kalendarzowy od KALENDARZ_OD, ten sam dla każdego rynku.
KALENDARZ_OD = np.datetime64("1900-01-01")
KALENDARZ_DNI = 50_000          # do 2036 roku
OUT = ets.OUTPUT_DIR.parent / "wyniki_tsmom"
OKRES_PODZIAL = "2009-12"   # koniec próby w artykule z 2012 r.; tsmom_okresy.csv: do tego miesiąca i po nim


# ============================================================
# JEDEN RYNEK
# ============================================================

def miesiace(close: pd.Series):
    """Dzienne log-zwroty, numer miesiąca każdego dnia, koniec każdego miesiąca."""
    close = close[close > 0].dropna()
    r = np.log(close).diff().dropna()
    okres = r.index.to_period("M")
    # zmienność ex ante: EWMA kwadratów zwrotów, roczna, z dniem opóźnienia jak w artykule
    var = (r ** 2).ewm(com=COM, min_periods=COM).mean().shift(1)
    vol_m = np.sqrt(var * 261).groupby(okres).last()
    return r, okres, vol_m


def miesieczne(r_dzienne: np.ndarray, grupy: np.ndarray) -> np.ndarray:
    """Suma log-zwrotów w miesiącu; r_dzienne (..., dni) → (..., miesiące)."""
    starts = np.r_[0, np.flatnonzero(np.diff(grupy)) + 1]
    return np.add.reduceat(r_dzienne, starts, axis=-1)


def pozycje(lr_m: np.ndarray, vol: np.ndarray):
    """Zwrot pozycji w miesiącu t+1 (proste zwroty) dla sygnału 12/1 z miesiąca t.

    lr_m: (..., M) miesięczne log-zwroty, vol: (M,) zmienność na koniec miesiąca.
    Zwraca (zwrot TSMOM, zwrot zawsze long, waga) dla miesięcy 1..M-1 przesuniętych o jeden.
    """
    cs = np.cumsum(lr_m, axis=-1)
    past = cs.copy()
    past[..., LOOKBACK:] = cs[..., LOOKBACK:] - cs[..., :-LOOKBACK]
    past[..., :LOOKBACK - 1] = np.nan                       # za mało historii
    sig = np.sign(past[..., :-1])
    w = VOL_TARGET / vol[:-1]
    nxt = np.expm1(lr_m[..., 1:])
    return sig * w * nxt, w * nxt


# ============================================================
# PORTFEL
# ============================================================

def statystyki(ret: pd.Series) -> dict:
    ret = ret.dropna()
    mu, sd = ret.mean() * 12, ret.std() * np.sqrt(12)
    return {"zwrot_roczny_pct": round(mu * 100, 2), "zmiennosc_pct": round(sd * 100, 2),
            "sharpe": round(mu / sd, 3) if sd > 0 else np.nan,
            "t_stat": round(ret.mean() / ret.std() * np.sqrt(len(ret)), 2) if sd > 0 else np.nan,
            "miesiace": len(ret)}


def main():
    synthetic = "--sztuczne" in sys.argv
    out = OUT / "sztuczne" if synthetic else OUT
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(2012)
    # (N_SIM, dni kalendarzowe) ±1 jako int8, ok. 50 MB
    znaki = rng.choice(np.array([-1, 1], dtype=np.int8), size=(N_SIM, KALENDARZ_DNI))

    # sumy po rynkach dla każdego miesiąca kalendarzowego: prawdziwe, long, moneta-kierunek, moneta-wykres
    acc = {}
    rynki_rows, grupa_of = [], {}

    def dodaj(klucz, okresy, wartosci):
        """wartosci: (M,) albo (N, M); NaN = rynek nie handluje w tym miesiącu."""
        s = acc.setdefault(klucz, {})
        v = np.atleast_2d(wartosci)
        for j, p in enumerate(okresy):
            col = v[:, j]
            if np.isnan(col).all():
                continue
            a = s.setdefault(p, [np.zeros(v.shape[0]), 0])
            a[0] = a[0] + np.nan_to_num(col)
            a[1] += 1

    for name, close, _ in ets.series_list(synthetic, True):
        grupa = ets.GROUP_OF.get(name, "")
        r, okres, vol_m = miesiace(close)
        if len(vol_m) < MIN_MIESIECY + LOOKBACK:
            print(f"POMINIĘTO {name}: za krótka historia")
            continue
        codes = okres.asi8
        okresy_m = vol_m.index
        vol = vol_m.to_numpy()
        rd = r.to_numpy()

        lr_m = miesieczne(rd, codes)
        ts, lg = pozycje(lr_m, vol)
        valid = ~np.isnan(ts)
        ok = okresy_m[1:]                      # zwrot należy do miesiąca t+1

        # losowy kierunek co miesiąc (na prawdziwym wykresie)
        coin_dir = rng.choice([-1.0, 1.0], size=(N_SIM, len(lg))) * lg
        coin_dir[:, ~valid] = np.nan
        # reguła na wykresach z monety: dzienne ruchy z losowym kierunkiem, dryf zostaje;
        # rzut wspólny dla wszystkich rynków danego dnia (korelacje między rynkami zostają)
        mu = rd.mean()
        dni = (r.index.values.astype("datetime64[D]") - KALENDARZ_OD).astype(np.int64)
        if dni.min() < 0 or dni.max() >= KALENDARZ_DNI:
            sys.exit(f"{name}: daty poza kalendarzem rzutów ({r.index[0]:%Y-%m-%d} – {r.index[-1]:%Y-%m-%d})")
        flips = mu + znaki[:, dni] * (rd - mu)
        ts_coin, _ = pozycje(miesieczne(flips, codes), vol)
        ts_coin[:, ~valid] = np.nan
        lg_valid = np.where(valid, lg, np.nan)

        dodaj("TSMOM", ok, ts)
        dodaj("Zawsze long", ok, lg_valid)
        dodaj("Losowy kierunek", ok, coin_dir)
        dodaj("Wykresy z monety", ok, ts_coin)
        grupa_of[name] = grupa
        for g in (grupa, "Wszystkie rynki"):
            if g:
                dodaj(f"TSMOM|{g}", ok, ts)
                dodaj(f"Wykresy z monety|{g}", ok, ts_coin)

        t = pd.Series(ts, index=ok).dropna()
        st = statystyki(t)
        sims = ts_coin[:, valid]
        sh_coin = sims.mean(axis=1) / sims.std(axis=1) * np.sqrt(12)
        rynki_rows.append({"rynek": name, "grupa": grupa, "od": str(t.index[0]), "do": str(t.index[-1]),
                           **st, "miesiace_na_plusie_pct": round((t > 0).mean() * 100, 1),
                           "moneta_sharpe_pas_dol": round(np.nanpercentile(sh_coin, 2.5), 3),
                           "moneta_sharpe_pas_gora": round(np.nanpercentile(sh_coin, 97.5), 3)})
        print(f"{name:32s} {st['miesiace']:4d} mies. | Sharpe TSMOM {st['sharpe']:+.2f} | "
              f"wykresy z monety [{np.nanpercentile(sh_coin, 2.5):+.2f} … {np.nanpercentile(sh_coin, 97.5):+.2f}]")

    if not acc:
        sys.exit("Brak rynków.")

    def portfel(klucz) -> pd.DataFrame:
        s = acc[klucz]
        okresy = sorted(s)
        return pd.DataFrame(np.array([s[p][0] / s[p][1] for p in okresy]),
                            index=pd.PeriodIndex(okresy, freq="M"))

    rows = []

    def wiersz(nazwa, kontrola, real: pd.Series, sims: pd.DataFrame | None, cel: list | None = None):
        st = statystyki(real)
        row = {"portfel": nazwa, "porownanie": kontrola, **st,
               "miesiace_na_plusie_pct": round((real.dropna() > 0).mean() * 100, 1)}
        if sims is not None:
            sh = (sims.mean() / sims.std() * np.sqrt(12)).to_numpy()
            vol = st["zmiennosc_pct"]      # kontrola przeliczona na zysk roczny przy ryzyku reguły
            row.update({"kontrola_sharpe_srednia": round(np.mean(sh), 3),
                        "kontrola_sharpe_pas_dol": round(np.percentile(sh, 2.5), 3),
                        "kontrola_sharpe_pas_gora": round(np.percentile(sh, 97.5), 3),
                        "kontrola_zwrot_przy_tym_ryzyku_pct": round(np.mean(sh) * vol, 2),
                        "kontrola_zwrot_pas_dol_pct": round(np.percentile(sh, 2.5) * vol, 2),
                        "kontrola_zwrot_pas_gora_pct": round(np.percentile(sh, 97.5) * vol, 2),
                        "p": round((np.sum(sh >= st["sharpe"]) + 1) / (len(sh) + 1), 4)})
        (rows if cel is None else cel).append(row)

    ts_p = portfel("TSMOM")[0]
    wiersz("Wszystkie rynki", "TSMOM (reguła z artykułu)", ts_p, None)
    wiersz("Wszystkie rynki", "Zawsze long (sam dryf)", portfel("Zawsze long")[0], None)
    wiersz("Wszystkie rynki", "TSMOM vs losowy kierunek co miesiąc", ts_p, portfel("Losowy kierunek"))
    wiersz("Wszystkie rynki", "TSMOM vs wykresy z monety", ts_p, portfel("Wykresy z monety"))
    for g in ets.SZEROKI:
        if f"TSMOM|{g}" in acc:
            wiersz(f"{g} (razem)", "TSMOM vs wykresy z monety",
                   portfel(f"TSMOM|{g}")[0], portfel(f"Wykresy z monety|{g}"))
    summary = pd.DataFrame(rows)
    summary.to_csv(out / "tsmom_podsumowanie.csv", index=False)
    pd.DataFrame(rynki_rows).to_csv(out / "tsmom_rynki.csv", index=False)
    lg_p, coin_p = portfel("Zawsze long")[0], portfel("Wykresy z monety")
    # Podział na okresy: badanie Moskowitza, Ooi, Pedersena kończy się w 2009, później hossa.
    # Osobny plik, żeby tsmom_podsumowanie.csv (czytany przez animacje) się nie zmienił.
    okresy_rows = []
    for od, do in [(None, OKRES_PODZIAL), (str(pd.Period(OKRES_PODZIAL, freq="M") + 1), None)]:
        cz = ts_p.loc[od:do].dropna()
        nazwa = f"{cz.index[0].year}–{cz.index[-1].year}"
        wiersz(nazwa, "TSMOM (reguła z artykułu)", cz, None, okresy_rows)
        wiersz(nazwa, "Zawsze long (sam dryf)", lg_p.loc[od:do], None, okresy_rows)
        wiersz(nazwa, "TSMOM vs wykresy z monety", cz, coin_p.loc[od:do], okresy_rows)
    okresy = pd.DataFrame(okresy_rows)
    okresy.to_csv(out / "tsmom_okresy.csv", index=False)
    wykres(ts_p, lg_p, coin_p, out / "tsmom_kapital.png", len(grupa_of))
    zapisz_kapital(ts_p, lg_p, coin_p, out / "tsmom_kapital.csv")
    wykresy_sharpe(summary, grupa_of, out)

    print()
    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(summary.to_string(index=False))
        print("\nOkresy (tsmom_okresy.csv):")
        print(okresy.to_string(index=False))
    print(f"\nWyniki: {out}")


def zapisz_kapital(ts: pd.Series, lg: pd.Series, coin: pd.DataFrame, path: Path) -> None:
    """Kapitał miesiąc po miesiącu (wielokrotność startu), te same linie co na tsmom_kapital.png:
    reguła, zawsze long i pas 95% wykresów z monety. Czyta go narzedzia/plansze_objasniajace/trend_animacje.py."""
    eq = lambda s: np.exp(np.log1p(s.fillna(0)).cumsum())  # noqa: E731
    c = np.exp(np.log1p(coin.fillna(0)).cumsum())
    df = pd.DataFrame({"tsmom": eq(ts), "zawsze_long": eq(lg),
                       "moneta_pas_dol": c.quantile(0.025, axis=1), "moneta_mediana": c.median(axis=1),
                       "moneta_pas_gora": c.quantile(0.975, axis=1)})
    df.index = df.index.astype(str)
    df.index.name = "miesiac"
    df.round(6).to_csv(path)


def wykres(ts: pd.Series, lg: pd.Series, coin: pd.DataFrame, path: Path, n_rynkow: int) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker  # noqa: F401
    from narzedzia.plansze import count_text
    bg, fg, green, grey = "#0B0D10", "#F2F2F2", "#00D084", "#6B7280"
    x = ts.index.to_timestamp()
    # Kapitał jako wielokrotność startu na skali logarytmicznej: przy dźwigni z celem zmienności
    # „zawsze long” rośnie wykładniczo i na zwykłej osi przykrywa resztę.
    eq = lambda s: np.exp(np.log1p(s.fillna(0)).cumsum())  # noqa: E731
    c = np.exp(np.log1p(coin.fillna(0)).cumsum())
    lo, hi = c.quantile(0.025, axis=1), c.quantile(0.975, axis=1)
    fig, ax = plt.subplots(figsize=(19.2, 10.8), dpi=100)
    fig.patch.set_facecolor(bg)
    ax.set_facecolor(bg)
    ax.fill_between(x, lo, hi, color=grey, alpha=0.35, lw=0,
                    label="95% wykresów z monety (ta sama reguła)")
    ax.plot(x, eq(lg), color=grey, lw=2.5, label="zawsze long")
    ax.plot(x, eq(ts), color=green, lw=3.5, label="TSMOM (12 mies.)")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:g}×")
    ax.yaxis.set_minor_formatter(matplotlib.ticker.NullFormatter())
    ax.set_ylabel("kapitał / kapitał startowy (skala log., bez kosztów)", color=grey, fontsize=16)
    ax.tick_params(colors=grey, labelsize=14)
    for sp in ax.spines.values():
        sp.set_visible(False)
    ax.grid(color="#1F242B", lw=1)
    ax.set_title(f"MOMENTUM 12 MIESIĘCY · {count_text(n_rynkow, 'rynek', 'rynki', 'rynków').upper()}",
                 color=fg, fontsize=34, fontweight="bold", loc="left", pad=20)
    ax.legend(loc="upper left", frameon=False, labelcolor=fg, fontsize=16)
    fig.savefig(path, facecolor=bg, bbox_inches="tight")
    plt.close(fig)


def wykres_pasy(rows: pd.DataFrame, labels: list, path: Path, title: str, subtitle: str) -> None:
    """Kropka = zysk roczny reguły, szary pas = 95% kontroli, kreska = średnia kontroli.
    Kontrola przeliczona na zysk przy tym samym ryzyku co reguła (Sharpe × zmienność reguły),
    żeby w filmie mówić „% rocznie”, a nie „Sharpe”. Układ jak murphy_rynki_*.png."""
    font = ets._body_font()
    fig, ax = ets.plt.subplots(figsize=ets.SIZE, dpi=ets.DPI, facecolor=ets.BLACK)
    fig.subplots_adjust(left=0.07, right=0.97, top=0.76, bottom=0.2)
    ets._header(fig, title, subtitle)
    ets._style(ax)
    for i, (_, r) in enumerate(rows.iterrows()):
        lo, hi = r["kontrola_zwrot_pas_dol_pct"], r["kontrola_zwrot_pas_gora_pct"]
        mid, val = r["kontrola_zwrot_przy_tym_ryzyku_pct"], r["zwrot_roczny_pct"]
        ax.bar(i, hi - lo, bottom=lo, width=0.5, color=ets.GRAY, alpha=0.3)
        ax.plot([i - 0.25, i + 0.25], [mid] * 2, color=ets.GRAY, linewidth=2)
        color = ets.GREEN if val > hi else ets.RED if val < lo else ets.WHITE
        ax.scatter(i, val, s=420, color=color, zorder=3)
        ax.text(i + 0.1, val, f"{val:.1f}%".replace(".", ","), color=color,
                fontsize=22, fontfamily=font, va="center")
    ax.set_xticks(range(len(rows)))
    ax.set_xticklabels(labels, color=ets.WHITE, fontsize=16, fontfamily=font)
    ax.axhline(0, color=ets.GRAY, linewidth=0.8, alpha=0.6)
    ax.set_ylabel("zysk roczny przy tym samym ryzyku, %", color=ets.GRAY, fontsize=16, fontfamily=font)
    ax.set_xlim(-0.6, len(rows) - 0.4)
    fig.savefig(path, dpi=ets.DPI, facecolor=ets.BLACK)
    ets.plt.close(fig)


def wykresy_sharpe(summary: pd.DataFrame, grupa_of: dict, out: Path) -> None:
    rynki = lambda n: ets.count_text(n, "rynek", "rynki", "rynków")  # noqa: E731
    wszystkie = summary[summary["portfel"] == "Wszystkie rynki"].set_index("porownanie")
    dwie = wszystkie.loc[["TSMOM vs losowy kierunek co miesiąc", "TSMOM vs wykresy z monety"]]
    wykres_pasy(dwie, ["losowy kierunek co miesiąc\n(na prawdziwych wykresach)",
                       "ta sama reguła na wykresach z monety\n(dryf zostaje, pamięci brak)"],
                out / "tsmom_dwie_kontrole.png", "MOMENTUM 12 MIESIĘCY: CZY BIJE MONETĘ?",
                f"portfel {rynki(len(grupa_of))}, bez kosztów · szary pas = 95% wyników kontroli · "
                "reguła z badań (Moskowitz, Ooi, Pedersen 2012)")
    grupy = summary[(summary["porownanie"] == "TSMOM vs wykresy z monety")
                    & (summary["portfel"] != "Wszystkie rynki")]
    grupy = pd.concat([grupy, summary[(summary["portfel"] == "Wszystkie rynki")
                                      & (summary["porownanie"] == "TSMOM vs wykresy z monety")]])
    liczba = {f"{g} (razem)": sum(1 for v in grupa_of.values() if v == g) for g in set(grupa_of.values())}
    liczba["Wszystkie rynki"] = len(grupa_of)
    wykres_pasy(grupy, [f"{p}\n{rynki(liczba.get(p, 0))}" for p in grupy["portfel"]],
                out / "tsmom_grupy.png", "MOMENTUM 12 MIESIĘCY: CZY BIJE MONETĘ?",
                "bez kosztów · szary pas = 95% wykresów z monety (ten sam dryf, ta sama reguła)")


if __name__ == "__main__":
    main()
