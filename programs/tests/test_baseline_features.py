"""Whether a feature carries what its name and its documentation say it carries.

Ordinals against publication order, the transliteration's own conventions, the absence of the
lexical layer, the two features that were once named for something other than their
content, every feature counted by the node type its values actually fall on, and the
features this version publishes."""

import csv
import json
import os
import re
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

import yaml

import baseline_corpus as C

# The measurement bodies below read the corpus handles and helpers by bare name.
# `C.exports()` publishes them into this module once the corpus is loaded, which is
# why each measurement calls it before doing anything else.


# TEST 6. Agreement of the stored ordinals with the publication order.
#
# Method: within each verse, read the segments and the word groups in node order, the order the
# dataset publishes, and count the adjacent pairs whose stored ordinal decreases. The ordinals are
# the segment's `rank`, over every segment, and `start_idx`, over the segments of the line: a
# `marginal` or `interlinear_note` segment follows the verse's words but carries the offsets of
# the words it annotates, which is its documented placement, and is counted as `beside_the_line`.
# A verse passes when neither inverts. Until 1.0 the word
# group's position and reading (`g_rank`, `g_reading`) were a third ordinal, tested for order and
# for density; they are no longer published, because node order carries the position and the
# segment `type` the reading.
#
# What it measures: whether a consumer reading the corpus in node order and a consumer sorting by
# the stored ordinals obtain the same sequence. An inversion would allow a verse to be published in
# an order that its own features contradict, a fault the preceding tests would not detect, because
# each of them reads in node order throughout.
@C.once
def run_06_ordinals_agree_with_node_order():
    C.setup()
    globals().update(C.exports())
    test6 = defaultdict(Counter)
    for _k, _vns in verse_nodes.items():
        _r = test6[corpus_of_verse[_k]]
        _r["verses"] += 1
        segs = [s for v in _vns for s in L.d(v, otype="segment")]
        ranks = [F.rank.v(s) for s in segs]
        # A note beside the line follows the verse's words but carries the offsets of the words it
        # annotates, so the offsets are read in order over the line's own segments only.
        starts = [F.start_idx.v(s) for s in segs if not segment_is_apparatus(s)]
        _r["beside_the_line"] += sum(1 for s in segs if segment_is_apparatus(s))
        _r["segments"] += len(segs)
        _r["segment_rank_inversions"] += sum(
            1 for a, b in zip(ranks, ranks[1:]) if a is not None and b is not None and b < a)
        _r["segment_span_inversions"] += sum(
            1 for a, b in zip(starts, starts[1:]) if a is not None and b is not None and b < a)
        _r["in_order"] += not any(
            (a is not None and b is not None and b < a)
            for pair in (ranks, starts) for a, b in zip(pair, pair[1:]))

    table("TEST 6  stored ordinals against publication order", test6,
          ["verses", "segments", "beside_the_line", "segment_rank_inversions",
           "segment_span_inversions", "in_order"],
          pct=[("% in order", "in_order", "verses")])
    results["6 ordinals agree with node order"] = (
        sum(test6[c]["verses"] for c in CORPORA), sum(test6[c]["in_order"] for c in CORPORA))


def test_06_ordinals_agree_with_node_order():
    _mark = len(C.violations)
    run_06_ordinals_agree_with_node_order()
    C.assert_own(_mark, "06_ordinals_agree_with_node_order")


