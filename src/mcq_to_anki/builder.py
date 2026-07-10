"""Build styled Anki decks (.apkg) from multiple-choice question JSON.

Front = stem + options; Back = correct answer + explanation
(TipTap JSON or raw HTML, referenced images bundled into the package).

Note type modes:
  default        A dedicated note type (Front/Back). No name collision with
                 Anki's stock Basic, so it never becomes "Basic+", keeps the
                 bundled CSS, and imports identically for everyone. Correct
                 for sharing the deck.
  merge_basic    Match THIS machine's Anki "Basic" note type by its private
                 numeric id AND exact field shape, so import merges into your
                 real Basic (no "+"). Personal-only: the id is per-profile, so
                 a deck built this way still becomes "Basic+" on anyone else's
                 machine. Merged cards render with your Basic's own styling
                 (Anki keeps the destination note type's CSS on merge).

Why an apkg can't universally land on everyone's Basic: Anki identifies note
types by a private 64-bit id minted at profile-creation time, not by name.
No distributable file can carry an id that matches every recipient's Basic.
"""

import hashlib
import html
import json
import os
import sqlite3
import sys
from importlib import resources
from pathlib import Path

import genanki

DEFAULT_MODEL_ID = 1620251007
DEFAULT_MODEL_NAME = "MCQ"
DEFAULT_GUID_NS = "mcq-to-anki"


def _template(name: str) -> str:
    return (resources.files("mcq_to_anki") / "templates" / name).read_text()


def stable_id(*parts: str) -> int:
    """Deterministic 31-bit id from strings (deck ids must fit in i64;
    keep them small and positive)."""
    h = hashlib.sha256("\x00".join(parts).encode()).digest()
    return int.from_bytes(h[:4], "big") & 0x7FFFFFFF


# --- local Anki "Basic" discovery (merge_basic mode) -----------------------

def anki_base() -> Path | None:
    for p in (
        Path.home() / "Library/Application Support/Anki2",  # macOS
        Path.home() / ".local/share/Anki2",                 # Linux
        Path(os.environ.get("APPDATA", "")) / "Anki2",       # Windows
    ):
        if p.is_dir():
            return p
    return None


def discover_local_basic(profile: str | None = None) -> dict | None:
    """Read the local Anki 'Basic' note type: its private id + ordered fields.

    Returns {profile, id, fields} or None. Opens the collection read-only and
    registers a stub for Anki's custom 'unicase' collation so queries run.
    """
    base = anki_base()
    if base is None:
        return None
    candidates = [d for d in base.iterdir() if (d / "collection.anki2").is_file()]
    if profile:
        candidates = [d for d in candidates if d.name == profile]
    for d in candidates:
        con = sqlite3.connect(f"file:{d / 'collection.anki2'}?mode=ro&immutable=1", uri=True)
        con.create_collation("unicase", lambda a, b: (a > b) - (a < b))
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "notetypes" in tables:  # modern schema (>= 18)
                row = con.execute("SELECT id FROM notetypes WHERE name='Basic'").fetchone()
                if not row:
                    continue
                bid = row[0]
                fields = [r[0] for r in con.execute(
                    "SELECT name FROM fields WHERE ntid=? ORDER BY ord", (bid,))]
            else:  # legacy: models JSON in col table
                models = json.loads(con.execute("SELECT models FROM col").fetchone()[0])
                hit = next(((int(mid), m) for mid, m in models.items() if m["name"] == "Basic"), None)
                if not hit:
                    continue
                bid, m = hit
                fields = [f["name"] for f in sorted(m["flds"], key=lambda x: x["ord"])]
            return {"profile": d.name, "id": bid, "fields": fields}
        finally:
            con.close()
    return None


def make_model(basic: dict | None = None,
               model_name: str = DEFAULT_MODEL_NAME,
               model_id: int = DEFAULT_MODEL_ID) -> tuple[genanki.Model, list[str]]:
    """Return (model, ordered field names).

    basic is None  -> dedicated note type (shareable, keeps bundled CSS).
    basic is a dict -> replicate the local Basic's id + fields so import
                       merges into it (no "Basic+"). On merge Anki keeps the
                       destination note type's own CSS, so ours is ignored.
    """
    qfmt, afmt, css = _template("front.html"), _template("back.html"), _template("styling.css")
    if basic is None:
        fields = ["Front", "Back"]
        model = genanki.Model(
            model_id,
            model_name,
            fields=[{"name": f} for f in fields],
            templates=[{"name": "Card 1", "qfmt": qfmt, "afmt": afmt}],
            css=css,
        )
        return model, fields
    fields = basic["fields"]
    model = genanki.Model(
        basic["id"],
        "Basic",
        fields=[{"name": f} for f in fields],
        templates=[{"name": "Card 1", "qfmt": qfmt, "afmt": afmt}],
        css=css,
    )
    return model, fields


def field_values(field_names: list[str], front: str, back: str) -> list[str]:
    """Place Front/Back into the model's fields by name; leave extras (e.g.
    a customised Basic's 'Disease' field) empty. Positional fallback if the
    note type lacks literal Front/Back names."""
    if "Front" in field_names or "Back" in field_names:
        return [front if n == "Front" else back if n == "Back" else "" for n in field_names]
    vals = [""] * len(field_names)
    if field_names:
        vals[0] = front
    if len(field_names) > 1:
        vals[1] = back
    return vals


