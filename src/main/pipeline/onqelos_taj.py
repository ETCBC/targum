import collections
import difflib
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from main.pipeline import onqelos_vocalization as ov

BOOKS = ov.BOOKS
TAJ_DIR = ov.TAJ_DIR


def _split_params(body: str) -> List[str]:
    parts, depth, start, k = [], 0, 0, 0
    while k < len(body):
        two = body[k : k + 2]
        if two in ("{{", "[["):
            depth += 1
            k += 2
            continue
        if two in ("}}", "]]"):
            depth -= 1
            k += 2
            continue
        if body[k] == "|" and depth == 0:
            parts.append(body[start:k])
            start = k + 1
        k += 1
    parts.append(body[start:])
    return parts


def _template_end(text: str, i: int) -> int:
    depth, j = 1, i + 2
    while j < len(text) and depth:
        if text.startswith("{{", j):
            depth += 1
            j += 2
        elif text.startswith("}}", j):
            depth -= 1
            j += 2
        else:
            j += 1
    return j


def resolve_templates(text: str) -> str:
    out, i = [], 0
    while i < len(text):
        if text.startswith("{{", i):
            j = _template_end(text, i)
            params = _split_params(text[i + 2 : j - 2])
            if params[0].strip() == "נוסח" and len(params) > 1:
                out.append(resolve_templates(params[1]))
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def _markup(text: str) -> str:
    text = re.sub(r"'''\[\[[^\]]*\]\]'''", " ", text)
    text = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", text)
    return re.sub(r"<[^>]*>|<[^>]*$", " ", text)


def _plain(body: str) -> str:
    return re.sub(r"\s+", " ", _markup(resolve_templates(body))).strip()


FIRST_PRINTING = "א"
_SIGLUM = re.compile(r"(\()?([א-ת])(\d?)(\))?(\?)?((?:\([^)]*\)|\[[^\]]*\])*)")
_SIC = "(!)"


@dataclass(frozen=True)
class Siglum:
    letter: str
    copy: str = ""
    doubtful: bool = False
    noted: bool = False


def _sigla_run(key: str) -> Tuple[List[Siglum], int]:
    out, pos = [], 0
    key = key or ""
    while pos < len(key):
        if key[pos] == ",":
            pos += 1
            continue
        m = _SIGLUM.match(key, pos)
        if not m or m.end() == pos:
            break
        quals = [
            q
            for q in re.findall(r"\([^)]*\)|\[[^\]]*\]", m.group(6) or "")
            if q != _SIC
        ]
        parenthesised = bool(m.group(1) and m.group(4))
        out.append(
            Siglum(
                m.group(2),
                m.group(3) or "",
                bool(m.group(5)),
                parenthesised or bool(quals),
            )
        )
        pos = m.end()
    return out, pos


def sigla(key: str) -> List[Siglum]:
    return _sigla_run(key)[0]


def _only_sigla(text: str) -> bool:
    text = (text or "").strip()
    found, end = _sigla_run(text)
    return bool(found) and end == len(text) and not _HEBREW_POINT.search(text)


def _names_first_printing(
    key: str, doubtful: bool = False, noted: bool = False
) -> bool:
    return any(
        s.letter == FIRST_PRINTING
        and not s.copy
        and s.doubtful == doubtful
        and s.noted == noted
        for s in sigla(key)
    )


def _names_first_printing_at_all(key: str) -> bool:
    return any(s.letter == FIRST_PRINTING and not s.copy for s in sigla(key))


_HEBREW_LETTER = re.compile("[א-ת]")
_HEBREW_POINT = re.compile("[ְ-ׇּׁׂ]")
_MISSING = "חסר"


def clean_reading(value: str) -> Optional[str]:
    value = (value or "").strip()
    m = re.fullmatch(r"<([^<>]*)>(.*)", value, flags=re.S)
    if m:
        value = m.group(1) + " " + m.group(2)
    value = _plain(value)
    if value.startswith(_MISSING):
        return ""
    words, queried = [], 0
    for token in value.split():
        bracketed = re.fullmatch(r"\(([^()]*)\)", token)
        if bracketed and _HEBREW_POINT.search(bracketed.group(1)):
            token = bracketed.group(1)
        if token[0] in "([<":
            break
        core = re.split(r"[(\[<]", token)[0]
        stop = core != token
        queried += "?" in core
        core = core.rstrip("!?.,;:")
        if not _HEBREW_LETTER.search(core) or not _HEBREW_POINT.search(core):
            break
        words.append(core)
        if stop:
            break
    if not words or queried >= 2:
        return None
    return " ".join(words)


