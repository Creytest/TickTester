
from collections.abc import Callable

import numpy as np
import pandas as pd

from narzedzia.tick_engine import TickExecutionEngine, build_bars


def _find_exit(
    side: str,
    stop_loss: float | None,
    take_profit: float | None,
    bid: np.ndarray,
    ask: np.ndarray,
    start: int,
) -> tuple[int, str | None]:
    """
    Zwraca indeks pierwszego ticku od `start`, na którym zadziała
    SL lub TP, oraz powód zamknięcia. (-1, None), jeśli żaden.

    Szuka w rosnących oknach, aby nie przeglądać całej tablicy
    dla transakcji zamykanych po kilku tickach.
    """
    if stop_loss is None and take_profit is None:
        return -1, None

    n = len(bid)
    pos = start
    window = 4096

    while pos < n:
        stop = min(n, pos + window)
        prices = bid[pos:stop] if side == "long" else ask[pos:stop]

        if side == "long":
            hit_sl = (
                prices <= stop_loss
                if stop_loss is not None
                else np.zeros(len(prices), dtype=bool)
            )
            hit_tp = (
                prices >= take_profit
                if take_profit is not None
                else np.zeros(len(prices), dtype=bool)
            )
        else:
            hit_sl = (
                prices >= stop_loss
                if stop_loss is not None
                else np.zeros(len(prices), dtype=bool)
            )
            hit_tp = (
                prices <= take_profit
                if take_profit is not None
                else np.zeros(len(prices), dtype=bool)
            )

        hit = hit_sl | hit_tp

        if hit.any():
            k = int(hit.argmax())
            # Na tym samym ticku SL ma pierwszeństwo przed TP.
            reason = "stop_loss" if hit_sl[k] else "take_profit"
            return pos + k, reason

        pos = stop
        window *= 2

    return -1, None


def _find_exit_breakeven(
    side: str,
    stop_loss: float | None,
    take_profit: float | None,
    break_even: float,
    entry_price: float,
    bid: np.ndarray,
    ask: np.ndarray,
    start: int,
) -> tuple[int, str | None]:
    """
    SL/TP z przesunięciem SL na cenę wejścia (break even), gdy cena
    (Bid dla longa, Ask dla shorta) dojdzie do poziomu break_even.

    Najpierw szukamy SL albo poziomu break_even. Jeśli pierwszy
    był break_even, od tego ticku SL = cena wejścia, a TP bez zmian.
    Wyjście na przesuniętym SL ma powód "breakeven".
    """
    index, reason = _find_exit(side, stop_loss, break_even, bid, ask, start)

    if index == -1 or reason == "stop_loss":
        return index, reason

    # Na ticku index cena jest już za break_even, więc SL na wejściu
    # nie zadziała na nim, a TP tak.
    index, reason = _find_exit(side, entry_price, take_profit, bid, ask, index)
    if reason == "stop_loss":
        reason = "breakeven"
    return index, reason


def _find_trailing_exit(
    side: str,
    levels: np.ndarray,
    bar_starts: np.ndarray,
    timestamps: np.ndarray,
    bid: np.ndarray,
    ask: np.ndarray,
    start: int,
) -> tuple[int, str | None, float | None]:
    """
    Wyjście na stopie przesuwanym co świecę (trailing stop).

    levels[j] to poziom stopu ustawiony na zamknięciu świecy j,
    więc w świecy b obowiązuje levels[b - 1] — jak strategy.exit
    wywoływane w Pine Script na każdej świecy. NaN: brak stopu.

    Zwraca indeks ticku, powód zamknięcia i poziom stopu, który
    zadziałał, albo (-1, None, None).
    """
    n = len(bid)
    pos = start
    window = 4096

    while pos < n:
        stop = min(n, pos + window)

        # Numer świecy dla każdego ticku liczymy tylko w oknie,
        # aby nie trzymać w pamięci tablicy dla wszystkich ticków.
        bar = np.searchsorted(
            bar_starts, timestamps[pos:stop], side="right"
        ) - 1
        stop_levels = levels[np.maximum(bar - 1, 0)]
        stop_levels = np.where(bar >= 1, stop_levels, np.nan)

        if side == "long":
            hit = bid[pos:stop] <= stop_levels
        else:
            hit = ask[pos:stop] >= stop_levels

        if hit.any():
            k = int(hit.argmax())
            return pos + k, "trailing_stop", float(stop_levels[k])

        pos = stop
        window *= 2

    return -1, None, None


