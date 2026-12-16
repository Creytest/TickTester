"""Język plansz i animacji: polski (domyślnie) albo angielski, bez kopiowania skryptów.

Każdy generator plansz importuje ten moduł na samej górze. Z flagą `--lang en`:
  - każdy napis rysowany przez matplotlib (Text) i PIL (ImageDraw.text) przechodzi przez słownik
    jezyk_en.py (dokładne zdania + wzorce z liczbami), liczby dostają kropkę dziesiętną
    i przecinek tysięcy (0,3 → 0.3, 10 000 → 10,000),
  - zapis idzie do osobnego odcinka: nagrania/TikTok/... → nagrania/TikTok_ENG/... (ta sama
    struktura i nazwy plików), więc polskie pliki w timeline DaVinci zostają nietknięte.

Użycie:  python narzedzia/plansze_objasniajace/tiktok_plansze.py --lang en
Napisy bez tłumaczenia trafiają do nagrania/<Odcinek>_ENG/_brak_tlumaczen.txt (do uzupełnienia słownika).
"""
from __future__ import annotations

import atexit
import os
import re
import sys
from pathlib import Path

_ENV = "PLANSZE_LANG"
if "--lang" in sys.argv:
    _i = sys.argv.index("--lang")
    os.environ[_ENV] = (sys.argv[_i + 1] if _i + 1 < len(sys.argv) else "pl").lower()
    del sys.argv[_i:_i + 2]
for _a in list(sys.argv):
    if _a.startswith("--lang="):
        os.environ[_ENV] = _a.split("=", 1)[1].lower()
        sys.argv.remove(_a)

LANG = os.environ.get(_ENV, "pl")
EN = LANG == "en"
PRZYROSTEK = "_ENG"
_BRAKI: set[str] = set()


def odcinek(nazwa: str) -> str:
    """Folder odcinka w nagrania/ dla bieżącego języka: TikTok → TikTok_ENG."""
    return nazwa + PRZYROSTEK if EN and not nazwa.endswith(PRZYROSTEK) else nazwa


def sciezka(p: Path) -> Path:
    """nagrania/TikTok/X/plik.png → nagrania/TikTok_ENG/X/plik.png (po angielsku); tworzy folder."""
    p = Path(p)
    if not EN:
        return p
    parts = list(p.parts)
    if "nagrania" in parts:
        i = parts.index("nagrania")
        if i + 1 < len(parts):
            parts[i + 1] = odcinek(parts[i + 1])
            p = Path(*parts)
    (p if not p.suffix else p.parent).mkdir(parents=True, exist_ok=True)
    return p


# ───────────────────────── tłumaczenie ─────────────────────────
_LICZBA_DZIES = re.compile(r"(?<![\w,])(\d+),(\d+)(?![\d,])")
_TYSIACE = re.compile(r"(?<=\d)[   ](?=\d{3}(?!\d))")
_PL = re.compile(r"[ąćęłńóśźżĄĆĘŁŃÓŚŹŻ]")


def liczby(s: str) -> str:
    """Polski zapis liczb → angielski: 0,3 → 0.3, 10 000 → 10,000."""
    s = _LICZBA_DZIES.sub(r"\1.\2", s)
    prev = None
    while prev != s:
        prev, s = s, _TYSIACE.sub(",", s)
    return s


def _slownik():
    from jezyk_en import DOKLADNE, WZORCE, FRAGMENTY
    dok, wz, fr = {}, [], []
    for d, w, f in _DODATKI:
        dok.update({k: v for k, v in d.items() if k not in dok})
        wz += w
        fr += f
    dok.update({k: v for k, v in DOKLADNE.items() if k not in dok})
    wz += list(WZORCE)
    fr += list(FRAGMENTY)
    return (dok, [(re.compile(p), r) for p, r in wz], [(re.compile(p), r) for p, r in fr])


_DOK = _WZ = _FR = None
_DODATKI: list = []
_SUROWO = [0]


def dodaj_slownik(dokladne: dict, wzorce=(), fragmenty=()) -> None:
    """Słownik jednego generatora (np. jezyk_en_trend.py), sprawdzany PRZED wspólnym jezyk_en.py."""
    global _DOK
    _DODATKI.append((dokladne, list(wzorce), list(fragmenty)))
    _DOK = None


