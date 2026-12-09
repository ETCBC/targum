"""Whether the published text is diplomatic, and whether every word carries what it should.

The text publishes only what each manuscript shows: readings from other witnesses and editors'
alternatives are left out, the scribes' additions and deletions are printed as such, and letters
conjectured over a lost part of the page are masked with one full stop each. Those rules are
applied when the publication is built. The two tests here check them against the published data
itself, together with the claim that a word feature is published only where it is complete."""

import re
from collections import Counter, defaultdict

import baseline_corpus as C

# The measurement bodies below read the corpus handles and helpers by bare name.
# `C.exports()` publishes them into this module once the corpus is loaded, which is
# why each measurement calls it before doing anything else.

# The segment types the diplomatic text publishes, and the types it must never publish. The second
# list names the editorial layers that are withheld or folded into another type, so that a rebuild
# which let one of them back in fails by name rather than only as an unknown value.
PUBLISHED_TYPES = frozenset({
    "unmarked_text", "marked_text", "variant", "addition", "deletion", "broken_text",
    "interlinear", "interlinear_note", "marginal",
})
WITHDRAWN_TYPES = ("withheld", "scribal_addition", "scribal_deletion", "editorial_deletion",
                   "incomplete", "source", "verse_variant", "uncertain_letter")
MASK = "."
LANGUAGES = frozenset({"Aramaic", "Hebrew"})
# The one feature of the lexical analysis v0.3.0 still publishes.
LEXICAL = ("gloss",)
SURFACES = ("voc", "cons", "voc_utf8", "cons_utf8")
_ETCBC_LETTER = re.compile(r"[A-Z<>]")


def _is_mask(s):
    s = (s or "").replace(" ", "")
    return bool(s) and set(s) == {MASK}


# TEST 16. The published text is diplomatic.
#
# Method: read every segment's `type` and every word's four surface strings, and test the rules
# that the publication can be checked against without the relational source behind it.
#
#   1  Every segment carries one of the nine published types, and none of the withdrawn ones.
#   2  A word in a `broken_text` segment shows no letter. Its letters are the editor's conjecture
#      over a lost page, so it prints one full stop per letter and nothing else.
#   3  A mask is the same in every script. It records how many letters are lost and nothing about
#      which, so a word whose consonantal form is a mask carries that same mask as its vocalised
#      form and in square script.
#   4  A word group whose words show no letter at all and include a mask is a lost reading. It is
#      published to show where the page is lost and how much, and it carries no gloss, because
#      any gloss it carried would be the sense of a conjecture.
#   5  `language` is `Aramaic` or `Hebrew`, on every word.
#
#   6  A morpheme whose every letter is masked carries no gloss either, though its reading shows
#      other letters (U22 of docs/0-3/DATASET_MATURITY_0_3.md, decided 2026-12-08: a word that
#      shows no letter claims no lexeme). Since v0.3.0 the gloss is the only lexical value
#      published, so it is the one these two checks read.
#
# A word that mixes a mask with letters is the mask of a conjecture inside a word otherwise on the
# page. It keeps its gloss, and its count is reported.
@C.once
def run_16_the_published_text_is_diplomatic():
    C.setup()
    globals().update(C.exports())
    types = Counter(F.type.v(_s) for _s in F.otype.s("segment"))
    print("  segment types: " + ", ".join(f"{_t} {_n:,}" for _t, _n in types.most_common()))
    check("segments of an unpublished type",
          sum(_n for _t, _n in types.items() if _t not in PUBLISHED_TYPES), 0,
          "the diplomatic text publishes nine segment types; anything else is an editorial "
          "layer that should have been withheld or folded")
    for _t in WITHDRAWN_TYPES:
        if types[_t]:
            print(f"          {_t}: {types[_t]:,} segments")

    test16 = defaultdict(Counter)
    groups = defaultdict(list)
    for _t in F.otype.s("text"):
        _c = corpus_of(_t)
        for _s in L.d(_t, otype="segment"):
            _type = F.type.v(_s)
            for _w in L.d(_s, otype="word"):
                _r = test16[_c]
                _r["words"] += 1
                _cons = F.cons.v(_w) or ""
                _lettered = bool(_ETCBC_LETTER.search(_cons))
                _masked = MASK in _cons
                groups[(_c, F.group.v(_w))].append((_w, _lettered, _masked))
                if _type == "broken_text":
                    _r["broken_text"] += 1
                    _r["broken_text_with_letter"] += _lettered
                if _masked and _lettered:
                    _r["part_masked"] += 1
                if _is_mask(_cons):
                    _r["masked"] += 1
                    _r["mask_differs_by_script"] += any(
                        (Fs(_f).v(_w) or "").replace(" ", "") != _cons.replace(" ", "")
                        for _f in ("voc", "voc_utf8", "cons_utf8"))
                if F.language.v(_w) not in LANGUAGES:
                    _r["language_unknown"] += 1

    for (_c, _g), _ws in groups.items():
        _r = test16[_c]
        if not any(_m for _, _, _m in _ws):
            continue
        _has_lex = lambda _w: any(Fs(_f).v(_w) is not None for _f in LEXICAL if _f in TF_FEATURES)
        if not any(_l for _, _l, _ in _ws):
            _r["lost_readings"] += 1
            _r["lost_reading_with_lexeme"] += any(_has_lex(_w) for _w, _, _ in _ws)
        else:
            _r["masked_morpheme_with_lexeme"] += sum(
                1 for _w, _l, _m in _ws if _m and not _l and _has_lex(_w))

    table("TEST 16  the published text is diplomatic", test16,
          ["words", "broken_text", "broken_text_with_letter", "masked", "mask_differs_by_script",
           "part_masked", "lost_readings", "lost_reading_with_lexeme",
           "masked_morpheme_with_lexeme", "language_unknown"])
    _t16 = Counter()
    for _c in CORPORA:
        _t16.update(test16[_c])
    check("`broken_text` words showing a letter", _t16["broken_text_with_letter"], 0,
          "a conjecture over a lost page is masked, one full stop per letter")
    check("masks that differ by script", _t16["mask_differs_by_script"], 0,
          "a mask records only how many letters are lost, which is the same in every script")
    check("lost readings carrying a gloss", _t16["lost_reading_with_lexeme"], 0,
          "a reading that shows no letter claims no gloss")
    check("masked morphemes carrying a gloss", _t16["masked_morpheme_with_lexeme"], 0,
          "a morpheme that shows no letter claims no gloss, whatever its reading shows")
    check("words with no known `language`", _t16["language_unknown"], 0,
          "`language` is `Aramaic` or `Hebrew` on every word")
    print()
    results["16 the published text is diplomatic"] = (
        _t16["words"], _t16["words"] - _t16["broken_text_with_letter"]
        - _t16["mask_differs_by_script"] - _t16["language_unknown"])


