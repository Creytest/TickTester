"""Cała angielska wersja materiałów odcinka z TikToka jedną komendą → nagrania/TikTok_ENG/.

Uruchamia istniejące generatory z flagą --lang en (html_eng.py tłumaczy gotowe wykresy HTML z wyników) (słownik: jezyk_en.py). Polskie pliki w nagrania/TikTok/
zostają nietknięte. Wyniki (plansze_*/, seria strat, koszty, Cloud MA) liczą się z Twoich lokalnych
wyników w nagrania/TikTok/<Strategia>/wyniki/, więc odpal to u siebie.

    python narzedzia/plansze_objasniajace/tiktok_eng.py          # PNG + MP4
    python narzedzia/plansze_objasniajace/tiktok_eng.py --png    # same PNG (szybko, do sprawdzenia)
    python narzedzia/plansze_objasniajace/tiktok_eng.py --stare-nazwy   # tylko kopie pod starymi nazwami (szybko)
Na końcu angielskie pliki dostają też kopie pod STARYMI nazwami, jeśli polski odcinek je ma
(zasady_animacja.mp4/.png, wyniki/animacja/*_2s.mp4): po Change Source Folder w Resolve
klipy z polskiego montażu znajdą swoje angielskie odpowiedniki.
Napisy, których brakuje w słowniku: nagrania/_brak_tlumaczen.txt.
"""
import shutil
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

PL, EN = ROOT / "nagrania" / "TikTok", ROOT / "nagrania" / "TikTok_ENG"


def stare_nazwy():
    """Kopie angielskich plików pod nazwami sprzed 2026-11-26, ale tylko tam, gdzie polski odcinek je ma.
    Nic nie kasuje i nie rusza polskich plików."""
    pary = []
    for d in sorted(p for p in PL.iterdir() if p.is_dir()):
        e = EN / d.name
        if (d / "zasady_animacja.mp4").exists():
            pary.append((e / "plansza_zasady.mp4", e / "zasady_animacja.mp4"))
        for stary in sorted(d.glob("wyniki*/animacja/*_2s.mp4")):
            nazwa = stary.name[:-len("_2s.mp4")]                      # 1_mediany / 2_wykres_kapitalu
            wyniki = e / stary.parent.parent.name
            zrodla = sorted(wyniki.glob(f"plansze_*/{nazwa}.mp4"), key=lambda f: f.stat().st_mtime)
            pary.append((zrodla[-1] if zrodla else wyniki / f"plansze_*/{nazwa}.mp4",
                         wyniki / "animacja" / stary.name))
    brak = []
    for src, dst in pary:
        if src.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            print("  ", dst.relative_to(ROOT), "  (stara nazwa)")
        else:
            brak.append(src.relative_to(ROOT))
    if not PNG and any((d / "zasady_animacja.png").exists() for d in PL.iterdir() if d.is_dir()):
        # ostatnia klatka animacji zasad pod starą nazwą (zasady_animacja.py --png zapisuje właśnie ją;
        # przy tiktok_eng.py --png ten krok już był)
        if subprocess.run([sys.executable, str(HERE / "zasady_animacja.py"), "--png", "--lang", "en"], cwd=ROOT).returncode:
            brak.append("zasady_animacja.png (błąd zasady_animacja.py --png)")
    for b in brak:
        print("BRAK (najpierw pełne tiktok_eng.py):", b)
    return not brak


if __name__ == "__main__":
    if "--stare-nazwy" in sys.argv:
        sys.exit(0 if stare_nazwy() else 1)
    bledy = []
    for krok in KROKI:
        print(f"\n=== {' '.join(krok)} --lang en")
        if subprocess.run([sys.executable, str(HERE / krok[0]), *krok[1:], "--lang", "en"], cwd=ROOT).returncode:
            bledy.append(krok[0])
    print("\n=== kopie pod starymi nazwami (jak w polskim montażu)")
    if not stare_nazwy():
        bledy.append("stare nazwy")
    print("\nGotowe → nagrania/TikTok_ENG/" + (f"   BŁĘDY: {', '.join(bledy)}" if bledy else ""))
    braki = ROOT / "nagrania" / "_brak_tlumaczen.txt"
    if braki.exists():
        print(f"Brakujące tłumaczenia: {braki} (dopisz je w jezyk_en.py)")