class surowo:
    """with jezyk.surowo(): set_text bez tłumaczenia (np. napis pisany literka po literce, już przetłumaczony)."""

    def __enter__(self):
        _SUROWO[0] += 1

    def __exit__(self, *a):
        _SUROWO[0] -= 1


def _jedna(s: str) -> tuple[str, bool]:
    global _DOK, _WZ, _FR
    if _DOK is None:
        _DOK, _WZ, _FR = _slownik()
    key = s.strip()
    if not key:
        return s, True
    if key in _DOK:
        return s.replace(key, _DOK[key]), True
    key2 = liczby(key)          # wzorce piszemy pod angielski zapis liczb
    for rx, rep in _WZ:
        m = rx.fullmatch(key2)
        if m:
            out = rep(m) if callable(rep) else m.expand(rep)
            return s.replace(key, out), True
    out = key2
    for rx, rep in _FR:
        out = rx.sub(rep, out)
    if out != key2:
        return s.replace(key, out), not (_PL.search(out) or _SLOWA_PL.search(out))
    return liczby(s), False


_WYJSCIA: set[str] = set()
_LOG: set[str] | None = set() if os.environ.get("PLANSZE_LOG") else None


def tr(s):
    """Napis w bieżącym języku (po polsku bez zmian)."""
    if not EN or _SUROWO[0] or not isinstance(s, str) or not s or s in _WYJSCIA:
        return s
    if _LOG is not None:
        _LOG.add(s)
    out, hit = _jedna(s)
    if not hit and "\n" in s:
        parts = [_jedna(line) for line in s.split("\n")]
        out, hit = "\n".join(p for p, _ in parts), all(h for _, h in parts)
    if not hit and (_PL.search(out) or _SLOWA_PL.search(out)):
        _BRAKI.add(s)
    _WYJSCIA.add(out)
    _WYJSCIA.update(out.split("\n"))
    return out


_SLOWA_PL = re.compile(r"\b(nad|pod|jest|nie|lub|albo|gdy|kiedy|tylko|oraz|świec\w*|wejście|wyjście|"
                       r"zysk\w*|strat\w*|rynk\w*|krok|plusie|minusie|kapitał\w*|mediana|transakc\w*)\b", re.I)


def _zapisz_braki():
    if _LOG:
        with open(os.environ["PLANSZE_LOG"], "a", encoding="utf-8") as f:
            f.writelines(repr(x) + "\n" for x in sorted(_LOG))
    if not _BRAKI:
        return
    root = Path(__file__).resolve().parents[2] / "nagrania"
    plik = root / "_brak_tlumaczen.txt"
    stare = set(plik.read_text(encoding="utf-8").splitlines()) if plik.exists() else set()
    plik.write_text("\n".join(sorted(stare | {repr(b) for b in _BRAKI})) + "\n", encoding="utf-8")
    print(f"[jezyk] {len(_BRAKI)} napisów bez tłumaczenia → {plik}", file=sys.stderr)


def _wlacz():
    from matplotlib.text import Text
    if getattr(Text, "_jezyk_en", False):
        return
    stary = Text.set_text

    def set_text(self, s):
        return stary(self, tr(s) if isinstance(s, str) else s)

    Text.set_text = set_text
    Text._jezyk_en = True
    try:
        from PIL import ImageDraw
        D = ImageDraw.ImageDraw
        for name in ("text", "textbbox", "textlength", "multiline_text", "multiline_textbbox"):
            if hasattr(D, name):
                f = getattr(D, name)

                def w(self, *a, _f=f, _n=name, **k):
                    a = list(a)
                    if _n in ("textlength",):
                        if a:
                            a[0] = tr(a[0])
                        elif "text" in k:
                            k["text"] = tr(k["text"])
                    else:
                        if len(a) >= 2:
                            a[1] = tr(a[1])
                        elif "text" in k:
                            k["text"] = tr(k["text"])
                    return _f(self, *a, **k)

                setattr(D, name, w)
        from PIL import ImageFont
        for cls in (ImageFont.FreeTypeFont,):
            for name in ("getbbox", "getlength", "getsize"):
                if hasattr(cls, name):
                    f = getattr(cls, name)
                    setattr(cls, name, lambda self, t, *a, _f=f, **k: _f(self, tr(t), *a, **k))
    except ImportError:
        pass
    atexit.register(_zapisz_braki)


if EN:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    _wlacz()
