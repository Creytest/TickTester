"""Plansza-zapowiedź „Następne: pojedyncze wskaźniki” do odcinka TikTok (ok. 6:05–6:13, apel o komentarze).

Nagłówek, cztery kafelki (RSI, MACD, Bollinger Bands, VWAP) wchodzą po kolei, RSI zapala się na zielono
ok. 1,1 s (pod „m.in. RSI” w narracji), od 1,7 s napis „Jaki wskaźnik sprawdzić? Napisz w komentarzu.”
Przez całe 8 s powolny najazd 3%.

Wyjście (nowe pliki, nic nie jest kasowane ani przenoszone; ponowne uruchomienie nadpisuje te same nazwy):
    nagrania/TikTok/zapowiedz_wskazniki.mp4  — 1920×1080, 30 kl./s, BT.709, 8 s
    nagrania/TikTok/zapowiedz_wskazniki.png  — ostatnia klatka
Użycie:
    python narzedzia/plansze_objasniajace/zapowiedz_wskazniki.py [--png]
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import jezyk  # noqa: E402  (--lang en: napisy po angielsku, zapis do nagrania/TikTok_ENG/)
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
FONTS = HERE / "fonts"
OUT = jezyk.sciezka(ROOT / "nagrania" / "TikTok")
NAZWA = "zapowiedz_wskazniki"

W, H, FPS, DUR = 1920, 1080, 30, 8.0
S = 2  # rysowanie w 2× i zmniejszenie = gładkie krawędzie
BG = (11, 13, 16)
WH = (242, 242, 242)
GR = (0, 208, 132)
TILE = (22, 25, 30)
EDGE = (48, 52, 58)
DOL = (200, 203, 208)

NAGLOWEK = "NASTĘPNE: POJEDYNCZE WSKAŹNIKI"
WSKAZNIKI = ["RSI", "MACD", "Bollinger Bands", "VWAP"]
PODSWIETL = "RSI"
PODSWIETL_OD = 1.1
DOL_TEKST = "Jaki wskaźnik sprawdzić? Napisz w komentarzu."


def anton(px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / "Anton-Regular.ttf"), px)


def inter(px: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(FONTS / "Inter-SemiBold.otf"), px)


def _cl(x: float) -> float:
    return max(0.0, min(1.0, x))


def _ease(x: float) -> float:
    x = _cl(x)
    return 1 - (1 - x) ** 3


def _mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def klatka(t: float) -> Image.Image:
    im = Image.new("RGB", (W * S, H * S), BG)
    d = ImageDraw.Draw(im)

    a = _ease(t / 0.5)
    f = anton(110 * S)
    tw = d.textlength(NAGLOWEK, font=f)
    d.text(((W * S - tw) / 2, (250 - 30 * (1 - a)) * S), NAGLOWEK, font=f, fill=_mix(BG, WH, a))

    kw, kh, gap = 380, 190, 40
    x0, y = (W - (4 * kw + 3 * gap)) / 2, 470
    for i, n in enumerate(WSKAZNIKI):
        a = _ease((t - 0.3 - 0.15 * i) / 0.45)
        if a <= 0:
            continue
        hl = _ease((t - PODSWIETL_OD) / 0.35) if n == PODSWIETL else 0.0
        x, yy = x0 + i * (kw + gap), y + 40 * (1 - a)
        ramka = _mix(BG, _mix(EDGE, GR, hl), a)
        d.rounded_rectangle([x * S, yy * S, (x + kw) * S, (yy + kh) * S], radius=18 * S,
                            fill=_mix(BG, TILE, a), outline=ramka, width=(2 + 2 * round(hl)) * S)
        d.rounded_rectangle([(x + 28) * S, (yy + 26) * S, (x + 78) * S, (yy + 32) * S], radius=3 * S, fill=ramka)
        f = anton((96 if len(n) < 6 else 50) * S)
        d.text(((x + kw / 2) * S, (yy + kh / 2 + 10) * S), n, font=f, fill=_mix(BG, _mix(WH, GR, hl), a), anchor="mm")

    a = _ease((t - 1.7) / 0.5)
    f = inter(52 * S)
    tw = d.textlength(DOL_TEKST, font=f)
    d.text(((W * S - tw) / 2, (820 + 20 * (1 - a)) * S), DOL_TEKST, font=f, fill=_mix(BG, DOL, a))

    im = im.resize((W, H), Image.LANCZOS)
    z = 1 + 0.03 * _cl(t / DUR)
    cw, ch = W / z, H / z
    return im.crop(((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2)).resize((W, H), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    mp4, png = OUT / f"{NAZWA}.mp4", OUT / f"{NAZWA}.png"
    if "--png" not in sys.argv:
        ff = shutil.which("ffmpeg")
        if not ff:
            import imageio_ffmpeg
            ff = imageio_ffmpeg.get_ffmpeg_exe()
        p = subprocess.Popen(
            [ff, "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
             "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "14", "-preset", "slow",
             "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(mp4)],
            stdin=subprocess.PIPE)
        for k in range(int(DUR * FPS)):
            p.stdin.write(klatka(k / FPS).tobytes())
        p.stdin.close()
        p.wait()
        print("ok", mp4, f"({DUR:.1f} s)")
    klatka(DUR).save(png)
    print("ok", png)


if __name__ == "__main__":
    main()
