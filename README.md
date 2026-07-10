[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![GitHub stars](https://img.shields.io/github/stars/htlin222/mcq-to-anki)](https://github.com/htlin222/mcq-to-anki/stargazers)
[![Python](https://img.shields.io/badge/Python-%3E%3D3.10-3776AB.svg?logo=python&logoColor=white)](https://www.python.org)

# mcq-to-anki

Build styled Anki decks (`.apkg`) from multiple-choice question JSON. Front = stem + options; Back = correct answer + explanation. Explanations may be [TipTap/ProseMirror](https://tiptap.dev) JSON documents (converted to HTML, referenced images bundled into the package) or raw HTML. Cards ship with a clean [Catppuccin](https://catppuccin.com)-themed template with automatic night-mode support.

Extracted from a board-exam study system where a community question bank lives in a SQL database and wiki-style explanations are TipTap documents — but the input is plain JSON, so any MCQ source works.

## Quick Start

```bash
uvx mcq-to-anki examples/sample-questions.json --deck "My Bank::{stem}"
# -> sample-questions deck as "My Bank-sample-questions.apkg"
```

Or from a checkout: `uv run mcq-to-anki <questions.json>`.

**Preview the card style:** open [`demo/index.html`](demo/index.html) in a browser (front in light *Latte*, back in dark *Mocha*, with a light/dark toggle). It inlines the real `templates/styling.css`, so it always matches an actual card. Regenerate after editing the CSS with `uv run examples/build-demo.py`.

Each input JSON file is an array of question rows and becomes one deck:

```jsonc
{
  "id": "114-001",              // stable unique id -> Anki guid (re-import updates, not duplicates)
  "stem": "Question text…",
  "options": [{ "key": "A", "text": "…" }],  // or "options_json": a JSON string of the same
  "answer": "B",
  "expl": { "type": "doc", "content": [] },  // TipTap JSON (object or string), optional
  "expl_html": "<p>…</p>"       // raw HTML alternative, wins over expl
}
```

### Options

| Flag | Meaning |
|---|---|
| `--deck NAME` | Deck name; `{stem}` expands to the input filename stem, `::` makes subdecks |
| `--out-dir DIR` | Where `.apkg` files land |
| `--guid-ns NS` | Guid namespace — keep it stable so rebuilds update existing cards in place |
| `--media-map PREFIX=DIR` | Resolve image `src` prefixes to local dirs (repeatable, first match wins) |
| `--model-name` / `--model-id` | Name/id of the dedicated note type |
| `--merge-basic` | Merge into *your* local Anki Basic note type (see below) |
| `--profile NAME` | Anki profile for `--merge-basic` (default: auto-detect) |

See `examples/export-d1.sh` for a full pipeline exporting from a Cloudflare D1 database with wrangler.

## Note type modes

**Default (shareable).** Cards use a dedicated note type (default name `MCQ`) with a stable id. No name collision with Anki's stock *Basic*, so imports never create a `Basic+` type, the bundled CSS is kept, and the deck imports identically for everyone. Use this whenever the deck is shared.

**`--merge-basic` (personal-only).** Matches *this machine's* Anki `Basic` note type by its private numeric id and exact field shape, so importing merges cards into your real Basic (no `+`). Anki keeps the destination note type's CSS on merge, so cards render with your own Basic styling. The id is minted per profile, so a deck built this way still becomes `Basic+` on anyone else's machine.

Why no apkg can universally land on everyone's Basic: Anki identifies note types by a private 64-bit id created at profile-creation time, not by name. No distributable file can carry an id matching every recipient's Basic.

If you want your existing Basic type to *look like* these cards, copy the template by hand into Anki's card editor from `src/mcq_to_anki/templates/` (`front.html`, `back.html`, `styling.css` — supports plain Basic cards and the generated MCQ markup).

## Library use

```python
from mcq_to_anki import MediaResolver, build_deck, make_model
```

`build_deck(rows, deck_name, out, model, field_names, media, stage_root, guid_ns=…)` is the core; `tiptap_to_html` and `render_question` are importable for custom pipelines.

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
