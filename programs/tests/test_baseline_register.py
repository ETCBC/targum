"""The exclusion register, the summary table and the gate.

The register names every unit the suite does not validate, bucketed by the test that does
not validate it, and checks each bucket against the shortfall that test reported. Because
it compares itself against the other modules, it calls their measurements rather than
relying on the order pytest happens to run them in. Running this module alone therefore
runs the whole suite's measurements, which is the point: the register is only meaningful
beside the figures it is derived from."""

import csv
import json
import os
import re
from collections import Counter, OrderedDict, defaultdict
from pathlib import Path

import yaml

import baseline_corpus as C
from test_baseline_composition import (
    run_01_words_compose_the_word_group,
    run_02_words_compose_the_segment,
    run_03_word_groups_compose_the_verse_line,
    run_04_segments_compose_the_verse_line,
    run_05_words_compose_the_verse_line,
    run_the_word_tier_offsets_resolve,
)
from test_baseline_features import run_06_ordinals_agree_with_node_order
from test_baseline_structure import (
    run_10_sections_are_determined,
    run_15_the_publication_key,
)


# Why each declared class is declared, in the manifest's own words, so that the file explains
# itself without a campaign document beside it. A declaration is only legitimate when something
# else asserts the property instead, and each reason below names what that is.
_DECLARED_REASONS = {
    "the word is published in the apparatus stream, which the verse line does not carry": (
        "The marginalia of Targum Neofiti are published inside the verse they annotate, as "
        "segments whose type is `marginal`, and the verse line carries the base stream alone. "
        "An offset is a position in that line, so a word of an annotation has none to carry, and "
        "`sql/checks/baseline.sql` 17d asserts from the other side that it must not: "
        "`note_words_with_offset_must_be_0`. The absence is the asserted state, not a shortfall. "
        "Since G7a the published `type` names the whole apparatus: `marginal` for a TNGl note in "
        "the margin, `interlinear_note` for the three CAL marks I(nterlineal) -- which until then "
        "published as plain `interlinear` and could not be told from an interlinear addition to "
        "the base text -- and `verse_variant` for a whole-verse reading transcribed on a line of its "
        "own, of which there has been none since v0.3.0 replaced Targum Onqelos, whose Leviticus "
        "26:44 carried the one, with the Yemenite Taj. `sql/checks/baseline.sql` 17n asserts that "
        "those three values are carried by apparatus rows and by nothing else."),
    "the morpheme is not written in the manuscript, so the line holds no position for it": (
        "Aramaic is agglutinative and CAL's decomposition names morphemes the orthography does "
        "not write: `wkl` is `w` + `mn` + `kl`, three monads over two written runs, and the `mn` "
        "has no letters of its own. An offset is a position in the verse line, so a morpheme "
        "with no letters has none to carry, and the absence is the model rather than a "
        "shortfall. `sql/checks/baseline.sql` 7b already treats it as the ordinary case, and "
        "since G3 the published `realization` feature states it on the word itself -- `zero` "
        "against `written` -- so a consumer can tell this from a word that is written and still "
        "unplaced, which the offsets bucket names. Zero realizations that are also apparatus "
        "words are declared under the class above instead. 0 of them carry a span, measured "
        "over the published views, so the two statements cannot contradict each other. Since "
        "v0.3.0 no such morpheme is published, and `realization` is withdrawn, so this class is "
        "empty and is kept as the guard that one does not return."),
}


