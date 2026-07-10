"""Command-line interface: one input JSON file -> one .apkg deck."""

import argparse
import json
import sys
import tempfile
from pathlib import Path

from .builder import (
    DEFAULT_GUID_NS,
    DEFAULT_MODEL_ID,
    DEFAULT_MODEL_NAME,
    MediaResolver,
    build_deck,
    discover_local_basic,
    make_model,
)


def parse_media_map(spec: str) -> tuple[str, Path]:
    if "=" not in spec:
        sys.exit(f"--media-map expects SRC_PREFIX=LOCAL_DIR, got: {spec}")
    prefix, root = spec.split("=", 1)
    return prefix, Path(root)


def main() -> None:
    ap = argparse.ArgumentParser(
        prog="mcq-to-anki",
        description="Build styled Anki decks (.apkg) from multiple-choice question JSON",
    )
    ap.add_argument("inputs", nargs="+", type=Path,
                    help="JSON file(s), each an array of question rows -> one deck per file")
    ap.add_argument("--deck", default="{stem}",
                    help="deck name; '{stem}' expands to the input filename stem "
                         "(use '::' for Anki subdecks, e.g. 'Bank::{stem}')")
    ap.add_argument("--out-dir", type=Path, default=Path("."),
                    help="output directory for .apkg files (default: cwd)")
    ap.add_argument("--guid-ns", default=DEFAULT_GUID_NS,
                    help="guid namespace: same ns + question id = same card on re-import "
                         f"(default: {DEFAULT_GUID_NS})")
    ap.add_argument("--model-name", default=DEFAULT_MODEL_NAME,
                    help=f"dedicated note type name (default: {DEFAULT_MODEL_NAME})")
    ap.add_argument("--model-id", type=int, default=DEFAULT_MODEL_ID,
                    help="dedicated note type id; keep stable across rebuilds")
    ap.add_argument("--media-map", action="append", default=[], metavar="PREFIX=DIR",
                    help="map image src prefix to a local dir, e.g. '/img/=./images' (repeatable)")
    ap.add_argument("--media-prefix", default="mcq-",
                    help="prefix for flattened media filenames inside the apkg (default: mcq-)")
    ap.add_argument("--merge-basic", action="store_true",
                    help="match local Anki 'Basic' (id+fields) so import merges into it (personal-only)")
    ap.add_argument("--profile",
                    help="Anki profile name for --merge-basic (default: auto-detect)")
    args = ap.parse_args()

    if args.merge_basic:
        basic = discover_local_basic(args.profile)
        if basic is None:
            sys.exit("--merge-basic: no local Anki 'Basic' note type found. "
                     "Run without the flag for the dedicated shareable note type.")
        model, field_names = make_model(basic)
        print(f"note type: merge into local Basic  profile={basic['profile']}  "
              f"id={basic['id']}  fields={field_names}")
        print("  note: delete any old 'Basic+' note type before importing, "
              "or same-guid cards stay stuck on Basic+.")
    else:
        model, field_names = make_model(None, args.model_name, args.model_id)
        print(f"note type: {args.model_name} (dedicated, shareable, no Basic+)")

    mappings = [parse_media_map(s) for s in args.media_map]
    all_missing: set[str] = set()
    with tempfile.TemporaryDirectory(prefix="mcq-anki-media-") as tmp:
        stage_root = Path(tmp)
        for src in args.inputs:
            rows = json.loads(src.read_text())
            if not isinstance(rows, list):
                sys.exit(f"{src}: expected a JSON array of question rows")
            deck_name = args.deck.replace("{stem}", src.stem)
            media = MediaResolver(mappings, args.media_prefix)
            out = args.out_dir / f"{deck_name.replace('::', '-')}.apkg"
            out, n, n_expl = build_deck(
                rows, deck_name, out, model, field_names, media, stage_root,
                guid_ns=args.guid_ns,
            )
            all_missing |= media.missing
            print(f"{out}: {n} cards, {n_expl} with explanation, "
                  f"{out.stat().st_size / 1e6:.1f} MB")

    if all_missing:
        print(f"\n{len(all_missing)} image(s) not found locally (dropped):", file=sys.stderr)
        for s in sorted(all_missing):
            print(f"  {s}", file=sys.stderr)


if __name__ == "__main__":
    main()
