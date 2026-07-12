[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/htlin222/mcq-to-anki)](https://github.com/htlin222/mcq-to-anki/stargazers)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?logo=python&logoColor=white)](https://www.python.org)
[![Built with genanki](https://img.shields.io/badge/built%20with-genanki-6f42c1.svg)](https://github.com/kerrickstaley/genanki)

# mcq-to-anki

Build styled Anki decks (`.apkg`) from multiple-choice question JSON. Front = stem + options; Back = correct answer + explanation. Explanations may be [TipTap/ProseMirror](https://tiptap.dev) JSON documents (converted to HTML, referenced images bundled into the package) or raw HTML. Cards ship with a clean [Catppuccin](https://catppuccin.com)-themed template with automatic night-mode support.

Extracted from a board-exam study system where a community question bank lives in a SQL database and wiki-style explanations are TipTap documents — but the input is plain JSON, so any MCQ source works.

![Card preview: front in Catppuccin Latte, back in Mocha night mode](demo/preview.png)

## Features

- **One JSON file → one deck** — each input file is an array of question rows and becomes its own `.apkg`; `::` in the deck name creates Anki subdecks
- **Stable re-imports** — question ids map to deterministic Anki guids, so rebuilding and re-importing *updates* existing cards instead of duplicating them (scheduling is preserved)
- **TipTap → HTML** — explanations written as TipTap/ProseMirror JSON (paragraphs, headings, lists, blockquotes, bold/italic/links, images) are converted to clean HTML; raw HTML is accepted too
- **Media bundling** — local images referenced in explanations are resolved via prefix mappings and packed into the `.apkg`; remote `http(s)` images stay inline
- **Catppuccin card template** — Latte in light mode, Mocha in night mode, no configuration needed
- **Shareable by default** — cards use a dedicated note type so imports never spawn a `Basic+` clone on other people's machines (see [Note type modes](#note-type-modes))
- **Zero-install run** — a single dependency ([genanki](https://github.com/kerrickstaley/genanki)); runs straight from `uvx`

## Installation

No install needed with [uv](https://docs.astral.sh/uv/):

```bash
uvx --from git+https://github.com/htlin222/mcq-to-anki mcq-to-anki questions.json
```

Or install it as a tool / package:

```bash
uv tool install git+https://github.com/htlin222/mcq-to-anki   # persistent CLI via uv
pip install git+https://github.com/htlin222/mcq-to-anki       # plain pip
```

From a checkout: `uv run mcq-to-anki <questions.json>`.

## Quick Start

```bash
mcq-to-anki examples/sample-questions.json --deck "My Bank::{stem}"
# -> sample-questions deck as "My Bank-sample-questions.apkg"
```

Import the `.apkg` into Anki (File → Import, or double-click). Rebuild and re-import any time — cards with the same id are updated in place.

**Preview the card style:** open [`demo/index.html`](demo/index.html) in a browser (front in light *Latte*, back in dark *Mocha*, with a light/dark toggle). It inlines the real `templates/styling.css`, so it always matches an actual card. Regenerate after editing the CSS with `uv run examples/build-demo.py`.

## Input format

Each input JSON file is an array of question rows:

```jsonc
[
  {
    "id": "114-001",
    "stem": "Question text…",
    "options": [
      { "key": "A", "text": "First option…" },
      { "key": "B", "text": "Second option…" }
    ],
    "answer": "B",
    "expl": { "type": "doc", "content": [] },
    "expl_html": "<p>…</p>"
  }
]
```

| Field | Required | Meaning |
|---|---|---|
| `id` | yes | Stable unique id → Anki guid; keep it constant so re-imports update rather than duplicate |
| `stem` | yes | Question text (plain text, HTML-escaped) |
| `options` | yes* | Array of `{key, text}` choices; *or* provide `options_json`, a JSON string of the same |
| `answer` | yes | Key of the correct option (e.g. `"B"`); its text is echoed on the back |
| `expl` | no | Explanation as a TipTap JSON document — an object or a JSON string |
| `expl_html` | no | Explanation as raw HTML; takes precedence over `expl` |

Supported TipTap nodes: `doc`, `paragraph`, `heading`, `bulletList`/`orderedList`/`listItem`, `blockquote`, `hardBreak`, `image`, and `text` with `bold`/`italic`/`link` marks. Unknown nodes pass their children through, so unsupported wrappers degrade gracefully.

See [`examples/sample-questions.json`](examples/sample-questions.json) for a working file, and [`examples/export-d1.sh`](examples/export-d1.sh) for a full pipeline exporting question rows from a Cloudflare D1 database with wrangler.

## CLI options

| Flag | Meaning |
|---|---|
| `--deck NAME` | Deck name; `{stem}` expands to the input filename stem, `::` makes subdecks |
| `--out-dir DIR` | Where `.apkg` files land (default: current directory) |
| `--guid-ns NS` | Guid namespace — keep it stable so rebuilds update existing cards in place |
| `--media-map PREFIX=DIR` | Resolve image `src` prefixes to local dirs (repeatable, first match wins) |
| `--media-prefix PREFIX` | Prefix for flattened media filenames inside the apkg (default: `mcq-`) |
| `--model-name` / `--model-id` | Name/id of the dedicated note type |
| `--merge-basic` | Merge into *your* local Anki Basic note type (see below) |
| `--profile NAME` | Anki profile for `--merge-basic` (default: auto-detect) |

## Images in explanations

Explanation images are handled three ways:

- **`http(s)` URLs** are left inline; Anki loads them from the network.
- **Local paths** are resolved through `--media-map PREFIX=DIR` mappings — e.g. `--media-map "/img/=./images"` maps `src="/img/x/y.png"` to `./images/x/y.png`. The flag is repeatable; the first matching prefix wins. Matched files are copied into the `.apkg` under a flattened name derived from the full src path, so same-named files from different directories can't collide.
- **Unresolved images** are dropped from the card and listed on stderr at the end of the build, so nothing fails silently.

## Note type modes

**Default (shareable).** Cards use a dedicated note type (default name `MCQ`) with a stable id. No name collision with Anki's stock *Basic*, so imports never create a `Basic+` type, the bundled CSS is kept, and the deck imports identically for everyone. Use this whenever the deck is shared.

**`--merge-basic` (personal-only).** Matches *this machine's* Anki `Basic` note type by its private numeric id and exact field shape, so importing merges cards into your real Basic (no `+`). Anki keeps the destination note type's CSS on merge, so cards render with your own Basic styling. The id is minted per profile, so a deck built this way still becomes `Basic+` on anyone else's machine.

Why no apkg can universally land on everyone's Basic: Anki identifies note types by a private 64-bit id created at profile-creation time, not by name. No distributable file can carry an id matching every recipient's Basic.

If you want your existing Basic type to *look like* these cards, copy the template by hand into Anki's card editor from `src/mcq_to_anki/templates/` (`front.html`, `back.html`, `styling.css` — supports plain Basic cards and the generated MCQ markup).

## Library use

The CLI is a thin wrapper; everything is importable for custom pipelines:

```python
import json, tempfile
from pathlib import Path
from mcq_to_anki import MediaResolver, build_deck, make_model

rows = json.loads(Path("questions.json").read_text())
model, field_names = make_model()          # dedicated shareable note type
media = MediaResolver([("/img/", Path("./images"))])

with tempfile.TemporaryDirectory() as tmp:
    out, n_cards, n_expl = build_deck(
        rows, "My Deck", Path("my-deck.apkg"),
        model, field_names, media, stage_root=Path(tmp),
    )
print(f"{n_cards} cards ({n_expl} with explanations) -> {out}")
```

Lower-level pieces are exported too: `tiptap_to_html(doc, media)` converts a TipTap document to HTML, and `render_question(row, media)` renders one row to `(front_html, back_html, has_explanation)`.

## Development

```bash
git clone https://github.com/htlin222/mcq-to-anki && cd mcq-to-anki
uv sync                                          # create venv + install deps
uv run mcq-to-anki examples/sample-questions.json --out-dir /tmp
uv run examples/build-demo.py                    # regenerate demo/index.html after CSS edits
```

The card template lives in `src/mcq_to_anki/templates/` (`front.html`, `back.html`, `styling.css`) — edit there and rebuild.

## Citation

If you use this project, please cite it:

**BibTeX:**

```bibtex
@software{lin2026mcqtoanki,
  author = {Lin, Hsieh-Ting},
  title = {mcq-to-anki: Build styled Anki decks from multiple-choice question JSON},
  year = {2026},
  url = {https://github.com/htlin222/mcq-to-anki},
  version = {0.1.0}
}
```

<details>
<summary>AMA format</summary>

Lin HT. mcq-to-anki: Build styled Anki decks from multiple-choice question JSON. Published online 2026. https://github.com/htlin222/mcq-to-anki

</details>

<details>
<summary>APA format</summary>

Lin, H.-T. (2026). *mcq-to-anki: Build styled Anki decks from multiple-choice question JSON* (Version 0.1.0) [Computer software]. https://github.com/htlin222/mcq-to-anki

</details>

## License

This project is licensed under the [MIT License](LICENSE).
