"""Animacje zakończenia odcinka TikTok (9 strategii) + zapowiedź odcinka o trendzie.

Liczby są przepisane z kart wyników w filmie (plansze 1_mediany każdej strategii, wyniki z TickTestera),
obietnice Win Rate z claimów autorów (zrodla_strategii.md, narracja). Gdzie obietnicy nie znamy: None.

Wyjście (nowe pliki, nic nie jest kasowane ani przenoszone; ponowne uruchomienie nadpisuje te same nazwy):
    nagrania/TikTok/zakonczenie/1_licznik.mp4              — 86 kombinacji, 3 na plusie (8 s)
    nagrania/TikTok/zakonczenie/2_tabela.mp4               — 9 strategii: na plusie, Win Rate, PF (10 s)
    nagrania/TikTok/zakonczenie/3_obietnica_vs_wynik.mp4   — obiecany vs mediana Win Rate (10 s)
    nagrania/TikTok/zakonczenie/4_zapowiedz_trend.mp4      — „Następny odcinek: czy trend istnieje?” (8 s)
    nagrania/TikTok/zakonczenie/5_plansza_koncowa.mp4      — 20 s pod ekran końcowy YouTube
    nagrania/TikTok/zakonczenie/10_wlasny_backtest.mp4     — „Zrób własny backtest albo podeślij mi strategię” (6 s)
    nagrania/TikTok/zakonczenie/11_w_przygotowaniu.mp4     — TradingView, Reddit, RSI (7 s)
    nagrania/TikTok/zakonczenie/12_pierwszy_odcinek.mp4    — pierwszy odcinek, krytyka, komentarze (8 s)
    + PNG ostatniej klatki każdej animacji (ta sama nazwa).
Użycie:
    python narzedzia/plansze_objasniajace/tiktok_zakonczenie.py [--png] [--tylko 2_tabela ...]
Wideo wymaga ffmpeg: w PATH albo `pip install imageio-ffmpeg`. Całość trwa kilka minut, postęp w konsoli.
"""
from __future__ import annotations

import math
import random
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
LOGO = HERE / "logo" / "logo_backtest_internetu.png"
OUT = jezyk.sciezka(ROOT / "nagrania" / "TikTok" / "zakonczenie")

W, H, FPS = 1920, 1080, 30
BG = (11, 13, 16)
WH = (242, 242, 242)
GR = (0, 208, 132)
RD = (255, 59, 48)
YE = (245, 197, 66)
GREY = (140, 145, 152)
DIM = (60, 64, 70)
TILE = (22, 25, 30)
EDGE = (48, 52, 58)

# (nazwa na planszy, na plusie, kombinacji, mediana Win Rate %, mediana Profit Factor, obiecany Win Rate % albo None)
STRATEGIE = [
    ("LuxAlgo S/R Breaks + MSTS", 1, 15, 33, 0.80, 90),
    ("EMA 9", 0, 5, 23, 0.69, None),
    ("SR Retest", 0, 5, 27, 0.40, 90),
    ("Cloud MA EMA 30/74", 2, 6, 27, 0.95, 90),
    ("RSI 6 (80/20) RR 2:1", 0, 15, 32, 0.72, None),
    ("SFP + Volume", 0, 5, 30, 0.66, 90),
    ("SSL + IFVG", 0, 5, 25, 0.24, 90),
    ("EMA 9 × VWAP", 0, 15, 23, 0.77, 90),
    ("BigBeluga Two-Pole + Stoch", 0, 15, 30, 0.63, 80),
]


def anton(px):
    return ImageFont.truetype(str(FONTS / "Anton-Regular.ttf"), px)


def inter(px, w="SemiBold"):
    return ImageFont.truetype(str(FONTS / f"Inter-{w}.otf"), px)


def cl(x):
    return max(0.0, min(1.0, x))


def ease(x):
    x = cl(x)
    return 1 - (1 - x) ** 3


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def pf_kolor(pf):  # jak plansze.profit_factor_color
    return RD if pf < 1 else (YE if pf < 1.2 else GR)


def plus_kolor(n, m):  # jak plansze.profitable_color
    r = n / m
    return RD if r < 0.5 else (YE if r < 0.8 else GR)


def nowa():
    im = Image.new("RGB", (W, H), BG)
    return im, ImageDraw.Draw(im)


def tytul(d, tekst, t, y=70, px=84):
    a = ease(t / 0.5)
    f = anton(px)
    d.text((W / 2, y + 24 * (1 - a)), tekst, font=f, fill=mix(BG, WH, a), anchor="mt")


