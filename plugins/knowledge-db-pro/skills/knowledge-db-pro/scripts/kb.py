#!/usr/bin/env python3
"""kb.py — SQLiteベースの知見DB CLI(標準ライブラリのみ・依存なし)

サブコマンド:
  init        DBを初期化 (<root>/.kb/knowledge.db)
  add         知見を追加
  search      全文検索(FTS5 trigram、なければLIKEに自動フォールバック)
  show        エントリ詳細を表示
  list        一覧(新しい順)
  update      エントリを更新
  delete      エントリを削除
  import-md   Markdown版知見DB(knowledge/)から取り込み
  export-md   Markdownミラーを書き出し(人間が読む用・git diff用)
  viewer      スタンドアロンHTMLビューアを生成
  stats       件数などの統計

DBの場所の解決順: --db 引数 > 環境変数 KB_DB > カレントから上方向に .kb/knowledge.db を探索
検索結果は意図的にコンパクト(1行/件)。詳細は `show ID` で取る(トークン節約)。
"""
import argparse
import html
import json
import os
import re
import sqlite3
import sys
from datetime import date, datetime
from pathlib import Path

# ---------------------------------------------------------------- DB基盤

SCHEMA = """
CREATE TABLE IF NOT EXISTS entries(
  id INTEGER PRIMARY KEY,
  title TEXT NOT NULL,
  conclusion TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'tech',
  tags TEXT NOT NULL DEFAULT '',
  session TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sources(
  id INTEGER PRIMARY KEY,
  entry_id INTEGER NOT NULL REFERENCES entries(id) ON DELETE CASCADE,
  location TEXT NOT NULL,
  source_type TEXT NOT NULL,
  anchor TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY, value TEXT);
"""


