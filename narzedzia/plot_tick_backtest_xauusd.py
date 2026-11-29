from pathlib import Path

import matplotlib.pyplot as plt
import mplfinance as mpf
import pandas as pd
import numpy as np
from matplotlib.collections import LineCollection

# Uruchamianie bezpośrednio z tego folderu: dodaj folder repo do ścieżki importów.
import sys
from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parents[1]))

from narzedzia.tick_config import (
    ASSETS,
    REAL_VOLUME,
    REVERSE_BID_ASK,
    INITIAL_CAPITAL,
    COMMISSION,
    SLIPPAGE_TICKS,
    RISK_PER_TRADE,
    TICK_SIZE,
)
from narzedzia.tick_data import daily_max_bid, load_ticks_cached
from narzedzia.tick_backtest import run_backtest
from narzedzia.interactive_chart import _marker_gap, clip_shapes, reindex_panel, save_interactive_chart
from narzedzia.odcinki import folder_wynikow
import importlib


# ============================================================
# KONFIGURACJA
# ============================================================

# Plik strategii z folderu strategies (bez .py).
# Dostępne strategie:
#   "BigBeluga_Stoch_80percent" — BigBeluga Two-Pole + Stochastic 7,3,3
#   "RSI6_80_20"                — RSI 6 (80/20) RR 2:1
STRATEGY = "RSI6_80_20"

ASSET = "XAUUSD"
TIMEFRAME = "5min"

START_DATE = "2014-01-01"
END_DATE = "2014-12-31"

# Liczba świec przed początkiem wybranego okresu,
# które służą do rozgrzania wskaźników.
WARMUP_BARS = 300


# ============================================================
# DANE TICKOWE
# ============================================================

def warmup_span(timeframe: str, strategy_module=None) -> pd.Timedelta:
    """
    Długość rozgrzewki: WARMUP_BARS świec interwału albo dłużej, gdy
    strategia ma atrybut WARMUP_DAYS (np. Key Level Zones potrzebuje
    całego poprzedniego miesiąca także na świecach 15 min).
    """
    span = pd.Timedelta(timeframe) * WARMUP_BARS
    days = getattr(strategy_module, "WARMUP_DAYS", 0)
    return max(span, pd.Timedelta(days=days))


def load_period_ticks(
    asset: str,
    timeframe: str,
    start_date: str,
    end_date: str,
    strategy_module=None,
) -> pd.DataFrame:
    """
    Wczytuje ticki od początku rozgrzewki do końca okresu.

    strategy_module: moduł strategii — jej WARMUP_DAYS wydłuża
    rozgrzewkę (patrz warmup_span).

    Przy pierwszym uruchomieniu dla danego roku tworzy pamięć
    podręczną w folderze cache, kolejne uruchomienia są szybkie.
    """
    start = pd.Timestamp(start_date) - warmup_span(timeframe, strategy_module)

    end = pd.Timestamp(end_date) + pd.Timedelta(days=1)

    return load_ticks_cached(
        ASSETS[asset],
        reverse_bid_ask=REVERSE_BID_ASK[asset],
        start_date=start.strftime("%Y-%m-%d"),
        end_date=end.strftime("%Y-%m-%d"),
        # Prawdziwy wolumen giełdy (BTCUSDT z Binance) zamiast liczby ticków.
        volume=asset in REAL_VOLUME,
    )


def period_stats(
    trades: pd.DataFrame,
    equity: pd.DataFrame,
    initial_capital: float,
) -> dict:
    """
    Statystyki wyłącznie dla wybranego okresu (bez rozgrzewki).

    Kapitał początkowy i końcowy to pierwszy i ostatni punkt
    krzywej kapitału w okresie. Wartości „gross” pomijają prowizje.
    """
    if not equity.empty:
        values = equity.sort_values("timestamp")["equity"].astype(float)
        times = pd.to_datetime(equity.sort_values("timestamp")["timestamp"])
        start_capital = float(values.iloc[0])
        final_capital = float(values.iloc[-1])
        years = (times.iloc[-1] - times.iloc[0]).days / 365.25
    else:
        values = pd.Series([initial_capital], dtype=float)
        start_capital = final_capital = float(initial_capital)
        years = 0.0

    total_return = final_capital / start_capital - 1

    cagr = (
        (final_capital / start_capital) ** (1 / years) - 1
        if years > 0 and final_capital > 0
        else None
    )

    peaks = values.cummax()
    max_drawdown = float((values / peaks - 1).min())

    stats = {
        "start_capital": start_capital,
        "final_capital": final_capital,
        "return": total_return,
        "cagr": cagr,
        "max_drawdown": max_drawdown,
        "trades": len(trades),
        "win_rate": None,
        "profit_factor": None,
        "profit_factor_gross": None,
        "avg_trade": None,
        "avg_trade_gross": None,
        "loss_streak": 0,
        "loss_streak_start": None,
        "loss_streak_end": None,
        "loss_streak_return": None,
    }

    if trades.empty:
        return stats

    def profit_factor(pnl: pd.Series):
        wins = pnl[pnl > 0].sum()
        losses = pnl[pnl < 0].sum()
        if losses < 0:
            return float(wins / abs(losses))
        return float("inf") if wins > 0 else None

    # Kapitał przed transakcją: po zamknięciu silnik zapisuje
    # kapitał powiększony o net_pnl.
    capital_before = trades["capital"] - trades["net_pnl"]

    stats["win_rate"] = float(trades["net_pnl"].gt(0).mean())
    stats["profit_factor"] = profit_factor(trades["net_pnl"])
    stats["profit_factor_gross"] = profit_factor(trades["gross_pnl"])
    stats["avg_trade"] = float((trades["net_pnl"] / capital_before).mean())
    stats["avg_trade_gross"] = float(
        (trades["gross_pnl"] / capital_before).mean()
    )
    stats.update(loss_streak(trades))

    return stats


