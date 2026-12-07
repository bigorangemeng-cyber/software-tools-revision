#!/usr/bin/env python3
"""Build the static revision site.  Usage:  python3 src/build.py
Writes HTML pages into the folder above src/ (the site root)."""
import html
import re
import sys
import textwrap
from collections import defaultdict
from pathlib import Path

SRC = Path(__file__).resolve().parent
OUT = SRC.parent
sys.path.insert(0, str(SRC))

import model as M                     # noqa: E402
import c_weeks                        # noqa: E402,F401  (declares weeks)
import c_unix                         # noqa: E402,F401  W0-W3
import c_git                          # noqa: E402,F401  W4-W5
import c_dev                          # noqa: E402,F401  W6-W7
import c_db                           # noqa: E402,F401  W8-W10
from c_weeks import MODULES, THREADS  # noqa: E402
from c_logic import QUESTION, SECTION  # noqa: E402
from c_labs import LABS, LAB_CONCEPTS  # noqa: E402
from c_quiz import QUIZ  # noqa: E402
import json  # noqa: E402

UPSTREAM = "https://github.com/cs-uob/software-tools/tree/main/"
REFS = defaultdict(set)   # target id -> set(source ids)
ERRORS = []
_src = {"id": None}


def esc(s):
    return html.escape(s, quote=True)


def bi(en, zh, cls=""):
    c = f" {cls}" if cls else ""
    return (f'<span class="l-en{c}" lang="en">{en}</span>'
            f'<span class="l-zh{c}" lang="zh-CN">{zh}</span>')


def href(cid):
    d = M.BY_ID[cid]
    return f"{M.WEEKS[d['week']]['slug']}.html#c-{cid}"


# ---------------------------------------------------------------- markup
def inline(s, lang):
    s = html.escape(s, quote=False)
    codes = []

    def keep(m):
        codes.append(m.group(1))
        return f"\x00{len(codes) - 1}\x00"

    s = re.sub(r"`([^`]+)`", keep, s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![A-Za-z0-9_*])\*(?=\S)([^*\n]+?)(?<=\S)\*(?![A-Za-z0-9_*])", r"<em>\1</em>", s)

    def link(m):
        cid, label = m.group(1), m.group(2)
        if cid not in M.BY_ID:
            ERRORS.append(f"[{_src['id']}] broken link [[{cid}]]")
            return label or cid
        d = M.BY_ID[cid]
        if _src["id"] and _src["id"] != cid:
            REFS[cid].add(_src["id"])
        if not label:
            label = d["t_en"] if lang == "en" else d["t_zh"]
        tip = esc(f"{d['t_en']} · {d['t_zh']} (W{d['week']})")
        return f'<a class="xref" href="{href(cid)}" title="{tip}" data-code="{CODE.get(cid, "")}">{label}</a>'

    s = re.sub(r"\[\[([\w-]+)(?:\|([^\]]+))?\]\]", link, s)
    s = re.sub(r"\x00(\d+)\x00", lambda m: f"<code>{codes[int(m.group(1))]}</code>", s)
    return s


def md(text, lang):
    if not text:
        return ""
    lines = textwrap.dedent(text).strip("\n").split("\n")
    out, i = [], 0
    while i < len(lines):
        ln = lines[i].rstrip()
        st = ln.strip()
        if not st:
            i += 1
            continue
        if st.startswith("```"):
            buf = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                buf.append(lines[i])
                i += 1
            i += 1
            out.append(f'<pre class="code">{esc(textwrap.dedent(chr(10).join(buf)))}</pre>')
            continue
        if st.startswith("- "):
            items = []
            while i < len(lines) and lines[i].strip().startswith("- "):
                items.append(inline(lines[i].strip()[2:], lang))
                i += 1
            out.append("<ul>" + "".join(f"<li>{x}</li>" for x in items) + "</ul>")
            continue
        if st.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                r = lines[i].strip()
                i += 1
                if re.fullmatch(r"\|[\s:|-]+\|", r):
                    continue
                cells = re.split(r"(?<!\\)\|", r.strip()[1:-1])
                rows.append([x.strip().replace("\\|", "|") for x in cells])
            h = "".join(f"<th>{inline(x, lang)}</th>" for x in rows[0])
            b = "".join("<tr>" + "".join(f"<td>{inline(x, lang)}</td>" for x in r) + "</tr>"
                        for r in rows[1:])
            out.append(f'<div class="tbl"><table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>')
            continue
        if st.startswith("! "):
            out.append(f'<p class="note">{inline(st[2:], lang)}</p>')
            i += 1
            continue
        if st.startswith("## "):
            out.append(f"<h4>{inline(st[3:], lang)}</h4>")
            i += 1
            continue
        buf = []
        while i < len(lines):
            s2 = lines[i].strip()
            if not s2 or s2[:2] in ("- ", "! ", "##") or s2.startswith("|") or s2.startswith("```"):
                break
            buf.append(s2)
            i += 1
        sep = " " if lang == "en" else ""
        out.append(f"<p>{inline(sep.join(buf), lang)}</p>")
    return "\n".join(out)


# ---------------------------------------------------------------- page shell
HEAD_JS = ("(function(){var m='both';try{var p=new URLSearchParams(location.search).get('lang');"
           "m=p||localStorage.getItem('st-lang')||'both'}catch(e){}"
           "if(!/^(en|zh|both)$/.test(m))m='both';document.documentElement.className='mode-'+m})()")


def sidebar(active=None, lab_active=None):
    parts = []
    for mod in MODULES:
        weeks = [w for w in sorted(M.WEEKS) if M.WEEKS[w]["module"] == mod["id"]]
        li = []
        for n in weeks:
            w = M.WEEKS[n]
            cur = ' aria-current="page"' if active == n else ""
            li.append(f'<li><a href="{w["slug"]}.html"{cur}><span class="wn">W{n}</span>'
                      f'{bi(w["en"], w["zh"])}</a></li>')
        parts.append(f'<div class="navmod m-{mod["id"]}"><div class="navmod-t">'
                     f'{bi(mod["en"], mod["zh"])}</div><ul>{"".join(li)}</ul></div>')
    li = []
    for n in sorted(LABS):
        cur = ' aria-current="page"' if lab_active == n else ""
        li.append(f'<li><a href="l{n:02d}.html"{cur}><span class="wn">L{n}</span>{bi(LABS[n]["en"].split(":")[0], LABS[n]["zh"].split("：")[-1])}</a></li>')
    parts.append(f'<div class="navmod m-lab"><div class="navmod-t">{bi("Labs", "实验")}</div><ul>{"".join(li)}</ul></div>')
    return f'<nav class="sidebar" aria-label="weeks">{"".join(parts)}</nav>'


