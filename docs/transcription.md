# The ETCBC Targum Corpus features

30 features over 6 node types, 497,127 word slots, 20,262 verses and
46 manuscripts.

Generated from the feature declaration in `config/xml.yml` and from the database. Every coverage
figure below is measured, at the feature's own tier, over the five publication tables.

> **This release publishes the text and its structure.** Every word carries its transcription in
> four forms, its offsets in the line where it is part of the line, and its place in the surface
> word it belongs to. Most words also carry an English gloss.

## The node types

`text` -> `book` -> `chapter` -> `verse` -> `segment` -> `word`

Every node type is contained in the text tree: a word belongs to one segment, a segment to one
verse, and so on up to the manuscript.

## Sections and structure

There are three section levels, `book`, `chapter` and `verse`, so
`T.nodeFromSection(('Genesis', 1, 1))` resolves, which is what every tool written against a
comparable corpus opens with.

A section address is **not unique across witnesses**. Of 5,855 distinct
`(book, chapter, verse)` addresses, 5,853 are carried by more than one **manuscript**, by up
to 12 of them, because `book` names the biblical book rather than the manuscript.
That is deliberate, because a corpus of parallel witnesses cannot have the manuscript at its first
section level and also be comparable with anything else. The witness is reached two other ways.
`structureTypes` carries the full `text -> book -> chapter -> verse` path and is subject to no
three-level limit, and the **`crossref` edge** names every parallel explicitly, so that
`E.crossref.f(verse)` returns every other reading of that verse, labelled `witness`, `view` or
`same_witness`.

## The text formats

| format | renders |
|---|---|
| `text-orig-full` | `voc_utf8` and `trailer`, Aramaic square script, vocalised |
| `text-cons` | `cons_utf8` and `trailer`, square script, consonantal |
| `text-trans-full` | `voc` and `trailer`, ETCBC transliteration, vocalised |
| `text-trans-cons` | `cons` and `trailer`, ETCBC transliteration, consonantal |

**`text-orig-full` and `text-cons` are the same string outside the Cairo Genizah and Targum
Onqelos.** The Genizah fragments carry their own pointing. Targum Onqelos is the first printing of
the Yemenite Taj (Jerusalem, 1894-1901) as the Hebrew Wikisource edition reports it, and carries
every point of that edition, shewa and the hatafs included. The
other witnesses are unpointed, so the two square-script formats differ only where there is pointing
to differ about. The two transliterated formats are always available, because the ETCBC pair is
derived.

**The text is diplomatic.** Each witness is given as its manuscript shows it, with the scribe's
additions, deletions and marginal readings. The manuscripts have been checked and every addition
and every deletion in them is the scribe's, so the segment types are `addition` and `deletion`,
with `interlinear` for an addition written between the lines. Readings taken from other witnesses
and editors' alternative readings are not published, and neither is an addition the transcription
takes from another witness. There are two exceptions. Pseudo-Jonathan's additions taken from the
Venice print of 1591 are published as readings beside the text, in segments of type `variant`, and
so is the apparatus of the edition Targum Onqelos is taken from, described below. No siglum is
printed. Letters conjectured over a lost part of the page are not published either: each
is written `.`, in a segment of type `broken_text`, so that the text shows the extent of the loss
and nothing of the conjecture.

**Targum Onqelos is the first printing of the Taj, with the edition's apparatus beside it.** The
Hebrew Wikisource edition records, at each place where its text departs from the first printing,
the printing's reading, and cites the readings of other witnesses under their own sigla. The words
outside segments of type `variant` are the first printing: at each such place the reading the edition gives for the
printing, and elsewhere the edition's text, which follows the printing. They are in segments of
type `unmarked_text`, or `marked_text` where a reading replaces more than one of them. Every other
reading the apparatus gives is published directly after the printed words it replaces, in a segment
of type `variant` of its own; where the edition corrects the printing, its own reading comes first. That is 1,362 readings. A reading
that adds words the printing lacks, or lacks words it has, is given with the printed word before
it. The edition's comments on its readings and its markup are removed and the maqaf is read as a
word boundary; no letter or point is changed. The Decalogue, which the Taj divides by its
accentuation into fewer verses than the other witnesses, is divided at the verse numbering they
share, so that each address names the same verse in every witness.

**A word is a unit of the written word where the word is divided, and the written word
otherwise.** The surface word is carried on its words: `group` on every word. The words of one surface word are
those that share a `group`, and the surface word's form is their forms joined without trailers. In Targum
Onqelos a written word is divided where it aligns with the transcription the division was made
on, which holds for 99.1% of its printed words; the rest are published whole, with a
negative `group` and no gloss. A variant reading is divided as the printed words it replaces where
the two differ only in pointing or in a mater lectionis.

## The features