# TEST 7. Case, spacing and stray diacritics in the ETCBC transliterated features.
#
# Method: count, per feature, the nodes whose value contains a lowercase letter. In the scheme
# the transliteration module defines, a lowercase letter is the final form of its consonant, so
# that `n` is a final nun against a medial `N`. The only lowercase letters that occur are
# `k m n p y`, and
# they are finals and nothing else. `y` is a final tsade, not a yod: yod is `J`.
#
# That is this repository extending ETCBC rather than following it. BHSA writes `MLK>` and
# `<BDJK`, all uppercase, because in Hebrew the final form is positionally predictable and so
# carries no information. Here the language is agglutinative and the decomposition of the source
# joins words, which is why a final letter can appear mid-string, and the
# reviewer who raised this read those 128 cases as errors. They are not errors; they are the
# reason the distinction cannot be re-derived from position.
#
# The distinction is nonetheless redundant HERE, which is what makes uppercasing safe. Every
# square-script column is derived directly from the source transliteration, selecting the final
# glyph from the
# own case; `ETCBC_TRANSLITERATION_HEBREW_CONSONANTS` is referenced only by its own definition
# and there is no ETCBC -> Hebrew path at all. So the final form is recorded twice, once in the
# square script and once in the case of a transliteration that claims to be ETCBC, and it is the
# transliteration that is wrong about itself. `upper()` is applied at the publication boundary,
# the stored columns keep the case of the source, and uppercasing preserves length so that the
# offsets still resolve.
#
# What it measures: whether the published transliteration is ETCBC. Every column must be 0.
#
# Two further integrity populations ride along. The internal space in `cons` USED TO BE
# deliberate. A lexical entry filed as several orthographic words occupied a single slot, and
# the space was restored so that the published line reconstructed character for character, which
# is why every other test here compares through `letters()`. The figure was asserted at its
# documented size of 2,750 rather than at zero, and the measurement described splitting those runs as
# deferred work for which the figure was the starting point.
#
# That work has since been done, and the expectation is now 0. A multi-word surface is split on
# its own whitespace and each part takes its own slot, which affects 5,636 words. No published
# consonantal form holds an internal space, so this check is an invariant rather than a pinned
# ceiling: a space returning to the feature would mean that a surface had reached the slot tier
# unsplit. The ordinals that number those parts are not published, because they describe the
# internal segmentation model rather than the text, so this check is the published evidence that
# the split occurred.
# U+0740 was the Genizah lacuna mark, and these two checks are now INVARIANTS AT 0 where they
# were pinned ceilings of 11 and 1,093. `G2` of docs/0-3/CAMPAIGN_GRAPH_CLOSURE.md, per `D7(a)`,
# gave the lacuna one notation across every tier -- the full stop the verse line has always
# written -- so the mark no longer appears in any Aramaic surface at all.
#
# The earlier reading of it was wrong in a way worth keeping on the record, because it is the
# reason the ceilings were pinned rather than questioned. It read the mark as a correct lacuna
# notation that merely had to stay segregated from letters, and reported that 837 of the 1,093
# group occurrences were "a lacuna beside letters, which is a partially lacunose orthographic word
# and is equally correct". Classified by position, 2,396 of the 3,593 stored occurrences were not
# lacunae at all: they were a MIS-MAPPED DAGESH, one dot after a consonant, which ETCBC writes as
# a full stop. The 837 "mixed" cases were mostly that. What looked like a notation needing
# segregation was two different characters sharing one codepoint.
#
# U+0740 is the SYRIAC FEMININE DOT and it survives in exactly one place: 420 cells of the legacy
# monad and group tables whose string is written in the Syriac script, where the dot is genuine.
# `G2b` restored those after `G2` flattened them. There is no Syriac in the Targum corpus, so none
# of them is published and `voc_u0740` and `g_voc_u0740` are 0 over the published corpus.
#
# The segregation checks below are kept rather than deleted. They are now implied by the two
# invariants, but they state a different thing -- that a lacuna mark may never share a word with a
# letter -- and that remains the right assertion if the mark ever returns.

