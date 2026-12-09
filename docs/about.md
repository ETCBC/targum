# The ETCBC Targum Corpus

Five Aramaic Targum corpora, published as diplomatic transcriptions in Text-Fabric.

| | |
|---|---|
| word slots | 497,127 |
| verses | 20,262 |
| manuscripts | 46 |
| canonical `(book, chapter, verse)` addresses | 5,855 |
| features | 30 over 6 node types |

## The corpora

| corpus | what it is |
|---|---|
| `onqelos` | Targum Onqelos, the standard Babylonian Targum: the first printing of the Yemenite Taj (Jerusalem, 1894-1901) as the Hebrew Wikisource edition reports it, with that edition's apparatus |
| `neofiti_full` | Codex Neofiti 1, with the readings in its own margins |
| `pseudo_jonathan` | Targum Pseudo-Jonathan, after Clarke et al. 1984 |
| `fragment_targum_*` | the Fragment Targums, 4 recensions, after Klein 1980 |
| `cairo_genizah_targum_fragment_*` | 39 Cairo Genizah fragments, after Klein 1986 |

**Every corpus here is a distinct manuscript**, so the five of them are five witnesses and
`crossref` labels every edge `witness`. Codex Neofiti 1 used to be published twice, as
`neofiti_full` and as a base-reading-only `neofiti_base`, and the `crossref` edge carried a second
label, `view`, for the pairs that were one manuscript under two editorial filters. `neofiti_base`
has been withdrawn, so `view` has no pairs left. A third label, `same_witness`, is reserved for
one manuscript holding more than one verse record at a single address, which nothing in the corpus
does.

## The text

Every witness is published as a **diplomatic text**: what its manuscript shows, including the
scribe's additions, deletions and marginal readings, published as segments of type `addition` and
`deletion`. Readings taken from other witnesses are not published, except in Pseudo-Jonathan and
Targum Onqelos, and letters conjectured over a lost part of the page are written `.`, one per
letter. Targum Onqelos is the first printing of the Yemenite Taj, letter for letter and point for
point, as the Hebrew Wikisource edition reports it, with that edition's corrections and the other
witnesses it cites published beside it as readings of type `variant`.

The release publishes the text and its structure, and an English gloss on most words. Earlier
versions remain available under their own tags and DOIs.

## Start here

* **[The features](transcription.md)**, all 30 of them, each with its measured coverage,
  and the withdrawn features with what replaces them.
* `T.nodeFromSection(('Genesis', 1, 1))` resolves, because the three section levels are `book`,
  `chapter` and `verse`. The manuscript is reached through `structureTypes`, which carries
  `text -> book -> chapter -> verse`.
* A section address is shared between witnesses, with 5,853 of 5,855 addresses carried
  by more than one manuscript, so resolving a section answers with one witness's verse. Use the
  `crossref` edge or the structure to establish which.

## What this is not

**There is no syntactic tier**, and that is a stated non-goal. Phrases, clauses and sentences would
be new scholarly annotation of 497,127 words rather than transcription.

## Provenance and licences

PostgreSQL is the source of truth, and the XML and Text-Fabric representations are regenerated
from it. The transcriptions of the four other corpora are derived from the electronic texts of the
Comprehensive Aramaic Lexicon and are licensed CC BY-NC 4.0. Targum Onqelos is adapted from Hebrew
Wikisource, `תרגום אונקלוס (תאג')`, by its contributors, and is licensed CC BY-SA 4.0: its
alternative readings and markup are removed, the maqaf is read as a word boundary, the text is
transliterated, its words are divided where they align with an earlier transcription, and its
Decalogue is divided at the common verse numbering.
