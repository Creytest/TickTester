"""Zbiera wszystkie klipy odcinka o formacjach świecowych do JEDNEGO folderu, w kolejności skryptu.

Kopiuje gotowe MP4 (oryginały zostają na miejscu) do nagrania/FormacjeSwiecowe/montaz/ pod nazwami
NN_<nazwa>.mp4, gdzie NN to kolejność w skrypcie /mnt/project-files/odcinek_formacje/skrypt_*_montaz.txt.
Ponowne uruchomienie nadpisuje pliki pod tymi samymi nazwami (montaż w DaVinci się nie rozjedzie).

Najpierw wygeneruj klipy:
    python narzedzia/plansze_objasniajace/formacje_tablica.py
    python narzedzia/plansze_objasniajace/formacje_pas_animacja.py
    python narzedzia/plansze_objasniajace/formacje_wyniki_animacja.py
    python narzedzia/plansze_objasniajace/formacje_zdania_animacja.py
Potem:
    python narzedzia/plansze_objasniajace/formacje_montaz.py
"""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1]))
from narzedzia.odcinki import NAGRANIA, folder_badania  # noqa: E402

# ścieżki względem nagrania/FormacjeSwiecowe/ (TikTok/... względem nagrania/), kolejność jak w skrypcie
KLIPY = [
    "zdania/1_01_plansza_najazd",
    "zdania/1_02_obietnice",
    "zdania/1_03_sprawdzimy",
    "zdania/2_01_wybierz",
    "zdania/3_01_brak_zasad",
    "zdania/3_02_tylko_kierunek",
    "zdania/4_01_mylil_doji",
    "zdania/4_02_objecie_knot",
    "zdania/4_03_poprawione",
    "pas/pas_a_losowe_wejscie",
    "pas/pas_b_srednia",
    "pas/pas_c_pas",
    "zdania/4_04_poza_pasem",
    "zdania/4_05_w_pasie",
    "zdania/4_06_dwa_warianty",
    "zdania/4_07_co_odwracac",
    "zdania/4_08_rynki_20",
    "wyniki_formacji/05_Tweezer_Bottom_a_rysunek",
    "wyniki_formacji/06_Tweezer_Top_a_rysunek",
    "wyniki_formacji/05_Tweezer_Bottom_b_wszystkie",
    "wyniki_formacji/05_Tweezer_Bottom_c_po_trendzie",
    "wyniki_formacji/06_Tweezer_Top_c_po_trendzie",
    "zdania/5_06a_tweezer_odwrotnie",
    "wyniki_formacji/01_Dragonfly_Doji_a_rysunek",
    "wyniki_formacji/02_Gravestone_Doji_a_rysunek",
    "wyniki_formacji/01_Dragonfly_Doji_b_wszystkie",
    "wyniki_formacji/01_Dragonfly_Doji_c_po_trendzie",
    "wyniki_formacji/02_Gravestone_Doji_b_wszystkie",
    "wyniki_formacji/02_Gravestone_Doji_c_po_trendzie",
    "zdania/5_02a_przypadek_1_na_20",
    "zdania/5_02b_doji_kolory",
    "wyniki_formacji/11_Three_White_Soldiers_a_rysunek",
    "wyniki_formacji/12_Three_Black_Crows_a_rysunek",
    "wyniki_formacji/11_Three_White_Soldiers_b_wszystkie",
    "wyniki_formacji/12_Three_Black_Crows_b_wszystkie",
    "wyniki_formacji/12_Three_Black_Crows_c_po_trendzie",
    "zdania/5_04a_inverted_kolumna",
    "wyniki_formacji/04_Inverted_Hammer_b_wszystkie",
    "wyniki_formacji/04_Inverted_Hammer_c_po_trendzie",
    "wyniki_formacji/03_Hammer_a_rysunek",
    "wyniki_formacji/03_Hammer_b_wszystkie",
    "wyniki_formacji/03_Hammer_c_po_trendzie",
    "wyniki_formacji/03_Hammer_d_ropa",
    "zwrot/zwrot_1_ropa",
    "zwrot/zwrot_1a_w_gore",
    "zwrot/zwrot_1b_koszty",
    "zwrot/zwrot_1c_mlot_dziala",
    "zwrot/zwrot_2_bitcoin",
    "zwrot/zwrot_3_zielony_mlot",
    "zwrot/zwrot_4_przypadek",
    "wyniki_formacji/08_Evening_Star_a_rysunek",
    "wyniki_formacji/08_Evening_Star_b_wszystkie",
    "wyniki_formacji/08_Evening_Star_c_po_trendzie",
    "wyniki_formacji/07_Morning_Star_a_rysunek",
    "wyniki_formacji/07_Morning_Star_b_wszystkie",
    "wyniki_formacji/07_Morning_Star_c_po_trendzie",
    "wyniki_formacji/10_Bearish_Engulfing_a_rysunek",
    "wyniki_formacji/10_Bearish_Engulfing_c_po_trendzie",
    "wyniki_formacji/09_Bullish_Engulfing_b_wszystkie",
    "wyniki_formacji/09_Bullish_Engulfing_c_po_trendzie",
    "tablica/tablica_formacji",
    "final/final_licznik_a_testy",
    "final/final_licznik_b_zgodnie",
    "final/final_licznik_c_odwrotnie",
    "final/final_licznik_d_przypadek",
    "final/final_korekta",
    "zdania/8_01_werdykt",
    "TikTok/zapowiedz_wskazniki",
]


def nazwa_montazu(nr: int, klip: str) -> str:
    stem = Path(klip).name
    stem = re.sub(r"^\d+_\d+[a-z]?_", "", stem) if klip.startswith("zdania/") else re.sub(r"^\d+_", "", stem)
    return f"{nr:02d}_{stem}.mp4"


def zrodlo(klip: str) -> Path:
    if klip.startswith("TikTok/"):
        return NAGRANIA / f"{klip}.mp4"
    return folder_badania("FormacjeSwiecowe", f"{klip}.mp4")


def main():
    out = folder_badania("FormacjeSwiecowe", "montaz")
    out.mkdir(parents=True, exist_ok=True)
    brak = []
    for nr, klip in enumerate(KLIPY, 1):
        src, dst = zrodlo(klip), out / nazwa_montazu(nr, klip)
        if not src.exists():
            brak.append(src)
            continue
        shutil.copy2(src, dst)
        print(f"  {dst.name}")
    print(f"Skopiowano {len(KLIPY) - len(brak)}/{len(KLIPY)} do {out}")
    for b in brak:
        print(f"  BRAK: {b}")


if __name__ == "__main__":
    main()