def run_backtest(
    tick_source: Callable,
    strategy: Callable[[pd.DataFrame], pd.DataFrame],
    timeframe: str = "5min",
    initial_capital: float = 10_000.0,
    commission: float = 0.0005,
    slippage_ticks: int = 1,
    tick_size: float = 0.01,
    risk_per_trade: float = 0.01,
    fixed_quantity: float = 1.0,
    equity_fraction: float | None = None,
    trade_start=None,
    opposite_signal: str = "ignore",
    same_signal: str = "ignore",
    max_entries: int = 1,
    tp_split: tuple | None = None,
    bar_builder: Callable[[pd.DataFrame], pd.DataFrame] | None = None,
    max_trades_per_day: int | None = None,
    max_losses_per_day: int | None = None,
    breakeven_after_tp1: bool = False,
    max_losing_streak: int | None = None,
) -> dict:
    """
    Backtest strategii na tickach Bid/Ask.

    tick_source() musi zwracać nowy iterator ticków przy każdym
    wywołaniu.

    Strategia otrzymuje świece Bid OHLC z kolumną volume (liczba
    ticków albo prawdziwy wolumen, gdy ticki mają kolumnę volume)
    i zwraca kolumny: buy, sell oraz opcjonalnie stop_loss
    i take_profit.

    Opcjonalne kolumny trail_long / trail_short włączają stop
    przesuwany co świecę: poziom z zamknięcia świecy obowiązuje
    od następnej świecy dla otwartej pozycji long / short.
    stop_loss przy sygnale służy wtedy do wielkości pozycji
    i powinien być równy poziomowi trailing stopu tej świecy.

    Sygnał jest wykonywany na pierwszym dostępnym ticku
    po zamknięciu świecy sygnałowej.

    equity_fraction: wielkość pozycji bez SL jako część kapitału,
    np. 1.0 = 100% kapitału z kapitalizacją. None: fixed_quantity.

    trade_start: opcjonalny początek handlu, np. START_DATE.
    Ticki i świece wcześniejsze służą tylko do rozgrzania
    wskaźników — przed tą chwilą nie otwieramy pozycji.

    Sygnał przy otwartej pozycji (odpowiedniki Pine Script):
    opposite_signal="reverse" — przeciwny sygnał zamyka pozycję
        i otwiera odwrotną (strategy.entry w drugą stronę),
    same_signal="update_exits" — sygnał w tę samą stronę nie
        dokłada pozycji, ale przestawia jej SL i TP (ponowne
        strategy.exit z tym samym id),
    same_signal="add" — sygnał w tę samą stronę dokłada kolejne
        wejście (pyramiding), najwyżej max_entries wejść w sumie.
        Wielkość dokładki: equity_fraction kapitału albo
        fixed_quantity. Wszystkie wejścia zamykają się razem,
        a każde jest osobną transakcją na liście (jak w TV).
    "ignore" — sygnał jest pomijany.

    Częściowe wyjścia (tp_split, np. (1/3, 1/3, 1/3)): pozycja
    dzieli się na części, każda z własnym TP z kolumn take_profit,
    take_profit_2, take_profit_3 i wspólnym SL. Każda część jest
    osobną transakcją na liście (jak strategy.exit z qty_percent).

    Opcjonalna kolumna entry_stop (zlecenie stop, jak strategy.entry
    ze stop= w Pine Script): sygnał buy / sell z ceną entry_stop
    wchodzi dopiero, gdy Ask (long) wzrośnie do tej ceny albo Bid
    (short) spadnie do niej w następnej świecy. Niewypełnione
    zlecenie wygasa wraz z tą świecą — strategia ponawia je
    sygnałem na kolejnej świecy. NaN: wejście jak zwykle.

    Opcjonalna kolumna entry_touch (wejście na dotyku poziomu):
    sygnał buy / sell z ceną entry_touch wchodzi rynkowo na
    pierwszym ticku następnej świecy, na którym Bid (cena świec)
    spadnie do tej ceny (long) albo wzrośnie do niej (short) —
    np. dotknięcie średniej od góry przy longu. Wygasa jak
    entry_stop. NaN: wejście jak zwykle.

    Opcjonalna kolumna break_even: gdy cena dojdzie do tego poziomu,
    SL przesuwa się na cenę wejścia (wyjście z powodem "breakeven").
    Działa przy stałym SL/TP, bez trailing stopu i tp_split.

    Opcjonalne kolumny exit_long / exit_short (odpowiednik
    strategy.close): zamykają otwartą pozycję long / short na
    pierwszym ticku po zamknięciu świecy, bez otwierania nowej.

    Opcjonalna kolumna exit_on_close: zamyka otwartą pozycję (long
    lub short) na ostatnim ticku PRZED zamknięciem tej świecy, czyli
    po cenie zamknięcia świecy — np. koniec sesji, gdy następny tick
    byłby dopiero po przerwie. Na tej świecy nie może być buy / sell.

    bar_builder: opcjonalna funkcja ticki → świece zamiast świec
    czasowych (np. cegły Renko). Świece muszą mieć kolumnę
    close_time: chwilę zamknięcia; sygnał wykonuje się na pierwszym
    ticku od tej chwili. timeframe służy wtedy tylko do krzywej
    kapitału.

    Limity dzienne (dzień kalendarzowy w czasie danych):
    max_trades_per_day — najwięcej otwartych transakcji danego dnia,
    max_losses_per_day — po tylu stratnych transakcjach zamkniętych
    danego dnia nie otwieramy kolejnych do końca dnia. None: bez limitu.
    max_losing_streak — po tylu pozycjach z rzędu zamkniętych na SL
    przerwa do następnego dnia (licznik zaczyna się wtedy od zera).

    breakeven_after_tp1 (z tp_split): po trafieniu TP1 pozostałe części
    pozycji mają SL na cenie wejścia (wyjście z powodem "breakeven").

    Zamiast przechodzić w Pythonie przez każdy tick, silnik
    wyszukuje na tablicach numpy tylko ticki, na których coś
    się dzieje: wejście po sygnale oraz pierwsze trafienie SL/TP.
    Wynik jest taki sam jak przy przetwarzaniu tick po ticku.
    """

    engine = TickExecutionEngine(
        initial_capital=initial_capital,
        commission=commission,
        slippage_ticks=slippage_ticks,
        tick_size=tick_size,
        risk_per_trade=risk_per_trade,
    )

    # ========================================================
    # 1. Wczytanie ticków do pamięci
    # ========================================================

    chunks = [chunk for chunk in tick_source() if not chunk.empty]

    if not chunks:
        raise ValueError("Nie udało się utworzyć świec z ticków.")

    # Przy jednej, już posortowanej partii unikamy kopii całej
    # tabeli — dla kilku lat ticków BTC to kilka GB pamięci.
    if len(chunks) == 1:
        ticks = chunks[0]
    else:
        ticks = pd.concat(chunks, ignore_index=True)

    if not ticks["timestamp"].is_monotonic_increasing:
        ticks = ticks.sort_values("timestamp", kind="stable")

    ticks = ticks.reset_index(drop=True)

    # ========================================================
    # 2. Budowa świec i generowanie sygnałów
    # ========================================================

    if bar_builder is not None:
        bars = bar_builder(ticks)
    else:
        bars = build_bars([ticks], timeframe)

    if bars.empty:
        raise ValueError("Nie udało się utworzyć świec z ticków.")

    signals = strategy(bars.copy())

    if not signals.index.equals(bars.index):
        raise ValueError(
            "Indeks sygnałów musi być identyczny z indeksem świec."
        )

    if not {"buy", "sell"}.issubset(signals.columns):
        raise ValueError(
            "Strategia musi zwracać kolumny 'buy' i 'sell'."
        )

    # Zdarzenia tworzymy tylko dla świec z sygnałem — pozostałe
    # i tak byłyby pominięte w pętli egzekucji.
    buy = signals["buy"].astype(bool).to_numpy()
    sell = signals["sell"].astype(bool).to_numpy()
    if "close_time" in bars.columns:
        close_times = pd.DatetimeIndex(bars["close_time"])
    else:
        close_times = bars.index + pd.Timedelta(timeframe)
    stop_losses = (
        signals["stop_loss"].to_numpy()
        if "stop_loss" in signals.columns
        else None
    )
    take_profits = (
        signals["take_profit"].to_numpy()
        if "take_profit" in signals.columns
        else None
    )

    extra_tps = [
        signals[column].to_numpy(dtype=float)
        if column in signals.columns
        else None
        for column in ("take_profit_2", "take_profit_3")
    ]

    entry_stops = (
        signals["entry_stop"].to_numpy(dtype=float)
        if "entry_stop" in signals.columns
        else None
    )
    entry_touches = (
        signals["entry_touch"].to_numpy(dtype=float)
        if "entry_touch" in signals.columns
        else None
    )
    break_evens = (
        signals["break_even"].to_numpy(dtype=float)
        if "break_even" in signals.columns
        else None
    )
    # Zlecenie stop ważne do końca następnej świecy.
    stop_until = np.append(
        close_times[1:].to_numpy(),
        np.datetime64("NaT"),
    )

    exit_long = (
        signals["exit_long"].astype(bool).to_numpy()
        if "exit_long" in signals.columns
        else np.zeros(len(bars), dtype=bool)
    )
    exit_short = (
        signals["exit_short"].astype(bool).to_numpy()
        if "exit_short" in signals.columns
        else np.zeros(len(bars), dtype=bool)
    )

    exit_on_close = (
        signals["exit_on_close"].astype(bool).to_numpy()
        if "exit_on_close" in signals.columns
        else np.zeros(len(bars), dtype=bool)
    )

    if (exit_on_close & (buy | sell)).any():
        raise ValueError(
            "exit_on_close nie może wypadać na świecy z buy / sell."
        )

    signal_events = []

    for i in np.flatnonzero(
        buy | sell | exit_long | exit_short | exit_on_close
    ):
        signal_events.append(
            {
                "time": close_times[i],
                "on_close": bool(exit_on_close[i]),
                "buy": bool(buy[i]),
                "sell": bool(sell[i]),
                "exit_long": bool(exit_long[i]),
                "exit_short": bool(exit_short[i]),
                "stop_loss": (
                    stop_losses[i]
                    if stop_losses is not None
                    else None
                ),
                "take_profit": (
                    take_profits[i]
                    if take_profits is not None
                    else None
                ),
                "entry_stop": (
                    entry_stops[i]
                    if entry_stops is not None
                    else np.nan
                ),
                "entry_touch": (
                    entry_touches[i]
                    if entry_touches is not None
                    else np.nan
                ),
                "break_even": (
                    break_evens[i]
                    if break_evens is not None
                    else np.nan
                ),
                "stop_until": stop_until[i],
                "extra_tps": [
                    float(column[i]) if column is not None else np.nan
                    for column in extra_tps
                ],
            }
        )

    signal_events.sort(key=lambda event: event["time"])

    trail_levels = {
        side: (
            signals[column].to_numpy(dtype=float)
            if column in signals.columns
            else None
        )
        for side, column in (
            ("long", "trail_long"),
            ("short", "trail_short"),
        )
    }

    # ========================================================
    # 3. Egzekucja na tickach
    # ========================================================

    valid = (ticks["bid"] > 0) & (ticks["ask"] >= ticks["bid"])

    if not valid.all():
        ticks = ticks.loc[valid].reset_index(drop=True)

    timestamps = ticks["timestamp"].to_numpy()

    if trade_start is not None:
        trade_start = (
            pd.Timestamp(trade_start)
            .to_datetime64()
            .astype(timestamps.dtype)
        )
    bar_starts = bars.index.to_numpy().astype(timestamps.dtype)
    bids = ticks["bid"].to_numpy(dtype=float)
    asks = ticks["ask"].to_numpy(dtype=float)
    n_ticks = len(ticks)

    def tick_at(i: int) -> tuple[pd.Timestamp, float, float]:
        return (
            pd.Timestamp(timestamps[i]),
            float(bids[i]),
            float(asks[i]),
        )

    # Indeks ticku, na którym otwarta pozycja zostanie zamknięta
    # przez SL/TP (-1: do końca danych).
    exit_index = -1
    exit_reason = None
    exit_stop = None

    def find_exit(side, sl, tp, start):
        """SL/TP stałe albo trailing stop, jeśli strategia go podaje."""
        if trail_levels[side] is not None:
            return _find_trailing_exit(
                side, trail_levels[side], bar_starts,
                timestamps, bids, asks, start,
            )
        index, reason = _find_exit(side, sl, tp, bids, asks, start)
        return index, reason, None

    # Dla krzywej kapitału: (indeks wejścia, indeks wyjścia).
    # Wyjście na końcu danych zapisujemy jako n_ticks.
    trade_spans = []

    # Liczba wejść danego dnia (max_trades_per_day).
    opened_per_day: dict = {}

    # Seria strat (max_losing_streak): liczymy pozycje od trades[streak_from],
    # przerwa do końca dnia pause_day.
    streak_from = 0
    pause_day = None

    def losing_streak() -> tuple[int, pd.Timestamp | None]:
        """Pozycje z rzędu (od końca) zamknięte na SL i dzień ostatniej."""
        positions = {}
        for trade in engine.trades[streak_from:]:
            key = trade["entry_time"]
            positions.setdefault(key, []).append(trade)
        count, last_day = 0, None
        for legs in reversed(list(positions.values())):
            if all(leg["reason"] == "stop_loss" for leg in legs):
                count += 1
                if last_day is None:
                    last_day = legs[-1]["exit_time"].normalize()
            else:
                break
        return count, last_day

    # Częściowe wyjścia: (indeks ticku, powód, poziom TP) dla
    # każdej części pozycji, w kolejności TP1, TP2, TP3.
    leg_exits = []

    def close(index, reason):
        # Wszystkie wejścia pozycji kończą się na tym samym ticku.
        legs = len(engine.position.legs)
        engine.close_position(*tick_at(index), reason)
        for span in trade_spans[-legs:]:
            span[1] = index
        leg_exits.clear()

    def close_at_exit():
        nonlocal exit_index, exit_reason
        if leg_exits:
            # Zamykamy pierwszą otwartą część pozycji.
            index, reason, level = leg_exits.pop(0)
            span = trade_spans[-len(engine.position.legs)]
            engine.close_first_leg(
                *tick_at(index), reason, take_profit=level
            )
            span[1] = index
            if leg_exits:
                exit_index, exit_reason = leg_exits[0][0], leg_exits[0][1]
            else:
                exit_index, exit_reason = -1, None
            return

        # Przy trailing stopie zapisujemy poziom, który zadziałał.
        if exit_stop is not None:
            engine.position.stop_loss = exit_stop
        close(exit_index, exit_reason)

    def flush_exits(index):
        """Zamyka wszystko, co SL/TP zamknęły do ticku index."""
        while (
            engine.position is not None
            and exit_index != -1
            and exit_index <= index
        ):
            close_at_exit()

    for event in signal_events:
        # Pomijamy niejednoznaczny sygnał.
        if event["buy"] and event["sell"]:
            continue

        # Pierwszy tick w chwili zamknięcia świecy lub później.
        i = int(
            np.searchsorted(
                timestamps,
                event["time"].to_datetime64().astype(timestamps.dtype),
                side="left",
            )
        )

        # Wyjście na zamknięciu świecy: ostatni tick przed jej końcem.
        if event["on_close"]:
            if engine.position is not None and i > 0:
                # Nie wcześniej niż tick wejścia tej pozycji.
                last = max(i - 1, trade_spans[-1][0])
                flush_exits(last)
                if engine.position is not None:
                    close(last, "session_close")
            continue

        if i >= n_ticks:
            break

        # W okresie rozgrzewki nie otwieramy pozycji.
        if trade_start is not None and timestamps[i] < trade_start:
            continue

        # Sygnał wyjścia zamyka pozycję, jeśli nie zamknął jej
        # wcześniej SL / TP.
        if (
            engine.position is not None
            and event["exit_" + engine.position.side]
        ):
            flush_exits(i)
            if engine.position is not None:
                close(i, "exit_signal")

        if not (event["buy"] or event["sell"]):
            continue

        desired_side = "long" if event["buy"] else "short"

        # Zlecenie stop: wejście na pierwszym ticku, który dojdzie
        # do ceny zlecenia przed końcem następnej świecy.
        # Wejście na dotyku: to samo okno, cena z drugiej strony.
        has_stop = not np.isnan(event["entry_stop"])
        has_touch = not np.isnan(event["entry_touch"])

        if has_stop or has_touch:
            last = (
                n_ticks
                if pd.isna(event["stop_until"])
                else int(np.searchsorted(
                    timestamps,
                    np.datetime64(event["stop_until"]).astype(timestamps.dtype),
                    side="left",
                ))
            )
            if has_stop and desired_side == "long":
                hit = asks[i:last] >= event["entry_stop"]
            elif has_stop:
                hit = bids[i:last] <= event["entry_stop"]
            elif desired_side == "long":
                hit = bids[i:last] <= event["entry_touch"]
            else:
                hit = bids[i:last] >= event["entry_touch"]

            if not hit.any():
                continue
            i += int(hit.argmax())

        sl = event["stop_loss"]
        tp = event["take_profit"]

        sl = (
            None
            if sl is None or pd.isna(sl)
            else float(sl)
        )
        tp = (
            None
            if tp is None or pd.isna(tp)
            else float(tp)
        )

        # SL/TP sprawdzane są przed sygnałami na tym samym ticku,
        # więc pozycja zamknięta na ticku i zwalnia miejsce.
        if engine.position is not None:
            flush_exits(i)

        if engine.position is not None:
            if engine.position.side == desired_side:
                if same_signal == "update_exits":
                    # Nowe poziomy działają od tego ticku; jeśli są
                    # już przekroczone, pozycja zamyka się od razu.
                    engine.position.stop_loss = sl
                    engine.position.take_profit = tp
                    exit_index, exit_reason, exit_stop = find_exit(
                        desired_side, sl, tp, i
                    )
                elif (
                    same_signal == "add"
                    and len(engine.position.legs) < max_entries
                ):
                    timestamp, bid, ask = tick_at(i)
                    if equity_fraction is not None:
                        entry_price = (
                            ask + slippage_ticks * tick_size
                            if desired_side == "long"
                            else bid - slippage_ticks * tick_size
                        )
                        quantity = (
                            engine.capital * equity_fraction / entry_price
                        )
                    else:
                        quantity = fixed_quantity

                    if quantity > 0:
                        engine.add_to_position(
                            timestamp, bid, ask, quantity
                        )
                        trade_spans.append([i, n_ticks])
                continue
            elif opposite_signal == "reverse":
                close(i, "reverse")
            else:
                # Zgodnie z Pine Script wchodzimy tylko bez pozycji.
                continue

        timestamp, bid, ask = tick_at(i)

        # Limity dzienne: liczba wejść i liczba strat tego dnia.
        if max_trades_per_day is not None or max_losses_per_day is not None:
            day = timestamp.normalize()
            if (
                max_trades_per_day is not None
                and opened_per_day.get(day, 0) >= max_trades_per_day
            ):
                continue
            if max_losses_per_day is not None:
                losses = sum(
                    1
                    for trade in engine.trades
                    if trade["exit_time"].normalize() == day
                    and trade["net_pnl"] < 0
                )
                if losses >= max_losses_per_day:
                    continue

        # Po serii strat przerwa do następnego dnia.
        if max_losing_streak is not None:
            day = timestamp.normalize()
            if pause_day is not None:
                if day <= pause_day:
                    continue
                streak_from, pause_day = len(engine.trades), None
            streak, last_day = losing_streak()
            if streak >= max_losing_streak:
                pause_day = last_day
                if day <= pause_day:
                    continue
                streak_from, pause_day = len(engine.trades), None

        # Weryfikujemy SL i TP względem oczekiwanej ceny wejścia.
        if desired_side == "long":
            expected_entry = (
                ask + slippage_ticks * tick_size
            )
            valid_sl = sl is None or sl < expected_entry
            valid_tp = tp is None or tp > expected_entry
        else:
            expected_entry = (
                bid - slippage_ticks * tick_size
            )
            valid_sl = sl is None or sl > expected_entry
            valid_tp = tp is None or tp < expected_entry

        if not valid_sl or not valid_tp:
            continue

        # Nie otwieramy pozycji, jeżeli SL jest już naruszony.
        if (
            desired_side == "long"
            and sl is not None
            and bid <= sl
        ):
            continue

        if (
            desired_side == "short"
            and sl is not None
            and ask >= sl
        ):
            continue

        # Wielkość pozycji: 1% kapitału ryzykowanego przy SL.
        if sl is not None:
            quantity = engine.calculate_position_size(
                side=desired_side,
                bid=bid,
                ask=ask,
                stop_loss=sl,
            )
        elif equity_fraction is not None:
            entry_price = (
                ask + slippage_ticks * tick_size
                if desired_side == "long"
                else bid - slippage_ticks * tick_size
            )
            quantity = engine.capital * equity_fraction / entry_price
        else:
            quantity = fixed_quantity

        if quantity <= 0:
            continue

        split = (
            tp_split is not None
            and tp is not None
            and not any(np.isnan(event["extra_tps"][:len(tp_split) - 1]))
        )
        levels = (
            [tp] + event["extra_tps"][:len(tp_split) - 1]
            if split
            else [tp]
        )
        fractions = tp_split if split else (1.0,)

        if max_trades_per_day is not None:
            day = timestamp.normalize()
            opened_per_day[day] = opened_per_day.get(day, 0) + 1

        engine.open_position(
            side=desired_side,
            timestamp=timestamp,
            bid=bid,
            ask=ask,
            quantity=quantity * fractions[0],
            stop_loss=sl,
            take_profit=tp,
        )
        trade_spans.append([i, n_ticks])

        # Pozostałe części pozycji: to samo wejście, inny TP.
        for fraction in fractions[1:]:
            engine.add_to_position(timestamp, bid, ask, quantity * fraction)
            trade_spans.append([i, n_ticks])

        # SL/TP sprawdzamy od następnego ticku po wejściu.
        if split:
            leg_exits.clear()
            for level in levels:
                index, reason, _ = find_exit(desired_side, sl, level, i + 1)
                leg_exits.append((index, reason, level))
            if (
                breakeven_after_tp1
                and len(leg_exits) > 1
                and leg_exits[0][1] == "take_profit"
            ):
                # Po TP1 reszta pozycji ze SL na cenie wejścia. Na ticku TP1
                # cena jest za wejściem, więc SL działa od kolejnych ticków.
                tp1_index = leg_exits[0][0]
                entry = engine.position.entry_price
                for k in range(1, len(leg_exits)):
                    level = leg_exits[k][2]
                    index, reason = _find_exit(
                        desired_side, entry, level, bids, asks, tp1_index
                    )
                    if reason == "stop_loss":
                        reason = "breakeven"
                    leg_exits[k] = (index, reason, level)
            exit_index, exit_reason = leg_exits[0][0], leg_exits[0][1]
            exit_stop = None
        elif (
            not np.isnan(event["break_even"])
            and trail_levels[desired_side] is None
        ):
            exit_index, exit_reason = _find_exit_breakeven(
                desired_side, sl, tp, float(event["break_even"]),
                engine.position.entry_price, bids, asks, i + 1,
            )
            exit_stop = None
        else:
            exit_index, exit_reason, exit_stop = find_exit(
                desired_side, sl, tp, i + 1
            )

    # ========================================================
    # 4. Zamknięcie pozycji na końcu dostępnych danych
    # ========================================================

    closed_at_end = False

    flush_exits(n_ticks)

    if engine.position is not None and n_ticks > 0:
        engine.close_position(*tick_at(n_ticks - 1), "end_of_data")
        closed_at_end = True

    # ========================================================
    # 5. Krzywa kapitału
    # ========================================================

    engine.equity_curve = _equity_curve(
        engine,
        timestamps,
        bids,
        asks,
        timeframe,
        trade_spans,
    )

    if closed_at_end:
        # Zapis końcowego stanu po zamknięciu pozycji.
        engine.record_equity(*tick_at(n_ticks - 1))

    # ========================================================
    # 6. Wyniki
    # ========================================================

    return {
        "bars": bars,
        "trades": pd.DataFrame(engine.trades),
        "equity": pd.DataFrame(engine.equity_curve),
        "stats": engine.get_results(),
    }