# --- explanation rendering --------------------------------------------------

class MediaResolver:
    """Map image src paths in explanations to local files.

    mappings: list of (src_prefix, local_dir). The first prefix that matches
    a src wins; the remainder of the src is joined under local_dir. Images
    with http(s) URLs are left inline (Anki loads them from the network).
    """

    def __init__(self, mappings: list[tuple[str, Path]], name_prefix: str = "mcq-"):
        self.mappings = mappings
        self.name_prefix = name_prefix
        self.media: dict[str, Path] = {}   # flattened name -> source file
        self.missing: set[str] = set()

    def resolve(self, src: str) -> str | None:
        """Return the flattened in-package media name, or None if unresolved."""
        for prefix, root in self.mappings:
            if src.startswith(prefix):
                p = root / src.removeprefix(prefix).lstrip("/")
                if p.is_file():
                    # Flatten the FULL src path so two dirs with a same-named
                    # file can't collide inside one package.
                    name = self.name_prefix + src.lstrip("/").replace("/", "-")
                    self.media[name] = p
                    return name
        self.missing.add(src)
        return None


def tiptap_to_html(node, media: MediaResolver) -> str:
    t = node.get("type")
    children = "".join(tiptap_to_html(c, media) for c in node.get("content", []))
    if t == "doc":
        return children
    if t == "text":
        text = html.escape(node.get("text", ""))
        for mark in node.get("marks", []):
            mt = mark.get("type")
            if mt == "bold":
                text = f"<b>{text}</b>"
            elif mt == "italic":
                text = f"<i>{text}</i>"
            elif mt == "link":
                href = html.escape(mark.get("attrs", {}).get("href", ""), quote=True)
                text = f'<a href="{href}">{text}</a>'
        return text
    if t == "paragraph":
        return f"<p>{children}</p>"
    if t == "heading":
        lvl = min(int(node.get("attrs", {}).get("level", 3)), 6)
        return f"<h{lvl}>{children}</h{lvl}>"
    if t in ("bulletList", "bullet_list"):
        return f"<ul>{children}</ul>"
    if t in ("orderedList", "ordered_list"):
        return f"<ol>{children}</ol>"
    if t in ("listItem", "list_item"):
        return f"<li>{children}</li>"
    if t == "blockquote":
        return f"<blockquote>{children}</blockquote>"
    if t == "hardBreak":
        return "<br>"
    if t == "image":
        src = node.get("attrs", {}).get("src", "")
        if src.startswith(("http://", "https://")):
            return f'<img src="{html.escape(src, quote=True)}">'
        name = media.resolve(src)
        if name is None:
            return ""
        return f'<img src="{html.escape(name, quote=True)}">'
    return children


# --- deck building ------------------------------------------------------------

def question_options(row: dict) -> list[dict]:
    opts = row.get("options")
    if opts is None:
        opts = json.loads(row["options_json"])
    return opts


def render_question(row: dict, media: MediaResolver) -> tuple[str, str, bool]:
    """Return (front_html, back_html, has_explanation) for one question row."""
    stem = html.escape(row["stem"]).strip()
    opts = question_options(row)
    opts_html = "".join(
        f'<li><span class="optkey">{html.escape(o["key"])}.</span>'
        f"{html.escape(o['text'])}</li>"
        for o in opts
    )
    front = (
        f'<div class="qid">{html.escape(str(row["id"]))}</div>'
        f'<div class="stem">{stem}</div><ul class="options">{opts_html}</ul>'
    )

    ans = row["answer"]
    ans_text = next((o["text"] for o in opts if o["key"] == ans), "")
    back = f'<div class="answer">正解:{html.escape(ans)}. {html.escape(ans_text)}</div>'

    expl_html = ""
    if row.get("expl_html"):
        expl_html = row["expl_html"].strip()
    elif row.get("expl"):
        doc = row["expl"]
        if isinstance(doc, str):
            doc = json.loads(doc)
        expl_html = tiptap_to_html(doc, media).strip()
    if expl_html:
        back += f'<div class="expl">{expl_html}</div>'
    return front, back, bool(expl_html)


def build_deck(rows: list[dict], deck_name: str, out: Path,
               model: genanki.Model, field_names: list[str],
               media: MediaResolver, stage_root: Path,
               guid_ns: str = DEFAULT_GUID_NS,
               deck_id: int | None = None) -> tuple[Path, int, int]:
    """Build one .apkg from question rows. Returns (path, n_cards, n_with_expl)."""
    deck = genanki.Deck(deck_id or stable_id(guid_ns, deck_name), deck_name)
    n_expl = 0
    for r in rows:
        front, back, has_expl = render_question(r, media)
        n_expl += has_expl
        deck.add_note(
            genanki.Note(
                model=model,
                fields=field_values(field_names, front, back),
                guid=genanki.guid_for(guid_ns, str(r["id"])),
            )
        )

    pkg = genanki.Package(deck)
    # genanki keys media by basename; our refs use flattened names, so stage copies.
    staged = stage_root / str(stable_id(deck_name))
    staged.mkdir(parents=True, exist_ok=True)
    staged_files = []
    for name, p in media.media.items():
        dst = staged / name
        dst.write_bytes(p.read_bytes())
        staged_files.append(str(dst))
    pkg.media_files = staged_files
    out.parent.mkdir(parents=True, exist_ok=True)
    pkg.write_to_file(str(out))
    return out, len(rows), n_expl
