import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime
from typing import Dict, Any, List, Optional
from xml.dom import minidom

from main.config import XML_DIR, PROGRAMS_DIR, BASE_DIR
from main.loaders.sql_to_xml import XMLConversionRepository

HIERARCHY = [
    "text",
    "book",
    "chapter",
    "verse",
    "segment",
    "word",
]

SCHEMA_ROWS = [
    ("word", "part", "word_part"),
    ("word", "trailer", "word_trailer"),
    ("word", "start_idx", "word_start_idx"),
    ("word", "end_idx", "word_end_idx"),
    ("word", "cons", "word_cons"),
    ("word", "voc", "word_voc"),
    ("word", "cons_utf8", "word_cons_utf8"),
    ("word", "voc_utf8", "word_voc_utf8"),
    ("word", "gloss", "word_gloss"),
    ("word", "language", "word_language"),
    ("word", "group", "word_g_id"),
    ("segment", "id", "segment_id"),
    ("segment", "start_idx", "segment_start_idx"),
    ("segment", "end_idx", "segment_end_idx"),
    ("segment", "type", "segment_type"),
    ("segment", "rank", "segment_rank"),
    ("segment", "segment", "segment_segment"),
    ("segment", "segment_utf8", "segment_segment_utf8"),
    ("verse", "verse", "verse_verse"),
    ("verse", "line", "verse_line"),
    ("verse", "line_utf8", "verse_line_utf8"),
    ("chapter", "chapter", "chapter_chapter"),
    ("book", "book", "book_book"),
    ("book", "id", "book_id"),
    ("text", "text", "text_text"),
    ("text", "manuscript", "text_manuscript"),
    ("text", "view", "text_view"),
]


UNPUBLISHED = (
    "word_source",
    "word_st",
    "word_nu",
    "word_definition",
    "word_nametype",
    "word_voc_source",
    "word_placement",
    "word_lex_rule",
    "word_gn_rule",
    "word_vs_rule",
)

RELEASE_SUFFIX = "_tf_v03"

TAGS = [row[0] for row in SCHEMA_ROWS]
ATTRS = [row[1] for row in SCHEMA_ROWS]
COLS = [row[2] for row in SCHEMA_ROWS]


class TFPipeline:

    COUNTER = 1

    RUN_DATE = os.environ.get("TF_RUN_DATE") or datetime.now().strftime("%Y-%m-%d")

    def __init__(
        self,
        range_start: int,
        range_end: int,
        file_suffix: Optional[str] = None,
        where_sql: Optional[str] = None,
    ):
        self.schema = self._build_schema()
        self.range_start = range_start
        self.range_end = range_end
        self.file_suffix = file_suffix
        self.where_sql = where_sql
        self.xml_conversion_repo = XMLConversionRepository()

    def from_view(self, view_name: str) -> None:
        data_rows = self.xml_conversion_repo.from_view(
            self.range_start, self.range_end, view_name, self.where_sql
        )
        print(f"{len(data_rows)} rows fetched for {view_name}. Generating XML")
        self.generate_xml(data_rows)
        print("XML generated, converting to TF")

    def _build_schema(self) -> Dict[str, Any]:
        schema = {}
        for i in range(len(TAGS)):
            tag, attr, sp, col = TAGS[i], ATTRS[i], "", COLS[i]
            if tag not in schema:
                schema[tag] = {}
            if attr not in schema[tag]:
                schema[tag][attr] = []

            schema[tag][attr].append({"sp": sp, "col_name": col})

        for tag in schema:
            for attr in schema[tag]:
                schema[tag][attr] = sorted(
                    schema[tag][attr],
                    key=lambda x: int(x["sp"]) if x["sp"] else 0,
                )
        return schema

    def _extract_attrs(self, tag: str, row_dict: Dict[str, Any]) -> Dict[str, str]:
        res = {}
        for attr, parts in self.schema.get(tag, {}).items():
            vals = []
            for p in parts:
                val = row_dict.get(p["col_name"])
                if val is not None:
                    if attr == "trailer":
                        vals.append(val)
                    else:
                        clean_val = str(val).strip()
                        if clean_val:
                            vals.append(clean_val)

            if vals:
                res[attr] = ",".join(vals)
        return res

    def _get_xml_file_path(self, row):
        tentative_str = str(row.get("text_text") or "").replace(" ", "_")
        return str(TFPipeline.COUNTER) + "_" + tentative_str

    def generate_xml(self, data_rows: List[Dict]) -> str | None:
        root = None
        current_nodes = {level: None for level in HIERARCHY}
        current_identifiers = {level: None for level in HIERARCHY}
        just_created = {level: False for level in HIERARCHY}

        for row in data_rows:
            for level_idx, level in enumerate(HIERARCHY):
                level_attrs = self._extract_attrs(level, row)
                is_new = False
                identifier = str(level_attrs)

                parent_changed = False
                if level_idx > 0:
                    parent_level = HIERARCHY[level_idx - 1]
                    parent_changed = just_created[parent_level]

                if (
                    level == HIERARCHY[-1]
                    or current_identifiers[level] != identifier
                    or parent_changed
                ):
                    is_new = True

                just_created[level] = is_new

                if is_new:
                    new_el = ET.Element(level, level_attrs)

                    for child_level in HIERARCHY[level_idx + 1 :]:
                        current_identifiers[child_level] = None

                    if level_idx == 0:
                        if root is None:
                            root = new_el
                    else:
                        parent_node = current_nodes[HIERARCHY[level_idx - 1]]
                        if parent_node is not None:
                            parent_node.append(new_el)

                    current_nodes[level] = new_el
                    current_identifiers[level] = identifier

        if root is not None:

            xmlstr = minidom.parseString(
                ET.tostring(root, encoding="utf-8")
            ).toprettyxml(indent="    ")
            xml_file_name = self._get_xml_file_path(data_rows[0])
            self._write_out_xml(xmlstr, xml_file_name)
            print(f"Successfully generated {xml_file_name}")
            TFPipeline.COUNTER += 1
        else:
            print("No data matched the provided query bounds.")

    def _write_out_xml(self, xmlstr: str, xml_file_name: str):
        xml_cleaned = "\n".join([line for line in xmlstr.split("\n") if line.strip()])
        output_folder = os.path.join(XML_DIR, TFPipeline.RUN_DATE, xml_file_name)
        os.makedirs(output_folder, exist_ok=True)

        output_xml_path = os.path.join(output_folder, f"{xml_file_name}.xml")
        with open(output_xml_path, "w", encoding="utf-8") as f:
            f.write(xml_cleaned)

    @staticmethod
    def convert_xml_to_tf():
        script_name = "xml_to_tf.py"
        try:
            print(
                f"Attempting to executing {script_name} within context: {PROGRAMS_DIR}"
            )
            env = dict(os.environ)
            src_dir = str(BASE_DIR / "src")
            existing = env.get("PYTHONPATH")
            env["PYTHONPATH"] = (
                f"{src_dir}{os.pathsep}{existing}" if existing else src_dir
            )
            result = subprocess.run(
                [sys.executable, script_name],
                cwd=PROGRAMS_DIR,
                check=True,
                text=True,
                env=env,
            )
            if result.stdout:
                print("Output:\n", result.stdout)

            import yaml

            config_path = BASE_DIR / "app" / "config.yaml"
            config = (
                yaml.safe_load(config_path.read_text()) if config_path.exists() else {}
            )
            version = str((config.get("provenanceSpec") or {}).get("version", ""))
            if version and not list((BASE_DIR / "tf" / version).glob("*.tf")):
                raise RuntimeError(
                    f"{script_name} exited 0 but tf/{version} holds no .tf file; "
                    f"see the compile log above for the error"
                )

            TFPipeline.invalidate_corpus_caches()

        except subprocess.CalledProcessError as e:
            print(f"An error occurred while running {script_name}.")
            print(f"Error output:\n{e.stderr}")
            raise

    @staticmethod
    def invalidate_corpus_caches() -> List[str]:
        removed: List[str] = []
        tf_root = BASE_DIR / "tf"
        if not tf_root.is_dir():
            return removed
        for version in sorted(tf_root.iterdir()):
            cache = version / ".cfm"
            if version.is_dir() and cache.is_dir():
                shutil.rmtree(cache, ignore_errors=True)
                if cache.exists():
                    print(f"could not remove the stale corpus index at {cache}")
                else:
                    removed.append(str(cache))
                    print(f"removed the stale corpus index at {cache}")
        return removed


