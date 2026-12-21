"""Liczby do hooka odcinka Reddit: 70% / 80% / 90% wpadają z uderzeniem (klipy do nałożenia na nagranie Reddita).

Każda liczba to osobny klip 2 s (1920×1080, 30 kl./s): liczba wpada z dużej skali, przy uderzeniu
błysk zielonej poświaty i krótkie drgnięcie kadru, potem stoi. Uderzenie wypada w 0,18 s klipu —
ustaw ten moment w DaVinci na uderzenie w muzyce.

    <nazwa>_alfa.mov  — ProRes 4444 z przezroczystym tłem: na nagranie Reddita (najlepiej przyciemnione),
    <nazwa>_alfa.png  — ostatnia klatka z przezroczystym tłem,
    <nazwa>.mp4       — to samo na czarnym tle kanału.
Do tego podglad_razem.mp4: trzy liczby po kolei na czarnym tle (tylko do obejrzenia).

Użycie:
    python narzedzia/plansze_objasniajace/reddit_hook.py
    python narzedzia/plansze_objasniajace/reddit_hook.py --podpis "WIN RATE"   # napis pod liczbą
    python narzedzia/plansze_objasniajace/reddit_hook.py --liczby 70% 80% 90% --sekundy 2
Wyniki (poza gitem): nagrania/Reddit/wyniki_hook/hook_70.mov … (te same nazwy przy ponownym uruchomieniu).
Wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`.
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from narzedzia.odcinki import folder_badania  # noqa: E402

FONTS = Path(__file__).resolve().parent / "fonts"
W, H, FPS = 1920, 1080, 30
BG = (11, 13, 16)
FG = (242, 242, 242)
GREEN = (0, 208, 132)
GRAY = (138, 143, 152)
UDERZENIE = 0.18     # s: liczba dochodzi do pełnej wielkości
COLOR = ["-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709",
         "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]


def ffmpeg() -> str:
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        if shutil.which("ffmpeg"):
            return "ffmpeg"
    sys.exit("Brak ffmpeg. Zainstaluj: pip install imageio-ffmpeg")


def warstwy(text: str, podpis: str | None):
    """(liczba RGBA, poświata RGBA, podpis RGBA albo None) — rysowane raz, potem tylko skalowane."""
    font = ImageFont.truetype(str(FONTS / "Anton-Regular.ttf"), 430)
    l, t, r, b = font.getbbox(text)
    pad = 120
    size = (r - l + 2 * pad, b - t + 2 * pad)
    num = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(num).text((pad - l, pad - t), text, font=font, fill=FG + (255,))
    # Poświata: rozmyta maska liczby na zielono, liczona w 1/4 rozmiaru (szybciej, wygląda tak samo).
    small = num.getchannel("A").resize((size[0] // 4, size[1] // 4), Image.BILINEAR)
    blur = small.filter(ImageFilter.GaussianBlur(10)).resize(size, Image.BILINEAR)
    glow = Image.new("RGBA", size, GREEN + (0,))
    glow.putalpha(blur.point(lambda v: min(255, int(v * 1.6))))
    sub = None
    if podpis:
        f2 = ImageFont.truetype(str(FONTS / "Inter-SemiBold.otf"), 64)
        l2, t2, r2, b2 = f2.getbbox(podpis)
        sub = Image.new("RGBA", (r2 - l2 + 20, b2 - t2 + 20), (0, 0, 0, 0))
        ImageDraw.Draw(sub).text((10 - l2, 10 - t2), podpis, font=f2, fill=GRAY + (255,))
    return num, glow, sub


def _scaled(img: Image.Image, s: float, alpha: float) -> Image.Image:
    w, h = max(1, int(img.width * s)), max(1, int(img.height * s))
    out = img.resize((w, h), Image.BILINEAR)
    if alpha < 1:
        a = np.asarray(out.getchannel("A"), dtype=np.float32) * alpha
        out.putalpha(Image.fromarray(a.astype(np.uint8)))
    return out


def klatka(t: float, num, glow, sub, rng) -> Image.Image:
    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if t < UDERZENIE:                       # wpada: z 1,8× do 0,96×, przyspiesza do uderzenia
        p = t / UDERZENIE
        s, a = 1.8 - 0.84 * p * p, min(1.0, p * 2.5)
    else:                                   # po uderzeniu: odbija do 1,0×
        p = min((t - UDERZENIE) / 0.14, 1.0)
        s, a = 0.96 + 0.04 * (1 - (1 - p) ** 3), 1.0
    # Poświata: błysk przy uderzeniu, potem zostaje lekka.
    g = 0.35 + 0.65 * np.exp(-max(t - UDERZENIE, 0) / 0.12) if t >= UDERZENIE else 0.5 * a
    # Drgnięcie kadru 0,25 s po uderzeniu.
    dx = dy = 0
    if UDERZENIE <= t < UDERZENIE + 0.25:
        amp = 16 * (1 - (t - UDERZENIE) / 0.25)
        dx, dy = (rng.uniform(-amp, amp) for _ in range(2))
    cy = H // 2 - (40 if sub is not None else 0)
    for layer, alpha in ((glow, g * a), (num, a)):
        im = _scaled(layer, s, alpha)
        canvas.alpha_composite(im, (int(W / 2 - im.width / 2 + dx), int(cy - im.height / 2 + dy)))
    if sub is not None:
        b = min(max((t - UDERZENIE - 0.05) / 0.2, 0.0), 1.0)
        if b > 0:
            im = _scaled(sub, 1.0, b)
            top = cy + int(num.height * s / 2) - 110
            canvas.alpha_composite(im, (int(W / 2 - im.width / 2 + dx), int(top + 20 * (1 - b) + dy)))
    return canvas


def zapisz(frames, path: Path, alfa: bool) -> None:
    codec = (["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"] if alfa
             else ["-c:v", "libx264", "-b:v", "12M", "-pix_fmt", "yuv420p"])
    cmd = [ffmpeg(), "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", *codec, *COLOR, str(path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for frame in frames:
        if not alfa:
            bg = Image.new("RGBA", (W, H), BG + (255,))
            bg.alpha_composite(frame)
            frame = bg
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    if proc.wait():
        sys.exit(f"ffmpeg nie zapisał {path}")
    print(f"  {path.relative_to(ROOT)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--liczby", nargs="+", default=["70%", "80%", "90%"])
    ap.add_argument("--podpis", default=None, help='napis pod liczbą, np. "WIN RATE" (domyślnie brak)')
    ap.add_argument("--sekundy", type=float, default=2.0)
    args = ap.parse_args()

    out = folder_badania("Reddit", "wyniki_hook")
    out.mkdir(parents=True, exist_ok=True)
    razem = []
    for text in args.liczby:
        num, glow, sub = warstwy(text, args.podpis)
        rng = np.random.default_rng(1)
        frames = [klatka(k / FPS, num, glow, sub, rng) for k in range(int(round(args.sekundy * FPS)))]
        name = "hook_" + text.replace("%", "").replace("+", "plus").replace(" ", "_")
        zapisz(frames, out / f"{name}_alfa.mov", alfa=True)
        zapisz(frames, out / f"{name}.mp4", alfa=False)
        frames[-1].save(out / f"{name}_alfa.png")
        print(f"  {(out / f'{name}_alfa.png').relative_to(ROOT)}")
        razem += frames[: int(0.8 * FPS)]
    zapisz(razem, out / "podglad_razem.mp4", alfa=False)


if __name__ == "__main__":
    main()