def page(title, body, active=None, wide=False, side=True, lab_active=None):
    top = f'''<header class="topbar">
  <a class="brand" href="index.html"><span class="logo">$_</span>{bi("Software Tools · Revision", "Software Tools 复习笔记")}</a>
  <nav class="topnav">
    <a href="index.html">{bi("Home", "首页", "ui")}</a>
    <a href="mindmap.html">{bi("Mind map", "思维导图", "ui")}</a>
    <a href="labs.html">{bi("Labs", "实验", "ui")}</a>
    <a href="quiz.html">{bi("Quiz", "自测", "ui")}</a>
    <a href="glossary.html">{bi("Glossary", "术语表", "ui")}</a>
    <a href="commands.html">{bi("Commands", "命令速查", "ui")}</a>
    <a href="all.html">{bi("All-in-one", "全文", "ui")}</a>
    <a class="nav-print" href="print.html">{bi("Print pack", "复习资料打印包", "ui")}</a>
  </nav>
  <button class="sk-open" type="button" data-sk-open aria-label="Search (Ctrl+K)"><svg viewBox="0 0 20 20" width="15" height="15" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M13 13l4 4" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>{bi("Search", "搜索", "ui")}<kbd class="sk-kbd">Ctrl K</kbd></button>
  <div class="langs" role="group" aria-label="language">
    <button data-mode="zh" type="button">中文</button><button data-mode="both" type="button">对照</button><button data-mode="en" type="button">EN</button>
  </div>
</header>'''
    layout = (f'<div class="layout">{sidebar(active, lab_active)}<main class="main{" wide" if wide else ""}">{body}</main></div>'
              if side else f'<main class="main solo">{body}</main>')
    foot = ('<footer class="foot">' + bi(
        "© 2026 Xuanyu Meng · Personal revision notes for COMS10012 / COMSM0085 Software Tools, weeks 0–10. "
        "Not affiliated with or endorsed by the University of Bristol; copyright in the original course materials belongs to their authors. ",
        "© 2026 Xuanyu Meng · Software Tools（COMS10012 / COMSM0085）第 0–10 讲个人复习笔记。"
        "与布里斯托大学及课程团队无隶属关系，亦未经其认可；课程原始材料版权归原作者所有。")
        + ' <a href="index.html#about">' + bi("Disclaimer", "完整声明") + '</a></footer>')
    return f'''<!DOCTYPE html>
<html lang="zh-CN" class="mode-both">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<script>{HEAD_JS}</script>
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
{top}
{layout}
{foot}
<script src="assets/app.js"></script>
<script src="assets/mindmap.js"></script>
</body>
</html>
'''


# ---------------------------------------------------------------- pieces
def chip(cid, here_week=None):
    d = M.BY_ID[cid]
    wk = f'<span class="cw">W{d["week"]}</span>' if d["week"] != here_week else ""
    return (f'<a class="chip m-{M.WEEKS[d["week"]]["module"]}" href="{href(cid)}" '
            f'title="{esc(d["t_en"] + " · " + d["t_zh"])}">{wk}<b>{esc(d["t_en"])}</b>'
            f'<small class="l-zh">{esc(d["t_zh"])}</small></a>')


def render_concept(d):
    _src["id"] = d["id"]
    en, zh = md(d["en"], "en"), md(d["zh"], "zh")
    _src["id"] = None
    code = f'<pre class="code">{esc(textwrap.dedent(d["code"]).strip(chr(10)))}</pre>' if d["code"] else ""
    for s in d["see"]:
        if s not in M.BY_ID:
            ERRORS.append(f"[{d['id']}] broken see-also {s}")
        else:
            REFS[s].add(d["id"])
    return d, en, zh, code


def concept_html(d, en, zh, code, here_week):
    see = [s for s in d["see"] if s in M.BY_ID]
    back = sorted((r for r in REFS[d["id"]] if r not in see and r != d["id"]),
                  key=lambda x: (M.BY_ID[x]["week"], x))
    rel = ""
    if see:
        rel += f'<div class="rel-row"><span class="rel-k">{bi("See also", "相关")}</span>{"".join(chip(s, here_week) for s in see)}</div>'
    if back:
        rel += f'<div class="rel-row"><span class="rel-k">{bi("Referenced by", "被引用")}</span>{"".join(chip(s, here_week) for s in back)}</div>'
    labs = LAB_REFS.get(d["id"], [])
    if labs:
        rel += (f'<div class="rel-row"><span class="rel-k">{bi("Practised in lab", "实验中练习")}</span>'
                + "".join(f'<a class="chip m-lab" href="{lab_href(n, p["id"])}" title="Lab {n}"><span class="cw">L{n}</span>'
                          f'<b>{esc(p["t_en"])}</b><small class="l-zh">{esc(p["t_zh"])}</small></a>' for n, p in labs)
                + '</div>')
    qs = QUIZ_REFS.get(d["id"], [])
    if qs:
        rel += (f'<div class="rel-row"><span class="rel-k">{bi("Practice questions", "自测题")}</span>'
                + "".join(f'<a class="chip qchip" href="quiz.html#q-{i}" title="practice question {i + 1}">✅ <b>Q{i + 1}</b></a>' for i in qs)
                + '</div>')
    rel = f'<footer class="rel">{rel}</footer>' if rel else ""
    ex = f'<span class="badge exam">{bi("exam focus", "重点")}</span>' if d["exam"] else ""
    ex += lab_badge(d)
    return f'''<article class="concept" id="c-{d["id"]}">
<h3><a class="anchor" href="#c-{d["id"]}" aria-label="link">#</a><span class="term-en">{esc(d["t_en"])}</span><span class="term-zh l-zh">{esc(d["t_zh"])}</span>{ex}</h3>
<div class="bi-body"><div class="l-en" lang="en">{en}</div><div class="l-zh" lang="zh-CN">{zh}</div></div>
{code}
{rel}
</article>'''


# ---------------------------------------------------------------- mind map data
def node(en, zh, k, m=None, h=None, c=None):
    d = {"en": en, "zh": zh, "k": k}
    if m:
        d["m"] = m
    if h:
        d["h"] = h
    if c:
        d["c"] = c
    return d


def week_tree(n, as_root=False):
    w = M.WEEKS[n]
    secs = []
    for i, s in enumerate(w["sections"], 1):
        kids = [node(d["t_en"], d["t_zh"], "concept", w["module"], href(d["id"])) for d in s["concepts"]]
        secs.append(node(f'{n}.{i} {s["en"]}', f'{n}.{i} {s["zh"]}', "section", w["module"],
                         f'{w["slug"]}.html#s-{n}-{s["id"]}', kids))
    if n in LABS:
        secs.append(lab_tree(n))
    return node(f'W{n} {w["en"]}', f'W{n} {w["zh"]}', "root" if as_root else "week", w["module"],
                f'{w["slug"]}.html', secs)


def course_tree():
    mods = []
    for mod in MODULES:
        weeks = [week_tree(k) for k in sorted(M.WEEKS) if M.WEEKS[k]["module"] == mod["id"]]
        mods.append(node(mod["en"], mod["zh"], "module", mod["id"], None, weeks))
    return node("Software Tools (TB1)", "Software Tools 第 0–10 讲", "root", None, None, mods)


def mindmap(mid, tree, open_depth, tools=False, cls=""):
    data = json.dumps(tree, ensure_ascii=False).replace("</", "<\\/")
    t = " data-tools" if tools else ""
    return (f'<div class="mm {cls}" data-src="{mid}" data-open="{open_depth}"{t}></div>'
            f'<script type="application/json" id="{mid}">{data}</script>')


