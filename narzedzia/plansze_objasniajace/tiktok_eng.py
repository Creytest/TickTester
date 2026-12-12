"""Cała angielska wersja materiałów odcinka z TikToka jedną komendą → nagrania/TikTok_ENG/.

Uruchamia istniejące generatory z flagą --lang en (html_eng.py tłumaczy gotowe wykresy HTML z wyników) (słownik: jezyk_en.py). Polskie pliki w nagrania/TikTok/
zostają nietknięte. Wyniki (plansze_*/, seria strat, koszty, Cloud MA) liczą się z Twoich lokalnych
wyników w nagrania/TikTok/<Strategia>/wyniki/, więc odpal to u siebie.

    python narzedzia/plansze_objasniajace/tiktok_eng.py          # PNG + MP4
    python narzedzia/plansze_objasniajace/tiktok_eng.py --png    # same PNG (szybko, do sprawdzenia)
Napisy, których brakuje w słowniku: nagrania/_brak_tlumaczen.txt.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PNG = "--png" in sys.argv

KROKI = [
    ["tiktok_plansze.py"],                                   # plansze zasad 1-2-3 (PNG)
    ["stochastic_plansze.py"],                               # plansza „czym jest Stochastic”
    ["rynki_plansza.py"] if PNG else ["rynki_animacja.py"],  # plansze rynków (+ MP4)
    ["zasady_animacja.py"] + (["--png"] if PNG else []),     # animacje zasad 1-2-3
    ["vwap_reset_animacja.py"] + (["--png"] if PNG else []),
    ["zapowiedz_wskazniki.py"] + (["--png"] if PNG else []),
    ["tiktok_zakonczenie.py"] + (["--png"] if PNG else []),
    ["tiktok_wnioski.py"] + (["--png"] if PNG else []),
    ["wyniki_animacja.py", "--wszystkie", "--odcinek", "TikTok"] + (["--png"] if PNG else []),
    ["html_eng.py"],                                         # wykresy HTML z wyników (kopie po angielsku)
]

if __name__ == "__main__":
    bledy = []
    for krok in KROKI:
        print(f"\n=== {' '.join(krok)} --lang en")
        if subprocess.run([sys.executable, str(HERE / krok[0]), *krok[1:], "--lang", "en"], cwd=ROOT).returncode:
            bledy.append(krok[0])
    print("\nGotowe → nagrania/TikTok_ENG/" + (f"   BŁĘDY: {', '.join(bledy)}" if bledy else ""))
    braki = ROOT / "nagrania" / "_brak_tlumaczen.txt"
    if braki.exists():
        print(f"Brakujące tłumaczenia: {braki} (dopisz je w jezyk_en.py)")
