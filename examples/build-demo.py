#!/usr/bin/env python3
"""Regenerate demo/index.html from the real card assets.

The preview inlines templates/styling.css verbatim (the single source of
truth) and renders one sample question through builder.render_question, so
the demo can never drift from what an actual .apkg card looks like.

Usage:  python3 examples/build-demo.py   (or: uv run examples/build-demo.py)
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mcq_to_anki.builder import MediaResolver, render_question  # noqa: E402

CSS = (ROOT / "src/mcq_to_anki/templates/styling.css").read_text()

QUESTION = {
    "id": "114-001",
    "stem": "Which statement is wrong about the prognostic factors for adult "
            "acute lymphoblastic leukemia (ALL)?",
    "options": [
        {"key": "A", "text": "Failure to achieve complete remission within 4 weeks is "
                             "regarded as an unfavorable factor in most adult ALL studies."},
        {"key": "B", "text": "Persistence of leukemic blasts between days 7 and 21 of "
                             "induction was considered an unfavorable factor."},
        {"key": "C", "text": "Early persistence of leukemic blasts in peripheral blood 7 days "
                             "after starting induction reflects chemotherapy resistance."},
        {"key": "D", "text": "MRD assessment by RQ-PCR for BCR::ABL1 in Ph-positive ALL is "
                             "prognostic during and after therapy and after HSCT."},
        {"key": "E", "text": "In E1910, adding blinatumomab to consolidation in adults in "
                             "MRD-negative remission from BCP-ALL improved overall survival."},
    ],
    "answer": "A",
    "expl_html": (
        "<h2>重點</h2>"
        "<p>題目問的是 <b>錯誤</b> 的敘述。MRD 監測已成為成人 ALL 的獨立預後指標。</p>"
        "<h2>正解 (A)</h2>"
        "<p><b>選項 A 看似正確</b>,但把「4 週」當絕對分界過度簡化,忽略不同 "
        "protocol 誘導期長度差異;MRD 時代形態學 CR 的時間點已不如 MRD 狀態重要。</p>"
        "<h2>其他選項</h2>"
        "<ul>"
        "<li><b>B / C（正確）:</b> 誘導期持續存在白血病細胞提示化療阻力。</li>"
        "<li><b>D（正確）:</b> Ph+ ALL 以 TKI 合併化療,3 個月達分子完全緩解者 RFS 可達 <i>71%</i>。</li>"
        "<li><b>E（正確）:</b> E1910 3 年 OS 85% vs 68%(HR 0.41,P=0.002)。</li>"
        "</ul>"
        "<blockquote>MRD 監測是 ALL 治療反應評估的核心標準。</blockquote>"
        '<p>參考:<a href="https://doi.org/10.1056/nejmoa2312948">Litzow et al. NEJM 2024</a></p>'
    ),
}

media = MediaResolver([])
front, back, _ = render_question(QUESTION, media)

HTML = f"""<!doctype html>
<html lang="zh-Hant">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>mcq-to-anki card preview</title>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Arial, sans-serif;
    }}
    .toolbar {{
      position: sticky; top: 0; z-index: 10;
      display: flex; gap: 12px; align-items: center;
      padding: 10px 16px;
      background: #181825; color: #cdd6f4;
      font-size: 13px;
    }}
    .toolbar strong {{ font-weight: 700; }}
    .toolbar .spacer {{ flex: 1; }}
    .toolbar button {{
      padding: 5px 12px; border: 1px solid #45475a; border-radius: 6px;
      background: #313244; color: #cdd6f4; font: inherit; cursor: pointer;
    }}
    .toolbar button.active {{ background: #89b4fa; color: #1e1e2e; border-color: #89b4fa; }}
    .demo {{ display: grid; grid-template-columns: minmax(0,1fr) minmax(0,1fr); }}
    .demo-view {{ min-width: 0; min-height: calc(100vh - 41px); }}
    .demo-label {{
      padding: 6px 16px; font-size: 12px; letter-spacing: .04em;
      text-transform: uppercase; opacity: .6;
      border-bottom: 1px solid var(--ctp-surface0);
    }}
    @media (max-width: 920px) {{ .demo {{ display: block; }} }}

/* ===== the real card CSS, inlined verbatim from templates/styling.css ===== */
{CSS}
  </style>
</head>
<body>
  <div class="toolbar">
    <strong>mcq-to-anki</strong> card preview
    <span class="spacer"></span>
    <button id="toggle" type="button">切換全暗 / 全亮</button>
  </div>
  <main class="demo">
    <section class="demo-view card" data-side="light">
      <div class="demo-label">Front · Latte</div>
      <main class="anki-note anki-note--front">
        <div class="field field-front">{front}</div>
      </main>
    </section>
    <section class="demo-view card nightMode" data-side="dark">
      <div class="demo-label">Back · Mocha (night)</div>
      <main class="anki-note anki-note--back">
        <section class="field field-front field-front--review">{front}</section>
        <section id="answer" class="field field-back">{back}</section>
      </main>
    </section>
  </main>
  <script>
    // Cycle: split (front light / back dark) -> all dark -> all light -> split
    const views = [...document.querySelectorAll('.demo-view')];
    const modes = ['split', 'dark', 'light'];
    let i = 0;
    document.getElementById('toggle').addEventListener('click', () => {{
      i = (i + 1) % modes.length;
      const m = modes[i];
      views.forEach(v => {{
        const night = m === 'dark' || (m === 'split' && v.dataset.side === 'dark');
        v.classList.toggle('nightMode', night);
      }});
    }});
  </script>
</body>
</html>
"""

out = ROOT / "demo" / "index.html"
out.parent.mkdir(exist_ok=True)
out.write_text(HTML)
print(f"wrote {out} ({len(HTML)} bytes)")