def week_main(n, rendered, level="h1"):
    w = M.WEEKS[n]
    mod = next(m for m in MODULES if m["id"] == w["module"])

    def wlink(k):
        x = M.WEEKS[k]
        return f'<a class="wk-link m-{x["module"]}" href="{x["slug"]}.html"><b>W{k}</b> {bi(x["en"], x["zh"])}</a>'
    builds = "".join(wlink(k) for k in w["builds"])
    leads = "".join(wlink(k) for k in w["leads"])
    flow = '<div class="flow">'
    if builds:
        flow += f'<div><span class="rel-k">{bi("Builds on", "前置")}</span>{builds}</div>'
    if leads:
        flow += f'<div><span class="rel-k">{bi("Leads to", "后续")}</span>{leads}</div>'
    if n in LABS:
        flow += (f'<div><span class="rel-k">{bi("Lab", "实验")}</span><a class="wk-link lab-link m-{w["module"]}" href="{lab_href(n)}">'
                 f'🧪 {bi(esc(LABS[n]["en"]), esc(LABS[n]["zh"]))}</a></div>')
    flow += "</div>"
    src = (f'<a class="src" href="{UPSTREAM}{w["folder"]}" rel="noopener">{bi("Original materials on GitHub ↗", "课程原始资料 ↗")}</a>'
           if w["folder"] else "")
    q_en, q_zh = QUESTION[n]
    question = (f'<div class="cq"><div class="cq-k">{bi("Core question", "核心问题")}</div>'
                f'<div class="cq-q">{bi(esc(q_en), esc(q_zh))}</div></div>')
    steps = []
    for i, s in enumerate(w["sections"], 1):
        se, sz = SECTION.get((n, s["id"]), ("", ""))
        steps.append(f'<li><span class="step-n">{i}</span><div><a class="step-t" href="#s-{n}-{s["id"]}">{bi(s["en"], s["zh"])}</a>'
                     f'<p class="step-d">{bi(esc(se), esc(sz))}</p></div></li>')
    hint = bi("click a node to fold · ↗ and leaves open the note", "点击节点折叠/展开 · ↗ 与末端节点跳到笔记")
    structure = (
        '<section class="structure">'
        f'<div class="st-chain card"><h2>{bi("Logic chain", "逻辑链")}</h2><ol class="chain-steps">{"".join(steps)}</ol></div>'
        f'<div class="st-map card"><h2>{bi("Mind map", "本讲思维导图")}<span class="hint">{hint}</span></h2>'
        f'{mindmap(f"mm-w{n:02d}", week_tree(n, True), 9, False, "mm-week")}</div>'
        '</section>')
    secs = []
    for i, s in enumerate(w["sections"], 1):
        se, sz = SECTION.get((n, s["id"]), ("", ""))
        cards = "".join(concept_html(*rendered[d["id"]], n) for d in s["concepts"])
        secs.append(f'<section class="sec" id="s-{n}-{s["id"]}"><header class="sec-h"><span class="sec-n">{n}.{i}</span>'
                    f'<div><h2>{bi(s["en"], s["zh"])}</h2><p class="sec-d">{bi(esc(se), esc(sz))}</p></div></header>{cards}</section>')
    recap = ""
    if w["recap_en"] or w["recap_zh"]:
        _src["id"] = None
        recap = (f'<section class="recap" id="recap-{n}"><h2>{bi("Exam checklist", "考点速记")}</h2>'
                 f'<div class="bi-body"><div class="l-en" lang="en">{md(w["recap_en"], "en")}</div>'
                 f'<div class="l-zh" lang="zh-CN">{md(w["recap_zh"], "zh")}</div></div></section>')
    h = level
    head = (f'<header class="wk-head"><div class="wk-badge">W{n}</div>'
            f'<div class="kicker">Week {n:02d} · {bi(mod["en"], mod["zh"])}</div>'
            f'<{h}>{bi(w["en"], w["zh"])}</{h}>{question}'
            f'<div class="bi-body lede"><p class="l-en" lang="en">{inline(w["sum_en"], "en")}</p>'
            f'<p class="l-zh" lang="zh-CN">{inline(w["sum_zh"], "zh")}</p></div>{flow}{src}</header>')
    return f'<div class="wk m-{w["module"]}" id="week-{n}">{head}{structure}{"".join(secs)}{recap}</div>'


def prevnext(n):
    ks = sorted(M.WEEKS)
    i = ks.index(n)
    out = '<nav class="pn">'
    if i > 0:
        p = M.WEEKS[ks[i - 1]]
        out += f'<a href="{p["slug"]}.html">← W{p["n"]} {bi(p["en"], p["zh"])}</a>'
    else:
        out += "<span></span>"
    if i < len(ks) - 1:
        q = M.WEEKS[ks[i + 1]]
        out += f'<a href="{q["slug"]}.html">W{q["n"]} {bi(q["en"], q["zh"])} →</a>'
    return out + "</nav>"


# ---------------------------------------------------------------- special pages
ABOUT_EN = [
    ("Author", "Xuanyu Meng (GitHub: <a href=\"https://github.com/bigorangemeng-cyber\">bigorangemeng-cyber</a>), a student at the University of Bristol. This is an independent, personal study project."),
    ("No affiliation", "This site is not affiliated with, reviewed or endorsed by the University of Bristol, the School of Computer Science or the Software Tools teaching team. It is not official course material."),
    ("Copyright of course materials", "Copyright in the original lectures, slides, lab sheets, example code and sample databases belongs to the University of Bristol and their respective authors; the originals are at <a href=\"https://github.com/cs-uob/software-tools\">cs-uob/software-tools</a>. The notes here are the author's own summaries, translations and re-organisation. Only short commands, code snippets and examples are quoted where needed to explain a point, with the source given; no complete lecture, slide deck, lab sheet or past exam paper is reproduced."),
    ("Use", "For non-commercial personal study and revision only. Please do not sell or republish it commercially. For anything assessed, always follow the official course materials and exam instructions."),
    ("Accuracy", "Notes may contain mistakes or omissions and are not official answers. Corrections are welcome via GitHub Issues."),
    ("How it was made", "Organised and formatted with the help of AI tools."),
    ("Removal requests", "If you hold rights in any material here and would prefer it not to be public, please open an issue on the <a href=\"https://github.com/bigorangemeng-cyber/software-tools-revision/issues\">GitHub repository</a>; it will be corrected or removed promptly."),
    ("This site", "The author's own text, structure, code and design © 2026 Xuanyu Meng."),
]
ABOUT_ZH = [
    ("作者", "Xuanyu Meng（GitHub：<a href=\"https://github.com/bigorangemeng-cyber\">bigorangemeng-cyber</a>），布里斯托大学学生。本站为独立的个人学习项目。"),
    ("无隶属关系", "本站与布里斯托大学、计算机学院及 Software Tools 教学团队无隶属关系，未经其审核或认可，不是官方课程资料。"),
    ("课程材料版权", "课程原始材料（讲座、幻灯片、实验文档、示例代码、样例数据库）的版权归布里斯托大学及各自作者所有，原始材料见 <a href=\"https://github.com/cs-uob/software-tools\">cs-uob/software-tools</a>。本站内容为作者用自己的话所做的概括、翻译与重新组织；仅在说明需要时少量引用命令、代码片段和示例，并注明出处；未转载任何完整的讲义、幻灯片、实验文档或往年试题。"),
    ("使用范围", "仅供非商业的个人学习与复习交流，请勿出售或用于商业转载。凡涉及考核，请以课程官方材料和考试说明为准。"),
    ("准确性", "笔记可能存在错误或遗漏，不构成官方答案。欢迎通过 GitHub Issues 指正。"),
    ("制作方式", "在 AI 工具辅助下整理与排版。"),
    ("删除请求", "如权利人认为本站任何内容不宜公开，请在 <a href=\"https://github.com/bigorangemeng-cyber/software-tools-revision/issues\">GitHub 仓库</a>提交 Issue，作者会尽快修改或删除。"),
    ("本站内容", "作者自己撰写的文字、结构、代码与设计 © 2026 Xuanyu Meng。"),
]


def about_html(compact=False):
    def lst(items):
        return "".join(f"<li><b>{k}</b>　{v}</li>" for k, v in items)
    return (f'<div class="about-body"><ul class="l-en" lang="en">{lst(ABOUT_EN)}</ul>'
            f'<ul class="l-zh" lang="zh-CN">{lst(ABOUT_ZH)}</ul></div>')


