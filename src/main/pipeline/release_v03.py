import argparse
import collections
from typing import Dict, List, Tuple

from main.loaders.db import db
from main.loaders.sql_to_xml import TF_ORDER_BY
from main.pipeline import onqelos_taj as ot

TEXTS = ("cairo_genizah", "frag_targ", "neofiti_full", "onqelos", "psj")
SOURCE_SUFFIX = "_tf_v02"
SUFFIX = "_tf_v03"

COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("word_part", "integer"),
    ("word_trailer", "text"),
    ("word_start_idx", "integer"),
    ("word_end_idx", "integer"),
    ("word_uid", "text"),
    ("word_cons", "text"),
    ("word_voc", "text"),
    ("word_cons_utf8", "text"),
    ("word_voc_utf8", "text"),
    ("word_gloss", "text"),
    ("word_language", "text"),
    ("word_g_voc", "text"),
    ("word_g_cons", "text"),
    ("word_g_voc_utf8", "text"),
    ("word_g_cons_utf8", "text"),
    ("word_g_id", "integer"),
    ("word_g_rank", "integer"),
    ("word_g_reading", "integer"),
    ("segment_id", "integer"),
    ("segment_start_idx", "integer"),
    ("segment_end_idx", "integer"),
    ("segment_type", "text"),
    ("segment_rank", "bigint"),
    ("segment_segment", "text"),
    ("segment_segment_utf8", "text"),
    ("verse_verse", "integer"),
    ("verse_line", "text"),
    ("verse_line_utf8", "text"),
    ("chapter_chapter", "integer"),
    ("book_book", "text"),
    ("book_id", "integer"),
    ("text_text", "text"),
    ("text_manuscript", "text"),
    ("text_view", "text"),
    ("verse_sort", "bigint"),
    ("verse_uid", "integer"),
    ("word_group_rank", "integer"),
    ("word_group_reading", "smallint"),
    ("word_rank", "integer"),
    ("word_id", "integer"),
    ("word_piece", "smallint"),
)
NAMES = [c for c, _ in COLUMNS]
G_STRINGS = ("word_g_voc", "word_g_cons", "word_g_voc_utf8", "word_g_cons_utf8")

TAJ_ID_BASE = 70_000_000


def read(text: str) -> List[dict]:
    with db.get_cursor() as cur:
        cur.execute(f"SELECT * FROM {text}{SOURCE_SUFFIX} {TF_ORDER_BY}")
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]


def without_zero_realizations(
    rows: List[dict],
) -> Tuple[List[dict], collections.Counter]:
    stats = collections.Counter()
    by_verse: Dict[int, List[dict]] = collections.defaultdict(list)
    order: List[int] = []
    for r in rows:
        if r["verse_uid"] not in by_verse:
            order.append(r["verse_uid"])
        by_verse[r["verse_uid"]].append(r)
    out: List[dict] = []
    for uid in order:
        verse = [dict(r) for r in by_verse[uid]]
        keep = [r["word_realization"] != "zero" for r in verse]
        for i, r in enumerate(verse):
            if keep[i]:
                continue
            stats["zero_dropped"] += 1
            group = (r["word_g_rank"], r["word_g_reading"])
            if r.get("word_trailer"):
                prev = next((k for k in range(i - 1, -1, -1) if keep[k]), None)
                if prev is None:
                    raise RuntimeError(
                        f"verse {uid} opens with an unwritten word that has a trailer"
                    )
                verse[prev]["word_trailer"] = (
                    verse[prev].get("word_trailer") or ""
                ) + r["word_trailer"]
                stats["trailer_moved"] += 1
            if r.get("word_g_voc") is not None or r.get("word_g_cons") is not None:
                nxt = next(
                    (
                        k
                        for k in range(len(verse))
                        if keep[k]
                        and (verse[k]["word_g_rank"], verse[k]["word_g_reading"])
                        == group
                    ),
                    None,
                )
                if nxt is not None:
                    for c in G_STRINGS:
                        verse[nxt][c] = r.get(c)
                    stats["group_strings_moved"] += 1
                else:
                    stats["group_dropped"] += 1
        kept = [r for r, k in zip(verse, keep) if k]
        ranks = sorted({r["word_g_rank"] for r in kept if r["word_g_rank"] is not None})
        if ranks and ranks != list(range(ranks[0], ranks[0] + len(ranks))):
            dense = {g: i for i, g in enumerate(ranks)}
            for r in kept:
                if r["word_g_rank"] is not None:
                    r["word_g_rank"] = dense[r["word_g_rank"]]
            stats["verses_reranked"] += 1
        out.extend(kept)
    return out, stats