def napis(d, xy, tekst, f, kolor, a, anchor="la"):
    d.text(xy, tekst, font=f, fill=mix(BG, kolor, a), anchor=anchor)


def najazd(im, t, dur, sila=0.03):
    z = 1 + sila * cl(t / dur)
    cw, ch = W / z, H / z
    return im.crop(((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2)).resize((W, H), Image.LANCZOS)


# ---------------------------------------------------------------- 1. licznik 3/86
def licznik(t, dur):
    im, d = nowa()
    tytul(d, "9 STRATEGII Z TIKTOKA", t)
    wszystkie = sum(s[2] for s in STRATEGIE)
    plus = sum(s[1] for s in STRATEGIE)
    # kropki: każda kombinacja to kropka, zielona = na plusie po kosztach
    kolory = []
    for _, p, n, *_ in STRATEGIE:
        kolory += [GR] * p + [RD] * (n - p)
    cols, r, gap = 22, 15, 46
    rows = math.ceil(len(kolory) / cols)
    x0 = (W - (cols - 1) * gap) / 2
    y0 = 260
    for i, k in enumerate(kolory):
        a = ease((t - 0.4 - i * 0.022) / 0.3)
        if a <= 0:
            continue
        x, y = x0 + (i % cols) * gap, y0 + (i // cols) * gap
        rr = r * (0.4 + 0.6 * a)
        d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=mix(BG, k, a))
    widoczne = sum(1 for i in range(len(kolory)) if t - 0.4 - i * 0.022 > 0)
    zielone = sum(1 for i, k in enumerate(kolory) if k == GR and t - 0.4 - i * 0.022 > 0)
    a = ease((t - 0.4) / 0.3)
    yb = y0 + rows * gap + 90
    f = anton(190)
    lewy = f"{zielone}"
    prawy = f" / {widoczne}"
    wl, wp = d.textlength(lewy, font=f), d.textlength(prawy, font=f)
    xs = (W - wl - wp) / 2
    napis(d, (xs, yb), lewy, f, GR if zielone else GREY, a)
    napis(d, (xs + wl, yb), prawy, f, WH, a)
    a2 = ease((t - 0.4 - len(kolory) * 0.022) / 0.5)
    napis(d, (W / 2, yb + 250), "kombinacji na plusie po kosztach", inter(46, "Regular"), WH, a2, "mt")
    assert plus == 3 and wszystkie == 86
    return najazd(im, t, dur)


# ---------------------------------------------------------------- 2. tabela
def tabela(t, dur):
    im, d = nowa()
    tytul(d, "PODSUMOWANIE", t, y=60)
    kol = [140, 1020, 1330, 1640]  # strategia | na plusie | Win Rate | PF
    yh, rh = 210, 80
    a = ease((t - 0.3) / 0.4)
    fh = inter(30, "SemiBold")
    for x, txt, anc in ((kol[0], "Strategia", "ls"), (kol[1], "Na plusie", "ms"),
                        (kol[2], "Win Rate", "ms"), (kol[3], "Profit Factor", "ms")):
        napis(d, (x, yh), txt, fh, GREY, a, anc)
    d.line([kol[0], yh + 18, W - 140, yh + 18], fill=mix(BG, DIM, a), width=2)
    fn, fv = inter(40, "SemiBold"), anton(56)
    for i, (n, p, m, wr, pf, claim) in enumerate(STRATEGIE):
        a = ease((t - 0.6 - i * 0.22) / 0.4)
        if a <= 0:
            continue
        y = yh + 40 + rh * i + rh / 2 + 20 * (1 - a)
        if i % 2 == 0:
            d.rectangle([kol[0] - 30, y - rh / 2, W - 110, y + rh / 2], fill=mix(BG, TILE, a))
        napis(d, (kol[0], y), n, fn, WH, a, "lm")
        napis(d, (kol[1], y), f"{p}/{m}", fv, plus_kolor(p, m), a, "mm")
        napis(d, (kol[2], y), f"{wr}%", fv, WH, a, "mm")
        napis(d, (kol[3], y), f"{pf:.2f}".replace(".", ","), fv, pf_kolor(pf), a, "mm")
    a = ease((t - 0.6 - len(STRATEGIE) * 0.22) / 0.5)
    napis(d, (W / 2, H - 50), "5 rynków  |  2021–2025  |  po kosztach  |  Win Rate i Profit Factor: mediany",
          inter(26, "Regular"), GREY, a, "ms")
    return najazd(im, t, dur, 0.02)


# ---------------------------------------------------------------- 3. obietnica vs wynik
def obietnica(t, dur):
    im, d = nowa()
    tytul(d, "OBIECANY WIN RATE KONTRA WYNIK", t, y=60)
    x0, x1 = 700, 1700  # oś 0–100%
    yh, rh = 220, 82
    a = ease((t - 0.3) / 0.4)
    fs = inter(26, "Regular")
    for v in (0, 25, 50, 75, 100):
        x = x0 + (x1 - x0) * v / 100
        d.line([x, yh - 10, x, yh + rh * len(STRATEGIE)], fill=mix(BG, (30, 33, 38), a), width=2)
        napis(d, (x, yh - 22), f"{v}%", fs, GREY, a, "ms")
    fn = inter(36, "SemiBold")
    fv = anton(44)
    for i, (n, _, _, wr, _, claim) in enumerate(STRATEGIE):
        y = yh + rh * i + rh / 2
        a = ease((t - 0.5 - i * 0.12) / 0.4)
        if a <= 0:
            continue
        napis(d, (x0 - 40, y), n, fn, WH, a, "rm")
        if claim:
            xc = x0 + (x1 - x0) * claim / 100
            d.rounded_rectangle([x0, y - 22, xc, y + 22], radius=6, outline=mix(BG, GREY, a), width=3)
            napis(d, (xc + 14, y), f"{claim}%", inter(30, "SemiBold"), GREY, a, "lm")
        g = ease((t - 1.8 - i * 0.12) / 0.8)
        if g > 0:
            xw = x0 + (x1 - x0) * wr / 100 * g
            d.rounded_rectangle([x0, y - 22, max(xw, x0 + 12), y + 22], radius=6, fill=WH)
            napis(d, (xw - 12, y), f"{round(wr * g)}%", fv, BG, cl(g * 3), "rm") if xw - x0 > 120 else None
    a = ease((t - 3.4) / 0.5)
    fl = inter(30, "Regular")
    xl = W / 2 - 380
    d.rounded_rectangle([xl, H - 78, xl + 44, H - 52], radius=5, outline=mix(BG, GREY, a), width=3)
    napis(d, (xl + 60, H - 65), "obietnica autora", fl, GREY, a, "lm")
    d.rounded_rectangle([xl + 400, H - 78, xl + 444, H - 52], radius=5, fill=mix(BG, WH, a))
    napis(d, (xl + 460, H - 65), "mediana w teście", fl, WH, a, "lm")
    return najazd(im, t, dur, 0.02)


# ---------------------------------------------------------------- 4. zapowiedź trendu
def _sciezka():
    rnd = random.Random(7)
    y, pts = 0.0, []
    for i in range(260):
        y += rnd.gauss(0.05, 1.0)
        pts.append(y)
    lo, hi = min(pts), max(pts)
    return [(240 + 1440 * i / (len(pts) - 1), 900 - 340 * (p - lo) / (hi - lo)) for i, p in enumerate(pts)]


SCIEZKA = _sciezka()


def zapowiedz(t, dur):
    im, d = nowa()
    a = ease(t / 0.5)
    napis(d, (W / 2, 150 + 20 * (1 - a)), "NASTĘPNY ODCINEK", inter(40, "SemiBold"), GREY, a, "mt")
    a = ease((t - 0.3) / 0.6)
    napis(d, (W / 2, 230 + 24 * (1 - a)), "CZY TREND ISTNIEJE?", anton(150), WH, a, "mt")
    g = cl((t - 0.9) / 3.5)
    n = max(2, int(len(SCIEZKA) * g))
    if g > 0:
        d.line(SCIEZKA[:n], fill=WH, width=4, joint="curve")
        x, y = SCIEZKA[n - 1]
        d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=GR)
    return najazd(im, t, dur)