def index_page():
    n_links = sum(len(v) for v in REFS.values())
    stats = (f'<div class="stats"><div><b>{len(M.WEEKS)}</b>{bi("lectures", "讲")}</div>'
             f'<div><b>{sum(len(w["sections"]) for w in M.WEEKS.values())}</b>{bi("sections", "小节")}</div>'
             f'<div><b>{len(M.CONCEPTS)}</b>{bi("concepts", "知识点")}</div>'
             f'<div><b>{len(M.CMDS)}</b>{bi("commands", "命令")}</div>'
             f'<div><b>{len(LABS)}</b>{bi("labs", "个实验")}</div>'
             f'<div><b>{len(QUIZ)}</b>{bi("practice Qs", "道自测题")}</div>'
             f'<div><b>{n_links}</b>{bi("cross-links", "概念互链")}</div></div>')
    # route: modules in order, each week = its core question
    rows = []
    for mod in MODULES:
        cards = []
        for n in sorted(M.WEEKS):
            w = M.WEEKS[n]
            if w["module"] != mod["id"]:
                continue
            q_en, q_zh = QUESTION[n]
            secs = "".join(f'<li>{bi(esc(s["en"]), esc(s["zh"]))}</li>' for s in w["sections"])
            cards.append(f'<a class="rcard" href="{w["slug"]}.html"><span class="rc-w">W{n}</span>'
                         f'<span class="rc-t">{bi(esc(w["en"]), esc(w["zh"]))}</span>'
                         f'<span class="rc-q">{bi(esc(q_en), esc(q_zh))}</span>'
                         f'<ol class="rc-s">{secs}</ol></a>')
        rows.append(f'<div class="rrow m-{mod["id"]}"><div class="rr-h"><h3>{bi(mod["en"], mod["zh"])}</h3>'
                    f'<p>{bi(mod["d_en"], mod["d_zh"])}</p></div><div class="rr-cards">{"".join(cards)}</div></div>')
    threads = []
    for t in THREADS:
        for cid in t["chain"]:
            if cid not in M.BY_ID:
                ERRORS.append(f"[thread {t['id']}] unknown {cid}")
        stops = "".join(f'<li>{chip(cid)}</li>' for cid in t["chain"] if cid in M.BY_ID)
        threads.append(f'<div class="thread"><div class="th-h"><h3>{bi(t["en"], t["zh"])}</h3><p>{bi(t["d_en"], t["d_zh"])}</p></div>'
                       f'<ol class="metro">{stops}</ol></div>')
    body = f'''<section class="hero">
<div class="hero-txt">
<div class="kicker">COMS10012 / COMSM0085 · Weeks 0–10 · TB1</div>
<h1>{bi("Software Tools", "Software Tools")}<span class="h1-sub">{bi("structured revision notes", "系统化复习笔记")}</span></h1>
<p class="lede">{bi("Four modules, eleven lectures, one question per lecture. Start from the mind map, follow the route, then use the threads to connect ideas across weeks.",
                     "四个模块、十一讲、每讲一个核心问题。先看思维导图建立全局，再按学习路线逐讲复习，最后用知识主线把不同讲的概念串起来。")}</p>
<div class="hero-cta"><a class="btn primary" href="mindmap.html">{bi("Open the mind map", "打开思维导图")} →</a><a class="btn" href="w01.html">{bi("Start at Week 1", "从第 1 讲开始")}</a><a class="btn" href="quiz.html">{bi("Practice questions", "自测题库")}</a><a class="btn" href="print.html">{bi("Revision print pack", "复习资料打印包")}</a></div>
</div>
{stats}
</section>
<section class="home-map card"><div class="sec-title"><span class="sec-num">01</span><h2>{bi("Mind map", "思维导图")}</h2>
<span class="hint">{bi("click to unfold weeks → sections → notes · drag to move", "点击展开 讲 → 小节 → 知识点 · 拖动平移")}</span><a class="more" href="mindmap.html">{bi("Full screen", "全屏查看")} →</a></div>
{mindmap("mm-home", course_tree(), 2, True, "mm-home")}</section>
<section class="route"><div class="sec-title"><span class="sec-num">02</span><h2>{bi("Learning route", "学习路线")}</h2><span class="hint">{bi("each lecture answers one question", "每一讲回答一个问题")}</span></div>{"".join(rows)}</section>
<section class="practice"><div class="sec-title"><span class="sec-num">03</span><h2>{bi("Labs and practice", "实验与自测")}</h2><span class="hint">{bi("the exam draws on labs as much as lectures", "考题同样来自实验")}</span></div>
<div class="pr-cards">
<a class="pr-card m-unix" href="labs.html"><span class="pr-ic">🧪</span><b>{bi("Labs board", "实验板块")}</b><span>{bi(f"{len(LABS)} labs: goal, steps, exam points, common mistakes and reference solutions — SQL answers run on the real databases.", f"{len(LABS)} 个实验：目标、步骤、考点、易错点和参考答案——SQL 答案在真实数据库上运行验证。")}</span></a>
<a class="pr-card m-dev" href="quiz.html"><span class="pr-ic">✅</span><b>{bi("Practice questions", "自测题库")}</b><span>{bi(f"{len(QUIZ)} exam-style questions with explanations, a 32-question timed mock exam and a review list of your mistakes.", f"{len(QUIZ)} 道仿真题附解析，32 题限时模拟考试，以及自动收集的错题本。")}</span></a>
<a class="pr-card m-db" href="print.html"><span class="pr-ic">🖨️</span><b>{bi("Revision print pack", "复习资料打印包")}</b><span>{bi("Checklists, commands, every note, every lab solution and an A–Z index on A4.", "考点速记、命令、全部笔记、全部实验答案和 A–Z 索引，A4 排版。")}</span></a>
</div></section>
<section class="threads"><div class="sec-title"><span class="sec-num">04</span><h2>{bi("Threads across the unit", "贯穿全课的知识主线")}</h2><span class="hint">{bi("the same idea, met again in later weeks", "同一个思想，在后面的讲里再次出现")}</span></div>{"".join(threads)}</section>
<section class="about card" id="about"><div class="sec-title"><span class="sec-num">05</span><h2>{bi("About & disclaimer", "关于与声明")}</h2></div>{about_html()}</section>
<section class="howto">{bi("Language switch (top right): 中文 / 对照 / EN. English terms always stay visible because the exam is in English. Chips are links; <b>W3</b> marks a concept from another week.",
                       "右上角切换 中文 / 对照 / EN。考试是英文的，所以英文术语始终显示。小标签都是链接，带 <b>W3</b> 的来自其它讲。")}</section>'''
    return page("Software Tools 复习笔记 · Revision", body, side=False)


def mindmap_page():
    body = (f'<div class="mm-page-h"><h1>{bi("Mind map of the whole unit", "全课程思维导图")}</h1>'
            f'<p class="lede">{bi("Course → modules → lectures → sections → notes. Click a node to fold or unfold it; ↗ and the last level open the note. Drag to move, use − / + / ⤢ to zoom.", "课程 → 模块 → 讲 → 小节 → 知识点。点击节点折叠/展开；↗ 与最末一级打开对应笔记。拖动平移，用 − / + / ⤢ 缩放。")}</p></div>'
            + mindmap("mm-full", course_tree(), 2, True, "mm-full"))
    return page("Mind map 思维导图 · Software Tools", body, side=False)


def glossary_page():
    rows = []
    for d in sorted(M.CONCEPTS, key=lambda x: x["t_en"].lower().lstrip("$.-`/")):
        w = M.WEEKS[d["week"]]
        sec = next(s for s in w["sections"] if s["id"] == d["sec"])
        rows.append(f'<tr><td><a href="{href(d["id"])}"><b>{esc(d["t_en"])}</b></a></td><td>{esc(d["t_zh"])}</td>'
                    f'<td><span class="cw m-{w["module"]}">W{d["week"]}</span></td><td>{bi(esc(sec["en"]), esc(sec["zh"]))}</td></tr>')
    body = f'''<h1>{bi("Glossary", "术语表")}</h1>
<p class="lede">{bi(f"All {len(M.CONCEPTS)} concepts, A–Z by English term. Type to filter (English or Chinese).", f"全部 {len(M.CONCEPTS)} 个知识点，按英文术语排序。输入中英文均可筛选。")}</p>
<input id="q" class="search" type="search" placeholder="filter… 例如 rebase / 外键 / setuid" autocomplete="off">
<div class="tbl"><table class="gloss filterable"><thead><tr><th>Term</th><th>中文</th><th>Week</th><th>{bi("Section", "小节")}</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>'''
    return page("Glossary 术语表 · Software Tools", body)


