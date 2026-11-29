# The ETCBC Targum Corpus
[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24637153.svg)](https://doi.org/10.5281/zenodo.24637153) [![License: CC BY-NC 4.0](https://img.shields.io/badge/license-CC_BY--NC_4.0-red)](https://creativecommons.org/licenses/by-nc/4.0/deed.en)

This repository contains [Text-Fabric](https://annotation.github.io/text-fabric/tf/) representations of Jewish Aramaic
translations of the Hebrew Bible, known collectively as Targums or Targummim (sing. 'Targum'). The datasets contain
linguistic annotations in accordance with other Text-Fabric datasets such as the [BHSA](https://github.com/ETCBC/bhsa)
as maintained by the [Eep Talstra Centre for Bible and Computer](https://etcbc.nl/), as well as
the [Samaritan Pentateuch](https://github.com/DT-UCPH/sp) and [Peshitta](https://github.com/etcbc/syriac) as maintained
by the [CACCT project](https://github.com/CACCHT).

PostgreSQL and XML datasets are included as well, in addition to Extract-Transform-Load (ETL) pipelines to convert from
SQL to XML to Text-Fabric.

## Quickstart

This data is best processed using [Context-Fabric](https://github.com/Context-Fabric/context-fabric). The [Text-Fabric](https://github.com/annotation/text-fabric) API is used throughout; for those unfamiliar with the Text Fabric API, we recommend the [start](https://nbviewer.jupyter.org/github/etcbc/bhsa/blob/master/tutorial/start.ipynb) and [search](https://nbviewer.jupyter.org/github/etcbc/bhsa/blob/master/tutorial/search.ipynb) tutorials, both of which use the BHSA database of the Hebrew Bible.

The easiest way to start querying the Targum data is via Jupyter notebook. [quickstart.ipynb](programs/quickstart.ipynb) provides a step-by-step entry point to evaluating the corpora in a typical research workflow.


---

## Texts

The following Targummim are included:

* **Pseudo-Jonathan:** British Library Add. Ms. 27031 (Clark, 1984)
* **Fragment Targums** (Klein, 1980):
    - **Fragment P:** Paris, ms. hebr. 110
    - **Fragment V:** Biblioteca Apostolica, Vatican, Ebr. 440
    - **Fragment N:** Nürnberg Stadtbibliothek, Solg. 2,2
* **Cairo Genizah Targum Fragments** (Klein, 1992): A, AA, B, BB, Br, C, CC, D, DD, E, EE, F, F2, FF, G, GG, H, HH, I,
  J, JJ, K, KK, LL, M, MM, NN, PP, Q, R, RR, S, T, U, W, X, Y, Z
* **Neofiti:** MS Neofiti, no. 1 ([Vatlib Digital View](https://digi.vatlib.it/view/MSS_Neofiti.1))
* **Onqelos:** Bar Ilan text, based off of mss from Sperber 1959)

The texts of Pseudo-Jonathan, Fragment Targums, and Cairo Genizah Fragments include a small number of variant readings. 
The texts of Neofiti and Onqelos contains thousands of variant readings and emendations. To retain this scribal and editorial layer as first order data, all texts are provided as 'full text' views which includes the base text alongside those short variant readings inserted in the manuscript interlinearly and in marginalia. Long form marginalia are included as well. 

See the [quickstart](./programs/quickstart.ipynb) guide for more information on modeling editorial emendations as data, in particular Sections 7 and
8. [structural_features.ipynb](./programs/structural_features.ipynb) works through features which are unique to this
dataset, many of which exist to handle the interaction between words and segments in complex editorial states.


## Features

All text features are based on the ETCBC conventions. Feature naming adheres more closely to
the [ETCBC Syriac corpus](https://github.com/ETCBC/syriac) than the [BHSA](https://github.com/ETCBC/bhsa/) conventions
to support interoperability between Aramaic corpora.

Consonantal texts use Aramaic square script, and vocalization of Targummim uses the Tiberian vowel system.


### Node Hierarchy

- **`text`**: One manuscript witness, published as its full text
- **`book`**: A book of the Pentateuch within one text
- **`chapter`**: A chapter within one book
- **`verse`**: A line of text, typically (though not always) corresponding to a verse in a book or manuscript
- **`segment`**: Grouping of words and word groups based on position within discrete editorial or emendation blocks (
  e.g., variants)
- **`word_group`**: Space-delimited units of characters, including immediately ensuing variants; contains at least one
  word
- **`word`**: Words (slots), the smallest semantic elements, carrying number, gender, part of speech and the rest of the
  morphology

An additional node type is `lexeme`, which is a dictionary headword with lexical data. This tier exists because a
lexeme's slots are distributed across
the whole corpus and many witnesses share them, so a dedicated tier removes significant duplication and provide a more
efficient method for evaluating lexical data

### Section and Witness Features

- **`text`**: Name of an Aramaic text, often a manuscript
- **`manuscript`**: The manuscript that a text witnesses, carried by `text` nodes
- **`view`**: Which editorial and emendation filters the published text of a manuscript has had applied to it
- **`book`**: Name of a Biblical book
- **`chapter`**: Chapter of the book
- **`verse`**: Number of the verse within the chapter
- **`type`**: Editorial state of a `segment`, such as `unmarked_text` for the base text or `editorial_deletion` for text
  marked for deletion

### Text Features

- **`line`**: Vocalized text of a verse in ETCBC transcription.
- **`line_utf8`**: Vocalized text of a verse in Aramaic square script
- **`segment`**: Vocalized text of a segment in ETCBC transcription
- **`segment_utf8`**: Vocalized text of a segment in Aramaic square script
- **`g_cons`**: Consonantal text of a word group in ETCBC transcription
- **`g_cons_utf8`**: Consonantal text of a word group in Aramaic square script
- **`g_voc`**: Vocalized text of a word group in ETCBC transcription
- **`g_voc_utf8`**: Vocalized text of a word group in Aramaic square script
- **`cons`**: Consonantal text of the realized word in ETCBC transcription
- **`cons_utf8`**: Consonantal text of the realized word in Aramaic square script
- **`voc`**: Vocalized text of the realized word in ETCBC transcription
- **`voc_utf8`**: Vocalized text of the realized word in Aramaic square script
- **`trailer`**: Content after a word, either a space or nothing

### Lexical Features

- **`lex`**: Disambiguated lexeme in consonantal ETCBC transcription, on `word` and `lexeme` nodes. If the lexeme is a
  verb, a [ is added, if it is a noun, a / is added. If there are more than one lexemes with the same consonants, they
  are disambiguated by adding zero or more = s to the values.
- **`lex_utf8`**: Lexeme in Aramaic square script. This feature groups homographs together exactly as `lex0` does
- **`lex0`**: `lex` with the disambiguation material removed, so that two homographs of one part of speech share a value
- **`gloss`**: English gloss
- **`definition`**: Extended translation or dictionary definition
- **`root`**: Root, typically of a verb
- **`freq_lex`**: How many words of the corpus have this lexeme (on `lexeme` nodes)
- **`rank_lex`**: Position of the lexeme in the frequency list of the corpus, 1 being the most frequent (on `lexeme`
  nodes)

### Morphological Features

- **`sp`**: Part of speech
- **`vs`**: Verbal stem / binyan
- **`st`**: Nominal state, either absolute, construct or emphatic, and `absolute or construct` where the two are not
  distinguished (partial)
- **`nu`**: Number (nominal only, partial)
- **`gn`**: Gender (nominal only, partial)
- **`description`**: Grammatical class of a word, pairing its broad category with its inflection for each of use, as in
  `noun, singular emphatic` or `verbal, peal`

### Edge Features

- **`parent`**: Edge between a node and its parent node. A `segment` points at its `verse` and a `word_group` at its
  `segment`, while a `word` points at its `lexeme`, or at its `word_group` if no lexeme exists
- **`sibling`**: Edge between two sibling nodes of one parent, maintained by
  `segment` and `word` nodes.
- **`crossref`**: Parallel witnesses. An edge between two `verse` nodes that carry the same canonical
  `(book, chapter, verse)` address

### Other Features
- **`id`**: Node ID, identifier carried over from the relational representation
- **`rank`**: Ordinal position of a node among its siblings, counting from the start of the enclosing node, within the
  line. Word groups competing for one position of the line share a rank, as do the pieces of a printed word that an
  editorial boundary divides
- **`reading`**: Which reading of a word group this is, `0` being the reading the edition prints and `1` upwards the
  alternatives recorded against it
- **`part`**: Which part of a word this node is, counting from 1, where an editorial boundary divides one printed word
  in two. A word with `part` 1 and no further parts is whole
- **`realization`**: Whether the orthography writes this morpheme at all. `written` is the ordinary case, and `zero` is
  a decomposed morpheme that isn't spelled out fully.
- **`source`**: Provenance of a word. `word` when a morphological analysis exists for a word, `word_group` where the
  word group has a surface form without analysis, and `none` for a word that has not been analysed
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