# ---------------------------------------------------------------- 5. plansza końcowa
_LOGO = None


def koncowa(t, dur):
    global _LOGO
    if _LOGO is None:
        lg = Image.open(LOGO).convert("RGBA")
        _LOGO = lg.resize((840, int(840 * lg.height / lg.width)), Image.LANCZOS)
    im, d = nowa()
    a = ease(t / 0.8)
    lg = _LOGO.copy()
    lg.putalpha(lg.getchannel("A").point(lambda v: int(v * a)))
    im.paste(lg, (int((W - lg.width) / 2), 120), lg)
    # Miejsca na elementy ekranu końcowego YouTube (film 16:9 i subskrypcja) — tylko delikatne ramki.
    b = ease((t - 0.5) / 0.8)
    kol = mix(BG, EDGE, b)
    d.rounded_rectangle([1000, 420, 1000 + 720, 420 + 405], radius=16, outline=kol, width=3)
    d.ellipse([350, 470, 350 + 300, 470 + 300], outline=kol, width=3)
    return im


# ---------------------------------------------------------------- 10–12. ostatnie zdania narracji (Kamil, 12.12)
def _srodek(d, y, tekst, f, kolor, t, t0, dy=24):
    a = ease((t - t0) / 0.5)
    napis(d, (W / 2, y + dy * (1 - a)), tekst, f, kolor, a, "mt")