def commands_page():
    blocks = []
    for n in sorted(M.WEEKS):
        cs = [x for x in M.CMDS if x["week"] == n]
        if not cs:
            continue
        w = M.WEEKS[n]
        rows = []
        for x in cs:
            if x["cid"] and x["cid"] not in M.BY_ID:
                ERRORS.append(f"[cmd {x['name']}] unknown concept {x['cid']}")
            link = chip(x["cid"]) if x["cid"] in M.BY_ID else ""
            rows.append(f'<tr><td><code>{esc(x["name"])}</code></td><td>{bi(inline(x["en"], "en"), inline(x["zh"], "zh"))}</td><td>{link}</td></tr>')
        blocks.append(f'<section class="cmdblock m-{w["module"]}"><h2><a href="{w["slug"]}.html">W{n} · {bi(w["en"], w["zh"])}</a></h2>'
                      f'<div class="tbl"><table class="cmds filterable"><tbody>{"".join(rows)}</tbody></table></div></section>')
    body = f'''<h1>{bi("Command cheatsheet", "命令速查表")}</h1>
<p class="lede">{bi(f"{len(M.CMDS)} commands, options and syntax forms, grouped by week. Each links to the concept note where it is explained.", f"共 {len(M.CMDS)} 条命令、选项与语法，按讲分组，每条都链接到对应的知识点笔记。")}</p>
<input id="q" class="search" type="search" placeholder="filter… 例如 chmod / journalctl / JOIN" autocomplete="off">
{"".join(blocks)}'''
    return page("Commands 命令速查 · Software Tools", body)


