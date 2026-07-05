#!/usr/bin/env python3
"""kb_viewer.py — Markdown知見DBから単一HTMLビューアを生成する。

使い方:
    python3 kb_viewer.py <knowledgeディレクトリ> [-o 出力先.html]

knowledge/ 配下の *.md (INDEX.md除く) から `## KB-XXXX:` 形式のエントリを
パースし、検索・フィルタ可能なスタンドアロンHTMLを出力する。依存なし。
"""
import argparse
import html
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ENTRY_RE = re.compile(r"^##\s+(KB-\d+)\s*[::]\s*(.+)$")
FIELD_RE = re.compile(r"^-\s*\**([^*::]+)\**\s*[::]\s*(.*)$")

FIELD_MAP = {
    "結論": "conclusion", "ソース": "sources", "検索アンカー": "anchor",
    "調査日": "date", "会話": "session", "タグ": "tags", "メモ": "note",
}


def parse_entries(root: Path):
    entries = []
    for md in sorted(root.rglob("*.md")):
        if md.name in ("INDEX.md", "README.md"):
            continue
        rel = md.relative_to(root)
        category = rel.parts[0] if len(rel.parts) > 1 else "(root)"
        cur = None
        for line in md.read_text(encoding="utf-8", errors="replace").splitlines():
            m = ENTRY_RE.match(line)
            if m:
                cur = {"id": m.group(1), "title": m.group(2).strip(),
                       "file": str(rel), "category": category,
                       "conclusion": "", "sources": [], "anchor": "",
                       "date": "", "session": "", "tags": "", "note": ""}
                entries.append(cur)
                continue
            if cur is None:
                continue
            fm = FIELD_RE.match(line.strip())
            if fm:
                key = FIELD_MAP.get(fm.group(1).strip())
                val = fm.group(2).strip()
                if key == "sources":
                    cur["sources"].append(val)
                elif key:
                    cur[key] = val
    return entries


def source_type(src: str) -> str:
    return "web" if re.search(r"https?://", src) else "local"


def build_html(entries, title="知見DB"):
    for e in entries:
        e["anchor"] = e["anchor"].strip("`")
        e["stypes"] = sorted({source_type(s) for s in e["sources"]}) or ["-"]
    data = json.dumps(entries, ensure_ascii=False)
    cats = sorted({e["category"] for e in entries})
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    cat_json = json.dumps(cats, ensure_ascii=False)
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(title)}</title>
<style>
:root {{
  --ink:#1d2129; --sub:#6b7280; --line:#e2e4e9; --paper:#fdfdfc;
  --card:#ffffff; --hit:#fff3a3; --hit-ink:#5c4a00; --accent:#2456a6;
  --local:#0e7a5f; --web:#7549b8;
}}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--paper); color:var(--ink);
  font:15px/1.65 "Hiragino Sans","Noto Sans JP",system-ui,sans-serif; }}
header {{ padding:28px 32px 18px; border-bottom:1px solid var(--line); }}
h1 {{ margin:0 0 2px; font-size:21px; letter-spacing:.02em; }}
.meta {{ color:var(--sub); font-size:12.5px; }}
.controls {{ display:flex; flex-wrap:wrap; gap:10px; align-items:center;
  padding:14px 32px; border-bottom:1px solid var(--line); background:var(--card);
  position:sticky; top:0; z-index:5; }}
#q {{ flex:1 1 260px; max-width:420px; padding:8px 12px; font-size:14px;
  border:1px solid var(--line); border-radius:6px; background:var(--paper); }}
#q:focus {{ outline:2px solid var(--accent); outline-offset:1px; }}
.chip {{ padding:5px 12px; font-size:12.5px; border:1px solid var(--line);
  border-radius:99px; background:var(--paper); cursor:pointer; color:var(--sub); }}