def loss_streak(trades: pd.DataFrame) -> dict:
    """
    Najdłuższa seria stratnych transakcji z rzędu (po kosztach):
    liczba, wejście pierwszej i wyjście ostatniej oraz zmiana
    kapitału w tej serii — miejsce do pokazania na filmie.
    """
    trades = trades.sort_values("entry_time").reset_index(drop=True)
    losing = trades["net_pnl"].lt(0).to_numpy()

    best_len = best_end = run = 0
    for i, lost in enumerate(losing):
        run = run + 1 if lost else 0
        if run > best_len:
            best_len, best_end = run, i

    if best_len == 0:
        return {
            "loss_streak": 0,
            "loss_streak_start": None,
            "loss_streak_end": None,
            "loss_streak_return": None,
        }

    first = trades.iloc[best_end - best_len + 1]
    last = trades.iloc[best_end]
    before = float(first["capital"] - first["net_pnl"])

    return {
        "loss_streak": int(best_len),
        "loss_streak_start": pd.Timestamp(first["entry_time"]),
        "loss_streak_end": pd.Timestamp(last["exit_time"]),
        "loss_streak_return": float(last["capital"]) / before - 1,
    }


def draw_stats(fig, stats: dict, left: float, right: float) -> None:
    """Rysuje rząd statystyk nad wykresem ceny."""

    def pct(value):
        return "–" if value is None else f"{value * 100:.2f}%"

    def pf(value):
        if value is None:
            return "–"
        return "∞" if value == float("inf") else f"{value:.2f}"

    def sign_color(value):
        if value is None or value == 0:
            return "black"
        return "green" if value > 0 else "red"

    start = stats["start_capital"]
    final = stats["final_capital"]

    items = [
        ("START CAPITAL", f"${start:,.0f}", "black"),
        ("FINAL CAPITAL", f"${final:,.0f}", sign_color(final - start)),
        ("RETURN", pct(stats["return"]), sign_color(stats["return"])),
        ("CAGR", pct(stats["cagr"]), sign_color(stats["cagr"])),
        (
            "MAX DRAWDOWN",
            pct(stats["max_drawdown"]),
            "red" if stats["max_drawdown"] < 0 else "black",
        ),
        ("TRADES", str(stats["trades"]), "black"),
        ("WIN RATE", pct(stats["win_rate"]), "black"),
        (
            "PROFIT FACTOR",
            f"{pf(stats['profit_factor'])} "
            f"({pf(stats['profit_factor_gross'])})",
            "black"
            if stats["profit_factor"] is None
            else ("green" if stats["profit_factor"] >= 1 else "red"),
        ),
        (
            "AVG TRADE",
            f"{pct(stats['avg_trade'])} ({pct(stats['avg_trade_gross'])})",
            sign_color(stats["avg_trade"]),
        ),
    ]

    width = (right - left) / len(items)

    for i, (label, value, color) in enumerate(items):
        x = left + width * (i + 0.5)
        fig.text(
            x, 0.905, label,
            ha="center", va="center", fontsize=9, color="gray",
        )
        fig.text(
            x, 0.885, value,
            ha="center", va="center", fontsize=13,
            fontweight="bold", color=color,
        )

    fig.text(
        right, 0.93,
        "W nawiasach: bez prowizji (gross). Avg trade: % kapitału.",
        ha="right", va="center", fontsize=7, color="gray",
    )


# Podfoldery strategii według źródła.
STRATEGY_SOURCES = ("tiktok", "reddit", "tradingview", "tradingview_porownawcze", "ksiazki", "youtube", "ai")