# `lex0` is `lex` with the BHSA disambiguation material removed, so it is an ETCBC string in its
# own right and has to fold with the rest. It is named conditionally because this measurement has to run
# against a dataset compiled before the feature existed as well as after.
@C.once
def run_07_the_etcbc_features_are_uppercase():
    C.setup()
    globals().update(C.exports())
    # `lex`, `lex0` and `root` were ETCBC word features until v0.3.0 withdrew the lexical layer.
    ETCBC_WORD = ("cons", "voc")
    ETCBC_GROUP = ("g_cons", "g_voc")
    _LOWER = re.compile(r"[a-z]")
    DOT = "\u0740"


    def lowercase_in(s):
        return bool(s) and bool(_LOWER.search(s))


    test7 = defaultdict(Counter)
    for _k, _vns in verse_nodes.items():
        _r = test7[corpus_of_verse[_k]]
        for _v in _vns:
            _r["verses"] += 1
            _r["line"] += lowercase_in(F.line.v(_v))
            _r["line_u0740"] += DOT in (F.line.v(_v) or "")
            for _s in L.d(_v, otype="segment"):
                _r["segments"] += 1
                _r["segment"] += lowercase_in(F.segment.v(_s))
            for _, _ws in word_groups(_v):
                _r["word_groups"] += 1
                for _f in ETCBC_GROUP:
                    _r[_f] += lowercase_in(group_string(_ws, _f))
                _gv = group_string(_ws) or ""
                _r["g_voc_u0740"] += DOT in _gv
                _r["g_voc_u0740_mixed"] += DOT in _gv and bool(_gv.strip(DOT + " "))
            for _w in L.d(_v, otype="word"):
                _r["words"] += 1
                _clean = True
                for _f in ETCBC_WORD:
                    _val = Fs(_f).v(_w)
                    _bad = lowercase_in(_val)
                    _clean &= not _bad
                    _r[_f] += _bad
                    _r[f"{_f}_mid"] += lowercase_in(_val[:-1] if _val else None)
                _r["words_upper"] += _clean
                _r["cons_space"] += " " in (F.cons.v(_w) or "").strip()
                _vv = F.voc.v(_w) or ""
                _r["voc_u0740"] += DOT in _vv
                # The two ways the mark could be wrong: sharing a word with a letter, or sitting on a
                # word the morphology was placed on rather than on a stand-in for a missing one.
                _r["voc_u0740_mixed"] += DOT in _vv and bool(_vv.strip(DOT + " "))
                _r["voc_u0740_on_a_word"] += DOT in _vv and not word_is_unanalysed(_w)

    table("TEST 7  lowercase in the ETCBC features, by tier", test7,
          ["words", *ETCBC_WORD, "word_groups", "g_cons", "g_voc",
           "verses", "line", "segments", "segment"])
    print()
    table("TEST 7  a final letter written mid-string, and the two diacritic populations", test7,
          ["words_upper", "cons_mid", "voc_mid",
           "cons_space", "voc_u0740", "voc_u0740_mixed", "voc_u0740_on_a_word",
           "g_voc_u0740", "g_voc_u0740_mixed", "line_u0740"])
    print()

    _t7 = Counter()
    for _c in CORPORA:
        _t7.update(test7[_c])
    for _f in (*ETCBC_WORD, *ETCBC_GROUP, "line", "segment"):
        check(f"lowercase in `{_f}`", _t7[_f], 0,
              "lowercase is the final form; the ETCBC features are uppercased at the "
              "publication boundary and the final glyph stays in the *_utf8 columns")
    for _f in ETCBC_WORD:
        check(f"a final letter mid-string in `{_f}`", _t7[f"{_f}_mid"], 0)
    # Absence, since G2. Both of these used to be pinned ceilings; see the block above.
    check("U+0740 sharing a word with a letter", _t7["voc_u0740_mixed"], 0,
          "a lacuna mark on a word that has letters of its own is a stray diacritic; since G2 "
          "there is no lacuna mark in any published surface at all")
    check("U+0740 on a word the morphology reached", _t7["voc_u0740_on_a_word"], 0)
    check("U+0740 in `line`", _t7["line_u0740"], 0,
          "the published line has never carried the lacuna mark, which is what gave the verse "
          "line authority over the surfaces in D7(a)")
    check("U+0740 in `voc`", _t7["voc_u0740"], 0,
          "an INVARIANT since G2, where it was a pinned ceiling of 11. The lacuna is written as "
          "the full stop the verse line writes, per D7(a); U+0740 is the Syriac feminine dot and "
          "there is no Syriac in this corpus")
    check("U+0740 in `g_voc`", _t7["g_voc_u0740"], 0,
          "an INVARIANT since G2, where it was a pinned ceiling of 1,093. 2,396 of the stored "
          "occurrences were a mis-mapped dagesh rather than a lacuna, which is why the ceiling "
          "should never have been pinned")
    check("internal space in `cons`", _t7["cons_space"], 0,
          "the multi-word surfaces are split on their own whitespace, so each part now takes its "
          "own slot. An invariant since the rebuild, where it had been a pinned ceiling of 2,750. "
          "A space returning to this feature means a surface reached the slot tier unsplit")

    results["7 the ETCBC features are uppercase"] = (
        sum(test7[c]["words"] for c in CORPORA), sum(test7[c]["words_upper"] for c in CORPORA))