@dataclass
class Note:
    base_from: str
    readings: List[str]
    wikisource_differs: bool = False


def _signs_key(text: str) -> str:
    return " ".join(forms(w).voc for w in taj_words(text))


def apparatus(
    params: List[str], stats: Optional[collections.Counter] = None
) -> Tuple[str, Note]:
    stats = stats if stats is not None else collections.Counter()
    main = params[1]
    pairs: List[Tuple[Optional[str], str]] = []
    for p in params[2:]:
        head = p.split("{{")[0]
        if "=" in head:
            k, v = p.split("=", 1)
            k = k.strip()
            vhead = v.split("{{")[0]
            if "=" in vhead and _only_sigla(k + vhead.split("=", 1)[0]):
                extra, v = v.split("=", 1)
                k = k + extra.strip()
            if k == "" and pairs and pairs[-1][0] is None and _only_sigla(v):
                pairs[-1] = (v.strip(), pairs[-1][1])
                continue
            pairs.append((k, v))
        elif _only_sigla(p):
            pairs.append(("", p))
        elif clean_reading(p) is not None:
            pairs.append((None, p))
        else:
            stats["comment_dropped"] += 1
    agreeing = " ".join(v for k, v in pairs if k == "")
    alternatives = [(k, v) for k, v in pairs if k != ""]

    chosen, base_from = None, "main"
    steps = [
        ("first_printing", dict()),
        ("doubtful", dict(doubtful=True)),
        ("noted", dict(noted=True)),
    ]
    for name, how in steps:
        if name == "doubtful" and _names_first_printing(agreeing, doubtful=True):
            break
        if name == "noted" and _names_first_printing_at_all(agreeing):
            break
        if name != "first_printing" and _names_first_printing(agreeing):
            break
        for n, (k, v) in enumerate(alternatives):
            if k is not None and _names_first_printing(k, **how):
                if clean_reading(v) is None:
                    stats["first_printing_unreadable"] += 1
                    continue
                chosen, base_from = n, name
                break
        if chosen is not None:
            break
    if chosen is not None and _names_first_printing(agreeing):
        stats["first_printing_stated_twice"] += 1

    readings: List[str] = []
    if chosen is not None:
        base = clean_reading(alternatives[chosen][1])
        readings.append(re.sub(r"\s+", " ", _markup(resolve_templates(main))).strip())
    else:
        base = None
    stats["base_" + base_from] += 1
    for n, (k, v) in enumerate(alternatives):
        if n == chosen:
            continue
        reading = clean_reading(v)
        if reading is None:
            stats["reading_unreadable"] += 1
            continue
        readings.append(reading)

    base_key = _signs_key(base if base is not None else resolve_templates(main))
    seen, kept = {base_key}, []
    for n, r in enumerate(readings):
        key = _signs_key(r)
        if key in seen:
            stats["reading_repeated"] += 1
            continue
        seen.add(key)
        kept.append((n, r))
    wikisource_differs = chosen is not None and bool(kept) and kept[0][0] == 0
    stats["wikisource_differs"] += wikisource_differs
    stats["readings"] += len(kept)
    return (base if base is not None else main), Note(
        base_from, [r for _, r in kept], wikisource_differs
    )


_OPEN, _CLOSE = 0xF0000, 0x100000


def _render(text: str, notes: List[Note], stats: collections.Counter) -> str:
    out, i = [], 0
    while i < len(text):
        if text.startswith("{{", i):
            j = _template_end(text, i)
            params = _split_params(text[i + 2 : j - 2])
            if params[0].strip() == "נוסח" and len(params) > 1:
                base, note = apparatus(params, stats)
                k = len(notes)
                notes.append(note)
                inner = (
                    _render(base, notes, stats) if note.base_from == "main" else base
                )
                out.append(chr(_OPEN + k) + inner + chr(_CLOSE + k))
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


@dataclass
class Place:
    lo: int
    hi: int
    readings: List[List[List["Unit"]]]
    wikisource_differs: bool = False


@dataclass
class SourceVerse:
    words: List[List["Unit"]]
    places: List[Place]


