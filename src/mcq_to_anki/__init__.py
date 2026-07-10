"""mcq-to-anki: build styled Anki decks from multiple-choice question JSON."""

__version__ = "0.1.0"

from .builder import (  # noqa: F401
    MediaResolver,
    build_deck,
    discover_local_basic,
    make_model,
    render_question,
    tiptap_to_html,
)