def onqelos(cohen: List[dict]) -> Tuple[List[dict], collections.Counter]:
    groups: Dict[Tuple[int, int], Dict[int, List[ot.Group]]] = collections.defaultdict(
        lambda: collections.defaultdict(list)
    )
    address: Dict[Tuple[int, int, int], dict] = {}
    last = None
    for r in cohen:
        key3 = (r["book_id"], r["chapter_chapter"], r["verse_verse"])
        address.setdefault(key3, r)
        if r["word_g_reading"] != 0:
            continue
        key = key3 + (r["word_g_rank"],)
        if key != last:
            groups[key3[:2]][key3[2]].append(ot.Group(key3[2], []))
            last = key
        groups[key3[:2]][key3[2]][-1].morphs.append(
            ot.Morph(r["word_cons"] or "", r["word_gloss"], r["word_language"])
        )

    stats = collections.Counter()
    by_chapter: Dict[Tuple[int, int], Dict[int, ot.SourceVerse]] = (
        collections.defaultdict(dict)
    )
    for (b, c, v), sv in ot.taj_verses(stats=stats).items():
        by_chapter[(b, c)][v] = sv
    stats = collections.Counter({f"apparatus_{k}": n for k, n in stats.items()})

    rows: List[dict] = []
    n_segment = n_group = 0
    for b, c in sorted(by_chapter):
        verses, st = ot.build_chapter(b, c, by_chapter[(b, c)], groups.get((b, c), {}))
        stats.update(st)
        for tv in verses:
            src = address.get((b, c, tv.verse))
            if src is None:
                raise RuntimeError(f"no canonical verse for Onqelos {b} {c}:{tv.verse}")
            stats["verses"] += 1
            marked = {
                i for p in tv.places if p.hi > p.lo for i in range(p.lo, p.hi + 1)
            }
            after: Dict[int, List[Tuple[ot.TajPlace, int]]] = collections.defaultdict(
                list
            )
            for p in tv.places:
                for n in range(len(p.readings)):
                    after[p.hi].append((p, n))
            tokens = []
            for i, (pieces, segmented) in enumerate(zip(tv.words, tv.segmented)):
                kind = "marked_text" if i in marked else "unmarked_text"
                tokens.append(((kind,), kind, i, 0, 0, pieces, segmented))
                for g_reading, (p, n) in enumerate(after.get(i, []), start=1):
                    for k, (pcs, seg) in enumerate(zip(p.readings[n], p.segmented[n])):
                        tokens.append(
                            (
                                ("variant", i, g_reading),
                                "variant",
                                i,
                                g_reading,
                                k,
                                pcs,
                                seg,
                            )
                        )
                    stats["variant_readings"] += 1
                    stats["variant_readings_wikisource"] += (
                        n == 0 and p.wikisource_differs
                    )
            word_forms = [
                ot.forms([u for pc in t[5] for u in pc.units]) for t in tokens
            ]
            line = " ".join(f.voc for f in word_forms)
            line_utf8 = " ".join(f.voc_utf8 for f in word_forms)

            verse_rows = []
            at = 1
            seg_key = None
            for t_i, (
                (key, kind, g_rank, g_reading, k_word, pieces, segmented),
                wf,
            ) in enumerate(zip(tokens, word_forms)):
                if key != seg_key or kind == "variant" and k_word == 0:
                    n_segment += 1
                    seg_key = key
                n_group += 1
                g_id = (TAJ_ID_BASE + n_group) * (1 if segmented else -1)
                rank_base = sum(
                    len(t[5])
                    for t in tokens[:t_i]
                    if t[2] == g_rank and t[3] == g_reading
                )
                for k, piece in enumerate(pieces):
                    pf = ot.forms(piece.units)
                    last_piece = k == len(pieces) - 1
                    last_word = t_i == len(tokens) - 1
                    first = k == 0
                    verse_rows.append(
                        {
                            "word_part": 1,
                            "word_trailer": (
                                (" " if not last_word else "") if last_piece else ""
                            ),
                            "word_start_idx": at,
                            "word_end_idx": at + len(pf.voc) - 1,
                            "word_uid": f"onqelos.{b}.{c}.{tv.verse}.{g_rank}.{g_reading}.{k_word + 1}.{k + 1}",
                            "word_cons": pf.cons,
                            "word_voc": pf.voc,
                            "word_cons_utf8": pf.cons_utf8,
                            "word_voc_utf8": pf.voc_utf8,
                            "word_gloss": piece.gloss,
                            "word_language": piece.language,
                            "word_g_voc": wf.voc if first else None,
                            "word_g_cons": wf.cons if first else None,
                            "word_g_voc_utf8": wf.voc_utf8 if first else None,
                            "word_g_cons_utf8": wf.cons_utf8 if first else None,
                            "word_g_id": g_id,
                            "word_g_rank": g_rank,
                            "word_g_reading": g_reading,
                            "word_group_rank": g_rank,
                            "word_group_reading": g_reading,
                            "word_rank": rank_base + k,
                            "word_id": None,
                            "word_piece": 1,
                            "segment_id": -(TAJ_ID_BASE + n_segment),
                            "segment_type": kind,
                        }
                    )
                    at += len(pf.voc)
                at += 1
                stats["published_words_" + kind] += 1
            by_segment: Dict[int, List[dict]] = collections.defaultdict(list)
            for r in verse_rows:
                by_segment[r["segment_id"]].append(r)
            for rank, (sid, seg_rows) in enumerate(
                sorted(by_segment.items(), key=lambda x: -x[0]), start=1
            ):
                s0, s1 = seg_rows[0]["word_start_idx"], seg_rows[-1]["word_end_idx"]
                for r in seg_rows:
                    r.update(
                        {
                            "segment_start_idx": s0,
                            "segment_end_idx": s1,
                            "segment_rank": rank,
                            "segment_segment": line[s0 - 1 : s1],
                            "segment_segment_utf8": _utf8_slice(
                                line, line_utf8, s0, s1
                            ),
                        }
                    )
                stats["segments_" + seg_rows[0]["segment_type"]] += 1
            for r in verse_rows:
                r.update(
                    {
                        "verse_verse": tv.verse,
                        "verse_line": line,
                        "verse_line_utf8": line_utf8,
                        "chapter_chapter": c,
                        "book_book": src["book_book"],
                        "book_id": b,
                        "text_text": "onqelos",
                        "text_manuscript": src["text_manuscript"],
                        "text_view": "diplomatic",
                        "verse_sort": src["verse_sort"],
                        "verse_uid": src["verse_uid"],
                    }
                )
                if line[r["word_start_idx"] - 1 : r["word_end_idx"]] != r["word_voc"]:
                    raise RuntimeError(
                        f"offset of {r['word_uid']} does not slice its own form"
                    )
            rows.extend(verse_rows)
    return rows, stats