def parse_verse(body: str, stats: Optional[collections.Counter] = None) -> SourceVerse:
    stats = stats if stats is not None else collections.Counter()
    notes: List[Note] = []
    text = _markup(_render(body, notes, stats))
    words: List[List[Unit]] = []
    opened: Dict[int, int] = {}
    closed: Dict[int, int] = {}
    at = 0
    for token in text.replace(MAQAF, " ").split():
        word: List[Unit] = []
        for ch in unicodedata.normalize("NFD", token):
            o = ord(ch)
            if _OPEN <= o < _CLOSE:
                opened[o - _OPEN] = at + len(word)
            elif o >= _CLOSE:
                closed[o - _CLOSE] = at + len(word)
            elif ch in _ETCBC_LETTER:
                word.append(Unit(ch))
            elif not word:
                continue
            elif ch in (SHIN_DOT, SIN_DOT):
                word[-1].dot = ch
            elif ch == DAGESH:
                word[-1].dagesh = True
            elif ch in _ETCBC_POINT:
                word[-1].points.append(ch)
        if word:
            words.append(word)
            at += len(word)
    starts, total = [], 0
    for w in words:
        starts.append(total)
        total += len(w)

    places: List[Place] = []
    for k, note in enumerate(notes):
        if not note.readings:
            continue
        g_o, g_c = opened[k], closed[k]
        covered = [
            i for i, s in enumerate(starts) if s < g_c and s + len(words[i]) > g_o
        ]
        prefix: List[Unit] = []
        suffix: List[Unit] = []
        if covered:
            first, last = covered[0], covered[-1]
            prefix = words[first][: max(0, g_o - starts[first])]
            suffix = words[last][max(0, g_c - starts[last]) :]
        readings = []
        for r in note.readings:
            rw = [list(w) for w in taj_words(r)]
            if rw:
                rw[0] = list(prefix) + rw[0]
                rw[-1] = rw[-1] + list(suffix)
            elif prefix or suffix:
                rw = [list(prefix) + list(suffix)]
            readings.append(rw)
        lo, hi = (covered[0], covered[-1]) if covered else (None, None)
        if not covered or any(not rw for rw in readings):
            before = max(
                (i for i, s in enumerate(starts) if s + len(words[i]) <= g_o),
                default=None,
            )
            if before is not None and (lo is None or before == lo - 1):
                lo, hi = before, (hi if hi is not None else before)
                readings = [[list(words[before])] + rw for rw in readings]
            else:
                after = min((i for i, s in enumerate(starts) if s >= g_c), default=None)
                if after is None:
                    stats["place_unlocated"] += 1
                    continue
                lo, hi = (lo if lo is not None else after), after
                readings = [rw + [list(words[after])] for rw in readings]
            stats["place_extended"] += 1
        places.append(Place(lo, hi, readings, note.wikisource_differs))
        stats["places"] += 1
    return SourceVerse(words, places)


def first_printing(body: str) -> str:
    text = _markup(_render(body, [], collections.Counter()))
    text = re.sub("[\U000f0000-\U0010ffff]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def taj_verses(
    src_dir: Path = TAJ_DIR, stats: Optional[collections.Counter] = None
) -> Dict[Tuple[int, int, int], SourceVerse]:
    stats = stats if stats is not None else collections.Counter()
    verses = {}
    for b, book in enumerate(BOOKS, start=1):
        chapters = json.loads(
            (Path(src_dir) / f"{book}.json").read_text(encoding="utf-8")
        )
        for c, wikitext in enumerate(chapters, start=1):
            for label, body in ov._taj_sections(wikitext):
                parts = label.split()
                if (
                    len(parts) != 2
                    or parts[0] in ov.TAJ_BOOKS
                    or ov.hebrew_numeral(parts[0]) != c
                ):
                    continue
                sv = parse_verse(body, stats)
                if sv.words:
                    verses[(b, c, ov.hebrew_numeral(parts[1]))] = sv
    return verses


_ETCBC_LETTER = {
    "א": ">",
    "ב": "B",
    "ג": "G",
    "ד": "D",
    "ה": "H",
    "ו": "W",
    "ז": "Z",
    "ח": "X",
    "ט": "V",
    "י": "J",
    "כ": "K",
    "ך": "K",
    "ל": "L",
    "מ": "M",
    "ם": "M",
    "נ": "N",
    "ן": "N",
    "ס": "S",
    "ע": "<",
    "פ": "P",
    "ף": "P",
    "צ": "Y",
    "ץ": "Y",
    "ק": "Q",
    "ר": "R",
    "ש": "C",
    "ת": "T",
}
_ETCBC_POINT = {
    "ְ": ":",
    "ֱ": ":E",
    "ֲ": ":A",
    "ֳ": ":@",
    "ִ": "I",
    "ֵ": ";",
    "ֶ": "E",
    "ַ": "A",
    "ָ": "@",
    "ׇ": "@",
    "ֹ": "O",
    "ֺ": "O",
    "ֻ": "U",
}
DAGESH, SHIN_DOT, SIN_DOT = "ּ", "ׁ", "ׂ"
MAQAF = "־"