def test_07_the_etcbc_features_are_uppercase():
    _mark = len(C.violations)
    run_07_the_etcbc_features_are_uppercase()
    C.assert_own(_mark, "07_the_etcbc_features_are_uppercase")


# TEST 8. No lexical or morphological layer is published.
#
# v0.3.0 withdrew the lexical layer: the lemma (`lex`, `lex0`, `lex_utf8`), the part of speech
# (`sp`), the root, the `lexeme` node type with its `freq_lex` and `rank_lex`, and `realization`,
# which marked the morphemes the manuscript does not write. `gloss` is the one feature of the
# analysis the release keeps. Until v0.3.0 this test measured the lexeme inventory of each corpus;
# it now asserts that the inventory is gone, in each of the three places a consumer could meet it:
# the Text-Fabric features, the application's display settings, and the XML the dataset is
# compiled from. Test 12 asserts the same names absent among the withheld features, and this test
# adds the node type and the two serialisations around it.
#
# With `realization` went the words it marked as unwritten, which carried no letters and so no
# offset. The second half of the test asserts that every published word has letters of its own.
WITHDRAWN_LEXICAL = ("lex", "lex0", "lex_utf8", "sp", "root", "freq_lex", "rank_lex",
                     "realization", "lexeme")


@C.once
def run_08_no_lexical_layer_is_published():
    C.setup()
    globals().update(C.exports())
    _present = sorted(f for f in WITHDRAWN_LEXICAL if f in TF_FEATURES)
    print(f"  lexical features in the dataset: {', '.join(_present) or 'none'}")
    check("lexical features in the dataset", len(_present), 0,
          "the lemma, the part of speech, the root, the lexeme tier and `realization` were "
          "withdrawn in v0.3.0")
    _otypes = set(F.otype.all)
    check("`lexeme` nodes", int("lexeme" in _otypes), 0, "the lexeme tier was withdrawn in v0.3.0")
    _app = yaml.safe_load((REPO_ROOT / "app/config.yaml").read_text())
    check("`lexeme` in the application's typeDisplay",
          int("lexeme" in (_app.get("typeDisplay") or {})), 0)

    # The XML the dataset was compiled from, where it is in the checkout: the most recent stamp,
    # which is the one the compiler reads. Scanned as text, because an attribute is all it takes.
    _xml_root = REPO_ROOT / "xml"
    _stamps = sorted(p for p in _xml_root.iterdir() if p.is_dir()) if _xml_root.is_dir() else []
    if _stamps:
        _pattern = re.compile(r"<lexeme\b|\s(?:" + "|".join(WITHDRAWN_LEXICAL) + r")=\"")
        _hits = Counter()
        for _path in _stamps[-1].rglob("*.xml"):
            with _path.open(encoding="utf8") as _fh:
                for _line in _fh:
                    for _m in _pattern.finditer(_line):
                        _hits[_m.group(0).strip(' ="<')] += 1
        print(f"  xml/{_stamps[-1].name}: {sum(_hits.values()):,} lexical attributes or elements"
              + (f" ({dict(_hits)})" if _hits else ""))
        check("lexical attributes in the XML", sum(_hits.values()), 0)
    else:
        print("  no xml/ in this checkout, so the serialisation is not scanned")

    test8 = defaultdict(Counter)
    for _k, _vns in verse_nodes.items():
        _r = test8[corpus_of_verse[_k]]
        for _v in _vns:
            for _w in L.d(_v, otype="word"):
                _r["words"] += 1
                _r["with_letters"] += bool((F.cons.v(_w) or "").strip())
                _r["with_gloss"] += F.gloss.v(_w) is not None
    table("TEST 8  every word has letters, and how many carry a gloss", test8,
          ["words", "with_letters", "with_gloss"],
          pct=[("% with letters", "with_letters", "words"), ("% glossed", "with_gloss", "words")])
    print()
    _t8 = Counter()
    for _c in CORPORA:
        _t8.update(test8[_c])
    check("words with no letters", _t8["words"] - _t8["with_letters"], 0,
          "a morpheme the manuscript does not write is not published since v0.3.0")
    results["8 no lexical layer, every word written"] = (_t8["words"], _t8["with_letters"])