# G9 of docs/0-3/CAMPAIGN_GRAPH_CLOSURE.md: every bucket at its declared floor, asserted.
#
# Until G9 the composition tests REPORTED their shortfall and the register merely agreed with it,
# so a rebuild that gave a defect back passed the gate. Now every bucket is asserted at a floor,
# by equality (D20): a bucket above its floor is a regression, and a bucket BELOW it fails too,
# because a bucket that empties for the wrong reason -- a withdrawn corpus taking its units and its
# denominator with it, as G4c did -- must be noticed and its floor restated on purpose. Every
# floor above 0 carries its reason here and in `baseline_exclusions.json`, so the manifest
# explains itself without the campaign document.
#
# Test 13 was the lexeme against its surface until v0.3.0 withdrew the lexical layer, and was a
# report rather than a floor (D10(b)). Test 13 is now Targum Onqelos against the Taj, which asserts
# its own checks and has no unit-level bucket.
_FLOORS = {
    "1 words compose the word group": (0, ""),
    "2 words compose the segment": (0, ""),
    "3 word groups compose the verse line": (0, ""),
    "4 segments compose the verse line": (0, ""),
    "5 words compose the verse line": (0, ""),
    "6 ordinals agree with node order": (0, ""),
    "word offsets carried by the word tier": (0, ""),
    "10 sections are determined": (0, (
        "2 until G8a (2026-11-25). G8 had registered frag_targ fragment_targum_p Deuteronomy and "
        "fragment_targum_v Leviticus permanently as transcribed with no verse number. The source "
        "does number them -- CAL's chapter page prints 16:18 and 21:06 -- and it was our copy "
        "of the line that had lost the coordinate, on 9 lines in all. G8a restored CAL's "
        "coordinate to the 9, confirmed by the user on review, so the floor is 0.")),
    "15 the publication key": (0, ""),
}


_MEASUREMENTS = (
    run_01_words_compose_the_word_group,
    run_02_words_compose_the_segment,
    run_03_word_groups_compose_the_verse_line,
    run_04_segments_compose_the_verse_line,
    run_05_words_compose_the_verse_line,
    run_06_ordinals_agree_with_node_order,
    run_the_word_tier_offsets_resolve,
    run_10_sections_are_determined,
    run_15_the_publication_key,
)


