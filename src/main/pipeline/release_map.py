import argparse
import csv
import os
import sys
from collections import defaultdict
from typing import Dict, List, Optional

from main.config import BASE_DIR
from main.loaders.db import db
from main.loaders.sql_to_xml import TF_ORDER_BY
from main.pipeline.tf_pipeline import release_windows

INTERNAL = (
    "verse_uid",
    "verse_sort",
    "word_id",
    "word_uid",
    "word_rank",
    "word_piece",
    "word_g_id",
    "word_g_rank",
    "word_g_reading",
    "word_group_rank",
    "word_group_reading",
    "segment_id",
)
CHECKED = (
    "text_text",
    "text_manuscript",
    "text_view",
    "book_book",
    "chapter_chapter",
    "verse_verse",
    "word_voc",
    "word_trailer",
)
MAP_COLUMNS = (
    "slot",
    "view",
    "text_text",
    "book_book",
    "chapter_chapter",
    "verse_verse",
    "position",
) + INTERNAL


class ReleaseMapError(Exception):
    pass


def _tf_version() -> str:
    import yaml

    with open(os.path.join(BASE_DIR, "app", "config.yaml"), encoding="utf-8") as fh:
        return str(yaml.safe_load(fh)["provenanceSpec"]["version"])


def _window_rows(
    view: str, start: int, end: int, where_sql: Optional[str]
) -> List[Dict]:
    cols = ", ".join(dict.fromkeys(CHECKED + INTERNAL))
    where = (
        f" WHERE {where_sql}"
        if where_sql
        else f" WHERE verse_uid >= {start} AND verse_uid <= {end}"
    )
    with db.get_cursor() as cur:
        cur.execute(f"SELECT {cols} FROM {view}{where} {TF_ORDER_BY}")
        names = [d[0] for d in cur.description]
        return [dict(zip(names, r)) for r in cur.fetchall()]


def _s(value) -> str:
    return "" if value is None else str(value).strip()


def build(tf_dir: Optional[str] = None) -> List[Dict]:
    from tf.fabric import Fabric

    tf_dir = tf_dir or os.path.join(BASE_DIR, "tf", _tf_version())
    TF = Fabric(locations=tf_dir, silent="deep")
    api = TF.load(
        "text manuscript view book chapter verse voc trailer group id", silent="deep"
    )
    F, L = api.F, api.L

    seg_id = {}
    for s in F.otype.s("segment"):
        for w in L.d(s, otype="word"):
            seg_id[w] = F.id.v(s)

    texts = {}
    for t in F.otype.s("text"):
        key = (_s(F.text.v(t)), _s(F.manuscript.v(t)), _s(F.view.v(t)))
        if key in texts:
            raise ReleaseMapError(f"two text nodes carry {key}")
        texts[key] = t

    rows_of = {}
    for view, start, end, where_sql, _suffix in release_windows():
        for r in _window_rows(view, start, end, where_sql):
            key = (_s(r["text_text"]), _s(r["text_manuscript"]), _s(r["text_view"]))
            rows_of.setdefault(key, []).append((view, r))

    out_by_slot = {}
    for key, items in rows_of.items():
        t = texts.pop(key, None)
        if t is None:
            raise ReleaseMapError(f"no text node carries {key}")
        words = L.d(t, otype="word")
        if len(words) != len(items):
            raise ReleaseMapError(
                f"{key}: {len(words):,} slots against {len(items):,} rows"
            )
        position = defaultdict(int)
        for w, (view, r) in zip(words, items):
            v = L.u(w, otype="verse")[0]
            got = (
                _s(F.text.v(t)),
                _s(F.manuscript.v(t)),
                _s(F.view.v(t)),
                _s(F.book.v(L.u(v, otype="book")[0])),
                _s(F.chapter.v(L.u(v, otype="chapter")[0])),
                _s(F.verse.v(v)),
                _s(F.voc.v(w)),
                F.trailer.v(w) or "",
                _s(F.group.v(w)),
                _s(seg_id.get(w)),
            )
            want = tuple(_s(r[c]) for c in CHECKED[:-1]) + (
                r["word_trailer"] or "",
                _s(r["word_g_id"]),
                _s(r["segment_id"]),
            )
            if got != want:
                raise ReleaseMapError(
                    f"slot {w} ({view}) disagrees with its row:\n"
                    f"  published {got}\n  internal  {want}"
                )
            addr = (got[0], got[3], got[4], got[5])
            position[addr] += 1
            out_by_slot[w] = {
                "slot": w,
                "view": view,
                "text_text": got[0],
                "book_book": got[3],
                "chapter_chapter": got[4],
                "verse_verse": got[5],
                "position": position[addr],
                **{c: r[c] for c in INTERNAL},
            }

    n_slots = F.otype.maxSlot
    if len(out_by_slot) != n_slots:
        raise ReleaseMapError(f"{len(out_by_slot):,} of {n_slots:,} slots mapped")
    if texts:
        raise ReleaseMapError(
            f"{len(texts)} text nodes no window reached: {list(texts)[:3]}"
        )
    uids = [r["word_uid"] for r in out_by_slot.values()]
    if len(set(uids)) != len(uids):
        raise ReleaseMapError("an internal word_uid names more than one slot")
    return [out_by_slot[w] for w in range(1, n_slots + 1)]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        prog="release_map",
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--tf", help="the Text-Fabric directory; defaults to tf/<version>"
    )
    parser.add_argument(
        "--check", action="store_true", help="build and verify, write nothing"
    )
    parser.add_argument("--out", help="write the map as CSV to this path")
    parser.add_argument("--slot", type=int, help="print the internal row of one slot")
    parser.add_argument("--uid", help="print the slot of one internal word_uid")
    args = parser.parse_args(argv)

    rows = build(args.tf)
    db.close()
    print(f"{len(rows):,} slots mapped, every one verified against its row")
    if args.slot is not None:
        print(rows[args.slot - 1])
    if args.uid is not None:
        hit = [r for r in rows if r["word_uid"] == args.uid]
        print(hit[0] if hit else f"no slot carries word_uid {args.uid!r}")
    if args.out:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", newline="", encoding="utf-8") as fh:
            wr = csv.DictWriter(fh, fieldnames=MAP_COLUMNS)
            wr.writeheader()
            wr.writerows(rows)
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