def test_08_no_lexical_layer_is_published():
    _mark = len(C.violations)
    run_08_no_lexical_layer_is_published()
    C.assert_own(_mark, "08_no_lexical_layer_is_published")


# TEST 9. Two features that carry something other than what they are named for.
#
# `gloss` is non-null on every word in the corpus, which is not a fact about lexical coverage.
# The
# tail of its COALESCE in the view layer is `concat_ws(', ', category, description)`, the same
# expression published beside it as `description`, so where the source has no gloss of any kind
# and no full definition, `gloss` is handed the lexical category, which is the literal value
# "nominal, proper name". A consumer filtering on a non-null gloss therefore receives the whole
# corpus.
# `gloss_is_a_category` names that population.
#
# `text` is two features under one name. The word element's character data is set from
# `cons_utf8` and the XML converter promotes element text to a feature called `text`, while the
# schema already carries `text` for the manuscript name, and `text` is a section feature
# (`@sectionFeatures=text,book,chapter`), so the collision is with the corpus's own spine. The two
# halves never disagree: across every word that has one, `text` differs from `cons_utf8` in zero
# cases, and that is the proof that the word half carries no information and can simply stop
# being emitted. This test asserts both the redundancy and its removal, so it keeps its value
# after the fix: if `text` ever comes back on a word carrying something of its own, the first
# check fails rather than the second.
@C.once
def run_09_a_feature_name_means_one_thing():
    C.setup()
    globals().update(C.exports())
    test9 = defaultdict(Counter)
    for _k, _vns in verse_nodes.items():
        _r = test9[corpus_of_verse[_k]]
        for _v in _vns:
            for _w in L.d(_v, otype="word"):
                # `description` left the release in v0.2.0, so the category a gloss could be
                # confused with is read only where a dataset still publishes it.
                # `gloss` and `definition` left it with the lexical features that cover only part
                # of the words they apply to (§11 of the campaign document), and are read likewise.
                _t = F.text.v(_w)
                _g = Fs("gloss").v(_w) if "gloss" in TF_FEATURES else None
                _d = Fs("description").v(_w) if "description" in TF_FEATURES else None
                _r["words"] += 1
                _r["gloss_present"] += _g is not None
                _r["gloss_is_a_category"] += _g is not None and _g == _d
                _r["has_definition"] += ("definition" in TF_FEATURES
                                         and Fs("definition").v(_w) is not None)
                _r["carries_text"] += _t is not None
                _r["text_differs"] += _t is not None and _t != F.cons_utf8.v(_w)

    table("TEST 9  gloss against description, and the word half of `text`", test9,
          ["words", "gloss_present", "gloss_is_a_category", "has_definition",
           "carries_text", "text_differs"],
          pct=[("% gloss is a category", "gloss_is_a_category", "gloss_present")])
    print()

    _t9 = Counter()
    for _c in CORPORA:
        _t9.update(test9[_c])
    check("`text` on a word differing from `cons_utf8`", _t9["text_differs"], 0,
          "the word half of `text` is a byte-for-byte copy of cons_utf8; if this is ever "
          "non-zero it has started carrying information and must not simply be dropped")
    check("word nodes carrying `text`", _t9["carries_text"], 0,
          "`text` is also the section feature of the `text` node type; the word half is "
          "redundant and is no longer emitted")
    if "description" in TF_FEATURES:
        check("words whose `gloss` is a lexical category", _t9["gloss_is_a_category"], 0,
              "the COALESCE tail hands `gloss` the value published beside it as `description`")

    results["9 `text` is one feature"] = (
        sum(test9[c]["words"] for c in CORPORA),
        sum(test9[c]["words"] - test9[c]["carries_text"] for c in CORPORA))