def load_strategy(name: str):
    """
    Moduł strategii po samej nazwie pliku, np. "RSI6_80_20".
    Szuka w strategies/tiktok, strategies/reddit, strategies/tradingview,
    strategies/tradingview_porownawcze, strategies/ksiazki, strategies/youtube, strategies/ai,
    potem w strategies.
    Stare nazwy z przedrostkiem "tick_" też działają.
    """
    folder = Path(__file__).resolve().parents[1] / "strategies"

    if name.startswith("tick_"):
        name = name[len("tick_"):]

    for source in STRATEGY_SOURCES:
        if (folder / source / f"{name}.py").exists():
            return importlib.import_module(f"strategies.{source}.{name}")

    return importlib.import_module(f"strategies.{name}")


def history_high(asset: str, ticks: pd.DataFrame, before) -> float | None:
    """
    Najwyższy Bid w danych przed chwilą before: z całego pliku
    (dzienne maksima z cache) i z wczytanych ticków tego samego dnia.
    """
    before = pd.Timestamp(before)
    daily = daily_max_bid(ASSETS[asset], reverse_bid_ask=REVERSE_BID_ASK[asset])
    values = [daily[daily.index < before.normalize()].max()]

    # Ticki są posortowane — bez maski na całej tabeli.
    first = ticks["timestamp"].searchsorted(before, side="left")
    if first > 0:
        values.append(ticks["bid"].iloc[:first].max())

    values = [value for value in values if pd.notna(value)]
    return float(max(values)) if values else None


def nearest_bar_index(index: pd.DatetimeIndex, timestamp) -> int:
    timestamp = pd.Timestamp(timestamp)
    pos = index.searchsorted(timestamp, side="right") - 1
    return max(0, min(int(pos), len(index) - 1))