def test_16_the_published_text_is_diplomatic():
    _mark = len(C.violations)
    run_16_the_published_text_is_diplomatic()
    C.assert_own(_mark, "16_the_published_text_is_diplomatic")


# TEST 17. A published word feature is complete on every word it applies to.
#
# The release publishes a word feature only where it has a value on every word it can apply to,
# in every corpus, with `gloss` as the one stated exception. This test is that claim, asserted
# rather than measured once at release time.
#
#   1  `language`, `group`, `part` and `trailer` are on every word. They are structural and have
#      no case in which they do not apply.
#   2  Every word carries all four surface strings. Since v0.3.0 no morpheme the manuscript does
#      not write is published, so there is no word without letters (test 8 asserts it from the
#      consonants alone).
#   3  Until 1.0 this part asserted that `uid` named one word, uniquely across the corpus (U28 of
#      docs/0-3/DATASET_MATURITY_0_3.md). From 1.0 `uid` is not published; the internal
#      `word_uid` is asserted unique, and paired with exactly one slot, by
#      `main.pipeline.release_map`, which raises otherwise.
#
# `gloss` is reported as its share of the words.
@C.once
def run_17_word_features_are_complete():
    C.setup()
    globals().update(C.exports())
    _total = ("language", "group", "part", "trailer")
    test17 = defaultdict(Counter)
    for _t in F.otype.s("text"):
        _c = corpus_of(_t)
        _r = test17[_c]
        for _w in L.d(_t, otype="word"):
            _r["words"] += 1
            _r["structural_missing"] += sum(1 for _f in _total if Fs(_f).v(_w) is None)
            _present = [bool((Fs(_f).v(_w) or "").strip()) for _f in SURFACES]
            _r["missing_surface"] += not all(_present)
            _r["gloss"] += F.gloss.v(_w) is not None

    table("TEST 17  word features are complete", test17,
          ["words", "structural_missing", "missing_surface", "gloss"],
          pct=[("% gloss", "gloss", "words")])
    _t17 = Counter()
    for _c in CORPORA:
        _t17.update(test17[_c])
    check("structural word features missing", _t17["structural_missing"], 0,
          "language, group, part and trailer apply to every word")
    check("words missing a surface", _t17["missing_surface"], 0,
          "every word carries voc, cons, voc_utf8 and cons_utf8")
    print()
    results["17 word features are complete"] = (
        _t17["words"], _t17["words"] - _t17["missing_surface"] - _t17["structural_missing"])


def test_17_word_features_are_complete():
    _mark = len(C.violations)
    run_17_word_features_are_complete()
    C.assert_own(_mark, "17_word_features_are_complete")