# Writes the exclusion register: every unit this suite does not validate, bucketed by the test
# that does not validate it.
#
# The tests above report populations and pass rates, which say how much of the dataset is sound but
# not WHICH part. A consumer who wants only validated material, and a maintainer closing the gap,
# both need the units named. This module names them, and it is written here rather than in a script
# of its own so that it cannot drift from the figures above: the final check asserts that every
# bucket's size equals the shortfall the corresponding test reported.
#
# IDENTIFIERS, not node numbers. Node numbers are assigned by the compiler and move whenever the
# dataset is rebuilt, so a register keyed on them is worthless the moment it is useful. Each unit
# is therefore keyed on something the dataset carries about the unit itself:
#
#   word_group   `id`, which is also how test 1 groups the pieces of a split group
#   segment      `id`
#   word         `<book>.<chapter>.<verse>.<position>` within its text, where `position` counts
#                the words of the verse from 1 in node order. It is asserted unique below. Until
#                1.0 the key was `uid`, which is no longer published; the register is internal,
#                and `main.pipeline.release_map` carries the same `position` beside the internal
#                `word_uid`, so a row joins back to its database row on
#                (text, book, chapter, verse, position).
#   verse        its address, the (text, book, chapter, verse) tuple
#
# Every row additionally carries the address and the corpus, so a bucket can be read without the
# dataset in hand, and `n_slots`, the number of word slots the unit covers, so the cost of an
# exclusion is visible before it is taken.
#
# Three files are written, because the register answers three different questions.
#
#   baseline_exclusions.csv       one row per unit per bucket. The worklist.
#   baseline_excluded_slots.csv   one row per DISTINCT word slot implicated by any bucket, with
#                                 the buckets that implicate it. This is the filter a consumer
#                                 applies, since a slot is where every tier ultimately lands.
#   baseline_exclusions.json      the manifest: the build it was measured against, the key
#                                 convention, and every bucket with its population and shortfall,
#                                 including the buckets that are empty. An empty bucket is a
#                                 result and is recorded as one.
#
# A test that passes completely contributes an empty bucket rather than no bucket, so the absence
# of a name from this register always means validated and never means unexamined.
#
@C.once
def run_the_exclusion_register():
    C.setup()
    globals().update(C.exports())
    for _m in _MEASUREMENTS:
        _m()
    EXCL_DIR = REPO_ROOT / "data" / "exclusions"
    EXCL_DIR.mkdir(parents=True, exist_ok=True)

    # bucket -> (node type, [(corpus, text, book, chapter, verse, unit_id, n_slots, detail)])
    _buckets = OrderedDict()


    def _bucket(name, node_type):
        _buckets[name] = (node_type, [])
        return _buckets[name][1]


    # A declared class is a population the suite does not validate because the claim does not
    # apply to it, not because it might be wrong. It is kept in a file of its own, with the same
    # keys and the same columns, for two reasons. A consumer filtering on the register wants the
    # units that might be defective, and a declared unit is not one of those, so mixing the two
    # would make the filter over-exclude. And a maintainer needs the declaration to stay visible
    # and counted, so that the ground for it can be re-examined and so that a population cannot
    # grow silently under cover of it.
    _declared = OrderedDict()


    def _declare(name, node_type):
        _declared[name] = (node_type, [])
        return _declared[name][1]


    _d_apparatus = _declare(
        "the word is published in the apparatus stream, which the verse line does not carry",
        "word")
    _d_zero = _declare(
        "the morpheme is not written in the manuscript, so the line holds no position for it",
        "word")

    # A word group is not a node since v0.2.0; its unit key is the `group` its words carry.
    _b1 = _bucket("1 words compose the word group", "word_group")
    _b2 = _bucket("2 words compose the segment", "segment")
    _b3 = _bucket("3 word groups compose the verse line", "verse")
    _b4 = _bucket("4 segments compose the verse line", "verse")
    _b5 = _bucket("5 words compose the verse line", "verse")
    _b6 = _bucket("6 ordinals agree with node order", "verse")
    _bo = _bucket("word offsets carried by the word tier", "word")
    _b10 = _bucket("10 sections are determined", "verse")
    _b15 = _bucket("15 the publication key", "verse")

    # The word key, the verse address and the word's position in the verse, read once over every
    # verse so that each row below reads it. The text is a column of its own on every row.
    _wkey = {}
    _wkeys_seen = Counter()
    for _k, _vns in verse_nodes.items():
        _text, _bk, _ch, _vs = _k
        _pos = 0
        for _v in _vns:
            for _w in L.d(_v, otype="word"):
                _pos += 1
                _wkey[_w] = f"{_bk}.{_ch}.{_vs}.{_pos}"
                _wkeys_seen[(_text, _wkey[_w])] += 1

    for _k, _vns in verse_nodes.items():
        _c = corpus_of_verse[_k]
        _text, _bk, _ch, _vs = _k
        _addr = (_c, _text, _bk, _ch, _vs)
        _line = max({F.line.v(_v) or "" for _v in _vns})

        # test 1, by the group's own id, as test 1 counts it
        _by_id = defaultdict(list)
        for _v in _vns:
            for _gid, _gws in word_groups(_v):
                _by_id[_gid].extend(_gws)
        for _gid, _words in _by_id.items():
            _ws = [_w for _w in _words if not word_is_unanalysed(_w)]
            if not _ws:
                continue
            if letters("".join(F.voc.v(_w) or "" for _w in _ws)) != letters(
                    group_string(_words) or ""):
                _b1.append((*_addr, _gid, len(_ws), "words do not spell the group"))

        # test 2, by the segment's own id
        for _v in _vns:
            for _s in L.d(_v, otype="segment"):
                _sw = L.d(_s, otype="word")
                _target = letters(F.segment.v(_s))
                _every = letters("".join(F.voc.v(_w) or "" for _w in _sw))
                if _every != _target:
                    _b2.append((*_addr, F.id.v(_s), len(_sw),
                                "the segment's words do not spell the segment"))

        # test 3, over the base stream, as test 3 counts it
        _built = []
        for _gid, _words in _by_id.items():
            if not group_is_apparatus(_words):
                _built.append(group_string(_words) or "")
        _nslots = sum(len(L.d(_v, otype="word")) for _v in _vns)
        if letters("".join(_built)) != letters(_line):
            _b3.append((*_addr, "", _nslots, "the word groups do not spell the line"))

        # test 4, over the base stream
        _segs = [_s for _v in _vns for _s in L.d(_v, otype="segment")
                 if not segment_is_apparatus(_s)]
        if letters("".join(F.segment.v(_s) or "" for _s in _segs)) != letters(_line):
            _b4.append((*_addr, "", _nslots, "the segments do not spell the line"))

        # test 5, over the base stream
        _every_word = [_w for _v in _vns for _w in L.d(_v, otype="word")]
        _ws = [_w for _w in _every_word if not word_is_apparatus(_w)]
        if "".join((F.voc.v(_w) or "") + (F.trailer.v(_w) or "")
                   for _w in _ws).strip() != _line:
            _b5.append((*_addr, "", _nslots, "the words do not spell the line exactly"))

        # the word tier's offsets over the base stream, by the word's own key. Two classes are declared rather than excluded, and the order of the
        # three branches is the order the classes were declared in, so that the 24 words which
        # are both an apparatus word and a zero realization are counted once and counted as
        # apparatus. An apparatus word carries no offset because the line holds no position for
        # it, which `baseline.sql` 17d asserts it must not; a zero realization carries none
        # because it has no letters to place, which is G3 and D8. What survives both is the
        # residue: a word the manuscript writes, in the line, that the dataset cannot locate.
        for _w in _every_word:
            if F.start_idx.v(_w) is None:
                if word_is_apparatus(_w):
                    _d_apparatus.append((*_addr, _wkey[_w], 1,
                                         "an annotation written beside the line "
                                         "carries no offset into it"))
                elif word_is_zero_realization(_w):
                    _d_zero.append((*_addr, _wkey[_w], 1,
                                    "the morpheme is not written, so there is "
                                    "no position in the line to carry"))
                else:
                    _bo.append((*_addr, _wkey[_w], 1,
                                "the word carries no offset into the line"))

    # test 10, which is counted over the text tier rather than over verse_nodes
    for _t in F.otype.s("text"):
        for _v in L.d(_t, otype="verse"):
            _chn = L.u(_v, otype="chapter")
            if not (F.verse.v(_v) is not None
                    and not (_chn and F.chapter.v(_chn[0]) in ("0", 0))):
                _b10.append((corpus_of(_t), F.text.v(_t),
                             F.book.v(L.u(_v, otype="book")[0]),
                             F.chapter.v(_chn[0]) if _chn else None, F.verse.v(_v),
                             "", len(L.d(_v, otype="word")),
                             "no verse number, or a chapter the source could not place"))

    # ---- write the worklist ----
    _COLS = ["test", "node_type", "corpus", "text", "book", "chapter", "verse",
             "unit_id", "n_slots", "detail"]
    with (EXCL_DIR / "baseline_exclusions.csv").open("w", newline="", encoding="utf8") as _fh:
        _wr = csv.writer(_fh)
        _wr.writerow(_COLS)
        for _name, (_nt, _rows) in _buckets.items():
            for _row in sorted(_rows, key=lambda _r: (_r[1], str(_r[2]), str(_r[3]),
                                                      str(_r[4]), str(_r[5]))):
                _wr.writerow([_name, _nt, *_row])

    # ---- write the declared classes, named with the same keys and the same columns ----
    with (EXCL_DIR / "baseline_declared.csv").open("w", newline="", encoding="utf8") as _fh:
        _wr = csv.writer(_fh)
        _wr.writerow(["declared_class", "node_type", "corpus", "text", "book", "chapter",
                      "verse", "unit_id", "n_slots", "detail"])
        for _name, (_nt, _rows) in _declared.items():
            for _row in sorted(_rows, key=lambda _r: (_r[1], str(_r[2]), str(_r[3]),
                                                      str(_r[4]), str(_r[5]))):
                _wr.writerow([_name, _nt, *_row])

    # ---- write the slot filter: one row per distinct word slot, with its buckets ----
    _slot_tests = defaultdict(set)
    _slot_where = {}
    for _name, (_nt, _rows) in _buckets.items():
        for _row in _rows:
            _c, _text, _bk, _ch, _vs, _uid, _n, _detail = _row
            if _nt == "word":
                _nodes = []
                _slot_tests[(_text, _uid)].add(_name)
                _slot_where[(_text, _uid)] = (_c, _text, _bk, _ch, _vs)
    for _name, (_nt, _rows) in _buckets.items():
        if _nt == "word":
            continue
        for _row in _rows:
            _c, _text, _bk, _ch, _vs, _uid, _n, _detail = _row
            _vns = verse_nodes.get((_text, _bk, _ch, _vs), ())
            if _nt == "verse":
                _targets = [_w for _v in _vns for _w in L.d(_v, otype="word")]
            else:
                _targets = [_w for _v in _vns
                            for _u in L.d(_v, otype=_nt) if F.id.v(_u) == _uid
                            for _w in L.d(_u, otype="word")]
            for _w in _targets:
                _key = (_text, _wkey[_w])
                _slot_tests[_key].add(_name)
                _slot_where[_key] = (_c, _text, _bk, _ch, _vs)

    with (EXCL_DIR / "baseline_excluded_slots.csv").open("w", newline="", encoding="utf8") as _fh:
        _wr = csv.writer(_fh)
        _wr.writerow(["corpus", "text", "book", "chapter", "verse", "word_key", "tests"])
        for _key in sorted(_slot_tests, key=lambda _k: (str(_k[0]), str(_k[1]))):
            _c, _text, _bk, _ch, _vs = _slot_where[_key]
            _wr.writerow([_c, _text, _bk, _ch, _vs, _key[1],
                          "; ".join(sorted(_slot_tests[_key]))])

    # ---- write the manifest ----
    _pop = {_n: _p for _n, (_p, _ok) in results.items()}
    _short = {_n: _p - _ok for _n, (_p, _ok) in results.items()}
    _manifest = {
        "measured_against": {
            "version": TF_VERSION,
            "xmlVersion": meta.get("xmlVersion"),
            "dateWritten": meta.get("dateWritten"),
        },
        "unit_key": {
            "word_group": "group, the identifier every word of the group carries",
            "segment": "id",
            "word": ("<book>.<chapter>.<verse>.<position> within the text, position counting the "
                     "words of the verse from 1; main.pipeline.release_map joins it to the "
                     "internal word_uid"),
            "verse": "the (text, book, chapter, verse) address",
        },
        "note": ("A unit absent from this register is validated by every test that examines it. "
                 "An empty bucket means the test passed completely, not that it was not run."),
        "declared_note": (
            "A declared class is a population a test does not validate because its claim does "
            "not apply, not because the unit might be wrong. Every unit is named in "
            "baseline_declared.csv, with the same keys and columns the buckets use. Declared "
            "units are deliberately absent from baseline_excluded_slots.csv, which is the filter "
            "a consumer applies to obtain only validated material: a declared unit is validated, "
            "by an assertion recorded in `reason`, so including it would make that filter "
            "over-exclude. The counts are kept so that the ground for a declaration stays "
            "visible and so that a declared population cannot grow unnoticed."),
        "buckets": [
            {
                "test": _name,
                "node_type": _nt,
                "excluded": len(_rows),
                "population": _pop.get(_name),
                "slots_covered": sum(_r[6] for _r in _rows),
                **({"floor": _FLOORS[_name][0], "floor_reason": _FLOORS[_name][1] or None}
                   if _name in _FLOORS else
                   {"floor": None, "floor_reason": "not asserted: D10(b), a reported diagnostic"}),
            }
            for _name, (_nt, _rows) in _buckets.items()
        ],
        "declared": [
            {
                "declared_class": _name,
                "node_type": _nt,
                "declared": len(_rows),
                "slots_covered": sum(_r[6] for _r in _rows),
                "reason": _DECLARED_REASONS[_name],
            }
            for _name, (_nt, _rows) in _declared.items()
        ],
        "excluded_slots": len(_slot_tests),
        "total_slots": sum(len(L.d(_v, otype="word")) for _vns in verse_nodes.values()
                           for _v in _vns),
    }
    (EXCL_DIR / "baseline_exclusions.json").write_text(
        json.dumps(_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf8")

    print(f"wrote {EXCL_DIR.relative_to(REPO_ROOT)}/")
    print(f"  {'bucket':<44} {'type':>11} {'excluded':>9} {'of':>9} {'slots':>9}")
    print("  " + "-" * 86)
    for _name, (_nt, _rows) in _buckets.items():
        print(f"  {_name:<44} {_nt:>11} {len(_rows):>9,} "
              f"{(_pop.get(_name) or 0):>9,} {sum(_r[6] for _r in _rows):>9,}")
    print("  " + "-" * 86)
    print(f"  {'distinct word slots implicated':<44} {'word':>11} "
          f"{len(_slot_tests):>9,} {_manifest['total_slots']:>9,} "
          f"{100.0 * len(_slot_tests) / _manifest['total_slots']:>8.2f}%")
    print()
    if _declared:
        print("  declared, and named in baseline_declared.csv rather than excluded:")
        for _name, (_nt, _rows) in _declared.items():
            print(f"  {_name[:70]:<70} {_nt:>11} {len(_rows):>9,}")
        print()

    # The word key has to name one word, or the slot filter merges two words into one row and a
    # consumer applying it excludes the wrong material.
    check("word keys naming more than one word",
          sum(1 for _u, _n in _wkeys_seen.items() if _u is not None and _n > 1), 0,
          "a word is keyed on its verse address and its position in the verse")

    # Every bucket must be exactly the shortfall its test reported, which is what keeps this register
    # honest: a predicate that drifts from the one above shows up here as a mismatch rather than as a
    # quietly different file.
    for _name, (_nt, _rows) in _buckets.items():
        if _name in _short:
            check(f"register agrees with {_name!r}", len(_rows), _short[_name],
                  "the register is generated from the same predicate the test counts with, so a "
                  "difference here means the two have drifted apart")

    # A declared class is held to the same standard as a bucket. The measurement that set the
    # declaration aside counted it, and this file names it unit by unit, so the two have to agree
    # or one of them is describing a different population. Without this check a declaration could
    # absorb a growing population silently, which is the one way declaring a class could do harm.
    for _name, _want in C.SHARED.get("declared_offsets", {}).items():
        _got = next((len(_rows) for _n, (_nt, _rows) in _declared.items()
                     if _n.startswith(_name)), None)
        check(f"register agrees with declared {_name!r}", _got, _want,
              "the declared class is named here unit by unit and counted by the measurement "
              "that set it aside, so a difference means the two have drifted apart")


    # G9: the floors. Equality, per D20.
    for _name, (_nt, _rows) in _buckets.items():
        if _name in _FLOORS:
            _floor, _why = _FLOORS[_name]
            check(f"bucket {_name!r} at its floor", len(_rows), _floor,
                  _why or "a bucket asserted at 0: any unit in it is a regression")


def test_the_exclusion_register_agrees_with_the_tests():
    _mark = len(C.violations)
    run_the_exclusion_register()
    C.assert_own(_mark, "the exclusion register")


# Collects the tests into one table. The population column states what was counted, which differs
# by test: groups for test 1, segments for test 2, verses for tests 3 through 6 and for test 10,
# words for tests 7 to 9 and for test 12, features for test 11, ordered verse pairs for test
# 14 and addresses for test 15. This is the summary to consult after the
# dataset is regenerated, because a change in any row reflects a change in the data or in the
# boundary of what the dataset publishes.
def report_summary():
    print(f"  {'test':<40} {'population':>12} {'pass':>12} {'%':>8}")
    print("  " + "-" * 76)
    for name, (n, ok) in results.items():
        print(f"  {name:<40} {n:>12,} {ok:>12,} {100.0 * ok / n:>8.2f}")


# The gate. Every check added above records its failures rather than raising, so that one run
# produces every figure; this is where the run is allowed to fail.
#
# The six original tests measure a corpus whose figures legitimately vary by manuscript, so they
# assert almost nothing and the table above is their report. The checks collected here are
# different in kind: each one states something that is either true of the published dataset or is
# a defect in it. A failure names the feature, what the dataset carries and what it should carry.
def gate():
    print(f"{len(violations)} failed check(s)\n")
    for _name, _got, _want, _note in violations:
        _g = f"{_got:,}" if isinstance(_got, int) else repr(_got)
        _wa = f"{_want:,}" if isinstance(_want, int) else repr(_want)
        print(f"  FAIL  {_name}\n          carries {_g}, expected {_wa}")
        if _note:
            print(f"          {_note}")

    return 1 if violations else 0
