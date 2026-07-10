#!/usr/bin/env bash
# Example: export a question bank from a Cloudflare D1 database (via wrangler)
# into the JSON shape mcq-to-anki expects, then build per-year decks.
#
# This mirrors how the tool is used in the hema-2026 project: questions live
# in a `questions` table, wiki explanations (TipTap JSON) in `explanations`.
#
# Usage: ./export-d1.sh <d1-db-name> <year> [--local]
set -euo pipefail

DB=$1
YEAR=$2
SCOPE=${3:---remote}

SQL="SELECT q.id, q.year, q.number, q.\"group\", q.stem, q.options_json,
     q.answer, COALESCE(e.content_json,'') expl
     FROM questions q LEFT JOIN explanations e ON e.question_id=q.id
     WHERE q.year=$YEAR ORDER BY q.number"

# wrangler prints a banner before the JSON; extract from the first '[' on.
pnpm exec wrangler d1 execute "$DB" "$SCOPE" --json --command "$SQL" \
  | python3 -c '
import json, sys
out = sys.stdin.read()
start = min(i for i in (out.find("["), out.find("{")) if i >= 0)
rows = json.loads(out[start:])[0]["results"]
for r in rows:
    if not r["expl"]:
        del r["expl"]
json.dump(rows, sys.stdout, ensure_ascii=False)
' > "questions-$YEAR.json"

# Images referenced as /img/years/<year>/<file> live under years/<year>/images/.
uvx mcq-to-anki "questions-$YEAR.json" \
  --deck "血專::${YEAR}年" \
  --guid-ns hema-2026 \
  --media-prefix hema- \
  --media-map "/img/years/$YEAR/=./years/$YEAR/images" \
  --media-map "/img/=./"
