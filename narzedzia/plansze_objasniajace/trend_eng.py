"""Angielska wersja animacji odcinka „Czy trend istnieje?” jedną komendą → nagrania/Trend_ENG/.

Uruchamia generatory z flagą --lang en (słownik: jezyk_en_trend.py). Polskie pliki w nagrania/Trend/
zostają nietknięte, angielskie mają te same nazwy w nagrania/Trend_ENG/ (po Change Source Folder w Resolve
klipy z polskiego montażu znajdą swoje angielskie odpowiedniki).
Liczby biorą się z Twoich lokalnych wyników w nagrania/Trend/, więc odpal to u siebie.

    python narzedzia/plansze_objasniajace/trend_eng.py          # PNG + MP4
    python narzedzia/plansze_objasniajace/trend_eng.py --png    # same PNG (szybko, do sprawdzenia)
Napisy, których brakuje w słowniku: nagrania/_brak_tlumaczen.txt.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DOD = [a for a in sys.argv[1:] if a in ("--png", "--sztuczne")]

KROKI = [
    ["moneta_wykres.py", "rzuty"] + (["--sztuczne"] if "--sztuczne" in DOD else []),  # quiz_A_B, odpowiedz (z rzuty.txt)
    ["rynki_moneta_animacja.py"] + DOD,                                               # 1_rynki … 4_razem
    ["trend_animacje.py"] + DOD,                                                      # 0_01 … 6_02 + efekty 16.12
]

if __name__ == "__main__":
    bledy = []
    for krok in KROKI:
        print(f"\n=== {' '.join(krok)} --lang en")
        if subprocess.run([sys.executable, str(HERE / krok[0]), *krok[1:], "--lang", "en"], cwd=ROOT).returncode:
            bledy.append(krok[0])
    print("\nGotowe → nagrania/Trend_ENG/" + (f"   BŁĘDY: {', '.join(bledy)}" if bledy else ""))
    braki = ROOT / "nagrania" / "_brak_tlumaczen.txt"
    if braki.exists():
        print(f"Brakujące tłumaczenia: {braki} (dopisz je w jezyk_en_trend.py)")