.chip.on {{ background:var(--ink); color:#fff; border-color:var(--ink); }}
#count {{ margin-left:auto; color:var(--sub); font-size:12.5px; }}
main {{ padding:20px 32px 60px; max-width:1080px; }}
.entry {{ background:var(--card); border:1px solid var(--line); border-radius:8px;
  padding:16px 20px 14px; margin-bottom:14px; }}
.entry-head {{ display:flex; gap:12px; align-items:baseline; flex-wrap:wrap; }}
.kbid {{ font:12px/1 ui-monospace,Menlo,monospace; color:var(--sub);
  border:1px solid var(--line); border-radius:4px; padding:3px 6px; white-space:nowrap; }}
.title {{ font-weight:600; font-size:15.5px; }}
.conc {{ margin:8px 0 10px; color:#333a45; }}
.row {{ display:flex; gap:8px; font-size:13px; margin:3px 0; align-items:baseline; }}
.k {{ color:var(--sub); min-width:5.5em; flex-shrink:0; }}
.src a {{ color:var(--accent); word-break:break-all; }}
.badge {{ font-size:11px; padding:1px 7px; border-radius:99px; margin-left:6px;
  border:1px solid currentColor; }}
.badge.local {{ color:var(--local); }} .badge.web {{ color:var(--web); }}
.anchor {{ font:12.5px ui-monospace,Menlo,monospace; background:var(--hit);
  color:var(--hit-ink); padding:2px 7px; border-radius:3px; cursor:pointer;
  border:none; box-shadow:0 0 0 1px #e8d76a inset; }}
.anchor:hover {{ filter:brightness(.96); }}
.anchor.copied::after {{ content:" ✓ コピー済"; font-size:11px; }}
.foot {{ margin-top:8px; color:var(--sub); font-size:12px; display:flex;
  gap:14px; flex-wrap:wrap; }}
.empty {{ color:var(--sub); text-align:center; padding:60px 0; }}
mark {{ background:var(--hit); color:inherit; padding:0 1px; }}
@media (max-width:640px) {{ header,.controls,main {{ padding-left:16px; padding-right:16px; }} }}
</style></head><body>
<header>
  <h1>{html.escape(title)}</h1>
  <div class="meta">エントリ {len(entries)} 件 ・ 生成 {generated} ・ <span style="background:var(--hit);padding:0 4px;border-radius:3px;">黄色のアンカー</span>をクリックでコピー → ソース側で Ctrl+F</div>
</header>
<div class="controls">
  <input id="q" type="search" placeholder="全文検索(結論・ソース・タグ・アンカー)" autofocus>
  <span id="catchips"></span>
  <button class="chip stype" data-v="local">local</button>
  <button class="chip stype" data-v="web">web</button>
  <span id="count"></span>
</div>
<main id="list"></main>
<script>
const DATA = {data};
const CATS = {cat_json};
let q = "", cat = null, stype = null;
const norm = s => (s||"").toLowerCase();
const esc = s => s.replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
const hl = (s) => {{
  const e = esc(s||"");
  if (!q) return e;
  try {{ return e.replace(new RegExp("(" + q.replace(/[.*+?^${{}}()|[\\]\\\\]/g,"\\\\$&") + ")","gi"), "<mark>$1</mark>"); }}
  catch {{ return e; }}
}};
function srcHtml(s) {{
  const isWeb = /https?:\\/\\//.test(s);
  const badge = `<span class="badge ${{isWeb?"web":"local"}}">${{isWeb?"web":"local"}}</span>`;
  const m = s.match(/https?:\\/\\/[^\\s)]+/);
  if (m) {{
    const url = m[0];
    return s.replace(url, `<a href="${{esc(url)}}" target="_blank" rel="noopener">${{hl(url)}}</a>`) + badge;
  }}
  return hl(s) + badge;
}}
function render() {{
  const list = document.getElementById("list");
  const hits = DATA.filter(e => {{
    if (cat && e.category !== cat) return false;
    if (stype && !e.stypes.includes(stype)) return false;
    if (!q) return true;
    const hay = norm([e.id,e.title,e.conclusion,e.anchor,e.tags,e.session,e.note,e.sources.join(" ")].join(" "));
    return hay.includes(norm(q));
  }});
  document.getElementById("count").textContent = hits.length + " / " + DATA.length + " 件";
  if (!hits.length) {{ list.innerHTML = '<div class="empty">該当する知見がありません</div>'; return; }}
  list.innerHTML = hits.map(e => `
    <article class="entry">
      <div class="entry-head"><span class="kbid">${{e.id}}</span><span class="title">${{hl(e.title)}}</span></div>
      <div class="conc">${{hl(e.conclusion)}}</div>
      ${{e.sources.map(s => `<div class="row src"><span class="k">ソース</span><span>${{srcHtml(s)}}</span></div>`).join("")}}
      ${{e.anchor ? `<div class="row"><span class="k">アンカー</span><button class="anchor" data-a="${{esc(e.anchor)}}" title="クリックでコピー">${{hl(e.anchor)}}</button></div>` : ""}}
      <div class="foot">
        <span>分類: ${{esc(e.category)}}</span><span>調査日: ${{esc(e.date||"-")}}</span>
        ${{e.tags ? `<span>タグ: ${{hl(e.tags)}}</span>` : ""}}
        ${{e.session ? `<span>会話: ${{hl(e.session)}}</span>` : ""}}
        <span>${{esc(e.file)}}</span>
      </div>
    </article>`).join("");
}}
document.getElementById("catchips").innerHTML =
  CATS.map(c => `<button class="chip cat" data-v="${{esc(c)}}">${{esc(c)}}</button>`).join(" ");
document.addEventListener("click", ev => {{
  const t = ev.target;
  if (t.classList.contains("cat")) {{
    cat = (cat === t.dataset.v) ? null : t.dataset.v;
    document.querySelectorAll(".cat").forEach(b => b.classList.toggle("on", b.dataset.v === cat));
    render();
  }} else if (t.classList.contains("stype")) {{
    stype = (stype === t.dataset.v) ? null : t.dataset.v;
    document.querySelectorAll(".stype").forEach(b => b.classList.toggle("on", b.dataset.v === stype));
    render();
  }} else if (t.classList.contains("anchor")) {{
    navigator.clipboard.writeText(t.dataset.a).then(() => {{
      t.classList.add("copied"); setTimeout(() => t.classList.remove("copied"), 1200);
    }});
  }}
}});
document.getElementById("q").addEventListener("input", ev => {{ q = ev.target.value.trim(); render(); }});
render();
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser(description="Markdown知見DB → HTMLビューア")
    ap.add_argument("root", help="knowledge ディレクトリのパス")
    ap.add_argument("-o", "--out", help="出力HTMLパス(既定: <root>/viewer.html)")
    args = ap.parse_args()
    root = Path(args.root).expanduser().resolve()
    if not root.is_dir():
        sys.exit(f"エラー: ディレクトリが見つかりません: {root}")
    entries = parse_entries(root)
    out = Path(args.out) if args.out else root / "viewer.html"
    out.write_text(build_html(entries), encoding="utf-8")
    print(f"生成しました: {out} ({len(entries)}件)")


if __name__ == "__main__":
    main()