def _utf8_slice(line: str, line_utf8: str, s0: int, s1: int) -> str:
    first = line[: s0 - 1].count(" ")
    n = line[s0 - 1 : s1].count(" ") + 1
    return " ".join(line_utf8.split(" ")[first : first + n])


def assert_unique(tables: Dict[str, List[dict]]) -> None:
    for col in ("word_uid",):
        seen = collections.Counter(r[col] for rows in tables.values() for r in rows)
        dup = [k for k, n in seen.items() if n > 1]
        if dup:
            raise RuntimeError(f"{col} is published twice: {dup[:5]}")
    for col in ("segment_id", "word_g_id"):
        minted = {r[col] for r in tables.get("onqelos", [])}
        for text, rows in tables.items():
            if text == "onqelos":
                continue
            clash = minted & {r[col] for r in rows}
            if clash:
                raise RuntimeError(
                    f"{col} minted for the Taj is used by {text}: {sorted(clash)[:5]}"
                )


_FINALS = str.maketrans("ךםןףץ", "כמנפצ")
GROUP_FORMS = tuple(
    zip(G_STRINGS, ("word_voc", "word_cons", "word_voc_utf8", "word_cons_utf8"))
)


def group_string_failures(rows: List[dict]) -> List[tuple]:
    groups: Dict[tuple, List[dict]] = collections.defaultdict(list)
    for r in rows:
        groups[
            (r["verse_uid"], r["word_g_id"], r["word_g_rank"], r["word_g_reading"])
        ].append(r)
    failures = []
    for ws in groups.values():
        for g_col, w_col in GROUP_FORMS:
            target = next((w[g_col] for w in ws if w[g_col] is not None), None)
            if target is None:
                continue
            built = "".join(w[w_col] or "" for w in ws)
            a, b = (
                x.replace(" ", "").replace(".", "").translate(_FINALS)
                for x in (built, target)
            )
            if a != b:
                failures.append((ws[0]["word_g_id"], g_col, target, built))
    return failures