def test_09_a_feature_name_means_one_thing():
    _mark = len(C.violations)
    run_09_a_feature_name_means_one_thing()
    C.assert_own(_mark, "09_a_feature_name_means_one_thing")


# TEST 11. Every node feature counted by the node type its occurrences actually fall on.
#
# The method is to read the backing store of each node feature directly, which is a mapping
# keyed by node number, and to tally the node type of every key. That makes the matrix exact and
# inexpensive,
# over all 495,216 slots and every higher node, rather than sampled.
#
# What it measures: whether a feature name means ONE thing. Cell 3 above asks a version of this
# question from the first 400 nodes of each type, which describes the dataset well enough to read
# the tests by, but cannot see a feature that lives overwhelmingly on one type and occasionally on
# another. That is exactly the shape of the fault the review found: `text` is the manuscript name
# on 68 `text` nodes and the surface form on 490,496 words, and it is also a SECTION feature, so
# the collision is with the corpus's own addressing. Nothing in the serialisation chain could have
# caught it, because the word half is produced by the XML converter promoting element character
# data to a feature and therefore has no row in the published schema and no source column. It is
# the one feature
# in the dataset outside the contract the `views_tf` docstring claims is total.
#
# Some names legitimately measure one quantity at two tiers, and the assertion is that the
# overloaded set is EXACTLY those: `id` is an identifier, the same kind of thing wherever it
# appears, and `rank`, `start_idx` and `end_idx` are the ordinal and the two offsets, defined the
# same way for a word, a word group and a segment. `text` was a sixth, and the only one whose two
# readings were different kinds of thing. This is the generic guard: it fails on the NEXT such
# feature without anyone having to think of it.
#
# Until v0.3.0 `lex`, `lex0` and `lex_utf8` were a second allowed group, published on `word` and on
# the `lexeme` node type alike. The lexical layer was withdrawn, so the allowed set is the tier
# pairs alone.
#
# `uid` left that group when the verse identifier was withheld, because such an identifier
# collides almost completely across the three family tables, so a consumer joining on it read the
# wrong row silently. From 1.0 it is not published on any tier, which test 12 asserts.
@C.once
def run_11_every_feature_counted_by_its_node_type():
    C.setup()
    globals().update(C.exports())
    # `rank` left this set in v0.2.0, when the `word_group` node was removed (TR31 of
    # docs/CAMPAIGN_TR_DIPLOMATIC_RELEASE.md): it is on `segment` alone now.
    TIER_PAIRS = {"id", "start_idx", "end_idx"}
    ALLOWED_OVERLOAD = TIER_PAIRS

    _types = list(F.otype.all)
    matrix = {}
    for _f in sorted(api.Fall()):
        if _f == "otype":
            continue
        _c = Counter()
        for _n in Fs(_f).data:
            _c[F.otype.v(_n)] += 1
        matrix[_f] = _c

    _w0 = max(len("feature"), max(len(f) for f in matrix))
    _w = {t: max(len(t), 9) for t in _types}
    print("TEST 11  node features by the node type they occur on")
    print("  " + "feature".ljust(_w0) + "  " + "  ".join(t.rjust(_w[t]) for t in _types)
          + "  " + "types".rjust(5))
    print("  " + "-" * _w0 + "  " + "  ".join("-" * _w[t] for t in _types) + "  " + "-" * 5)
    for _f, _c in matrix.items():
        _mark = "" if len(_c) == 1 else ("  <- tier pair" if _f in ALLOWED_OVERLOAD
                                         else "  <- OVERLOADED")
        print("  " + _f.ljust(_w0) + "  "
              + "  ".join((f"{_c[t]:,}" if _c[t] else "-").rjust(_w[t]) for t in _types)
              + f"  {len(_c):>5}" + _mark)
    print()

    overloaded = {f for f, c in matrix.items() if len(c) > 1}
    print(f"  overloaded: {', '.join(sorted(overloaded)) or 'none'}")
    print(f"  allowed:    {', '.join(sorted(ALLOWED_OVERLOAD))}")
    check("features overloaded across node types", len(overloaded - ALLOWED_OVERLOAD), 0,
          "a name carrying two different kinds of thing: "
          + (", ".join(sorted(overloaded - ALLOWED_OVERLOAD)) or "none"))
    check("tier-pair features that lost their second tier",
          len(ALLOWED_OVERLOAD - overloaded), 0,
          "`id`, `start_idx` and `end_idx` are each defined at more than one tier, and one of "
          "them falling back to a single type means a tier stopped carrying it")

    results["11 a feature name means one thing"] = (
        len(matrix), sum(1 for f, c in matrix.items() if len(c) == 1 or f in ALLOWED_OVERLOAD))