def main(
    asset: str = ASSET,
    timeframe: str = TIMEFRAME,
    start_date: str = START_DATE,
    end_date: str = END_DATE,
    show: bool = True,
    save_path=None,
    html_path=None,
    trades_path=None,
    print_trades: bool = True,
    ticks: pd.DataFrame | None = None,
    strategy: str = STRATEGY,
    initial_capital: float = INITIAL_CAPITAL,
) -> dict:
    """
    Backtest jednego aktywa z wykresem.

    show=False i save_path pozwalają zapisać wykres do pliku
    bez otwierania okna (używa tego run_all_assets.py).
    html_path zapisuje interaktywny wykres HTML, trades_path
    listę transakcji do CSV. Zwraca statystyki wybranego okresu.

    ticks pozwala podać ticki wczytane wcześniej (posortowane,
    z zapasem na rozgrzewkę), np. raz dla kilku interwałów.

    initial_capital: kapitał na start okresu — przy teście
    w kawałkach kapitał końcowy poprzedniego kawałka.
    """
    strategy_module = load_strategy(strategy)

    start_time = pd.Timestamp(start_date)
    end_time = pd.Timestamp(end_date) + pd.Timedelta(days=1)

    if end_time <= start_time:
        raise ValueError("END_DATE musi być późniejsza niż START_DATE.")

    # ========================================================
    # 1. USTALENIE ZAKRESU DANYCH I ROZGRZEWKI
    # ========================================================

    if ticks is None:
        print("Wczytywanie danych tickowych...")

        all_ticks = load_period_ticks(
            asset, timeframe, start_date, end_date, strategy_module
        )
        all_ticks = all_ticks.sort_values("timestamp").reset_index(
            drop=True
        )
    else:
        all_ticks = ticks

    if all_ticks.empty:
        raise RuntimeError("Nie znaleziono danych tickowych.")

    selected_ticks = all_ticks[
        (all_ticks["timestamp"] >= start_time)
        & (all_ticks["timestamp"] < end_time)
    ]

    if selected_ticks.empty:
        raise RuntimeError(
            f"Brak ticków w okresie {start_date} – {end_date}. "
            "Sprawdź zakres dat i ścieżkę w narzedzia/tick_config.py."
        )

    first_selected_tick = selected_ticks["timestamp"].iloc[0]

    # Początek świecy, na której znajduje się pierwszy tick okresu.
    first_selected_bar = first_selected_tick.floor(timeframe)

    # Potrzebujemy świec poprzedzających wybrany okres.
    warmup_start = first_selected_bar - warmup_span(
        timeframe, strategy_module
    )

    print(f"Okres backtestu: {start_date} – {end_date}")
    print(f"Pierwszy tick w okresie: {first_selected_tick}")
    print(f"Rozgrzewka od: {warmup_start}")

    # Strategie ze szczytem wszech czasów (atrybut HISTORY_HIGH)
    # dostają najwyższy Bid z danych sprzed rozgrzewki.
    if hasattr(strategy_module, "HISTORY_HIGH"):
        strategy_module.HISTORY_HIGH = history_high(
            asset, all_ticks, warmup_start
        )
        print(f"Szczyt sprzed rozgrzewki (z pliku): {strategy_module.HISTORY_HIGH}")

        # Szczyt sprzed początku pliku (atrybut KNOWN_ATH strategii:
        # {aktywo: (wartość, dzień, źródło)}) — bierzemy wyższy.
        known = getattr(strategy_module, "KNOWN_ATH", {}).get(asset)
        if known is not None and pd.Timestamp(known[1]) < warmup_start:
            value, day, source = known
            current = strategy_module.HISTORY_HIGH
            if current is None or value > current:
                strategy_module.HISTORY_HIGH = float(value)
                print(f"Szczyt z KNOWN_ATH: {value} ({day}, {source}) — wyższy niż w pliku")

    # Strategie z ceną "1 tick za świecą" (atrybut TICK) dostają
    # najmniejszą zmianę ceny aktywa (syminfo.mintick).
    if hasattr(strategy_module, "TICK"):
        strategy_module.TICK = TICK_SIZE[asset]

    # Strategie z własnymi świecami (np. Renko, atrybut BUILD_BARS)
    # dostają nazwę aktywa (atrybut ASSET), np. do wielkości cegły.
    if hasattr(strategy_module, "ASSET"):
        strategy_module.ASSET = asset

    # ========================================================
    # 2. BACKTEST
    # ========================================================

    def backtest_tick_source():
        # Ticki są posortowane, więc wycinamy zakres po pozycjach
        # zamiast maską — bez kopii całej tabeli w pamięci.
        times = all_ticks["timestamp"]
        first = times.searchsorted(warmup_start, side="left")
        last = times.searchsorted(end_time, side="left")

        # Silnik oczekuje iteratora DataFrame'ów.
        yield all_ticks.iloc[first:last].reset_index(drop=True)

    result = run_backtest(
        tick_source=backtest_tick_source,
        strategy=strategy_module.generate_signals,
        timeframe=timeframe,
        initial_capital=initial_capital,
        commission=COMMISSION[asset],
        slippage_ticks=SLIPPAGE_TICKS,
        tick_size=TICK_SIZE[asset],
        # Strategia może podać własne ryzyko (np. 0,5% od autora).
        risk_per_trade=getattr(strategy_module, "RISK_PER_TRADE", RISK_PER_TRADE),
        # Świece rozgrzewki liczą wskaźniki, ale nie handlują.
        trade_start=start_time,
        opposite_signal=strategy_module.OPPOSITE_SIGNAL,
        same_signal=strategy_module.SAME_SIGNAL,
        # Najwięcej wejść w jedną pozycję przy SAME_SIGNAL = "add".
        max_entries=getattr(strategy_module, "PYRAMIDING", 1),
        # Strategie bez SL: część kapitału na pozycję (np. 100%).
        equity_fraction=getattr(strategy_module, "EQUITY_FRACTION", None),
        # Częściowe wyjścia na TP1/TP2/TP3, np. (1/3, 1/3, 1/3).
        tp_split=getattr(strategy_module, "TP_SPLIT", None),
        # Własne świece zamiast czasowych, np. cegły Renko.
        bar_builder=getattr(strategy_module, "BUILD_BARS", None),
        # Limity dzienne, np. max 3 transakcje i koniec dnia po 2 stratach.
        max_trades_per_day=getattr(strategy_module, "MAX_TRADES_PER_DAY", None),
        max_losses_per_day=getattr(strategy_module, "MAX_LOSSES_PER_DAY", None),
        # Po TP1 reszta pozycji ze SL na wejściu; przerwa po serii strat.
        breakeven_after_tp1=getattr(strategy_module, "BREAKEVEN_AFTER_TP1", False),
        max_losing_streak=getattr(strategy_module, "MAX_LOSING_STREAK", None),
    )

    bars_all = result["bars"].copy()
    trades_all = result["trades"].copy()
    equity_all = result["equity"].copy()

    if bars_all.empty:
        raise RuntimeError("Brak świec do narysowania.")

    # ========================================================
    # 3. OGRANICZENIE WYKRESU DO WYBRANEGO OKRESU
    # ========================================================

    # Wskaźniki zostały policzone na danych obejmujących rozgrzewkę.
    # Dopiero teraz ograniczamy widok do wybranego okresu.
    bars = bars_all[
        (bars_all.index >= start_time)
        & (bars_all.index < end_time)
    ].copy()

    if bars.empty:
        raise RuntimeError(
            "Brak świec w wybranym okresie po przetworzeniu danych."
        )

    # Odrzucamy transakcje, które rozpoczęły się przed okresem.
    # Ponieważ backtest rozpoczyna się od świec rozgrzewki,
    # transakcje z rozgrzewki nie powinny być częścią wyników okresu.
    trades = trades_all[
        (trades_all["entry_time"] >= start_time)
        & (trades_all["entry_time"] < end_time)
    ].copy() if not trades_all.empty else trades_all.copy()

    # Krzywa kapitału obejmuje tylko wybrany okres.
    if not equity_all.empty:
        equity = equity_all.copy()
        equity["timestamp"] = pd.to_datetime(equity["timestamp"])

        equity = equity[
            (equity["timestamp"] >= start_time)
            & (equity["timestamp"] < end_time)
        ].copy()
    else:
        equity = equity_all.copy()

    signals = strategy_module.generate_signals(bars_all.copy())
    signals = signals.reindex(bars.index)

    # ========================================================
    # 4. SYGNAŁY I TRANSAKCJE
    # ========================================================

    raw_buy = pd.Series(float("nan"), index=bars.index)
    raw_sell = pd.Series(float("nan"), index=bars.index)

    entries_long = pd.Series(float("nan"), index=bars.index)
    entries_short = pd.Series(float("nan"), index=bars.index)
    exits = pd.Series(float("nan"), index=bars.index)

    buy_mask = signals["buy"].fillna(False).astype(bool)
    sell_mask = signals["sell"].fillna(False).astype(bool)

    # Odstęp znaczników: ułamek typowej wysokości świecy, a nie
    # procent ceny (na EURUSD 0,1% to kilka świec).
    gap = _marker_gap(
        bars["high"].to_numpy(dtype=float), bars["low"].to_numpy(dtype=float)
    )
    raw_buy.loc[buy_mask] = bars.loc[buy_mask, "low"] - 0.7 * gap
    raw_sell.loc[sell_mask] = bars.loc[sell_mask, "high"] + 0.7 * gap

    if not trades.empty:
        for _, trade in trades.iterrows():
            entry_idx = nearest_bar_index(
                bars.index, trade["entry_time"]
            )
            exit_idx = nearest_bar_index(
                bars.index, trade["exit_time"]
            )

            if trade["side"] == "long":
                entries_long.iloc[entry_idx] = float(
                    trade["entry_price"]
                )
            else:
                entries_short.iloc[entry_idx] = float(
                    trade["entry_price"]
                )

            exits.iloc[exit_idx] = float(trade["exit_price"])

    # ========================================================
    # 5. WSKAŹNIKI STRATEGII DO WYKRESU
    # ========================================================

    # Liczone na świecach z rozgrzewką, pokazywane tylko w okresie.
    indicators = strategy_module.indicators(bars_all.copy())

    # indicators()["signal_markers"] = False: bez małych trójkątów
    # sygnału (strategia oznacza świece sygnałowe sama, np. SFP).
    show_signals = indicators.get("signal_markers", True)
    if not show_signals:
        raw_buy[:] = np.nan
        raw_sell[:] = np.nan

    trend = indicators.get("trend")

    if trend is not None:
        trend = trend.reindex(bars.index).copy()

        # Ukrycie początkowych 300 świec dotyczy tylko wizualizacji.
        # Nie zmienia obliczeń filtra ani sygnałów.
        trend.iloc[:min(300, len(trend))] = np.nan

    # Opcjonalne etykiety: (nazwa, maska świec, tekst, kolor,
    # "above"/"below"), np. zielone i czerwone „B” LuxAlgo.
    bar_labels = indicators.get("labels") or []

    # Opcjonalne dodatkowe linie na cenie: (nazwa, seria, kolor),
    # np. dwie średnie kroczące.
    overlays = [
        (name, series.reindex(bars.index), color)
        for name, series, color in indicators.get("overlays") or []
    ]

    # Opcjonalne kropki w podanej cenie: (nazwa, seria cen, kolor,
    # "above"/"below"), np. pivoty na knotach.
    markers = [
        (name, series.reindex(bars.index), color, location)
        for name, series, color, location in indicators.get("markers") or []
    ]

    # Opcjonalne wypełnienie korpusów świec przez wskaźnik:
    # {"base", "value", "color"} — serie na każdą świecę. Korpus jest
    # wtedy pusty z ramką w kolorze ceny, a w środku pasek od base
    # do value (jak Volume Delta Candles LuxAlgo).
    candle_fill = indicators.get("candle_fill")

    # Opcjonalne strefy (prostokąty) i odcinki linii na cenie:
    # zones (czas od, czas do, góra, dół, kolor), lines (czas od,
    # cena od, czas do, cena do, kolor) — przycięte do okresu.
    shape_zones, shape_lines = clip_shapes(
        indicators.get("zones"), indicators.get("lines"),
        bars_all.index, bars.index[0], bars.index[-1],
    )

    if candle_fill is not None:
        candle_fill = {
            key: series.reindex(bars.index)
            for key, series in candle_fill.items()
        }

    # Panel wskaźnika pod ceną i opcjonalny drugi (np. MACD).
    # Klucz "points": kropki (nazwa, seria, kolor), np. przecięcia.
    panel = reindex_panel(indicators["panel"], bars.index)
    panel2 = reindex_panel(indicators.get("panel2"), bars.index)

    # ========================================================
    # 7. WYKRES CENY I WSKAŹNIKÓW
    # ========================================================

    addplots = [
        mpf.make_addplot(
            raw_buy,
            type="scatter",
            marker="^",
            markersize=45,
            color="deepskyblue",
        ),
        mpf.make_addplot(
            raw_sell,
            type="scatter",
            marker="v",
            markersize=45,
            color="orange",
        ),
        mpf.make_addplot(
            entries_long,
            type="scatter",
            marker="^",
            markersize=180,
            color="lime",
        ),
        mpf.make_addplot(
            entries_short,
            type="scatter",
            marker="v",
            markersize=180,
            color="red",
        ),
        mpf.make_addplot(
            exits,
            type="scatter",
            marker="x",
            markersize=140,
            color="black",
        ),
    ]

    for _, series, color in overlays:
        addplots.append(
            mpf.make_addplot(series, color=color, width=1.5)
        )

    for _, series, color, _ in markers:
        if series.notna().any():
            addplots.append(
                mpf.make_addplot(
                    series, type="scatter", marker="o",
                    markersize=25, color=color,
                )
            )

    def panel_plots(p, number, default_range):
        # Drugi panel bez "range" (np. MACD) dostaje skalę z danych.
        y_range = p.get("range", default_range)
        extra = {"ylim": y_range}
        if y_range is None:
            values = pd.concat([s for _, s, _ in p["lines"]], axis=1)
            lo, hi = np.nanmin(values.to_numpy(dtype=float)), np.nanmax(values.to_numpy(dtype=float))
            pad = (hi - lo) * 0.08 or 1.0
            y_range = (lo - pad, hi + pad)
            # Jedna oś Y na panel — inaczej mplfinance dokłada drugą,
            # gdy serie mają różny zakres.
            extra = {"ylim": y_range, "secondary_y": False}

        for i, (_, series, color) in enumerate(p["lines"]):
            addplots.append(
                mpf.make_addplot(
                    series,
                    panel=number,
                    color=color,
                    ylabel=p["title"] if i == 0 else "",
                    **extra,
                )
            )

        # Poziomy panelu (np. 30 i 70 dla RSI) jako przerywane linie.
        levels = p.get("levels", ())
        level_colors = p.get("level_colors") or ["gray"] * len(levels)
        for level, level_color in zip(levels, level_colors):
            addplots.append(
                mpf.make_addplot(
                    pd.Series(float(level), index=bars.index),
                    panel=number,
                    color=level_color,
                    width=1.2,
                    linestyle="--",
                    **extra,
                )
            )

        for _, series, color in p.get("points") or []:
            addplots.append(
                mpf.make_addplot(
                    series,
                    panel=number,
                    type="scatter",
                    marker="o",
                    markersize=40,
                    color=color,
                    **extra,
                )
            )

    panel_plots(panel, 1, (0, 100))
    if panel2:
        panel_plots(panel2, 2, None)

    # mplfinance wywraca się na serii bez ani jednej wartości: przy
    # automatycznym wyborze osi Y liczy maksimum z pustej listy.
    # Puste serie punktów (np. brak sygnałów short) pomijamy, puste
    # linie (np. trailing stop bez transakcji w okresie) rysujemy na
    # głównej osi panelu — nic nie widać, a panel zostaje.
    def has_values(data) -> bool:
        return bool(pd.DataFrame(data).notna().any().all())

    addplots = [
        plot
        for plot in addplots
        if plot["type"] != "scatter" or has_values(plot["data"])
    ]
    for plot in addplots:
        if not has_values(plot["data"]):
            plot["secondary_y"] = False

    fig, axes = mpf.plot(
        bars,
        type="candle",
        style=(
            "yahoo"
            if candle_fill is None
            # Puste korpusy z ramką w kolorze ceny — w środku
            # wypełnienie wskaźnika rysowane niżej.
            else mpf.make_mpf_style(
                base_mpf_style="yahoo",
                marketcolors=mpf.make_marketcolors(
                    up="white",
                    down="white",
                    edge={"up": "#26a69a", "down": "#ef5350"},
                    wick={"up": "#26a69a", "down": "#ef5350"},
                    ohlc={"up": "#26a69a", "down": "#ef5350"},
                ),
            )
        ),
        volume=False,
        addplot=addplots,
        panel_ratios=(5, 2, 2) if panel2 else (5, 2),
        figsize=(18, 12),
        title=(
            f"{asset} | {timeframe} | {strategy_module.NAME}\n"
            f"{start_date} – {end_date}"
        ),
        ylabel="Cena Bid",
        datetime_format="%Y-%m-%d %H:%M",
        xrotation=15,
        returnfig=True,
        warn_too_much_data=len(bars) + 1,
    )

    price_ax = axes[0]

    if candle_fill is not None:
        base = candle_fill["base"].to_numpy(dtype=float)
        value = candle_fill["value"].to_numpy(dtype=float)
        has_fill = np.isfinite(base) & np.isfinite(value)
        price_ax.bar(
            np.arange(len(bars))[has_fill],
            (value - base)[has_fill],
            bottom=base[has_fill],
            width=0.5,
            color=candle_fill["color"].to_numpy(dtype=object)[has_fill],
            linewidth=0,
        )

    # ========================================================
    # 8. TWO-POLE FILTER W KOLORACH
    # ========================================================

    x = np.arange(len(bars))
    y = (
        trend.to_numpy(dtype=float)
        if trend is not None
        else np.full(len(bars), np.nan)
    )

    valid = np.isfinite(y)

    if valid.sum() >= 2:
        points = np.column_stack((x, y)).reshape(-1, 1, 2)
        segments = np.concatenate(
            [points[:-1], points[1:]],
            axis=1,
        )

        delta = trend.diff(2).to_numpy()
        colors = []

        for i in range(len(segments)):
            idx = i + 1

            if (
                not np.isfinite(y[i])
                or not np.isfinite(y[i + 1])
                or idx >= len(delta)
                or not np.isfinite(delta[idx])
            ):
                colors.append("yellow")
            elif delta[idx] > 0:
                colors.append("lime")
            elif delta[idx] < 0:
                colors.append("red")
            else:
                colors.append("yellow")

        line = LineCollection(
            segments,
            colors=colors,
            linewidths=2,
            zorder=5,
        )

        price_ax.add_collection(line)

    # Etykiety wskaźnika jak w TradingView.
    for _, mask, text, color, location in bar_labels:
        mask = mask.reindex(bars.index).fillna(False).to_numpy(dtype=bool)
        above = location == "above"

        for i in np.flatnonzero(mask):
            price_ax.text(
                i,
                bars["high"].iloc[i] + 1.5 * gap
                if above
                else bars["low"].iloc[i] - 1.5 * gap,
                text,
                color="white",
                fontsize=10,
                fontweight="bold",
                ha="center",
                va="bottom" if above else "top",
                bbox=dict(boxstyle="square,pad=0.2", fc=color, ec="none"),
                zorder=6,
            )

    # ========================================================
    # 9. POZIOMY SL I TP
    # ========================================================

    if not trades.empty:
        for _, trade in trades.iterrows():
            entry_idx = nearest_bar_index(
                bars.index, trade["entry_time"]
            )
            exit_idx = nearest_bar_index(
                bars.index, trade["exit_time"]
            )

            if exit_idx < entry_idx:
                exit_idx = entry_idx

            sl = trade.get("stop_loss")
            tp = trade.get("take_profit")

            if pd.notna(sl):
                price_ax.hlines(
                    float(sl),
                    entry_idx,
                    exit_idx,
                    colors="red",
                    linestyles="dashed",
                    linewidth=1.0,
                    alpha=0.8,
                )

            if pd.notna(tp):
                price_ax.hlines(
                    float(tp),
                    entry_idx,
                    exit_idx,
                    colors="green",
                    linestyles="dashed",
                    linewidth=1.0,
                    alpha=0.8,
                )

    # ========================================================
    # 10. WYKRES KAPITAŁU POD WYKRESEM CENY
    # ========================================================

    # mplfinance zwraca osie obu paneli; equity dodajemy jako
    # kolejny panel Matplotlib współdzielący oś X z wykresem ceny.
    # Szerokość i lewa krawędź jak w panelu ceny, aby daty
    # obu wykresów pokrywały się w pionie. Panele mplfinance kończą
    # się na 0,18 wysokości, więc kapitał zajmuje pas 0,05–0,17.
    price_box = price_ax.get_position()

    equity_ax = fig.add_axes(
        [price_box.x0, 0.05, price_box.width, 0.12],
        sharex=price_ax,
    )

    equity_ax.set_ylabel("Kapitał ($)")
    equity_ax.set_xlabel("Data")
    equity_ax.axhline(
        initial_capital,
        linestyle="--",
        linewidth=1,
        color="gray",
        label="Kapitał początkowy",
    )

    if not equity.empty and {"timestamp", "equity"}.issubset(equity.columns):
        equity = equity.sort_values("timestamp")

        times = pd.to_datetime(equity["timestamp"])
        values = pd.to_numeric(equity["equity"], errors="coerce")

        valid_equity = values.notna()
        times = times[valid_equity]
        values = values[valid_equity]

        # Oś X jest współdzielona ze świecami, które mplfinance
        # rysuje w numerach świec (0, 1, 2...), a nie w datach.
        # Zamieniamy więc czas każdego punktu na numer świecy.
        positions = bars.index.searchsorted(times, side="right") - 1
        x_equity = np.clip(positions, 0, len(bars) - 1).astype(float)
        y_equity = values.to_numpy(dtype=float)

        if len(y_equity) >= 2:
            # Kolor odcinka zależy od położenia obu punktów
            # względem kapitału początkowego.
            y0 = y_equity[:-1]
            y1 = y_equity[1:]

            colors = np.where(
                (y0 >= initial_capital) & (y1 >= initial_capital),
                "green",
                np.where(
                    (y0 < initial_capital) & (y1 < initial_capital),
                    "red",
                    "gray",
                ),
            )

            points = np.column_stack((x_equity, y_equity))
            segments = np.stack((points[:-1], points[1:]), axis=1)

            equity_ax.add_collection(
                LineCollection(
                    segments,
                    colors=list(colors),
                    linewidths=1.5,
                )
            )

            equity_ax.set_ylim(
                min(y_equity.min(), initial_capital) * 0.995,
                max(y_equity.max(), initial_capital) * 1.005,
            )

        elif len(y_equity) == 1:
            equity_ax.scatter(x_equity, y_equity, s=10)

    else:
        equity_ax.text(
            0.5,
            0.5,
            "Brak danych krzywej kapitału w wybranym okresie",
            ha="center",
            va="center",
            transform=equity_ax.transAxes,
        )

    equity_ax.grid(True, alpha=0.25)
    equity_ax.legend(loc="upper left")

    # Ukrywamy etykiety dat z górnych paneli.
    for ax in axes:
        if ax is not equity_ax:
            ax.tick_params(axis="x", labelbottom=False)

    # Dopasowanie odstępów, żeby panele nie nachodziły na siebie.
    fig.subplots_adjust(
        left=0.10,
        right=0.95,
        top=0.91,
        bottom=0.28,
        hspace=0.05,
    )

    # Statystyki okresu nad wykresem ceny.
    stats = period_stats(trades, equity, initial_capital)
    draw_stats(fig, stats, 0.04, 0.96)

    # ========================================================
    # 11. WYNIKI
    # ========================================================

    if trades_path is not None and not trades.empty:
        trades.to_csv(trades_path, index=False, sep=";", decimal=",")

    if html_path is not None:
        try:
            save_interactive_chart(
                html_path,
                title=(
                    f"{asset} | {timeframe} | {start_date} – {end_date}"
                    f" | {strategy_module.NAME}"
                ),
                bars=bars,
                signals=signals,
                trades=trades,
                show_signals=show_signals,
                trend=trend,
                panel=panel,
                panel2=panel2,
                equity=equity,
                stats=stats,
                initial_capital=initial_capital,
                labels=bar_labels,
                overlays=overlays,
                candle_fill=candle_fill,
                markers=markers,
                zones=shape_zones,
                lines=shape_lines,
            )
        except ImportError:
            print(
                "Brak biblioteki plotly — wykres HTML pominięty. "
                "Zainstaluj ją komendą: pip install plotly"
            )

    if print_trades:
        print("\n=== TRANSAKCJE DO KONTROLI ===")

        if not trades.empty:
            columns = [
                "side",
                "entry_time",
                "exit_time",
                "entry_price",
                "exit_price",
                "stop_loss",
                "take_profit",
                "reason",
                "net_pnl",
            ]

            available_columns = [
                column for column in columns if column in trades.columns
            ]

            print(trades[available_columns].to_string(index=False))
        else:
            print("Brak zamkniętych transakcji w wybranym okresie.")

    print("\n=== PODSUMOWANIE OKRESU ===")

    # Statystyki tylko dla wybranego okresu, bez rozgrzewki —
    # te same, które są pokazane nad wykresem.
    for key, value in stats.items():
        print(f"{key}: {value}")

    if save_path is not None:
        fig.savefig(save_path, dpi=100)

    if show:
        plt.show()
    else:
        plt.close(fig)

    # Krzywa kapitału okresu dla plansz w run_all_assets.py.
    if not equity.empty:
        equity = equity[["timestamp", "equity"]]
    stats["equity"] = equity
    # Transakcje okresu do sklejenia testu w kawałkach.
    stats["trades_table"] = trades
    # Świece dzienne do zbiorczego wykresu HTML testu w kawałkach.
    stats["daily_bars"] = (
        bars[["open", "high", "low", "close"]]
        .resample("1D")
        .agg({"open": "first", "high": "max", "low": "min", "close": "last"})
        .dropna()
    )
    return stats


if __name__ == "__main__":
    # Obok okna matplotlib zapisujemy interaktywny wykres HTML.
    output_dir = folder_wynikow(STRATEGY)
    output_dir.mkdir(parents=True, exist_ok=True)

    main(
        html_path=output_dir / (
            f"{STRATEGY}_{ASSET.replace(' ', '_')}_{TIMEFRAME}"
            f"_{START_DATE}_{END_DATE}.html"
        )
    )