def assert_group_strings(tables: Dict[str, List[dict]]) -> None:
    bad = [
        (text, *f) for text, rows in tables.items() for f in group_string_failures(rows)
    ]
    if bad:
        raise RuntimeError(
            f"{len(bad)} group strings are not the join of their words: {bad[:8]}"
        )


def stored_difference(text: str, rows: List[dict]) -> collections.Counter:
    with db.get_cursor() as cur:
        cur.execute(f"SELECT {', '.join(NAMES)} FROM {text}{SUFFIX}")
        stored = collections.Counter(
            tuple(None if v is None else str(v) for v in r) for r in cur.fetchall()
        )
    built = collections.Counter(
        tuple(None if r.get(c) is None else str(r.get(c)) for c in NAMES) for r in rows
    )
    out = collections.Counter()
    if built - stored:
        out["only_built"] = sum((built - stored).values())
    if stored - built:
        out["only_stored"] = sum((stored - built).values())
    return out


def write(text: str, rows: List[dict]) -> None:
    table = f"{text}{SUFFIX}"
    with db.transaction() as conn:
        with conn.cursor() as cur:
            cur.execute(f"DROP TABLE IF EXISTS {table}")
            cur.execute(
                f"CREATE TABLE {table} ({', '.join(f'{c} {t}' for c, t in COLUMNS)})"
            )
            cur.execute(
                f"COMMENT ON TABLE {table} IS 'v0.3.0 publication table. Written by "
                f"main.pipeline.release_v03 from {text}{SOURCE_SUFFIX}"
                + (" and the Wikisource Taj" if text == "onqelos" else "")
                + "; do not hand-edit, rebuild it.'"
            )
            with cur.copy(f"COPY {table} ({', '.join(NAMES)}) FROM STDIN") as copy:
                for r in rows:
                    copy.write_row([r.get(c) for c in NAMES])
            cur.execute(f"CREATE INDEX ON {table} (verse_uid)")


def build(texts=TEXTS) -> Tuple[Dict[str, List[dict]], Dict[str, collections.Counter]]:
    tables, stats = {}, {}
    for text in texts:
        source = read(text)
        if text == "onqelos":
            tables[text], stats[text] = onqelos(source)
        else:
            tables[text], stats[text] = without_zero_realizations(source)
        stats[text]["rows_in"] = len(source)
        stats[text]["rows_out"] = len(tables[text])
    return tables, stats


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="build in memory and compare with the stored *_tf_v03; write nothing",
    )
    args = parser.parse_args(argv)
    tables, stats = build()
    for text in TEXTS:
        print(text, dict(sorted(stats[text].items())))
    assert_unique(tables)
    assert_group_strings(tables)
    if args.check:
        differing = 0
        for text in TEXTS:
            diff = stored_difference(text, tables[text])
            differing += sum(diff.values())
            print(
                f"{text}{SUFFIX}",
                "rows",
                len(tables[text]),
                "differing",
                dict(diff) or 0,
            )
        return 1 if differing else 0
    for text in TEXTS:
        write(text, tables[text])
        print("wrote", f"{text}{SUFFIX}", len(tables[text]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
