import argparse
import datetime
import difflib
import json
import re
import unicodedata
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from main.config.env import BASE_DIR

SOURCE_DIR = BASE_DIR / "data" / "raw" / "sefaria_onkelos"
BOOKS = ("Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy")

DEFAULT_VERSION = "Sifsei Chachomim Chumash, Metsudah Publications, 2009"
ALLOWED_LICENCES = {"CC-BY-NC", "CC-BY", "CC0", "Public Domain"}

API = "https://www.sefaria.org/api/v3/texts/Onkelos_{book}?version=hebrew%7C{version}"
USER_AGENT = "research-client/1.0"


def _slug(version: str) -> str:
    return re.sub(r"[^0-9A-Za-z]+", "_", version).strip("_").lower()


def fetch(version: str = DEFAULT_VERSION, out_dir: Path = SOURCE_DIR) -> Path:
    target = Path(out_dir) / _slug(version)
    target.mkdir(parents=True, exist_ok=True)
    manifest = {
        "version": version,
        "retrieved": datetime.date.today().isoformat(),
        "books": {},
    }
    for book in BOOKS:
        url = API.format(book=book, version=urllib.parse.quote(version))
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=60) as resp:
            payload = json.load(resp)
        found = [
            v for v in payload.get("versions", []) if v.get("versionTitle") == version
        ]
        if not found:
            raise RuntimeError(f"Sefaria returned no version {version!r} for {book}")
        v = found[0]
        if v.get("license") not in ALLOWED_LICENCES:
            raise RuntimeError(
                f"{version!r} is licensed {v.get('license')!r}, which the release cannot carry"
            )
        (target / f"{book}.json").write_text(
            json.dumps(v["text"], ensure_ascii=False), encoding="utf-8"
        )
        manifest["books"][book] = {"url": url, "chapters": len(v["text"])}
        manifest["license"] = v.get("license")
        manifest["versionSource"] = v.get("versionSource")
    (target / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return target


def load(
    version: str = DEFAULT_VERSION, src_dir: Path = SOURCE_DIR
) -> Dict[Tuple[int, int, int], str]:
    base = Path(src_dir) / _slug(version)
    verses = {}
    for b, book in enumerate(BOOKS, start=1):
        chapters = json.loads((base / f"{book}.json").read_text(encoding="utf-8"))
        for c, chapter in enumerate(chapters, start=1):
            for v, text in enumerate(chapter, start=1):
                if isinstance(text, str) and text.strip():
                    verses[(b, c, v)] = text
    return verses


TAJ_VERSION = "Targum Onkelos (Taj), Hebrew Wikisource"
TAJ_DIR = SOURCE_DIR.parent / "wikisource_onkelos_taj"
TAJ_API = "https://he.wikisource.org/w/api.php"
TAJ_TITLE = "תרגום אונקלוס (תאג')/ספר {book}/{chapter}"
TAJ_BOOKS = ("בראשית", "שמות", "ויקרא", "במדבר", "דברים")

_HEBREW_NUMERALS = {
    "א": 1,
    "ב": 2,
    "ג": 3,
    "ד": 4,
    "ה": 5,
    "ו": 6,
    "ז": 7,
    "ח": 8,
    "ט": 9,
    "י": 10,
    "כ": 20,
    "ל": 30,
    "מ": 40,
    "נ": 50,
    "ס": 60,
    "ע": 70,
    "פ": 80,
    "צ": 90,
    "ק": 100,
}


def hebrew_numeral(s: str) -> int:
    return sum(_HEBREW_NUMERALS[ch] for ch in s if ch in _HEBREW_NUMERALS)


def _numeral(n: int) -> str:
    out = ""
    for value, letter in sorted(
        ((v, k) for k, v in _HEBREW_NUMERALS.items()), reverse=True
    ):
        while n >= value:
            out, n = out + letter, n - value
    return out.replace("יה", "טו").replace("יו", "טז")


def fetch_taj(
    out_dir: Path = TAJ_DIR, chapters: Sequence[int] = (50, 40, 27, 36, 34)
) -> Path:
    import time

    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)
    manifest = {
        "version": TAJ_VERSION,
        "retrieved": datetime.date.today().isoformat(),
        "license": "CC-BY-SA",
        "source": TAJ_API,
        "books": {},
    }
    for book, hebrew, n in zip(BOOKS, TAJ_BOOKS, chapters):
        titles = [
            TAJ_TITLE.format(book=hebrew, chapter=_numeral(c)) for c in range(1, n + 1)
        ]
        found: Dict[str, Tuple[int, str]] = {}
        for i in range(0, len(titles), 50):
            q = urllib.parse.urlencode(
                {
                    "action": "query",
                    "prop": "revisions",
                    "rvprop": "ids|content",
                    "rvslots": "main",
                    "titles": "|".join(titles[i : i + 50]),
                    "format": "json",
                    "formatversion": 2,
                }
            )
            req = urllib.request.Request(
                TAJ_API, data=q.encode(), headers={"User-Agent": USER_AGENT}
            )
            with urllib.request.urlopen(req, timeout=60) as resp:
                for page in json.load(resp)["query"]["pages"]:
                    rev = page["revisions"][0]
                    found[page["title"]] = (
                        rev["revid"],
                        rev["slots"]["main"]["content"],
                    )
            time.sleep(1)
        missing = [t for t in titles if t not in found]
        if missing:
            raise RuntimeError(f"Wikisource returned no page for {missing[:3]}")
        (target / f"{book}.json").write_text(
            json.dumps([found[t][1] for t in titles], ensure_ascii=False),
            encoding="utf-8",
        )
        manifest["books"][book] = {
            "titles": titles,
            "revids": [found[t][0] for t in titles],
        }
    (target / "MANIFEST.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return target


_TAJ_START = re.compile(r"<קטע התחלה=([^/>]+)/>")


def _taj_sections(wikitext: str) -> List[Tuple[str, str]]:
    out = []
    for m in _TAJ_START.finditer(wikitext):
        end = wikitext.find(f"<קטע סוף={m.group(1)}/>", m.end())
        if end >= 0:
            out.append((m.group(1).strip(), wikitext[m.end() : end]))
    return out


def _taj_verse(wikitext: str) -> str:
    text = re.sub(r"\{\{נוסח\|([^|}]*)(?:\|[^}]*)?\}\}", r"\1", wikitext)
    text = re.sub(r"\{\{[^{}]*\}\}", " ", text)
    text = re.sub(r"<[^>]*>|\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    return re.sub(r"\s+", " ", text).strip()


def load_taj(src_dir: Path = TAJ_DIR) -> Dict[Tuple[int, int, int], str]:
    verses = {}
    for b, book in enumerate(BOOKS, start=1):
        chapters = json.loads(
            (Path(src_dir) / f"{book}.json").read_text(encoding="utf-8")
        )
        for c, wikitext in enumerate(chapters, start=1):
            for label, body in _taj_sections(wikitext):
                parts = label.split()
                if (
                    len(parts) != 2
                    or parts[0] in TAJ_BOOKS
                    or hebrew_numeral(parts[0]) != c
                ):
                    continue
                text = _taj_verse(body)
                if text:
                    verses[(b, c, hebrew_numeral(parts[1]))] = text
    return verses


_TAGS = re.compile(r"<[^>]*>|\{[^}]*\}|\([^)]*\)|\[[^\]]*\]")
_CANTILLATION = {chr(c) for c in range(0x0591, 0x05B0)} | {
    "ֽ",
    "ֿ",
    "׀",
    "׃",
    "ׄ",
    "ׅ",
    "׆",
    "׳",
    "״",
    "‍",
    "‌",
    "͏",
}

_LETTERS = {
    "א": ")",
    "ב": "b",
    "ג": "g",
    "ד": "d",
    "ה": "h",
    "ו": "w",
    "ז": "z",
    "ח": "x",
    "ט": "T",
    "י": "y",
    "כ": "k",
    "ך": "K",
    "ל": "l",
    "מ": "m",
    "ם": "M",
    "נ": "n",
    "ן": "N",
    "ס": "s",
    "ע": "(",
    "פ": "p",
    "ף": "P",
    "צ": "c",
    "ץ": "C",
    "ק": "q",
    "ר": "r",
    "ש": "$",
    "ת": "t",
}
_POINTS = {
    "ַ": "a",
    "ָ": "A",
    "ׇ": "A",
    "ֶ": "e",
    "ֵ": "E",
    "ִ": "i",
    "ֻ": "u",
    "ֹ": "o",
    "ֺ": "o",
    "ְ": ":",
    "ֲ": ":a",
    "ֱ": ":e",
    "ֳ": ":o",
    "ּ": ".",
}
_SIN_DOT, _SHIN_DOT = "ׂ", "ׁ"


def _clean(text: str) -> str:
    text = _TAGS.sub(" ", text)
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if ch not in _CANTILLATION)
    return text.replace("־", " ")


def to_cal(word: str) -> str:
    units: List[List[str]] = []
    for ch in unicodedata.normalize("NFD", word):
        if ch in _LETTERS:
            units.append([_LETTERS[ch], "", ""])
        elif not units:
            continue
        elif ch == _SIN_DOT and units[-1][0] == "$":
            units[-1][0] = "&"
        elif ch == "\u05bc":
            units[-1][1] = "."
        elif ch in _POINTS:
            units[-1][2] += _POINTS[ch]
    out = []
    for i, (letter, dagesh, vowels) in enumerate(units):
        if (
            letter == "w"
            and i > 0
            and not vowels
            and dagesh
            and not out[-1][-1:] in "aAeEiuo"
        ):
            out.append("U")
        elif letter == "w" and i > 0 and vowels == "o":
            out.append("O")
        else:
            out.append(letter + dagesh + vowels)
    return "".join(out)


_MEDIAL = str.maketrans({"K": "k", "M": "m", "N": "n", "P": "p", "C": "c"})


def medial(cal: str) -> str:
    return cal.translate(_MEDIAL)


def words(verse: str) -> List[str]:
    return [w for w in _clean(verse).split() if any(ch in _LETTERS for ch in w)]


def consonants(cal: str) -> str:
    from main.utils.transliteration import make_entry

    return make_entry(cal)


def _units(cal: str) -> List[str]:
    units: List[str] = []
    i = 0
    while i < len(cal):
        ch = cal[i]
        if ch in "UO" or not _is_point(ch):
            units.append(ch)
        elif units:
            units[-1] += ch
        i += 1
    return units


def _is_point(ch: str) -> bool:
    return ch in "aAeEiuo:."


def split_pointing(
    cal_word: str, piece_consonants: Sequence[str]
) -> Optional[List[str]]:
    units = _units(cal_word)
    cons = [_fold(consonants(u)) for u in units]
    out: List[str] = []
    k = 0
    for piece in piece_consonants:
        need = _fold(piece)
        raw = (piece or "").upper()
        got = ""
        start = k
        while len(got) < len(need) and k < len(units):
            got += cons[k]
            k += 1
        if got != need:
            return None
        pointed = []
        for u in units[start:k]:
            at = len("".join(_fold(consonants(p)) for p in pointed))
            if u[:1] in "$&" and at < len(raw):
                u = ("&" if raw[at] == "F" else "$") + u[1:]
            pointed.append(u)
        out.append("".join(pointed))
    if k != len(units):
        return None
    return out


EXACT = "exact"
ALIGNED = "aligned"

Projection = Tuple[List[str], str]


def project_verse(
    sefaria_verse: str, groups: Sequence[Sequence[str]]
) -> List[Optional[Projection]]:
    sw = [to_cal(w) for w in words(sefaria_verse)]
    s_keys = [_key(w) for w in sw]
    g_keys = [_fold("".join(pieces)) for pieces in groups]
    upper_groups = [[(p or "").upper() for p in pieces] for pieces in groups]
    result: List[Optional[Projection]] = [None] * len(groups)
    matcher = difflib.SequenceMatcher(a=g_keys, b=s_keys, autojunk=False)
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            for gi, si in zip(range(i1, i2), range(j1, j2)):
                split = split_pointing(sw[si], upper_groups[gi])
                result[gi] = (split, EXACT) if split is not None else None
        elif tag == "replace":
            _align_block(g_keys, s_keys, sw, upper_groups, result, i1, i2, j1, j2)
    return result


def render_group(pieces: Sequence[str]) -> Tuple[List[str], List[str], str, str]:
    from main.utils.transliteration import make_g_entry, make_g_entry_ara

    med = [medial(p or "") for p in pieces]
    written = [i for i, p in enumerate(med) if p]
    last = written[-1] if written else -1
    voc = [make_g_entry(p).upper() if p else "" for p in med]
    voc_utf8 = [
        make_g_entry_ara(p, word_final=(i == last)) if p else ""
        for i, p in enumerate(med)
    ]
    whole = "".join(med)
    return voc, voc_utf8, "".join(voc), make_g_entry_ara(whole) if whole else ""


def project_chapter(
    sefaria: Dict[int, str], verses: Sequence[Tuple[int, Sequence[Sequence[str]]]]
) -> List[List[Optional[Projection]]]:
    out = [
        project_verse(sefaria[v], groups) if sefaria.get(v) else [None] * len(groups)
        for v, groups in verses
    ]
    whole_text = " ".join(sefaria[v] for v in sorted(sefaria))
    flat = [g for _, groups in verses for g in groups]
    whole = project_verse(whole_text, flat) if whole_text else [None] * len(flat)
    at = 0
    for res in out:
        for k, found in enumerate(res):
            if found is None:
                res[k] = whole[at + k]
        at += len(res)
    return out


MAX_JOIN = 3


def _key(cal_word: str) -> str:
    from main.utils.transliteration import make_entry

    return _fold(make_entry(cal_word))


def _fold(etcbc: str) -> str:
    return (etcbc or "").upper().replace("F", "C")


def _attempt(g_keys, s_keys, sw, groups, gi, gn, sj, sn) -> Optional[Projection]:
    pieces = [p for g in groups[gi : gi + gn] for p in g]
    if "".join(g_keys[gi : gi + gn]) == "".join(s_keys[sj : sj + sn]):
        split = split_pointing("".join(medial(w) for w in sw[sj : sj + sn]), pieces)
        if split is not None:
            return split, EXACT
    if _skeleton("".join(g_keys[gi : gi + gn])) != _skeleton(
        "".join(s_keys[sj : sj + sn])
    ):
        return None
    split = transfer(sw[sj : sj + sn], pieces)
    return (split, ALIGNED) if split is not None else None


def _skeleton(key: str) -> str:
    return re.sub("[WJ>H]", "", key.replace("S", "C"))


def _align_block(g_keys, s_keys, sw, groups, result, i1, i2, j1, j2) -> None:
    n, m = i2 - i1, j2 - j1
    inf = float("inf")
    best = [[inf] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    for a in range(n + 1):
        for b in range(m + 1):
            here = best[a][b]
            if here == inf:
                continue
            moves = [(1, 0, None), (0, 1, None)]
            for k in range(1, MAX_JOIN + 1):
                if a < n and b + k <= m:
                    moves.append((1, k, "match"))
                if k > 1 and a + k <= n and b < m:
                    moves.append((k, 1, "match"))
            for da, db, kind in moves:
                if a + da > n or b + db > m:
                    continue
                if kind is None:
                    cost, found = 1.0, None
                else:
                    found = _attempt(g_keys, s_keys, sw, groups, i1 + a, da, j1 + b, db)
                    if found is None:
                        continue
                    cost = (0.0 if found[1] == EXACT else 0.3) + 0.01 * (da + db - 2)
                if here + cost < best[a + da][b + db]:
                    best[a + da][b + db] = here + cost
                    back[a + da][b + db] = (a, b, da, found)
    a, b = n, m
    while (a, b) != (0, 0):
        pa, pb, da, found = back[a][b]
        if found is not None:
            pieces, kind = found
            at = 0
            for g in range(i1 + pa, i1 + pa + da):
                k = len(groups[g])
                result[g] = (pieces[at : at + k], kind)
                at += k
        a, b = pa, pb


_ETCBC_TO_CAL = {
    ">": ")",
    "B": "b",
    "G": "g",
    "D": "d",
    "H": "h",
    "W": "w",
    "Z": "z",
    "X": "x",
    "V": "T",
    "J": "y",
    "K": "k",
    "L": "l",
    "M": "m",
    "N": "n",
    "S": "s",
    "<": "(",
    "P": "p",
    "Y": "c",
    "Q": "q",
    "R": "r",
    "F": "&",
    "C": "$",
    "T": "t",
}
_VOWELS = "aAeEiuo"
DIVINE_NAME = "JWJ"


def _vowel(points: str) -> str:
    return "".join(ch for ch in points if ch in _VOWELS)


def _substitutable(ours: str, theirs_letter: str, final: bool) -> bool:
    if ours == "S" and theirs_letter == "&":
        return True
    return final and {ours, _fold(consonants(theirs_letter))} <= {"H", ">", "J"}


def _name_split(s_words: Sequence[str]) -> Optional[Tuple[List[str], bool]]:
    if not s_words:
        return None
    units = _units(medial(s_words[-1]))
    letters = [_fold(consonants("w" if u in ("U", "O") else u[0])) for u in units]
    if letters == ["J", "J"]:
        return list(s_words[:-1]), True
    if letters[-2:] == ["J", "J"]:
        return list(s_words[:-1]) + ["".join(units[:-2])], False
    return None


def transfer(
    s_words: Sequence[str], pieces: Sequence[str], followed: bool = False
) -> Optional[List[str]]:
    if len(pieces) > 1 and (pieces[-1] or "").upper() == DIVINE_NAME:
        split = _name_split(s_words)
        if split is None or not split[0]:
            return None
        head = transfer(split[0], pieces[:-1], followed=split[1] or followed)
        return head + ["ywy"] if head is not None else None
    ours: List[Tuple[int, str]] = []
    for pi, piece in enumerate(pieces):
        for ch in (piece or "").upper():
            if ch not in _ETCBC_TO_CAL:
                return None
            ours.append((pi, ch))
    if not ours:
        return None
    divine = set()
    at = 0
    for piece in pieces:
        if (piece or "").upper() == DIVINE_NAME:
            divine.update(range(at, at + len(piece)))
        at += len(piece or "")

    theirs = []
    for wi, w in enumerate(s_words):
        units = _units(medial(w))
        for k, u in enumerate(units):
            letter, pts = ("w", u) if u in ("U", "O") else (u[0], u[1:])
            theirs.append(
                (_fold(consonants(letter)), letter, pts, wi, k == len(units) - 1)
            )
    if not theirs:
        return None
    last_word = len(s_words) - (0 if followed else 1)

    a = [_fold(ch) for _, ch in ours]
    b = [t[0] for t in theirs]
    out: List[Optional[str]] = [None] * len(ours)
    shape: List[str] = [""] * len(ours)

    def piece_final(i: int) -> bool:
        return i + 1 == len(ours) or ours[i + 1][0] != ours[i][0]

    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
        a=a, b=b, autojunk=False
    ).get_opcodes():
        if tag in ("equal", "replace"):
            if i2 - i1 != j2 - j1:
                return None
            for i, j in zip(range(i1, i2), range(j1, j2)):
                _, letter, pts, _, _ = theirs[j]
                if (
                    tag == "replace"
                    and i not in divine
                    and not _substitutable(ours[i][1], letter, piece_final(i))
                ):
                    return None
                if pts in ("U", "O"):
                    if ours[i][1] != "W":
                        return None
                    shape[i], out[i] = pts, ""
                else:
                    out[i] = pts
        elif tag == "insert":
            for j in range(j1, j2):
                _, letter, pts, wi, last = theirs[j]
                prev = i1 - 1
                if prev < 0 or out[prev] is None:
                    return None
                if pts in ("U", "O"):
                    if _vowel(out[prev]):
                        return None
                    out[prev] += pts.lower()
                elif pts or letter not in ("w", "y", ")"):
                    return None
                elif last and wi < last_word:
                    out[prev] = "".join(
                        ch for ch in out[prev] if ch not in _VOWELS + ":"
                    )
                elif last:
                    return None
        elif tag == "delete":
            for i in range(i1, i2):
                ch = ours[i][1]
                if i in divine:
                    out[i] = ""
                    continue
                if ch in "JW" and i + 1 < len(ours) and ours[i + 1] == (ours[i][0], ch):
                    out[i] = ""
                    continue
                prev = i - 1
                if prev < 0 or out[prev] is None:
                    return None
                v = _vowel(out[prev])
                if ch in "JW" and ours[prev][1] == ch and ours[prev][0] == ours[i][0]:
                    out[i], out[prev] = out[prev], ""
                elif ch == "J" and v and v[-1] in "ieE":
                    out[i] = ""
                elif ch == "W" and v and v[-1] in "uoA" and ours[prev][0] == ours[i][0]:
                    out[prev] = out[prev].replace(v[-1], "")
                    shape[i], out[i] = ("O" if v[-1] == "A" else v[-1].upper()), ""
                elif ch == ">" and v and not piece_final(i):
                    out[i] = ""
                else:
                    return None
    if any(p is None for p in out):
        return None
    for i in divine:
        out[i], shape[i] = "", ""

    result = ["" for _ in pieces]
    for i, (pi, ch) in enumerate(ours):
        result[pi] += shape[i] or (_ETCBC_TO_CAL[ch] + out[i])
    for piece, pointed in zip(pieces, result):
        if _fold(consonants(pointed)) != _fold(piece) or consonants(
            pointed
        ).upper().count("F") != (piece or "").upper().count("F"):
            return None
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="download one Sefaria version (network)")
    f.add_argument("--version", default=DEFAULT_VERSION)
    sub.add_parser(
        "fetch-taj", help="download the Taj from Hebrew Wikisource (network)"
    )
    args = parser.parse_args()
    if args.cmd == "fetch":
        print("wrote", fetch(args.version))
    elif args.cmd == "fetch-taj":
        print("wrote", fetch_taj())