def release_windows():
    out = []
    psj_view_ids = [
        (3065, 4594),
        (4595, 5803),
        (5804, 6654),
        (6655, 7936),
        (7937, 8895),
    ]
    for start_id, end_id in psj_view_ids:
        out.append(("psj" + RELEASE_SUFFIX, start_id, end_id, None, ""))

    fg_view_id_ranges = [
        (275, 485),
        (486, 665),
        (666, 698),
        (732, 823),
        (824, 901),
        (902, 905),
        (906, 1155),
        (1156, 1364),
        (1365, 1444),
        (1445, 1607),
        (1608, 1826),
        (18099, 18099),
        (18100, 18100),
        (18101, 18105),
    ]
    for start_id, end_id in fg_view_id_ranges:
        out.append(("frag_targ" + RELEASE_SUFFIX, start_id, end_id, None, ""))

    from main.loaders.db import db as _db

    with _db.get_cursor() as _cur:
        _cur.execute(
            "SELECT DISTINCT text_text FROM cairo_genizah"
            + RELEASE_SUFFIX
            + " ORDER BY text_text"
        )
        cg_manuscripts = [r[0] for r in _cur.fetchall()]

    for manuscript in cg_manuscripts:
        out.append(
            (
                "cairo_genizah" + RELEASE_SUFFIX,
                0,
                0,
                "text_text = " + repr(manuscript).replace('"', "'"),
                "",
            )
        )

    neofiti_full_ids = [
        (12248, 13771),
        (13772, 14984),
        (14985, 15843),
        (15844, 17132),
        (17133, 18091),
    ]
    for start_id, end_id in neofiti_full_ids:
        out.append(
            ("neofiti_full" + RELEASE_SUFFIX, start_id, end_id, None, "_FULL_TEXT")
        )

    onqelos_ids = [
        (15371, 16903),
        (16904, 18116),
        (18117, 18976),
        (18977, 20264),
        (20265, 21223),
    ]
    for start_id, end_id in onqelos_ids:
        out.append(("onqelos" + RELEASE_SUFFIX, start_id, end_id, None, ""))
    return out


if __name__ == "__main__":
    for view, start_id, end_id, where_sql, file_suffix in release_windows():
        print(f"\n--- Processing {view}: {where_sql or f'{start_id} to {end_id}'} ---")
        kwargs = {"range_start": start_id, "range_end": end_id}
        if where_sql:
            kwargs["where_sql"] = where_sql
        if file_suffix:
            kwargs["file_suffix"] = file_suffix
        TFPipeline(**kwargs).from_view(view)

    TFPipeline.convert_xml_to_tf()
