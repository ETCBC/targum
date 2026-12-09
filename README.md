# The ETCBC Targum Corpus

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.23785216.svg)](https://doi.org/10.5281/zenodo.23785216) [![License: CC BY-NC 4.0](https://img.shields.io/badge/license-CC_BY--NC_4.0-red)](https://creativecommons.org/licenses/by-nc/4.0/deed.en) [![Onqelos: CC BY-SA 4.0](https://img.shields.io/badge/Onqelos-CC_BY--SA_4.0-lightgrey)](https://creativecommons.org/licenses/by-sa/4.0/deed.en)

This repository contains [Text-Fabric](https://annotation.github.io/text-fabric/tf/) representations of Jewish Aramaic
translations of the Hebrew Bible, known collectively as Targums or Targummim (sing. 'Targum'). The datasets contain
diplomatic transcriptions and their textual structure, following the conventions of other Text-Fabric datasets such as
the [BHSA](https://github.com/ETCBC/bhsa)
as maintained by the [Eep Talstra Centre for Bible and Computer](https://etcbc.nl/), as well as
the [Samaritan Pentateuch](https://github.com/DT-UCPH/sp) and [Peshitta](https://github.com/etcbc/syriac) as maintained
by the [CACCT project](https://github.com/CACCHT).

PostgreSQL and XML datasets are included as well, in addition to Extract-Transform-Load (ETL) pipelines to convert from
SQL to XML to Text-Fabric.

---

## Texts

The following Targummim are included:

* **Pseudo-Jonathan:** British Library Add. Ms. 27031 (Clarke, 1984)
* **Fragment Targums** (Klein, 1980):
    - **Fragment P:** Paris, ms. hebr. 110
    - **Fragment V:** Biblioteca Apostolica, Vatican, Ebr. 440
    - **Fragment N:** Nürnberg Stadtbibliothek, Solg. 2,2
* **Cairo Genizah Targum Fragments** (Klein, 1986): A, AA, B, BB, Br, C, CC, D, DD, E, EE, F, F2, FF, G, GG, H, HH, I,
  J, JJ, K, KK, LL, M, MM, NN, PP, Q, R, RR, S, T, U, W, X, Y, Z
* **Neofiti:** MS Neofiti, no. 1 ([Vatlib Digital View](https://digi.vatlib.it/view/MSS_Neofiti.1))
* **Onqelos:** the first printing of the Yemenite Taj, Jerusalem 1894-1901, as the Hebrew Wikisource edition of its
  Onkelos reports it, with that edition's apparatus ([Hebrew Wikisource](https://he.wikisource.org/wiki/תרגום_אונקלוס_%28תאג'%29))

Every text is published as a diplomatic text, which is what its manuscript shows. The scribes' own additions and
deletions are retained as first order data, in segments of type `addition` and `deletion`, and every addition and
deletion in these manuscripts has been verified against the manuscript as the scribe's own. Neofiti's short interlinear
readings and its long form marginalia are included in the verse they annotate rather than as a separate text. Readings
taken from other witnesses and an editor's alternative readings are not published, with two exceptions: in
Pseudo-Jonathan, the readings the transcription takes from the Venice print of 1591 are published as segments of type
`variant`, and in Targum Onqelos, the apparatus of the edition it is taken from is published the same way. Where the page is lost, a letter an editor has conjectured is written `.`, in a segment of type
`broken_text`, so that the text shows the extent of the loss and nothing of the conjecture.

Targum Onqelos is the first printing of the Taj letter for letter and point for point, shewa included, as the Hebrew
Wikisource edition reports it. That edition records, wherever its text departs from the first printing, the printing's
reading, and cites the readings of other witnesses under their own sigla. The words outside segments of type `variant` are the
first printing, in segments of type `unmarked_text`, or `marked_text` where a reading replaces more than one of them. The
edition's own reading where it corrects the printing, which comes first, and every other reading of its apparatus follow
directly after the printed words they replace, each in a segment of type `variant` of its own.
No siglum is printed. The text is adapted from that edition, by Hebrew Wikisource contributors, and is licensed CC BY-SA
4.0 accordingly. The adaptation takes the first printing's reading as the text and lays out the apparatus as variant
readings, removes the edition's comments and markup, reads the maqaf as a word boundary, transliterates the text,
divides its words where they align with an earlier transcription of the same Targum, and divides the Decalogue at the
verse numbering the other texts share. Every other text is licensed
CC BY-NC 4.0.

The datasets publish the text and its structure, and an English gloss on each word where one is assigned.

See the [quickstart](./programs/quickstart.ipynb) guide for more information, in particular Sections 7 and
8. [structural_features.ipynb](./programs/structural_features.ipynb) works through features which are unique to this
dataset, many of which exist to handle the interaction between words and segments in complex editorial states.

---

## Features

All text features are based on the ETCBC conventions. Feature naming adheres more closely to
the [ETCBC Syriac corpus](https://github.com/ETCBC/syriac) than the [BHSA](https://github.com/ETCBC/bhsa/) conventions
to support interoperability between Aramaic corpora.

Consonantal texts use Aramaic square script, and vocalization of Targummim uses the Tiberian vowel system.

Features are grouped below by node tier. Where a feature name is also a node type, the feature
is the identity of that node, so `verse` numbers a verse on a `verse` node and `book` names a book on a `book`
node.

### Node Hierarchy

- **`text`**: One manuscript witness, published as its diplomatic text
- **`book`**: A book of the Pentateuch within one text
- **`chapter`**: A chapter within one book
- **`verse`**: A line of text, typically (though not always) corresponding to a verse in a book or manuscript
- **`segment`**: Grouping of words based on position within discrete editorial blocks (e.g., variants, additions,
  deletions)
- **`word`**: Words (slots), the smallest units of the text: a unit of the written word where the word is divided,
  otherwise the written word

The surface word as the manuscript writes it, the word group, is not a node. Its words share a `group`, and its text is
their forms (`voc`, `cons`, `voc_utf8` or `cons_utf8`) joined without trailers. A word carries no identifier of its own: within one version its node number identifies it, and
across versions its verse address and its position among the words of the verse do.

### Section and Witness Features

- **`text`**: Name of an Aramaic text, often a manuscript
- **`manuscript`**: The manuscript that a text witnesses, carried by `text` nodes
- **`view`**: Which editorial and emendation filters the published text of a manuscript has had applied to it
- **`book`**: Name of a Biblical book
- **`chapter`**: Chapter of the book
- **`verse`**: Number of the verse within the chapter
- **`type`**: Editorial state of a `segment`, such as `unmarked_text` for the base text, `addition` and `deletion` for
  what the scribe added or cancelled, `interlinear` for an addition written between the lines, and `broken_text` for a
  lost part of the page

### Text Features

- **`line`**: Vocalized text of a verse in ETCBC transcription.
- **`line_utf8`**: Vocalized text of a verse in Aramaic square script
- **`segment`**: Vocalized text of a segment in ETCBC transcription
- **`segment_utf8`**: Vocalized text of a segment in Aramaic square script
- **`cons`**: Consonantal text of the word in ETCBC transcription
- **`cons_utf8`**: Consonantal text of the word in Aramaic square script
- **`voc`**: Vocalized text of the word in ETCBC transcription, with shewa as `:` and the hatafs as `:A`, `:E` and `:@`
  where the text writes them
- **`voc_utf8`**: Vocalized text of the word in Aramaic square script
- **`trailer`**: Content after a word, either a space or nothing

### Word Features

- **`gloss`**: English gloss of the word, where one is assigned
- **`language`**: `Hebrew` for a word inside a Hebrew quotation the transcription marks, otherwise `Aramaic`

A word feature is published only where it has a value on every word it can apply to, in every text. `gloss` is the one
exception, published although some words carry none.

### Edge Features

- **`parent`**: Edge between a node and its parent node. A `segment` points at its `verse`, and a `word` at its
  `segment`
- **`sibling`**: Edge between two sibling nodes of one parent, maintained by
  `segment` and `word` nodes.
- **`crossref`**: Parallel witnesses. An edge between two `verse` nodes that carry the same canonical
  `(book, chapter, verse)` address

### Structural Features

- **`rank`**: Ordinal position of a `segment` among its siblings within the line
- **`group`**: The identifier of the word group a word belongs to, on every word. A negative value marks a word group that
  is not divided. It identifies a word group within one version only
- **`part`**: Which part of a word this node is, counting from 1, where an editorial boundary divides one printed word
  in two. A word with `part` 1 and no further parts is whole
- **`start_idx`**: One-based character offset of the first character of a word or of a segment within the `line` of the
  verse that holds it. A segment's offsets are the minimum and the maximum of the offsets of its words, except for a
  reading transcribed on a line of its own.
- **`end_idx`**: One-based character offset of the last character, so that the slice from `start_idx - 1` to `end_idx`
  of `line` returns the word's own `voc` or the segment's own `segment`.

## Data Model

More details on the data model can be found in the forthcoming article:

> "Graph Datasets of the Jewish Aramaic Pentateuch"

For more information about Context Fabric, see:
> Kingham, Cody. "Carrying Text-Fabric Forward: Context-Fabric and the Scalable Corpus Ecosystem." January 2026.
