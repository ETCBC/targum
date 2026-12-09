"""Whether Targum Onqelos is the first printing of the Yemenite Taj, letter for letter and point
for point, with the edition's apparatus beside it.

From v0.3.0 the release takes Targum Onqelos from the Onkelos of the Yemenite Taj in the Hebrew
Wikisource edition, and from nothing else. Its text is the first printing of the Taj as that
edition reports it; the edition's own corrections and the readings of the other witnesses it
cites are published as variants. The test here checks the published text against the edition
where the stored copy of it is in the checkout, and checks the properties the published data can
show on its own everywhere."""

import json
import re
import unicodedata
from collections import Counter

import baseline_corpus as C

# The signs the release keeps: the letters, the vowel points with shewa and the hatafs, dagesh, the
# shin and sin dots and qamats qatan. Meteg, the accents, the sof pasuq, the maqaf and every other
# mark are not part of a word.
_KEPT = re.compile("[א-תְ-ׇּׁׂ]")
_SHEWA = "ְ"
_BOOKS = ("Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy")
_ONQELOS_TYPES = frozenset({"unmarked_text", "marked_text", "variant"})


def _signs(text):
    """The kept signs of a pointed text, in canonical order, with nothing between the words."""
    return unicodedata.normalize("NFD", "".join(_KEPT.findall(unicodedata.normalize("NFD", text or ""))))


def _resolve(text):
    """Wikisource markup to the first printing's plain text, through the build's own reading of
    the apparatus (`main.pipeline.onqelos_taj.first_printing`): at each `{{נוסח}}` the reading
    the edition gives for the first printing, or its main reading where it gives none."""
    import sys
    sys.path.insert(0, str(REPO_ROOT / "src"))
    from main.pipeline.onqelos_taj import first_printing

    return first_printing(text)


_NUMERALS = {"א": 1, "ב": 2, "ג": 3, "ד": 4, "ה": 5, "ו": 6, "ז": 7, "ח": 8, "ט": 9, "י": 10,
             "כ": 20, "ל": 30, "מ": 40, "נ": 50, "ס": 60, "ע": 70, "פ": 80, "צ": 90, "ק": 100}
_HEBREW_BOOKS = ("בראשית", "שמות", "ויקרא", "במדבר", "דברים")


def _taj_chapters(src):
    """The stored edition's text per `(book, chapter)`, as the sections labelled `<chapter> <verse>`
    read in page order."""
    out = {}
    for b, book in enumerate(_BOOKS, start=1):
        pages = json.loads((src / f"{book}.json").read_text(encoding="utf-8"))
        for c, page in enumerate(pages, start=1):
            parts = []
            for m in re.finditer(r"<קטע התחלה=([^/>]+)/>", page):
                label = m.group(1).split()
                if (len(label) != 2 or label[0] in _HEBREW_BOOKS
                        or sum(_NUMERALS.get(ch, 0) for ch in label[0]) != c):
                    continue
                end = page.find(f"<קטע סוף={m.group(1)}/>", m.end())
                if end >= 0:
                    parts.append(_resolve(page[m.end():end]))
            out[(b, c)] = " ".join(parts)
    return out