def wlasny_backtest(t, dur):
    im, d = nowa()
    _srodek(d, 330, "ZRÓB WŁASNY BACKTEST", anton(150), WH, t, 0.0)
    _srodek(d, 560, "albo podeślij mi strategię", inter(56, "Regular"), GREY, t, 0.6)
    return najazd(im, t, dur)


W_PRZYGOTOWANIU = ["TRADINGVIEW", "REDDIT", "RSI"]


def w_przygotowaniu(t, dur):
    im, d = nowa()
    _srodek(d, 220, "W PRZYGOTOWANIU", anton(120), WH, t, 0.0)
    kw, kh, gap = 440, 220, 50
    x0 = (W - 3 * kw - 2 * gap) / 2
    for i, nazwa in enumerate(W_PRZYGOTOWANIU):
        a = ease((t - 0.6 - 0.35 * i) / 0.45)
        if a <= 0:
            continue
        x, y = x0 + i * (kw + gap), 500 + 30 * (1 - a)
        d.rounded_rectangle([x, y, x + kw, y + kh], radius=18, fill=mix(BG, TILE, a), outline=mix(BG, EDGE, a), width=3)
        d.line([x + 34, y + 34, x + 94, y + 34], fill=mix(BG, GR, a), width=6)
        napis(d, (x + kw / 2, y + kh / 2 + 12), nazwa, anton(70), WH, a, "mm")
    return najazd(im, t, dur)


def pierwszy_odcinek(t, dur):
    im, d = nowa()
    _srodek(d, 250, "TO MÓJ PIERWSZY ODCINEK", anton(130), WH, t, 0.0)
    _srodek(d, 470, "Konstruktywna krytyka mile widziana", inter(56, "SemiBold"), GR, t, 0.6)
    _srodek(d, 600, "Źle odwzorowana strategia? Napisz w komentarzu.", inter(46, "Regular"), GREY, t, 1.2)
    _srodek(d, 670, "Chętnie ją poprawię albo dopracuję razem z Tobą.", inter(46, "Regular"), GREY, t, 1.5)
    return najazd(im, t, dur)


ANIMACJE = {
    "1_licznik": (licznik, 8.0),
    "2_tabela": (tabela, 10.0),
    "3_obietnica_vs_wynik": (obietnica, 10.0),
    "4_zapowiedz_trend": (zapowiedz, 8.0),
    "5_plansza_koncowa": (koncowa, 20.0),
    "10_wlasny_backtest": (wlasny_backtest, 6.0),
    "11_w_przygotowaniu": (w_przygotowaniu, 7.0),
    "12_pierwszy_odcinek": (pierwszy_odcinek, 8.0),
}


def ffmpeg():
    ff = shutil.which("ffmpeg")
    if not ff:
        import imageio_ffmpeg
        ff = imageio_ffmpeg.get_ffmpeg_exe()
    return ff


def zapisz(nazwa, fn, dur, tylko_png):
    mp4, png = OUT / f"{nazwa}.mp4", OUT / f"{nazwa}.png"
    if not tylko_png:
        p = subprocess.Popen(
            [ffmpeg(), "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-crf", "16",
             "-preset", "medium", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
             "-color_trc", "bt709", str(mp4)], stdin=subprocess.PIPE)
        n = int(dur * FPS)
        for k in range(n):
            p.stdin.write(fn(k / FPS, dur).tobytes())
            if k % FPS == 0:
                print(f"\r{nazwa}: {k // FPS}/{int(dur)} s", end="", flush=True)
        p.stdin.close()
        p.wait()
        print(f"\rok {mp4} ({dur:.0f} s)        ")
    fn(dur, dur).save(png)
    print("ok", png)


def main():
    tylko_png = "--png" in sys.argv
    wybrane = sys.argv[sys.argv.index("--tylko") + 1:] if "--tylko" in sys.argv else list(ANIMACJE)
    OUT.mkdir(parents=True, exist_ok=True)
    for nazwa in wybrane:
        fn, dur = ANIMACJE[nazwa]
        zapisz(nazwa, fn, dur, tylko_png)


if __name__ == "__main__":
    main()