def _equity_curve(
    engine: TickExecutionEngine,
    timestamps: np.ndarray,
    bids: np.ndarray,
    asks: np.ndarray,
    timeframe: str,
    trade_spans: list,
) -> list[dict]:
    """
    Kapitał wraz z niezrealizowanym wynikiem, zapisywany na
    pierwszym ticku każdego interwału (po jego przetworzeniu).
    """
    if len(timestamps) == 0:
        return []

    unit = np.datetime_data(timestamps.dtype)[0]
    step = pd.Timedelta(timeframe) // pd.Timedelta(1, unit=unit)
    # Pierwszy tick każdego interwału: szukamy granic interwałów
    # w posortowanych tickach zamiast liczyć klucz dla każdego ticku
    # (przy ~330 mln ticków BTC to 2,5 GB pamięci).
    first_key = int(timestamps[0].astype("int64")) // step
    last_key = int(timestamps[-1].astype("int64")) // step
    edges = (
        np.arange(first_key, last_key + 1, dtype=np.int64) * step
    ).astype(timestamps.dtype)
    sample = np.unique(np.searchsorted(timestamps, edges, side="left"))
    sample = sample[sample < len(timestamps)]

    # Zmiany kapitału zrealizowanego w kolejności ticków.
    # Na tym samym ticku zamknięcie następuje przed wejściem.
    changes = []

    for trade, (entry_index, exit_index) in zip(
        engine.trades, trade_spans
    ):
        changes.append(
            (entry_index, 1, -trade["entry_commission"])
        )
        changes.append(
            (
                exit_index,
                0,
                trade["gross_pnl"] - trade["exit_commission"],
            )
        )

    changes.sort(key=lambda change: (change[0], change[1]))

    change_index = np.array([c[0] for c in changes], dtype=np.int64)
    capital_path = np.cumsum(
        [engine.initial_capital] + [c[2] for c in changes]
    )

    capital = capital_path[
        np.searchsorted(change_index, sample, side="right")
    ]
    equity = capital.astype(float)

    for trade, (entry_index, exit_index) in zip(
        engine.trades, trade_spans
    ):
        first = np.searchsorted(sample, entry_index, side="left")
        last = np.searchsorted(sample, exit_index, side="left")

        if first >= last:
            continue

        points = sample[first:last]

        if trade["side"] == "long":
            unrealized = (
                bids[points] - trade["entry_price"]
            ) * trade["quantity"]
        else:
            unrealized = (
                trade["entry_price"] - asks[points]
            ) * trade["quantity"]

        equity[first:last] = equity[first:last] + unrealized

    times = pd.DatetimeIndex(timestamps[sample])

    return [
        {"timestamp": time, "equity": float(value)}
        for time, value in zip(times, equity)
    ]