# ---------------------------------------------------------------- search index (Ctrl+K)
def plain(text):
    """Markup source -> plain text for the search index."""
    if not text:
        return ""
    t = textwrap.dedent(text)

    def lab(m):
        cid, label = m.group(1), m.group(2)
        if label:
            return label
        d = M.BY_ID.get(cid)
        return d["t_en"] if d else cid
    t = re.sub(r"\[\[([\w-]+)(?:\|([^\]]+))?\]\]", lab, t)
    t = t.replace("```", " ").replace("**", "").replace("`", "")
    t = re.sub(r"^\s*(?:[-!|]|##)\s*", "", t, flags=re.M)
    t = t.replace("|", " ")
    t = re.sub(r"(?<!\S)[:-]{3,}(?!\S)", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def clip(t, n):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + " …"


def search_index():
    ix = []

    def add(kind, en, zh, h, w=None, m=None, body="", code="", tag="", star=False):
        e = {"k": kind, "e": en, "z": zh, "h": h}
        if w is not None:
            e["w"] = w
        if m:
            e["m"] = m
        if body:
            e["b"] = body
        if code:
            e["c"] = code
        if tag:
            e["t"] = tag
        if star:
            e["s"] = 1
        ix.append(e)
    for h, en, zh in (("index.html", "Home", "首页"), ("mindmap.html", "Mind map", "思维导图"),
                      ("labs.html", "Labs board", "实验板块"), ("quiz.html", "Practice questions / mock exam", "自测题库 / 模拟考试"),
                      ("glossary.html", "Glossary", "术语表"), ("commands.html", "Command cheatsheet", "命令速查表"),
                      ("all.html", "All-in-one page", "全文单页"), ("print.html", "Revision print pack", "复习资料打印包"),
                      ("index.html#about", "About & disclaimer", "关于与声明")):
        add("page", en, zh, h)
    for n in sorted(M.WEEKS):
        w = M.WEEKS[n]
        q_en, q_zh = QUESTION[n]
        add("week", f"W{n} {w['en']}", w["zh"], f"{w['slug']}.html", n, w["module"],
            clip(f"{q_en} {q_zh} {plain(w['sum_en'])} {plain(w['sum_zh'])}", 400))
        if w["recap_en"] or w["recap_zh"]:
            add("week", f"W{n} exam checklist", f"第 {n} 讲考点速记", f"{w['slug']}.html#recap-{n}", n, w["module"],
                clip(plain(w["recap_en"]) + " " + plain(w["recap_zh"]), 700), star=True)
        for i, sec in enumerate(w["sections"], 1):
            se, sz = SECTION.get((n, sec["id"]), ("", ""))
            add("sec", sec["en"], sec["zh"], f"{w['slug']}.html#s-{n}-{sec['id']}", n, w["module"],
                clip(f"{se} {sz}", 300), code=f"{n}.{i}")
    for d in M.CONCEPTS:
        w = M.WEEKS[d["week"]]
        body = plain(d["en"]) + " " + plain(d["zh"]) + " " + re.sub(r"\s+", " ", textwrap.dedent(d["code"]))
        add("concept", d["t_en"], d["t_zh"], href(d["id"]), d["week"], w["module"], clip(body, 1400),
            CODE[d["id"]], star=d["exam"])
    for x in M.CMDS:
        h = href(x["cid"]) if x["cid"] in M.BY_ID else f"commands.html"
        add("cmd", x["name"], plain(x["zh"]), h, x["week"], M.WEEKS[x["week"]]["module"], plain(x["en"]))
    for n in sorted(LABS):
        L = LABS[n]
        mod = M.WEEKS[n]["module"]
        add("lab", f"Lab {n}: {L['en']}", L["zh"], lab_href(n), n, mod,
            clip(f"{L['goal_en']} {L['goal_zh']} {plain(L['exam_en'])} {plain(L['exam_zh'])} {plain(L['pit_en'])} {plain(L['pit_zh'])}", 1000))
        for p in L["parts"]:
            body = " ".join(plain(p[k]) for k in ("en", "zh", "sol_en", "sol_zh")) + " " + re.sub(r"\s+", " ", p["code"] + " " + p["sol_code"])
            add("lab", p["t_en"], p["t_zh"], lab_href(n, p["id"]), n, mod, clip(body, 1200), tag=f"L{n}")
    for i, x in enumerate(QUIZ):
        if x["cid"] not in M.BY_ID:
            continue
        opts = " / ".join(plain(o if isinstance(o, str) else o[0]) for o in x["options"])
        add("quiz", plain(x["en"]), plain(x["zh"]), f"quiz.html#q-{i}", x["week"], M.WEEKS[x["week"]]["module"],
            clip(opts + " " + plain(x["exp_en"]) + " " + plain(x["exp_zh"]), 600))
    data = json.dumps(ix, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return "window.ST_INDEX=" + data + ";\n"


# ---------------------------------------------------------------- main
# ---------------------------------------------------------------- labs & quiz
def lab_href(n, pid=None):
    return f"l{n:02d}.html" + (f"#lp-{pid}" if pid else "")


def lab_badge(d):
    if d["id"] in LAB_CONCEPTS and d["week"] in LABS:
        return (f'<a class="badge lab" href="{lab_href(d["week"])}" title="from Lab {d["week"]}">'
                f'🧪 {bi("lab", "实验")}</a>')
    return ""


def lab_part_html(n, p):
    def body(en, zh):
        if not (en or zh):
            return ""
        return (f'<div class="bi-body"><div class="l-en" lang="en">{md(en, "en")}</div>'
                f'<div class="l-zh" lang="zh-CN">{md(zh, "zh")}</div></div>')
    code = f'<pre class="code">{esc(textwrap.dedent(p["code"]).strip(chr(10)))}</pre>' if p["code"] else ""
    sol = ""
    if p["sol_en"] or p["sol_zh"] or p["sol_code"]:
        sc = f'<pre class="code">{esc(textwrap.dedent(p["sol_code"]).strip(chr(10)))}</pre>' if p["sol_code"] else ""
        sol = (f'<details class="sol"><summary>{bi("Show reference solution", "展开参考答案")}'
               f'<span class="sol-hint">{bi("try it yourself first", "先自己做")}</span></summary>'
               f'{sc}{body(p["sol_en"], p["sol_zh"])}</details>')
    for s in p["see"]:
        if s not in M.BY_ID:
            ERRORS.append(f"[lab {n}/{p['id']}] unknown concept {s}")
    see = "".join(chip(s) for s in p["see"] if s in M.BY_ID)
    rel = f'<footer class="rel"><div class="rel-row"><span class="rel-k">{bi("Notes", "对应笔记")}</span>{see}</div></footer>' if see else ""
    return (f'<article class="concept lab-part" id="lp-{p["id"]}"><h3><a class="anchor" href="#lp-{p["id"]}">#</a>'
            f'<span class="term-en">{esc(p["t_en"])}</span><span class="term-zh l-zh">{esc(p["t_zh"])}</span></h3>'
            f'{body(p["en"], p["zh"])}{code}{sol}{rel}</article>')


def lab_main(n):
    L = LABS[n]
    w = M.WEEKS[n]
    files = " ".join(f'<a href="{UPSTREAM.replace("/tree/", "/blob/")}{f}" rel="noopener"><code>{esc(f.split("/")[-1])}</code></a>' for f in L["files"])
    boxes = ""
    if L["exam_en"] or L["exam_zh"]:
        boxes += (f'<div class="lab-box exam"><h3>🎯 {bi("What the exam asks", "考点")}</h3><div class="bi-body">'
                  f'<div class="l-en" lang="en">{md(L["exam_en"], "en")}</div><div class="l-zh" lang="zh-CN">{md(L["exam_zh"], "zh")}</div></div></div>')
    if L["pit_en"] or L["pit_zh"]:
        boxes += (f'<div class="lab-box pit"><h3>⚠️ {bi("Common mistakes", "易错点")}</h3><div class="bi-body">'
                  f'<div class="l-en" lang="en">{md(L["pit_en"], "en")}</div><div class="l-zh" lang="zh-CN">{md(L["pit_zh"], "zh")}</div></div></div>')
    steps = "".join(f'<li><a href="#lp-{p["id"]}">{bi(esc(p["t_en"]), esc(p["t_zh"]))}</a></li>' for p in L["parts"])
    parts = "".join(lab_part_html(n, p) for p in L["parts"])
    return f'''<div class="wk lab-page m-{w["module"]}" id="lab-{n}">
<header class="wk-head"><div class="wk-badge">L{n}</div>
<div class="kicker">Lab {n:02d} · {bi(w["en"], w["zh"])}</div>
<h1>{bi(esc(L["en"]), esc(L["zh"]))}</h1>
<div class="cq"><div class="cq-k">{bi("Goal", "实验目标")}</div><div class="cq-q">{bi(esc(L["goal_en"]), esc(L["goal_zh"]))}</div></div>
<div class="flow"><div><span class="rel-k">{bi("Lecture notes", "对应讲义")}</span><a class="wk-link m-{w["module"]}" href="{w["slug"]}.html"><b>W{n}</b> {bi(w["en"], w["zh"])}</a></div>
<div><span class="rel-k">{bi("Lab sheets", "实验原文")}</span>{files}</div></div>
</header>
<section class="lab-boxes">{boxes}</section>
<section class="structure"><div class="card st-chain"><h2>{bi("Lab steps", "实验步骤")}</h2><ol class="lab-steps">{steps}</ol></div></section>
{parts}
</div>'''


def lab_pager(n):
    ks = sorted(LABS)
    i = ks.index(n)
    out = '<nav class="pn">'
    out += (f'<a href="{lab_href(ks[i-1])}">← L{ks[i-1]} {bi(esc(LABS[ks[i-1]]["en"]), esc(LABS[ks[i-1]]["zh"]))}</a>' if i > 0 else "<span></span>")
    out += (f'<a href="{lab_href(ks[i+1])}">L{ks[i+1]} {bi(esc(LABS[ks[i+1]]["en"]), esc(LABS[ks[i+1]]["zh"]))} →</a>' if i < len(ks) - 1 else "")
    return out + "</nav>"


def labs_index_page():
    cards = []
    for n in sorted(LABS):
        L, w = LABS[n], M.WEEKS[n]
        nsol = sum(1 for p in L["parts"] if p["sol_en"] or p["sol_zh"] or p["sol_code"])
        items = "".join(f'<li>{bi(esc(p["t_en"]), esc(p["t_zh"]))}</li>' for p in L["parts"])
        cards.append(f'<a class="rcard m-{w["module"]}" href="{lab_href(n)}"><span class="rc-w">L{n}</span>'
                     f'<span class="rc-t">{bi(esc(L["en"]), esc(L["zh"]))}</span>'
                     f'<span class="rc-q">{bi(esc(L["goal_en"]), esc(L["goal_zh"]))}</span>'
                     f'<ol class="rc-s">{items}</ol><span class="rc-meta">{len(L["parts"])} {bi("parts", "个步骤")} · {nsol} {bi("solutions", "份参考答案")}</span></a>')
    body = (f'<div class="mm-page-h"><h1>{bi("Labs: key points and solutions", "实验板块：重点与参考答案")}</h1>'
            f'<p class="lede">{bi("Every weekly lab summarised: goal, steps, what the exam asks, common mistakes, and reference solutions (collapsed — try first). SQL answers were run against the lab databases; Datalog rules were checked with an evaluator.", "每周实验的总结：目标、步骤、考点、易错点和参考答案（默认折叠——先自己做）。SQL 答案在实验数据库上运行过；Datalog 规则用求值器验证过。")}</p></div>'
            f'<div class="rr-cards labs-grid">{"".join(cards)}</div>')
    return page("Labs 实验板块 — Software Tools", body, side=False)


def quiz_page():
    data = []
    for i, x in enumerate(QUIZ):
        if x["cid"] not in M.BY_ID:
            ERRORS.append(f"[quiz {i}] unknown concept {x['cid']}")
            continue
        opts = []
        for o in x["options"]:
            if isinstance(o, str):
                opts.append(f"<code>{esc(o)}</code>")
            else:
                opts.append(bi(inline(o[0], "en"), inline(o[1], "zh")))
        d = M.BY_ID[x["cid"]]
        data.append(dict(id=i, w=x["week"], m=M.WEEKS[x["week"]]["module"],
                         q=bi(inline(x["en"], "en"), inline(x["zh"], "zh")),
                         o=opts, a=x["ans"], e=bi(inline(x["exp_en"], "en"), inline(x["exp_zh"], "zh")),
                         h=href(x["cid"]), t=f'{d["t_en"]} · {d["t_zh"]}'))
    data.sort(key=lambda x: (x["w"], x["id"]))   # display by week; ids stay stable
    js = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    weeks = sorted({x["w"] for x in data})
    chips = "".join(f'<button type="button" data-w="{n}" class="m-{M.WEEKS[n]["module"]}">W{n}</button>' for n in weeks)
    body = f'''<div class="mm-page-h"><h1>{bi("Practice questions", "自测题库")}</h1>
<p class="lede">{bi(f"{len(data)} original four-option questions in the style of the TB1 paper, each with an explanation and a link to the note. Wrong answers are saved to your review list in this browser.", f"共 {len(data)} 道原创四选一题，仿照 TB1 考卷风格，每题附解析和对应笔记链接。答错的题会保存到本浏览器的错题本。")}</p></div>
<div class="qz" id="qz">
<div class="qz-tabs" role="tablist">
<button type="button" data-tab="practice" aria-selected="true">{bi("Practise by lecture", "按讲练习")}</button>
<button type="button" data-tab="mock">{bi("Mock exam · 32 Qs · 60 min", "模拟考试 · 32 题 · 60 分钟")}</button>
<button type="button" data-tab="wrong">{bi("Review list", "错题本")} <span class="qz-count" id="qz-wn">0</span></button>
</div>
<div class="qz-panel" data-panel="practice">
<div class="qz-filter"><button type="button" data-w="all" aria-pressed="true">{bi("All", "全部")}</button>{chips}<span class="qz-score" id="qz-score"></span></div>
<div id="qz-practice"></div></div>
<div class="qz-panel" data-panel="mock" hidden>
<div class="qz-mock-start" id="qz-mock-start"><p>{bi("32 questions drawn across all lectures, no feedback until you submit. Option E (no answer) mirrors the real paper. The timer is only a guide.", "从各讲抽取 32 题，交卷前不显示对错。E 选项（不作答）与真实考卷一致。计时仅供参考。")}</p>
<button type="button" class="btn primary" id="qz-start">{bi("Start mock exam", "开始模拟考试")}</button></div>
<div id="qz-mock" hidden><div class="qz-bar"><span id="qz-timer">60:00</span><span id="qz-prog"></span><button type="button" class="btn" id="qz-submit">{bi("Submit", "交卷")}</button></div><div id="qz-mock-list"></div></div>
<div id="qz-result" hidden></div></div>
<div class="qz-panel" data-panel="wrong" hidden><div id="qz-wrong"></div></div>
</div>
<script type="application/json" id="qz-data">{js}</script>
<script type="application/json" id="qz-ui">{json.dumps(dict(check=bi("Note", "查看笔记"), correct=bi("Correct", "正确"), wrong=bi("Not quite", "错误"), none=bi("No wrong answers saved yet.", "还没有错题。"), e=bi("E. I do not want any marks for this question", "E. 本题不作答"), score=bi("Score", "得分"), skipped=bi("skipped", "未作答"), retry=bi("Retry", "再做一遍"), clear=bi("Clear list", "清空错题本")), ensure_ascii=False)}</script>
<script src="assets/quiz.js"></script>'''
    return page("Practice questions 自测题库 — Software Tools", body, side=False)


def lab_tree(n):
    L = LABS[n]
    kids = [node(p["t_en"], p["t_zh"], "concept", M.WEEKS[n]["module"], lab_href(n, p["id"])) for p in L["parts"]]
    return node(f"🧪 Lab {n}", f"🧪 实验 {n}", "section", M.WEEKS[n]["module"], lab_href(n), kids)


def print_labs(rendered):
    out = []
    for n in sorted(LABS):
        L, w = LABS[n], M.WEEKS[n]
        parts = [f'<div class="pp-week m-{w["module"]}" id="pl-{n}"><div class="pp-wh"><span class="pp-wn">L{n}</span>'
                 f'<div><h2>{bi(esc(L["en"]), esc(L["zh"]))}</h2><p class="pp-q"><b>⟶</b> {bi(esc(L["goal_en"]), esc(L["goal_zh"]))}</p></div></div>']
        for key, t_en, t_zh in (("exam", "What the exam asks", "考点"), ("pit", "Common mistakes", "易错点")):
            en, zh = L[key + "_en"], L[key + "_zh"]
            if en or zh:
                parts.append(f'<div class="pp-c"><div class="pp-ct"><b>{bi(t_en, t_zh)}</b></div><div class="pp-cb">'
                             f'<div class="l-en" lang="en">{md(en, "en")}</div><div class="l-zh" lang="zh-CN">{md(zh, "zh")}</div></div></div>')
        for i, p in enumerate(L["parts"], 1):
            body = ""
            for a, b in ((p["en"], p["zh"]), (p["sol_en"], p["sol_zh"])):
                if a or b:
                    body += f'<div class="pp-cb"><div class="l-en" lang="en">{md(a, "en")}</div><div class="l-zh" lang="zh-CN">{md(b, "zh")}</div></div>'
            for c in (p["code"], p["sol_code"]):
                if c:
                    body += f'<pre class="code">{esc(textwrap.dedent(c).strip(chr(10)))}</pre>'
            parts.append(f'<div class="pp-c"><div class="pp-ct"><span class="pp-code">L{n}.{i}</span><b>{esc(p["t_en"])}</b>'
                         f'<span class="pp-tz l-zh">{esc(p["t_zh"])}</span></div>{body}</div>')
        parts.append("</div>")
        out.append("".join(parts))
    return "".join(out)


CODE = {}
LAB_REFS = defaultdict(list)    # concept id -> [(lab n, part)]
QUIZ_REFS = defaultdict(list)   # concept id -> [quiz index]
for _n in sorted(LABS):
    for _p in LABS[_n]["parts"]:
        for _s in _p["see"]:
            LAB_REFS[_s].append((_n, _p))
for _i, _x in enumerate(QUIZ):
    QUIZ_REFS[_x["cid"]].append(_i)


def assign_codes():
    for n in sorted(M.WEEKS):
        for si, s in enumerate(M.WEEKS[n]["sections"], 1):
            for ci, d in enumerate(s["concepts"], 1):
                CODE[d["id"]] = f"{n}.{si}.{ci}"


def print_page(rendered):
    weeks = sorted(M.WEEKS)
    # ---- cover
    toc = "".join(
        f'<li><a href="#pw-{n}"><b>W{n}</b> {bi(esc(M.WEEKS[n]["en"]), esc(M.WEEKS[n]["zh"]))}</a></li>' for n in weeks)
    exam = M.BY_ID["tb1-exam"]
    cover = f'''<section class="pp-cover">
<div class="kicker">COMS10012 / COMSM0085 · TB1 · Weeks 0–10</div>
<h1>{bi("Software Tools — revision print pack", "Software Tools 复习资料打印包")}</h1>
<p class="pp-lede">{bi(f"{len(M.CONCEPTS)} notes, {len(M.CMDS)} commands, every lecture's checklist, all labs with solutions, and an A–Z index. Every note has a code <b>week.section.item</b> (e.g. <b>2.3.4</b>); arrows like <b>[2.3.4]</b> inside a note point to the related note.",
                       f"共 {len(M.CONCEPTS)} 个知识点、{len(M.CMDS)} 条命令、每讲考点速记、全部实验与参考答案，以及 A–Z 术语索引。每个知识点都有编号 <b>讲.小节.条目</b>（如 <b>2.3.4</b>）；笔记中的 <b>[2.3.4]</b> 表示相关知识点的位置。")}</p>
<div class="pp-howto"><b>{bi("How to look things up", "查找方法")}</b><ol>
<li>{bi("Know the term? Part E index → code → find it in Part C.", "知道英文术语 → 查 E 部分索引 → 按编号在 C 部分找到笔记。")}</li>
<li>{bi("Question names a command? Part B.", "题目里出现命令/选项 → 查 B 部分命令速查。")}</li>
<li>{bi("Need the big picture of a topic? Part A (one block per lecture).", "需要快速回忆某讲要点 → 查 A 部分考点速记。")}</li>
<li>{bi("Question shows a lab task (SQL query, grep, git workflow)? Part D.", "题目像实验任务（SQL 查询、grep、git 流程）→ 查 D 部分实验答案。")}</li>
</ol></div>
<div class="pp-parts"><div><b>A</b>{bi("Exam checklists", "考点速记")}</div><div><b>B</b>{bi("Command cheatsheet", "命令速查")}</div><div><b>C</b>{bi("All notes by lecture", "全部知识点（按讲）")}</div><div><b>D</b>{bi("Labs & solutions", "实验与答案")}</div><div><b>E</b>{bi("A–Z term index", "A–Z 术语索引")}</div></div>
<p class="pp-author">{bi("Compiled by Xuanyu Meng · github.com/bigorangemeng-cyber/software-tools-revision", "整理：Xuanyu Meng · github.com/bigorangemeng-cyber/software-tools-revision")}</p>
<h3>{bi("Lectures", "目录")}</h3><ol class="pp-toc">{toc}</ol>
<div class="pp-disc">{bi("Personal revision notes, not official course material; not affiliated with or endorsed by the University of Bristol. Copyright in the original course materials belongs to their authors (github.com/cs-uob/software-tools); this pack contains the author's own summaries with short quoted examples. Non-commercial study use only.",
"个人复习笔记，非官方课程资料，与布里斯托大学无隶属关系、未经其认可。课程原始材料版权归原作者所有（github.com/cs-uob/software-tools）；本打印包为作者自行概括整理，仅少量引用示例。仅限非商业学习使用。")}</div>
<div class="pp-c pp-exam"><div class="pp-cb"><div class="l-en" lang="en">{rendered["tb1-exam"][1]}</div><div class="l-zh" lang="zh-CN">{rendered["tb1-exam"][2]}</div></div></div>
</section>'''
    # ---- A: checklists
    recaps = []
    for n in weeks:
        w = M.WEEKS[n]
        if not (w["recap_en"] or w["recap_zh"]):
            continue
        recaps.append(f'<div class="pp-recap m-{w["module"]}"><h3><span class="pp-wn">W{n}</span>{bi(esc(w["en"]), esc(w["zh"]))}</h3>'
                      f'<div class="pp-cb"><div class="l-en" lang="en">{md(w["recap_en"], "en")}</div><div class="l-zh" lang="zh-CN">{md(w["recap_zh"], "zh")}</div></div></div>')
    part_a = f'<section class="pp-part" id="pa"><h2 class="pp-h"><span>A</span>{bi("Exam checklists", "考点速记")}</h2>{"".join(recaps)}</section>'
    # ---- B: commands
    cblocks = []
    for n in weeks:
        cs = [x for x in M.CMDS if x["week"] == n]
        if not cs:
            continue
        rows = "".join(f'<tr><td><code>{esc(x["name"])}</code></td><td class="l-en">{inline(x["en"], "en")}</td>'
                       f'<td class="l-zh">{inline(x["zh"], "zh")}</td><td class="pp-ref">{CODE.get(x["cid"], "")}</td></tr>' for x in cs)
        cblocks.append(f'<tr class="pp-tr-h m-{M.WEEKS[n]["module"]}"><th colspan="4">W{n} · {bi(esc(M.WEEKS[n]["en"]), esc(M.WEEKS[n]["zh"]))}</th></tr>{rows}')
    part_b = (f'<section class="pp-part" id="pb"><h2 class="pp-h"><span>B</span>{bi("Command cheatsheet", "命令速查")}</h2>'
              f'<table class="pp-cmds"><tbody>{"".join(cblocks)}</tbody></table></section>')
    # ---- C: notes
    wk_html = []
    for n in weeks:
        w = M.WEEKS[n]
        q_en, q_zh = QUESTION[n]
        chain = " → ".join(f'{i}. {bi(esc(s["en"]), esc(s["zh"]))}' for i, s in enumerate(w["sections"], 1))
        parts = [f'<div class="pp-week m-{w["module"]}" id="pw-{n}"><div class="pp-wh"><span class="pp-wn">W{n}</span>'
                 f'<div><h2>{bi(esc(w["en"]), esc(w["zh"]))}</h2>'
                 f'<p class="pp-q"><b>Q</b> {bi(esc(q_en), esc(q_zh))}</p><p class="pp-chain">{chain}</p></div></div>']
        for si, s in enumerate(w["sections"], 1):
            parts.append(f'<h3 class="pp-sh"><span>{n}.{si}</span>{bi(esc(s["en"]), esc(s["zh"]))}</h3>')
            for d in s["concepts"]:
                _, en, zh, code = rendered[d["id"]]
                star = '<span class="pp-star">★</span>' if d["exam"] else ""
                parts.append(f'<div class="pp-c" id="p-{d["id"]}"><div class="pp-ct"><span class="pp-code">{CODE[d["id"]]}</span>'
                             f'<b>{esc(d["t_en"])}</b><span class="pp-tz l-zh">{esc(d["t_zh"])}</span>{star}</div>'
                             f'<div class="pp-cb"><div class="l-en" lang="en">{en}</div><div class="l-zh" lang="zh-CN">{zh}</div></div>{code}</div>')
        parts.append("</div>")
        wk_html.append("".join(parts))
    part_c = f'<section class="pp-part" id="pc"><h2 class="pp-h"><span>C</span>{bi("All notes by lecture", "全部知识点（按讲）")}</h2>{"".join(wk_html)}</section>'
    # ---- E: labs
    part_e = f'<section class="pp-part" id="pe"><h2 class="pp-h"><span>D</span>{bi("Labs: key points and solutions", "实验重点与参考答案")}</h2>{print_labs(rendered)}</section>'
    # ---- D: index
    items = "".join(
        f'<li><span class="ix-t"><a href="#p-{d["id"]}"><b>{esc(d["t_en"])}</b></a> <span class="l-zh">{esc(d["t_zh"])}</span></span><span class="pp-ref">{CODE[d["id"]]}</span></li>'
        for d in sorted(M.CONCEPTS, key=lambda x: x["t_en"].lower().lstrip("$.-`/~<")))
    part_d = f'<section class="pp-part" id="pd"><h2 class="pp-h"><span>E</span>{bi("A–Z term index", "A–Z 术语索引")}</h2><ul class="pp-index">{items}</ul></section>'
    bar = (f'<div class="pp-bar"><button type="button" onclick="window.print()">{bi("Print / Save as PDF", "打印 / 另存为 PDF")}</button>'
           f'<a class="pp-dl" href="exam-pack-bilingual.pdf" download>{bi("Ready-made PDF (bilingual)", "下载现成 PDF（中英对照）")}</a>'
           f'<span>{bi("Tip: A4, scale 100%, tick “Background graphics”. Choose 对照 / 中文 / EN first; English terms are kept in every mode.", "提示：A4 纸、缩放 100%、勾选“背景图形”。先在右上角选 对照 / 中文 / EN；任何模式下英文术语都会保留。")}</span></div>')
    body = f'<div class="pp">{bar}{cover}{part_a}{part_b}{part_c}{part_e}{part_d}</div>'
    body = re.sub(r'href="w\d\d\.html#c-([\w-]+)"', r'href="#p-\1"', body)
    return page("Revision print pack 复习资料打印包 — Software Tools", body, side=False)


def main():
    assign_codes()
    rendered = {d["id"]: render_concept(d) for d in M.CONCEPTS}   # first pass fills REFS
    pages = {}
    for n in sorted(M.WEEKS):
        w = M.WEEKS[n]
        pages[f'{w["slug"]}.html'] = page(f'W{n} {w["en"]} · {w["zh"]} — Software Tools',
                                          week_main(n, rendered) + prevnext(n), active=n)
    allbody = (f'<h1>{bi("All lectures in one page", "全部内容（单页 / 打印版）")}</h1>'
               f'<p class="lede">{bi("Everything on one page: handy for Ctrl+F and for printing.", "全部内容在一页：方便 Ctrl+F 搜索，也方便打印成开卷考试用的笔记。")}</p>'
               + "".join(week_main(n, rendered, "h1") for n in sorted(M.WEEKS)))
    # on all.html, links should stay on the page
    allbody = re.sub(r'href="w\d\d\.html#', 'href="#', allbody)
    allbody = re.sub(r'"h": "w\d\d\.html#', '"h": "#', allbody)
    pages["all.html"] = page("All-in-one 全部内容 — Software Tools", allbody)
    pages["glossary.html"] = glossary_page()
    pages["commands.html"] = commands_page()
    pages["index.html"] = index_page()
    pages["mindmap.html"] = mindmap_page()
    pages["print.html"] = print_page(rendered)
    for n in sorted(LABS):
        pages[lab_href(n)] = page(f'Lab {n} {LABS[n]["en"]} · {LABS[n]["zh"]} — Software Tools',
                                  lab_main(n) + lab_pager(n), lab_active=n)
    pages["labs.html"] = labs_index_page()
    pages["quiz.html"] = quiz_page()
    if ERRORS:
        print("\n".join(ERRORS))
        sys.exit(1)
    for name, text in pages.items():
        (OUT / name).write_text(text, encoding="utf-8")
    ix = search_index()
    (OUT / "assets" / "search-index.js").write_text(ix, encoding="utf-8")
    n_ix = ix.count('{"k":')
    print(f"search index: {n_ix} entries, {len(ix.encode()) // 1024} KB")
    print(f"ok: {len(pages)} pages, {len(M.CONCEPTS)} concepts, {len(M.CMDS)} commands, "
          f"{sum(len(v) for v in REFS.values())} cross-links")


if __name__ == "__main__":
    main()