| feature | node | coverage | filled | of |
|---|---|---|---|---|
| [`part`](#part) | `word` | 100.0% | 497,127 | 497,127 |
| [`trailer`](#trailer) | `word` | 100.0% | 497,127 | 497,127 |
| [`start_idx`](#start-idx) | `word` | 97.9% | 486,620 | 497,127 |
| [`end_idx`](#end-idx) | `word` | 97.9% | 486,620 | 497,127 |
| [`cons`](#cons) | `word` | 100.0% | 497,127 | 497,127 |
| [`voc`](#voc) | `word` | 100.0% | 497,127 | 497,127 |
| [`cons_utf8`](#cons-utf8) | `word` | 100.0% | 497,127 | 497,127 |
| [`voc_utf8`](#voc-utf8) | `word` | 100.0% | 497,127 | 497,127 |
| [`gloss`](#gloss) | `word` | 91.9% | 456,924 | 497,127 |
| [`language`](#language) | `word` | 100.0% | 497,127 | 497,127 |
| [`group`](#group) | `word` | 100.0% | 497,127 | 497,127 |
| [`id`](#id) | `segment` | 100.0% | 57,121 | 57,121 |
| [`start_idx`](#start-idx) | `segment` | 100.0% | 57,121 | 57,121 |
| [`end_idx`](#end-idx) | `segment` | 100.0% | 57,121 | 57,121 |
| [`type`](#type) | `segment` | 100.0% | 57,121 | 57,121 |
| [`rank`](#rank) | `segment` | 100.0% | 57,121 | 57,121 |
| [`segment`](#segment) | `segment` | 100.0% | 57,121 | 57,121 |
| [`segment_utf8`](#segment-utf8) | `segment` | 100.0% | 57,121 | 57,121 |
| [`verse`](#verse) | `verse` | 100.0% | 20,262 | 20,262 |
| [`line`](#line) | `verse` | 100.0% | 20,262 | 20,262 |
| [`line_utf8`](#line-utf8) | `verse` | 100.0% | 20,262 | 20,262 |
| [`chapter`](#chapter) | `chapter` | 100.0% | 1,020 | 1,020 |
| [`book`](#book) | `book` | 100.0% | 80 | 80 |
| [`id`](#id) | `book` | 100.0% | 80 | 80 |
| [`text`](#text) | `text` | 100.0% | 46 | 46 |
| [`manuscript`](#manuscript) | `text` | 100.0% | 46 | 46 |
| [`view`](#view) | `text` | 100.0% | 46 | 46 |

## Feature by feature

### `part`

*on `word` nodes, 100.0%, 497,127 of 497,127* *(stored as an integer, so it sorts numerically)*

Which part of a surface word this node is, counting from 1, where a segment boundary divides one printed word in two

### `trailer`

*on `word` nodes, 100.0%, 497,127 of 497,127*

Content after a word (empty space or None)

### `start_idx`

*on `word` nodes, 97.9%, 486,620 of 497,127* *(stored as an integer, so it sorts numerically)*

one-based character offset of the first character of a word or of a segment within `line`

### `end_idx`

*on `word` nodes, 97.9%, 486,620 of 497,127* *(stored as an integer, so it sorts numerically)*

one-based character offset of the last character of a word or of a segment within `line`

### `cons`

*on `word` nodes, 100.0%, 497,127 of 497,127*

Consonantal text of a word in ETCBC transcription, including matres lectionis

### `voc`

*on `word` nodes, 100.0%, 497,127 of 497,127*

Vocalized text of a word in ETCBC transcription.

### `cons_utf8`

*on `word` nodes, 100.0%, 497,127 of 497,127*

Consonantal text of a word in Aramaic square script, including matres lectionis

### `voc_utf8`

*on `word` nodes, 100.0%, 497,127 of 497,127*

Vocalized text of a word in Aramaic square script

### `gloss`

*on `word` nodes, 91.9%, 456,924 of 497,127*

English gloss of the word

### `language`

*on `word` nodes, 100.0%, 497,127 of 497,127*

Aramaic or Hebrew

### `group`

*on `word` nodes, 100.0%, 497,127 of 497,127* *(stored as an integer, so it sorts numerically)*

Identifier of the word group (the surface word as the manuscript writes it)

### `id`

*on `segment` nodes, 100.0%, 57,121 of 57,121* *(stored as an integer, so it sorts numerically)*

primary key generated by text fabric

### `start_idx`

*on `segment` nodes, 100.0%, 57,121 of 57,121* *(stored as an integer, so it sorts numerically)*

one-based character offset of the first character of a word or of a segment within `line`

### `end_idx`

*on `segment` nodes, 100.0%, 57,121 of 57,121* *(stored as an integer, so it sorts numerically)*

one-based character offset of the last character of a word or of a segment within `line`

### `type`

*on `segment` nodes, 100.0%, 57,121 of 57,121*

type of the node (e.g., unmarked_text for segment, diplomatic for view)

### `rank`

*on `segment` nodes, 100.0%, 57,121 of 57,121* *(stored as an integer, so it sorts numerically)*

ordinal position of the node among its siblings, counting from the start of the enclosing node, within the line

### `segment`

*on `segment` nodes, 100.0%, 57,121 of 57,121*

Grouping of words based on position within discrete editorial or emendation blocks (e.g., variants, additions, deletions)

### `segment_utf8`

*on `segment` nodes, 100.0%, 57,121 of 57,121*

Vocalized text of a segment in Aramaic square script

### `verse`

*on `verse` nodes, 100.0%, 20,262 of 20,262* *(stored as an integer, so it sorts numerically)*

A line of text, typically corresponding to a verse of a chapter in a book or manuscript

### `line`

*on `verse` nodes, 100.0%, 20,262 of 20,262*

Vocalized text of a verse in ETCBC transcription. The words of a marginal reading or of a note between the lines are not included

### `line_utf8`

*on `verse` nodes, 100.0%, 20,262 of 20,262*

Vocalized text of a verse in Aramaic square script

### `chapter`

*on `chapter` nodes, 100.0%, 1,020 of 1,020* *(stored as an integer, so it sorts numerically)*

Chapter of the book

### `book`

*on `book` nodes, 100.0%, 80 of 80*

Name of book, often biblical

### `id`

*on `book` nodes, 100.0%, 80 of 80* *(stored as an integer, so it sorts numerically)*

primary key generated by text fabric

### `text`

*on `text` nodes, 100.0%, 46 of 46*

Name of an Aramaic text, often a manuscript

### `manuscript`

*on `text` nodes, 100.0%, 46 of 46*

The manuscript that a text witnesses, carried by `text` nodes.

### `view`

*on `text` nodes, 100.0%, 46 of 46*

Grouping of segments based on editorial and emendation filters present in the text. Default is 'diplomatic'

## Coverage

`gloss` is the one feature above that is not on every node it can apply to. It is published where
a gloss is assigned, which is most of the words but not all, and in Targum Onqelos only on the
words its division reaches. Every other word feature has a value on every word it applies to. The
offsets are absent where a word is not part of the line: a marginal reading or a note between the
lines, which the line does not carry.

## The withdrawn features

Features that earlier versions carried and this one does not. Each is listed with what to read
instead, because a consumer who finds one missing would otherwise read it as data loss.

| feature | tier | why, and what replaces it |
|---|---|---|
| `id` | `word` | The primary key of the unit in the relational source. Withdrawn because those identifiers collide almost completely across the three underlying table families, so a consumer joining on one without also knowing its family read an unrelated row silently, and in plausible Aramaic. A word is the slot, so within one version its node number identifies it; to cite one across versions, give its verse address and its position among the words of the verse. |
| `uid` | `word` | An identifier of the word made from internal keys of the relational source. Withdrawn because it added nothing a consumer needs: within one version the slot's node number identifies a word, and across versions the verse address and the word's position do. |
| `g_rank`, `g_reading` | `word` | The position of the word's surface word in the line, and which of the readings competing for that position it is. Withdrawn because the order of the words and the segment `type` carry both: a reading is in a segment of type `variant`, and follows the words it replaces, which are in a segment of type `marked_text` where there is more than one of them. |
| `g_id` | `word` | Renamed. Read `group`, which carries the same value. |
| `uid` | `verse` | The verse key of the relational source, with the same family scoping problem. Read the canonical address instead, since `(book, chapter, verse)` is a section path and `T.nodeFromSection(('Genesis', 1, 1))` resolves. |
| `text` on `word` | `word` | A byte-for-byte copy of the word's own `cons_utf8`, published under a name that the text node also used, so one feature held both word values and manuscript names while `text` was a structure feature besides. Measured, no value differed from `cons_utf8`. Read `cons_utf8`. |
| `piece`, `pieces` | `word` | Ordinals of the internal segmentation model, numbering the whitespace-delimited parts of one unit filed as several orthographic words. Withdrawn because they describe the model rather than the text. Read `part`, which numbers the editorial division of a word. |
| `variant` | `word_group` | A description of the witness a reading comes from. Withdrawn because all but a handful of the readings that carried a value held one repeated legend sentence, which also named an internal file reference that a consumer cannot resolve. Read the segment `type`, which states the editorial state of the reading, and the order of the segments, which orders the candidates. |
| `g_voc`, `g_cons`, `g_voc_utf8`, `g_cons_utf8` | `word` | The strings of the surface word, formerly on its first word. Join `voc`, `cons`, `voc_utf8` or `cons_utf8` over the words that share a `group`, without their trailers (`T.text` would put the spaces of the line back). The join differs from the withdrawn string only in a few groups, by a space inside the surface word, a lost-letter dot, or the final or medial shape of a letter. |
| the `word_group` node, with its `id`, `rank` and `reading` | `word_group` | The surface word as the manuscript writes it. Removed as a node in v0.2.0; nothing it carried was lost. The words of one surface word are the words that share a `group`. |

## What is recorded but is not a feature

**The witness a reading comes from.** Readings taken from other witnesses are not published, so
every published reading is its own manuscript's. 7,874 of them are readings the manuscript
carries in its margin, in segments of type `marginal`. The sigla and their descriptions are not
published. The editorial state of a reading is published, as the segment `type` and the
order of the segments.

## The absent syntactic tier, as a non-goal

This corpus has **no phrase, clause or sentence tier**, and will not acquire one in this release.
That is a stated non-goal rather than an omission. A consumer trained on the BHSA, where phrase,
clause and sentence are node types and `function`, `rela` and `typ` are features, will find none of
them here, and should read the absence as this dataset declining to invent them.