@dataclass
class Unit:
    letter: str
    dot: str = ""
    dagesh: bool = False
    points: List[str] = field(default_factory=list)

    @property
    def etcbc(self) -> str:
        return "F" if self.dot == SIN_DOT else _ETCBC_LETTER[self.letter]

    @property
    def voc(self) -> str:
        return (
            self.etcbc
            + ("." if self.dagesh else "")
            + "".join(_ETCBC_POINT[p] for p in self.points)
        )

    @property
    def voc_utf8(self) -> str:
        return (
            self.letter
            + self.dot
            + (DAGESH if self.dagesh else "")
            + "".join(self.points)
        )

    @property
    def cons_utf8(self) -> str:
        return self.letter + self.dot


def units(word: str) -> List[Unit]:
    out: List[Unit] = []
    for ch in unicodedata.normalize("NFD", word):
        if ch in _ETCBC_LETTER:
            out.append(Unit(ch))
        elif not out:
            continue
        elif ch in (SHIN_DOT, SIN_DOT):
            out[-1].dot = ch
        elif ch == DAGESH:
            out[-1].dagesh = True
        elif ch in _ETCBC_POINT:
            out[-1].points.append(ch)
    return out


def taj_words(verse: str) -> List[List[Unit]]:
    words = []
    for token in verse.replace(MAQAF, " ").split():
        us = units(token)
        if us:
            words.append(us)
    return words


@dataclass
class Forms:
    voc: str
    cons: str
    voc_utf8: str
    cons_utf8: str


def forms(us: Sequence[Unit]) -> Forms:
    return Forms(
        voc="".join(u.voc for u in us),
        cons="".join(u.etcbc for u in us),
        voc_utf8="".join(u.voc_utf8 for u in us),
        cons_utf8="".join(u.cons_utf8 for u in us),
    )


@dataclass
class Morph:
    cons: str
    gloss: Optional[str]
    language: Optional[str]


@dataclass
class Group:
    verse: int
    morphs: List[Morph]

    @property
    def letters(self) -> str:
        return "".join(m.cons for m in self.morphs)


def _fold(letters: str) -> str:
    s = (letters or "").upper().replace("F", "C").replace("S", "C")
    return s[:-1] + ">" if s[-1:] in ("H", ">") else s


def _skeleton(letters: str) -> str:
    return re.sub("[WJ>]", "", _fold(letters))


DIVINE_NAME = "JWJ"
_MATRES = set("WJ>H")


def _cohen_letters(morphs: Sequence[Morph]) -> List[Tuple[str, int]]:
    out = []
    for mi, m in enumerate(morphs):
        cons = (m.cons or "").upper()
        if cons == DIVINE_NAME:
            cons = "JJ"
        out.extend((ch, mi) for ch in cons)
    return out


def assign(
    taj: Sequence[Sequence[Unit]], morphs: Sequence[Morph]
) -> Optional[List[List[int]]]:
    ours = _cohen_letters(morphs)
    flat = [(u.etcbc, wi) for wi, w in enumerate(taj) for u in w]
    if not ours or not flat:
        return None
    t_key = "".join(ch for ch, _ in flat)
    c_key = "".join(ch for ch, _ in ours)
    if _skeleton(t_key) != _skeleton(c_key):
        return None
    a = list(_fold(t_key))
    b = list(_fold(c_key))
    owner: List[Optional[int]] = [None] * len(flat)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(
        a=a, b=b, autojunk=False
    ).get_opcodes():
        if tag == "equal" or (
            tag == "replace"
            and i2 - i1 == j2 - j1
            and all(x in _MATRES and y in _MATRES for x, y in zip(a[i1:i2], b[j1:j2]))
        ):
            for i, j in zip(range(i1, i2), range(j1, j2)):
                owner[i] = ours[j][1]
            continue
        if any(ch not in _MATRES for ch in a[i1:i2]) or any(
            ch not in _MATRES for ch in b[j1:j2]
        ):
            return None
        for i in range(i1, i2):
            owner[i] = ours[j1 - 1][1] if j1 > 0 else ours[min(j2, len(ours) - 1)][1]
    out: List[List[int]] = [[] for _ in taj]
    for (_, wi), mi in zip(flat, owner):
        out[wi].append(mi)
    seen_in: Dict[int, int] = {}
    for wi, ms in enumerate(out):
        if not ms or ms != sorted(ms):
            return None
        for mi in set(ms):
            if seen_in.setdefault(mi, wi) != wi:
                return None
    return out