# TEST 13. Targum Onqelos is the first printing of the Taj.
#
# Method: read every Onqelos verse, and compare each chapter's printed words, the words outside
# segments of type `variant`, in square script and with their points, against the stored Wikisource pages the
# release was built from. The comparison is of the signs the release keeps (letters, vowel points,
# dagesh and the shin and sin dots) in canonical Unicode order, with the spaces between words
# ignored, so that it rests on neither the order the corpus writes a letter's points in nor the
# word division. It is made chapter by chapter because the Decalogue is divided at the common
# verse numbering rather than at the Taj's, which moves words between verses and changes no sign.
#
#   1  Every chapter's printed words equal the first printing as the edition reports it. The
#      stored copy lives under `data/raw/wikisource_onkelos_taj/`; where the checkout does not
#      carry it, or the build's source is absent, this part is reported as not run rather than
#      passed.
#   2  Every Onqelos segment is `unmarked_text`, `marked_text` or `variant`. The printing is
#      reported with no addition, deletion or lost letter, so any other type would be another
#      text's apparatus.
#   3  Every variant reading follows printed words, so that each reading names the words it
#      stands beside: no `variant` segment comes before the verse's first printed word. (Until 1.0
#      this part also compared each word's `g_reading` with its segment, and matched each
#      reading's `g_rank` to a printed word's; neither is published now, and the order of the
#      segments is what states the relation.)
#   4  The edition's shewa is kept. The corpus's other pointed witness writes none, so a build
#      that passed the Taj through the shared vowel makers would publish none here either.
#
# The share of word nodes of the printing the division reaches, which is also the share that can
# carry a gloss, and the number of variant readings, are reported.
@C.once
def run_13_targum_onqelos_is_the_first_printing():
    C.setup()
    globals().update(C.exports())
    _onq = [_t for _t in F.otype.s("text") if corpus_of(_t) == "onq"]
    published = {}
    types = Counter()
    stats = Counter()
    for _t in _onq:
        for _v in L.d(_t, otype="verse"):
            _book = F.book.v(L.u(_v, otype="book")[0])
            _ch = int(F.chapter.v(L.u(_v, otype="chapter")[0]))
            _key = (_BOOKS.index(_book) + 1, _ch)
            _printed = []
            stats["verses"] += 1
            for _s in L.d(_v, otype="segment"):
                _type = F.type.v(_s)
                types[_type] += 1
                if _type == "variant":
                    stats["readings"] += 1
                    stats["variant_words"] += len(L.d(_s, otype="word"))
                    stats["readings_unanchored"] += not _printed
                    continue
                for _w in L.d(_s, otype="word"):
                    _printed.append(F.voc_utf8.v(_w) or "")
                    stats["words"] += 1
                    stats["shewa"] += (F.voc_utf8.v(_w) or "").count(_SHEWA)
                    stats["divided"] += (F.group.v(_w) or 0) > 0
                    stats["glossed"] += F.gloss.v(_w) is not None
            published.setdefault(_key, []).append((F.verse.v(_v), " ".join(_printed)))
    print(f"  {stats['verses']:,} verses, {stats['words']:,} word nodes of the printing, "
          f"{len(published):,} chapters")
    print("  segment types: " + ", ".join(f"{_k} {_n:,}" for _k, _n in types.most_common()))
    print(f"  variant readings: {stats['readings']:,}, of {stats['variant_words']:,} words")
    print(f"  word nodes of the printing the division reaches: {stats['divided']:,} "
          f"({stats['divided'] / max(1, stats['words']):.2%}), glossed {stats['glossed']:,} "
          f"({stats['glossed'] / max(1, stats['words']):.2%})")
    print(f"  shewa written {stats['shewa']:,} times")

    check("Onqelos segments of a type the edition's apparatus does not give",
          sum(_n for _k, _n in types.items() if _k not in _ONQELOS_TYPES), 0,
          "the printing is reported with no addition, deletion or lost letter, so only the printed "
          "text, the words a reading replaces and the readings themselves can be published")
    check("Onqelos variant readings beside no printed word", stats["readings_unanchored"], 0,
          "each reading follows the printed words it stands beside")
    check("Onqelos words carrying shewa, as any", int(stats["shewa"] > 0), 1,
          "the edition's shewa is kept; none at all means the vowel makers dropped it")

    src = REPO_ROOT / "data" / "raw" / "wikisource_onkelos_taj"
    matched = 0
    if (src / "Genesis.json").exists() and (REPO_ROOT / "src/main/pipeline/onqelos_taj.py").exists():
        taj = _taj_chapters(src)
        differing = []
        for _key in sorted(set(taj) | set(published)):
            _ours = _signs(" ".join(_line for _, _line in sorted(published.get(_key, []))))
            _theirs = _signs(taj.get(_key, ""))
            if _ours == _theirs:
                matched += 1
            else:
                differing.append(_key)
        print(f"  chapters equal to the stored edition: {matched:,} of {len(set(taj) | set(published)):,}")
        for _key in differing[:5]:
            print(f"    differs: book {_key[0]} chapter {_key[1]}")
        check("Onqelos chapters differing from the first printing", len(differing), 0,
              "every letter and point of the printed words is the first printing's")
        results["13 Targum Onqelos is the first printing of the Taj"] = (len(set(taj) | set(published)), matched)
    else:
        print("  the stored edition is not in this checkout, so the source comparison is not run")
    print()


def test_13_targum_onqelos_is_the_first_printing():
    _mark = len(C.violations)
    run_13_targum_onqelos_is_the_first_printing()
    C.assert_own(_mark, "13_targum_onqelos_is_the_first_printing")