def test_11_every_feature_counted_by_its_node_type():
    _mark = len(C.violations)
    run_11_every_feature_counted_by_its_node_type()
    C.assert_own(_mark, "11_every_feature_counted_by_its_node_type")


# TEST 12. The features of this version, and whether they sit where they claim.
#
# The method is to assert that each feature sits on the tier the documentation places it on, and
# then that every feature withdrawn from an earlier version is absent. A feature read from the
# wrong tier returns None without raising, which is the sharpest reason to assert the tier and not
# the name, and a withdrawn feature that returned in a later rebuild would be a silent change to a
# citable dataset.
#
# v0.3.0 adds no feature. It withdraws the lexical layer (test 8 asserts it in full), so the
# features below are the transcription and the structure, with `gloss` the one feature of the
# analysis that is kept.
#
# 1.0 renames `g_id` to `group` and withholds `uid`, `g_rank` and `g_reading`.
@C.once
def run_12_the_features_of_this_version():
    C.setup()
    globals().update(C.exports())
    _WORD_TIER = ["cons", "voc", "cons_utf8", "voc_utf8", "trailer", "part", "gloss",
                  "language", "group", "start_idx", "end_idx"]
    _TEXT_TIER = ["manuscript"]

    # Withheld deliberately. `lex_id` and `lex_key` were identifiers, `dialect` did not vary
    # usefully, `lex_dialects`, `gloss_norm` and `voc_lex` were dictionary properties, and
    # `variant`, `nametype`, `piece` and `pieces` were either a single legend sentence or an
    # ordinal of the internal segmentation model. v0.2.0 withdrew `vs`, `gn` and `description`
    # (docs/CAMPAIGN_TR_DIPLOMATIC_RELEASE.md, TD1), then the partial lexical features and the
    # statements of how the data was made (§11 there). v0.3.0 withdrew the rest of the lexical
    # layer (§13 there). All of them stay in the SQL tables of the release that last carried them.
    _WITHDRAWN = ["lex_id", "lex_key", "dialect", "lex_dialects", "gloss_norm",
                  "voc_lex", "variant", "nametype", "piece", "pieces", "vs", "gn", "description",
                  "source", "st", "nu", "definition", "voc_source",
                  "placement", "lex_rule", "gn_rule", "vs_rule",
                  "lex", "lex0", "lex_utf8", "sp", "root", "freq_lex", "rank_lex", "realization",
                  # 1.0 (decided 2026-12-08): the word identifiers are withheld and `g_id` is
                  # published as `group`. `main.pipeline.release_map` maps a slot to them.
                  "uid", "g_id", "g_rank", "g_reading",
                  # The word-group strings, each the join of the group's word forms.
                  "g_voc", "g_cons", "g_voc_utf8", "g_cons_utf8"]

    _all_features = TF_FEATURES


    def _occurs_on(feat, otype):
        """How many nodes of `otype` carry `feat`.

        The result is 0 both when the feature is absent from the dataset and when it is present on
        another tier, which is the confusion this measurement exists to detect.
        """
        if feat not in _all_features:
            return 0
        _f = Fs(feat)
        return sum(1 for _n in F.otype.s(otype) if _f.v(_n) is not None)


    print("TEST 12  the features of this version, and the tier each one occupies")
    _tiers = [("word", _WORD_TIER), ("text", _TEXT_TIER)]
    for _otype, _feats in _tiers:
        for _f in _feats:
            _n = _occurs_on(_f, _otype)
            print(f"  {'ok  ' if _n else 'FAIL'}  {_f:<13} on {_otype:<7} {_n:>8,} nodes")
            check(f"`{_f}` occurs on the `{_otype}` tier", int(_n > 0), 1,
                  "declared in config/xml.yml and emitted by tf_pipeline.SCHEMA_ROWS")
    print()

    print("TEST 12  the features withheld from this version")
    for _f in _WITHDRAWN:
        _absent = _f not in _all_features
        print(f"  {'ok  ' if _absent else 'FAIL'}  {_f:<13} is withheld and absent")
        check(f"`{_f}` is absent from the dataset", int(not _absent), 0,
              "withheld as an identifier, a recoverable value, a constant, or part of the "
              "lexical layer")
    print()

    # The manuscript tier. `text` names the manuscript, and since G4c every manuscript is
    # published once, so `text` is one-to-one with the codex.
    _ms = Counter(F.manuscript.v(_t) for _t in F.otype.s("text"))
    _n_texts = sum(_ms.values())
    print(f"  {_n_texts} text nodes over {len(_ms)} manuscripts")
    for _m, _n in sorted(_ms.items(), key=lambda kv: (-kv[1], kv[0] or "")):
        if _n > 1:
            print(f"    {str(_m):<34} {_n:>4} text nodes")
    check("text nodes with no `manuscript`", _ms[None], 0,
          "every text node names the manuscript it witnesses")
    check("manuscripts carrying more than one text node",
          sum(1 for _n in _ms.values() if _n > 1), 0,
          "an INVARIANT since G4c, where it was 1. `neofiti_base` and `neofiti_full` were the one "
          "manuscript published under two views; base_raw is withdrawn, so no manuscript carries "
          "two text nodes and `text` is one-to-one with the codex again")
    print()

    _words = len(F.otype.s("word"))
    _misplaced = sum(1 for _f in _WORD_TIER if _occurs_on(_f, "word") == 0) + sum(
        1 for _f in _WITHDRAWN if _f in _all_features)
    results["12 the features of this version say what they claim"] = (
        len(_WORD_TIER) + len(_TEXT_TIER) + len(_WITHDRAWN),
        len(_WORD_TIER) + len(_TEXT_TIER) + len(_WITHDRAWN) - _misplaced)


def test_12_the_features_of_this_version():
    _mark = len(C.violations)
    run_12_the_features_of_this_version()
    C.assert_own(_mark, "12_the_features_of_this_version")