def find_db(explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser()
    env = os.environ.get("KB_DB")
    if env:
        return Path(env).expanduser()
    cur = Path.cwd()
    for p in [cur, *cur.parents]:
        cand = p / ".kb" / "knowledge.db"
        if cand.exists():
            return cand
    sys.exit("エラー: 知見DBが見つかりません。`kb.py init --root <プロジェクトルート>` で初期化するか --db で指定してください。")


def connect(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys=ON")
    return con


def fts_mode(con) -> str:
    row = con.execute("SELECT value FROM meta WHERE key='fts'").fetchone()
    return row["value"] if row else "like"


def init_fts(con) -> str:
    """FTS5 trigram → FTS5 unicode61 → LIKE の順で試す。"""
    for mode, tok in (("trigram", "tokenize='trigram'"), ("unicode61", "")):
        try:
            con.execute(
                f"CREATE VIRTUAL TABLE IF NOT EXISTS entries_fts USING fts5("
                f"title, conclusion, tags, note, srcs, entry_id UNINDEXED{',' + tok if tok else ''})")
            return mode
        except sqlite3.OperationalError:
            continue
    return "like"


def fts_text_of(con, eid: int):
    e = con.execute("SELECT * FROM entries WHERE id=?", (eid,)).fetchone()
    srcs = con.execute("SELECT location, anchor FROM sources WHERE entry_id=?", (eid,)).fetchall()
    src_text = " ".join(f"{s['location']} {s['anchor']}" for s in srcs)
    return e, src_text


def fts_sync(con, eid: int, delete_only=False):
    if fts_mode(con) == "like":
        return
    con.execute("DELETE FROM entries_fts WHERE entry_id=?", (eid,))
    if delete_only:
        return
    e, src_text = fts_text_of(con, eid)
    con.execute(
        "INSERT INTO entries_fts(title, conclusion, tags, note, srcs, entry_id) VALUES (?,?,?,?,?,?)",
        (e["title"], e["conclusion"], e["tags"], e["note"], src_text, eid))


def kbid(n: int) -> str:
    return f"KB-{n:04d}"


def parse_id(s: str) -> int:
    m = re.search(r"(\d+)", s)
    if not m:
        sys.exit(f"エラー: IDを解釈できません: {s}")
    return int(m.group(1))


def stype_of(location: str) -> str:
    return "web" if re.match(r"https?://", location) else "local"


def parse_source_arg(raw: str):
    """'場所 :: アンカー' 形式。アンカーは省略可。"""
    if "::" in raw:
        loc, anchor = raw.split("::", 1)
    else:
        loc, anchor = raw, ""
    loc, anchor = loc.strip(), anchor.strip().strip("`")
    return loc, stype_of(loc), anchor

# ---------------------------------------------------------------- コマンド


def cmd_init(args):
    root = Path(args.root).expanduser().resolve()
    dbdir = root / ".kb"
    dbdir.mkdir(parents=True, exist_ok=True)
    path = dbdir / "knowledge.db"
    con = connect(path)
    con.executescript(SCHEMA)
    mode = init_fts(con)
    con.execute("INSERT OR REPLACE INTO meta(key,value) VALUES('fts',?)", (mode,))
    con.commit()
    print(f"初期化しました: {path} (検索モード: {mode})")


def cmd_add(args):
    con = connect(find_db(args.db))
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cur = con.execute(
        "INSERT INTO entries(title,conclusion,category,tags,session,note,created_at,updated_at)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (args.title, args.conclusion, args.category, args.tags or "",
         args.session or "", args.note or "", now, now))
    eid = cur.lastrowid
    for raw in args.source or []:
        loc, st, anchor = parse_source_arg(raw)
        con.execute("INSERT INTO sources(entry_id,location,source_type,anchor) VALUES (?,?,?,?)",
                    (eid, loc, st, anchor))
    fts_sync(con, eid)
    con.commit()
    print(f"追加しました: {kbid(eid)}: {args.title}")


def _compact_line(con, e) -> str:
    src = con.execute("SELECT location, source_type FROM sources WHERE entry_id=? LIMIT 1",
                      (e["id"],)).fetchone()
    s = f"{src['location']} ({src['source_type']})" if src else "(ソースなし)"
    concl = e["conclusion"].splitlines()[0]
    if len(concl) > 60:
        concl = concl[:60] + "…"
    return f"[{kbid(e['id'])}] ({e['category']}) {e['title']} — {concl} | {s} | {e['updated_at'][:10]}"


def _search_like(con, query, category, limit):
    terms = query.split()
    where, params = [], []
    for t in terms:
        where.append("""(e.title LIKE ? OR e.conclusion LIKE ? OR e.tags LIKE ? OR e.note LIKE ?
          OR EXISTS(SELECT 1 FROM sources s WHERE s.entry_id=e.id
                    AND (s.location LIKE ? OR s.anchor LIKE ?)))""")
        params += [f"%{t}%"] * 6
    if category:
        where.append("e.category=?")
        params.append(category)
    sql = f"SELECT e.* FROM entries e WHERE {' AND '.join(where)} ORDER BY e.updated_at DESC LIMIT ?"
    return con.execute(sql, params + [limit]).fetchall()


def cmd_search(args):
    con = connect(find_db(args.db))
    mode = fts_mode(con)
    rows = []
    if mode != "like":
        terms = [t for t in args.query.split() if (mode != "trigram" or len(t) >= 3)]
        if terms:
            match = " AND ".join('"' + t.replace('"', '""') + '"' for t in terms)
            try:
                sql = ("SELECT e.* FROM entries_fts f JOIN entries e ON e.id=f.entry_id "
                       "WHERE entries_fts MATCH ?")
                params = [match]
                if args.category:
                    sql += " AND e.category=?"
                    params.append(args.category)
                sql += " ORDER BY bm25(entries_fts) LIMIT ?"
                rows = con.execute(sql, params + [args.limit]).fetchall()
            except sqlite3.OperationalError:
                rows = []
    if not rows:  # FTS未使用・短い語・ヒットなし → LIKEフォールバック
        rows = _search_like(con, args.query, args.category, args.limit)
    if not rows:
        print("該当なし(DB未登録。通常の調査に進み、終わったら add で保存してください)")
        return
    print(f"{len(rows)}件ヒット(詳細は `kb.py show <ID>`):")
    for e in rows:
        print(_compact_line(con, e))


def cmd_show(args):
    con = connect(find_db(args.db))
    eid = parse_id(args.id)
    e = con.execute("SELECT * FROM entries WHERE id=?", (eid,)).fetchone()
    if not e:
        sys.exit(f"エラー: {kbid(eid)} は存在しません")
    print(f"## {kbid(eid)}: {e['title']}")
    print(f"- 結論: {e['conclusion']}")
    for s in con.execute("SELECT * FROM sources WHERE entry_id=?", (eid,)):
        print(f"- ソース: {s['location']} ({s['source_type']})")
        if s["anchor"]:
            print(f"  - 検索アンカー: `{s['anchor']}`")
    print(f"- 分類: {e['category']}" + (f" / タグ: {e['tags']}" if e["tags"] else ""))
    print(f"- 調査日: {e['created_at'][:10]} / 更新: {e['updated_at'][:10]}")
    if e["session"]:
        print(f"- 会話: {e['session']}")
    if e["note"]:
        print(f"- メモ: {e['note']}")


def cmd_list(args):
    con = connect(find_db(args.db))
    sql, params = "SELECT * FROM entries", []
    if args.category:
        sql += " WHERE category=?"
        params.append(args.category)
    sql += " ORDER BY updated_at DESC LIMIT ?"
    for e in con.execute(sql, params + [args.limit]):
        print(_compact_line(con, e))


def cmd_update(args):
    con = connect(find_db(args.db))
    eid = parse_id(args.id)
    if not con.execute("SELECT 1 FROM entries WHERE id=?", (eid,)).fetchone():
        sys.exit(f"エラー: {kbid(eid)} は存在しません")
    sets, params = [], []
    for field in ("title", "conclusion", "category", "tags", "session", "note"):
        val = getattr(args, field)
        if val is not None:
            sets.append(f"{field}=?")
            params.append(val)
    if sets:
        sets.append("updated_at=?")
        params.append(datetime.now().strftime("%Y-%m-%d %H:%M"))
        con.execute(f"UPDATE entries SET {', '.join(sets)} WHERE id=?", params + [eid])
    if args.clear_sources:
        con.execute("DELETE FROM sources WHERE entry_id=?", (eid,))
    for raw in args.add_source or []:
        loc, st, anchor = parse_source_arg(raw)
        con.execute("INSERT INTO sources(entry_id,location,source_type,anchor) VALUES (?,?,?,?)",
                    (eid, loc, st, anchor))
    fts_sync(con, eid)
    con.commit()
    print(f"更新しました: {kbid(eid)}")


def cmd_delete(args):
    con = connect(find_db(args.db))
    eid = parse_id(args.id)
    fts_sync(con, eid, delete_only=True)
    n = con.execute("DELETE FROM entries WHERE id=?", (eid,)).rowcount
    con.commit()
    print(f"削除しました: {kbid(eid)}" if n else f"{kbid(eid)} は存在しません")


# ---------------------------------------------------------------- md入出力

ENTRY_RE = re.compile(r"^##\s+KB-(\d+)\s*[::]\s*(.+)$")
FIELD_RE = re.compile(r"^-\s*\**([^*::]+)\**\s*[::]\s*(.*)$")


def cmd_import_md(args):
    con = connect(find_db(args.db))
    root = Path(args.dir).expanduser()
    count = 0
    for md in sorted(root.rglob("*.md")):
        if md.name in ("INDEX.md", "README.md"):
            continue
        rel = md.relative_to(root)
        category = rel.parts[0] if len(rel.parts) > 1 else "tech"
        cur = None
        for line in md.read_text(encoding="utf-8", errors="replace").splitlines():
            m = ENTRY_RE.match(line)
            if m:
                now = datetime.now().strftime("%Y-%m-%d %H:%M")
                c = con.execute(
                    "INSERT INTO entries(title,conclusion,category,created_at,updated_at)"
                    " VALUES (?,?,?,?,?)", (m.group(2).strip(), "", category, now, now))
                cur = c.lastrowid
                count += 1
                continue
            if cur is None:
                continue
            fm = FIELD_RE.match(line.strip())
            if not fm:
                continue
            key, val = fm.group(1).strip(), fm.group(2).strip()
            if key == "結論":
                con.execute("UPDATE entries SET conclusion=? WHERE id=?", (val, cur))
            elif key == "ソース":
                loc = re.sub(r"\s*\((local|web)[^)]*\)\s*$", "", val)
                con.execute("INSERT INTO sources(entry_id,location,source_type) VALUES (?,?,?)",
                            (cur, loc, stype_of(loc)))
            elif key == "検索アンカー":
                con.execute(
                    "UPDATE sources SET anchor=? WHERE entry_id=? AND anchor=''", (val.strip("`"), cur))
            elif key == "タグ":
                con.execute("UPDATE entries SET tags=? WHERE id=?", (val, cur))
            elif key == "会話":
                con.execute("UPDATE entries SET session=? WHERE id=?", (val, cur))
            elif key == "調査日":
                d = re.match(r"(\d{4}-\d{2}-\d{2})", val)
                if d:
                    con.execute("UPDATE entries SET created_at=? WHERE id=?", (d.group(1), cur))
            elif key == "メモ":
                con.execute("UPDATE entries SET note=? WHERE id=?", (val, cur))
        # ファイル単位でFTS同期
    for (eid,) in con.execute("SELECT id FROM entries"):
        fts_sync(con, eid)
    con.commit()
    print(f"取り込みました: {count}件")


def cmd_export_md(args):
    con = connect(find_db(args.db))
    out = Path(args.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    index_lines = ["# 知見DB インデックス", "| ID | 分類 | 結論 | 調査日 | 更新 |",
                   "|---|---|---|---|---|"]
    by_cat: dict[str, list[str]] = {}
    for e in con.execute("SELECT * FROM entries ORDER BY id"):
        lines = [f"## {kbid(e['id'])}: {e['title']}", f"- 結論: {e['conclusion']}"]
        for s in con.execute("SELECT * FROM sources WHERE entry_id=?", (e["id"],)):
            lines.append(f"- ソース: {s['location']} ({s['source_type']})")
            if s["anchor"]:
                lines.append(f"- 検索アンカー: `{s['anchor']}`")
        lines.append(f"- 調査日: {e['created_at'][:10]} / 更新: {e['updated_at'][:10]}")
        if e["session"]:
            lines.append(f"- 会話: {e['session']}")
        if e["tags"]:
            lines.append(f"- タグ: {e['tags']}")
        if e["note"]:
            lines.append(f"- メモ: {e['note']}")
        by_cat.setdefault(e["category"], []).append("\n".join(lines))
        index_lines.append(
            f"| {kbid(e['id'])} | {e['category']} | {e['title']} | {e['created_at'][:10]} | {e['updated_at'][:10]} |")
    for cat, blocks in by_cat.items():
        (out / f"{cat}.md").write_text(f"# {cat}\n\n" + "\n\n".join(blocks) + "\n", encoding="utf-8")
    (out / "INDEX.md").write_text("\n".join(index_lines) + "\n", encoding="utf-8")
    print(f"書き出しました: {out}/ (INDEX.md + カテゴリ別md)")


def cmd_stats(args):
    con = connect(find_db(args.db))
    total = con.execute("SELECT COUNT(*) c FROM entries").fetchone()["c"]
    print(f"総件数: {total} / 検索モード: {fts_mode(con)}")
    for r in con.execute("SELECT category, COUNT(*) c FROM entries GROUP BY category ORDER BY c DESC"):
        print(f"  {r['category']}: {r['c']}件")
    r = con.execute("SELECT MAX(updated_at) m FROM entries").fetchone()
    if r["m"]:
        print(f"最終更新: {r['m']}")

# ---------------------------------------------------------------- ビューア


def cmd_viewer(args):
    con = connect(find_db(args.db))
    entries = []
    for e in con.execute("SELECT * FROM entries ORDER BY updated_at DESC"):
        srcs = [{"location": s["location"], "type": s["source_type"], "anchor": s["anchor"]}
                for s in con.execute("SELECT * FROM sources WHERE entry_id=?", (e["id"],))]
        entries.append({
            "id": kbid(e["id"]), "title": e["title"], "conclusion": e["conclusion"],
            "category": e["category"], "tags": e["tags"], "session": e["session"],
            "note": e["note"], "created": e["created_at"][:10], "updated": e["updated_at"][:10],
            "sources": srcs, "stypes": sorted({s["type"] for s in srcs}) or ["-"],
        })
    cats = sorted({e["category"] for e in entries})
    out = Path(args.out).expanduser() if args.out else find_db(args.db).parent / "viewer.html"
    out.write_text(build_html(entries, cats), encoding="utf-8")
    print(f"生成しました: {out} ({len(entries)}件)")


def build_html(entries, cats):
    data = json.dumps(entries, ensure_ascii=False)
    cat_json = json.dumps(cats, ensure_ascii=False)
    generated = datetime.now().strftime("%Y-%m-%d %H:%M")
    n = len(entries)
    return f"""<!DOCTYPE html>
<html lang="ja"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>知見DB</title>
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
.row {{ display:flex; gap:8px; font-size:13px; margin:3px 0; align-items:baseline; flex-wrap:wrap; }}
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
  <h1>知見DB</h1>
  <div class="meta">エントリ {n} 件 ・ 生成 {generated} ・ <span style="background:var(--hit);padding:0 4px;border-radius:3px;">黄色のアンカー</span>をクリックでコピー → ソース側で Ctrl+F</div>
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
const esc = s => (s||"").replace(/[&<>"]/g, c => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]));
const hl = (s) => {{
  const e = esc(s||"");
  if (!q) return e;
  try {{ return e.replace(new RegExp("(" + q.replace(/[.*+?^${{}}()|[\\]\\\\]/g,"\\\\$&") + ")","gi"), "<mark>$1</mark>"); }}
  catch {{ return e; }}
}};
function srcHtml(s) {{
  const badge = `<span class="badge ${{s.type}}">${{s.type}}</span>`;
  const body = s.type === "web"
    ? `<a href="${{esc(s.location)}}" target="_blank" rel="noopener">${{hl(s.location)}}</a>`
    : hl(s.location);
  const anchor = s.anchor
    ? ` <button class="anchor" data-a="${{esc(s.anchor)}}" title="クリックでコピー">${{hl(s.anchor)}}</button>` : "";
  return body + badge + anchor;
}}
function render() {{
  const list = document.getElementById("list");
  const hits = DATA.filter(e => {{
    if (cat && e.category !== cat) return false;
    if (stype && !e.stypes.includes(stype)) return false;
    if (!q) return true;
    const hay = norm([e.id, e.title, e.conclusion, e.tags, e.session, e.note,
      e.sources.map(s => s.location + " " + s.anchor).join(" ")].join(" "));
    return hay.includes(norm(q));
  }});
  document.getElementById("count").textContent = hits.length + " / " + DATA.length + " 件";
  if (!hits.length) {{ list.innerHTML = '<div class="empty">該当する知見がありません</div>'; return; }}
  list.innerHTML = hits.map(e => `
    <article class="entry">
      <div class="entry-head"><span class="kbid">${{e.id}}</span><span class="title">${{hl(e.title)}}</span></div>
      <div class="conc">${{hl(e.conclusion)}}</div>
      ${{e.sources.map(s => `<div class="row src"><span class="k">ソース</span><span>${{srcHtml(s)}}</span></div>`).join("")}}
      <div class="foot">
        <span>分類: ${{esc(e.category)}}</span>
        <span>調査日: ${{esc(e.created)}} / 更新: ${{esc(e.updated)}}</span>
        ${{e.tags ? `<span>タグ: ${{hl(e.tags)}}</span>` : ""}}
        ${{e.session ? `<span>会話: ${{hl(e.session)}}</span>` : ""}}
        ${{e.note ? `<span>メモ: ${{hl(e.note)}}</span>` : ""}}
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

# ---------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(description="SQLiteベース知見DB CLI")
    ap.add_argument("--db", help="DBファイルのパス(省略時: KB_DB環境変数 → 上方向探索)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="DBを初期化")
    p.add_argument("--root", default=".", help="プロジェクトルート(既定: カレント)")
    p.set_defaults(fn=cmd_init)

    p = sub.add_parser("add", help="知見を追加")
    p.add_argument("--title", required=True, help="結論を1行で(見出し)")
    p.add_argument("--conclusion", required=True, help="結論の詳細1〜2行")
    p.add_argument("--category", default="tech", help="tech / company / その他")
    p.add_argument("--source", action="append",
                   help="'場所 :: 検索アンカー' 形式。複数指定可。アンカー省略可")
    p.add_argument("--tags", help="カンマ区切りタグ")
    p.add_argument("--session", help="会話セッションIDまたは依頼内容1行")
    p.add_argument("--note", help="補足メモ")
    p.set_defaults(fn=cmd_add)

    p = sub.add_parser("search", help="全文検索(結果はコンパクト表示)")
    p.add_argument("query")
    p.add_argument("--category")
    p.add_argument("--limit", type=int, default=8)
    p.set_defaults(fn=cmd_search)

    p = sub.add_parser("show", help="エントリ詳細")
    p.add_argument("id", help="KB-0042 または 42")
    p.set_defaults(fn=cmd_show)

    p = sub.add_parser("list", help="一覧(新しい順)")
    p.add_argument("--category")
    p.add_argument("--limit", type=int, default=20)
    p.set_defaults(fn=cmd_list)

    p = sub.add_parser("update", help="エントリ更新")
    p.add_argument("id")
    for f in ("title", "conclusion", "category", "tags", "session", "note"):
        p.add_argument(f"--{f}")
    p.add_argument("--add-source", action="append", help="'場所 :: アンカー' を追加")
    p.add_argument("--clear-sources", action="store_true", help="既存ソースを全削除")
    p.set_defaults(fn=cmd_update)

    p = sub.add_parser("delete", help="エントリ削除")
    p.add_argument("id")
    p.set_defaults(fn=cmd_delete)

    p = sub.add_parser("import-md", help="Markdown版(knowledge/)から取り込み")
    p.add_argument("dir")
    p.set_defaults(fn=cmd_import_md)

    p = sub.add_parser("export-md", help="Markdownミラー書き出し")
    p.add_argument("--out", default="knowledge-export", help="出力ディレクトリ")
    p.set_defaults(fn=cmd_export_md)

    p = sub.add_parser("viewer", help="HTMLビューア生成")
    p.add_argument("--out", help="出力パス(既定: .kb/viewer.html)")
    p.set_defaults(fn=cmd_viewer)

    p = sub.add_parser("stats", help="統計")
    p.set_defaults(fn=cmd_stats)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