MAX_JOIN = 3


def _attempt(taj_run, group_run) -> Optional[List[List[int]]]:
    morphs = [m for g in group_run for m in g.morphs if m.cons]
    return assign(taj_run, morphs) if morphs else None


@dataclass
class Match:
    ti: int
    tn: int
    gi: int
    gn: int
    owners: List[List[int]]


def align(taj: Sequence[Sequence[Unit]], groups: Sequence[Group]) -> List[Match]:
    t_keys = [_fold("".join(u.etcbc for u in w)) for w in taj]
    g_keys = [
        _fold("JJ" if g.letters.upper() == DIVINE_NAME else g.letters) for g in groups
    ]
    out: List[Match] = []
    sm = difflib.SequenceMatcher(a=t_keys, b=g_keys, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for ti, gi in zip(range(i1, i2), range(j1, j2)):
                owners = _attempt([taj[ti]], [groups[gi]])
                if owners is not None:
                    out.append(Match(ti, 1, gi, 1, owners))
        elif tag == "replace":
            out.extend(_align_block(taj, groups, i1, i2, j1, j2))
    return out


def _align_block(taj, groups, i1, i2, j1, j2) -> List[Match]:
    n, m = i2 - i1, j2 - j1
    inf = float("inf")
    best = [[inf] * (m + 1) for _ in range(n + 1)]
    back: List[List[Optional[tuple]]] = [[None] * (m + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    for a in range(n + 1):
        for b in range(m + 1):
            here = best[a][b]
            if here == inf:
                continue
            moves = [(1, 0), (0, 1)]
            for k in range(1, MAX_JOIN + 1):
                moves.append((1, k))
                if k > 1:
                    moves.append((k, 1))
            for da, db in moves:
                if a + da > n or b + db > m:
                    continue
                if da and db:
                    found = _attempt(
                        taj[i1 + a : i1 + a + da], groups[j1 + b : j1 + b + db]
                    )
                    if found is None:
                        continue
                    cost = 0.3 + 0.01 * (da + db - 2)
                else:
                    found, cost = None, 1.0
                if here + cost < best[a + da][b + db]:
                    best[a + da][b + db] = here + cost
                    back[a + da][b + db] = (a, b, da, db, found)
    out = []
    a, b = n, m
    while (a, b) != (0, 0):
        pa, pb, da, db, found = back[a][b]
        if found is not None:
            out.append(Match(i1 + pa, da, j1 + pb, db, found))
        a, b = pa, pb
    return out[::-1]


@dataclass
class Piece:
    units: List[Unit]
    gloss: Optional[str] = None
    language: str = "Aramaic"


def cut(
    word: List[Unit], owners: Optional[List[int]], morphs: Sequence[Morph]
) -> List[Piece]:
    if owners is None:
        return [Piece(list(word))]
    pieces: List[Piece] = []
    current = None
    for u, mi in zip(word, owners):
        if mi != current:
            m = morphs[mi]
            pieces.append(Piece([], m.gloss, m.language or "Aramaic"))
            current = mi
        pieces[-1].units.append(u)
    return pieces


@dataclass
class TajPlace:
    lo: int
    hi: int
    readings: List[List[List[Piece]]]
    segmented: List[List[bool]]
    wikisource_differs: bool = False


@dataclass
class TajVerse:
    book: int
    chapter: int
    verse: int
    words: List[List[Piece]]
    segmented: List[bool]
    places: List[TajPlace] = field(default_factory=list)


def _morphs_of(
    found: Sequence[Optional[Tuple[List[int], List[Morph]]]],
) -> Optional[List[Morph]]:
    out: List[Morph] = []
    seen = set()
    for f in found:
        if f is None:
            return None
        owners, morphs = f
        for mi in owners:
            if id(morphs[mi]) not in seen:
                seen.add(id(morphs[mi]))
                out.append(morphs[mi])
    return out


def _cut_reading(
    reading: List[List[Unit]], found
) -> Tuple[List[List[Piece]], List[bool]]:
    morphs = _morphs_of(found)
    if morphs:
        owners = assign(reading, morphs)
        if owners is not None:
            return [cut(w, o, morphs) for w, o in zip(reading, owners)], [True] * len(
                reading
            )
    pieces, segmented = [], []
    for w in reading:
        done = None
        for f in found:
            if f is None:
                continue
            ms = _morphs_of([f])
            o = assign([w], ms) if ms else None
            if o is not None:
                done = cut(w, o[0], ms)
                break
        pieces.append(done if done is not None else cut(w, None, []))
        segmented.append(done is not None)
    return pieces, segmented


def build_chapter(
    book: int,
    chapter: int,
    verses: Dict[int, SourceVerse],
    groups_by_verse: Dict[int, List[Group]],
) -> Tuple[List[TajVerse], collections.Counter]:
    stats = collections.Counter()
    taj = dict(sorted(verses.items()))
    same_numbering = sorted(taj) == sorted(groups_by_verse)
    units_out: List[Tuple[int, List[List[Unit]], list, List[Place]]] = []

    def run(words, groups):
        found: List[Optional[Tuple[List[int], List[Morph]]]] = [None] * len(words)
        target: List[Optional[int]] = [None] * len(words)
        for mt in align(words, groups):
            morphs = [
                m for g in groups[mt.gi : mt.gi + mt.gn] for m in g.morphs if m.cons
            ]
            for k in range(mt.tn):
                found[mt.ti + k] = (mt.owners[k], morphs)
                target[mt.ti + k] = groups[mt.gi].verse
        return found, target

    if same_numbering:
        for v, sv in taj.items():
            found, _ = run(sv.words, groups_by_verse.get(v, []))
            units_out.append((v, sv.words, found, sv.places))
    else:
        flat_words = [w for sv in taj.values() for w in sv.words]
        flat_places, at = [], 0
        for sv in taj.values():
            flat_places.extend(
                Place(p.lo + at, p.hi + at, p.readings, p.wikisource_differs)
                for p in sv.places
            )
            at += len(sv.words)
        flat_groups = [g for v in sorted(groups_by_verse) for g in groups_by_verse[v]]
        found, target = run(flat_words, flat_groups)
        spans = []
        at = 0
        for v, sv in taj.items():
            n = len(sv.words)
            tv = target[at : at + n]
            cur_target = next((t for t in tv if t is not None), None)
            start = 0
            for k in range(n):
                if tv[k] is not None and cur_target is not None and tv[k] > cur_target:
                    spans.append((cur_target, at + start, at + k))
                    stats["decalogue_cuts"] += 1
                    start, cur_target = k, tv[k]
            spans.append((cur_target, at + start, at + n))
            at += n
        for verse, s0, s1 in spans:
            local = []
            for p in flat_places:
                if s0 <= p.lo < s1:
                    if p.hi >= s1:
                        raise RuntimeError(
                            f"an apparatus place in book {book} chapter {chapter} "
                            f"crosses the canonical verse boundary before {verse + 1}"
                        )
                    local.append(
                        Place(p.lo - s0, p.hi - s0, p.readings, p.wikisource_differs)
                    )
            units_out.append((verse, flat_words[s0:s1], found[s0:s1], local))
        numbers = [u[0] for u in units_out]
        if numbers != sorted(groups_by_verse) or len(set(numbers)) != len(numbers):
            raise RuntimeError(
                f"re-dividing book {book} chapter {chapter} gave verses {numbers}, "
                f"not the canonical {sorted(groups_by_verse)}"
            )

    out = []
    for v, words, found, places in units_out:
        pieces, segmented = [], []
        for w, f in zip(words, found):
            pcs = cut(w, f[0], f[1]) if f else cut(w, None, [])
            pieces.append(pcs)
            segmented.append(f is not None)
            stats["words"] += 1
            stats["words_segmented" if f else "words_whole"] += 1
            stats["pieces"] += len(pcs)
            stats["pieces_glossed"] += sum(1 for p in pcs if p.gloss)
        tps = []
        for p in places:
            readings, segs = [], []
            for r in p.readings:
                rp, rs = _cut_reading(r, found[p.lo : p.hi + 1])
                readings.append(rp)
                segs.append(rs)
                stats["reading_words"] += len(rp)
                stats["reading_words_segmented"] += sum(rs)
                stats["reading_pieces"] += sum(len(x) for x in rp)
                stats["reading_pieces_glossed"] += sum(
                    1 for x in rp for y in x if y.gloss
                )
            tps.append(TajPlace(p.lo, p.hi, readings, segs, p.wikisource_differs))
            stats["places"] += 1
            stats["readings"] += len(readings)
        out.append(TajVerse(book, chapter, v, pieces, segmented, tps))
    return out, stats
