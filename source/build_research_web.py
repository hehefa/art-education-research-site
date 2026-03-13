from __future__ import annotations

import json
import re
import shutil
from dataclasses import dataclass, asdict
from html import escape
from pathlib import Path

import markdown

ROOT = Path('/Users/hefa/.openclaw/workspace-liuzi/01-Projects/艺术教育体系调研')
OUT = Path('/Users/hefa/.openclaw/workspace-liuzi/output/艺术教育体系调研网页站')
SOURCE_OUT = OUT / 'source'

FEATURED = [
    '2026-03-13_第一阶段研究深度总结.md',
    '2026-03-13_第二轮深挖执行方案.md',
    '艺术教育体系横向对比报告.md',
    '13-视觉传达-英美项目要求与作品集规则.md',
    '14-产品工业设计-英美项目要求与作品集规则.md',
    '15-室内空间建筑相关-英美项目要求与作品集规则.md',
]

CATEGORY_ORDER = [
    '总览与总控',
    '项目级深挖',
    '体系调研',
    '方向深度调研',
    '细分领域调研',
]

RESOURCE_ORDER = [
    '官方原始文档',
    '提取文本',
]

HOME_FILTERS = [
    ('all', '全部'),
    ('advisor', '顾问优先'),
    ('family', '家长/学生优先'),
    ('deepdive', '项目级深挖'),
    ('system', '体系/框架'),
    ('toolkit', '工具模板'),
]


@dataclass
class Doc:
    id: str
    title: str
    rel_path: str
    category: str
    section: str
    source_href: str
    html: str
    excerpt: str
    read_minutes: int
    headings: list[dict]
    words: int
    featured: bool
    audiences: list[str]
    labels: list[str]
    family_bucket: str


def clean_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def category_for(rel: str) -> tuple[str, str]:
    p = Path(rel)
    if p.parts[0] == '方向深度调研':
        return '方向深度调研', p.parts[0]
    if p.parts[0] == '细分领域调研':
        return '细分领域调研', p.parts[0]
    name = p.name
    if re.match(r'^(13|14|15)-', name):
        return '项目级深挖', '项目级深挖'
    if name.startswith('2026-03-13_'):
        return '总览与总控', '总览与总控'
    if any(key in name for key in ['A-Level', 'AP', 'IB', 'BTEC', '横向对比', '调研框架']):
        return '体系调研', '体系调研'
    return '总览与总控', '总览与总控'


def title_for(path: Path, text: str) -> str:
    for line in text.splitlines():
        m = re.match(r'^#\s+(.+?)\s*$', line.strip())
        if m:
            return m.group(1)
    return path.stem


def slugify(s: str) -> str:
    s = s.strip().lower()
    s = re.sub(r'<[^>]+>', '', s)
    s = re.sub(r'[`*_~\[\](){}!?:;,."“”‘’/\\]+', '-', s)
    s = re.sub(r'\s+', '-', s)
    s = re.sub(r'-+', '-', s).strip('-')
    return s or 'section'


def add_anchor_ids(html_text: str) -> str:
    def repl(match: re.Match) -> str:
        level = match.group(1)
        attrs = match.group(2) or ''
        inner = match.group(3)
        plain = re.sub(r'<[^>]+>', '', inner)
        slug = slugify(plain)
        if 'id=' in attrs:
            return match.group(0)
        return f'<h{level}{attrs} id="{slug}">{inner}</h{level}>'

    return re.sub(r'<h([1-4])(.*?)>(.*?)</h\1>', repl, html_text, flags=re.S)


def render_markdown(text: str) -> str:
    body = markdown.markdown(
        text,
        extensions=['tables', 'fenced_code', 'sane_lists', 'toc'],
        output_format='html5',
    )
    return add_anchor_ids(body)


def make_excerpt(text: str) -> str:
    lines = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or line.startswith('>') or line.startswith('- '):
            continue
        lines.append(line)
    blob = ' '.join(lines)
    blob = re.sub(r'\s+', ' ', blob)
    return blob[:180] + ('…' if len(blob) > 180 else '')


def read_minutes(text: str) -> int:
    chars = len(re.sub(r'\s+', '', text))
    return max(1, round(chars / 900))


def word_count(text: str) -> int:
    return len(re.sub(r'\s+', '', text))


def headings_from_markdown(text: str) -> list[dict]:
    items: list[dict] = []
    for line in text.splitlines():
        m = re.match(r'^(#{1,4})\s+(.+?)\s*$', line)
        if not m:
            continue
        level = len(m.group(1))
        label = m.group(2).strip()
        slug = slugify(label)
        items.append({'level': level, 'text': label, 'slug': slug})
    return items


def infer_tags(title: str, rel: str, category: str) -> tuple[list[str], list[str], str]:
    hay = f'{title} {rel} {category}'
    audiences = ['research']
    labels: list[str] = []
    bucket = 'archive'

    if category == '项目级深挖':
        labels.append('项目级深挖')
        bucket = 'deepdive'
        audiences.append('advisor')
    if category == '体系调研':
        labels.append('体系框架')
        bucket = 'system'
    if category == '方向深度调研':
        labels.append('方向判断')
        bucket = 'direction'
        audiences.append('advisor')
    if category == '细分领域调研':
        labels.append('细分工具')
        bucket = 'toolkit'
        audiences.append('advisor')

    if any(k in hay for k in ['咨询', '问诊', '匹配', 'SOP', '总表', '规划', '时间线']):
        audiences.append('advisor')
        labels.append('顾问工具')
        bucket = 'toolkit'
    if any(k in hay for k in ['学生', '家长', '决策手册']):
        audiences.append('family')
        labels.append('家长/学生')
    if any(k in hay for k in ['总结', '执行方案', '横向对比', '官方更新']):
        audiences.append('advisor')
        labels.append('建议先读')
        if bucket == 'archive':
            bucket = 'system'

    audiences = sorted(set(audiences))
    labels = sorted(set(labels), key=labels.index if labels else None)
    return audiences, labels, bucket


def gather_docs() -> list[Doc]:
    docs: list[Doc] = []
    md_files = sorted(ROOT.rglob('*.md'))
    idx = 1
    for path in md_files:
        if '.venv' in path.parts:
            continue
        rel = path.relative_to(ROOT).as_posix()
        text = path.read_text(encoding='utf-8')
        title = title_for(path, text)
        category, section = category_for(rel)
        audiences, labels, bucket = infer_tags(title, rel, category)
        source_target = SOURCE_OUT / rel
        source_target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, source_target)
        docs.append(
            Doc(
                id=f'doc-{idx:03d}',
                title=title,
                rel_path=rel,
                category=category,
                section=section,
                source_href=f'source/{rel}',
                html=render_markdown(text),
                excerpt=make_excerpt(text),
                read_minutes=read_minutes(text),
                headings=headings_from_markdown(text),
                words=word_count(text),
                featured=path.name in FEATURED,
                audiences=audiences,
                labels=labels,
                family_bucket=bucket,
            )
        )
        idx += 1
    return docs


def copy_resources() -> dict[str, list[dict]]:
    resources: dict[str, list[dict]] = {k: [] for k in RESOURCE_ORDER}
    for path in sorted(ROOT.rglob('*')):
        if '.venv' in path.parts or not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() == '.md':
            continue
        target = SOURCE_OUT / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        group = '官方原始文档' if rel.startswith('official-docs/') else '提取文本'
        if rel.startswith('extracted-text/'):
            group = '提取文本'
        resources.setdefault(group, []).append(
            {
                'title': path.name,
                'rel_path': rel,
                'href': f'source/{rel}',
                'ext': path.suffix.lower().lstrip('.'),
            }
        )
    return resources


def render_doc_chip(doc: Doc) -> str:
    label_html = ''.join(f'<span class="doc-tag">{escape(label)}</span>' for label in doc.labels[:3])
    audiences = ' '.join(doc.audiences)
    return f'''<a class="feature-card" href="#{doc.id}" data-doc="{doc.id}" data-audience="{audiences}" data-bucket="{doc.family_bucket}">
        <div class="feature-card-top">
            <span class="eyebrow">{escape(doc.category)}</span>
            <div class="tag-row">{label_html}</div>
        </div>
        <h3>{escape(doc.title)}</h3>
        <p>{escape(doc.excerpt)}</p>
        <div class="meta-line"><span>{doc.read_minutes} 分钟阅读</span><span>{escape(doc.rel_path)}</span></div>
    </a>'''


def render_mini_doc(doc: Doc) -> str:
    audiences = ' '.join(doc.audiences)
    label = doc.labels[0] if doc.labels else doc.category
    return f'''<a class="mini-doc" href="#{doc.id}" data-doc="{doc.id}" data-audience="{audiences}" data-bucket="{doc.family_bucket}">
        <span class="mini-kicker">{escape(label)}</span>
        <strong>{escape(doc.title)}</strong>
        <span>{doc.read_minutes} 分钟 · {escape(doc.rel_path)}</span>
    </a>'''


def build_home(docs: list[Doc], resources: dict[str, list[dict]]) -> str:
    total_chars = sum(d.words for d in docs)
    deep_dives = [d for d in docs if d.category == '项目级深挖']
    advisor_docs = [d for d in docs if 'advisor' in d.audiences][:6]
    family_docs = [d for d in docs if 'family' in d.audiences][:4]
    featured_docs = [d for d in docs if d.featured][:6]

    filter_buttons_parts = []
    for key, label in HOME_FILTERS:
        active = ' active' if key == 'all' else ''
        filter_buttons_parts.append(
            f'<button class="filter-pill{active}" data-home-filter="{key}">{label}</button>'
        )
    filter_buttons = ''.join(filter_buttons_parts)

    quick_lanes = f'''
    <section class="home-section-block quicklane-grid">
      <article class="entry-panel" data-home-card data-audience="advisor research" data-bucket="toolkit deepdive system">
        <span class="section-kicker">顾问版入口</span>
        <h3>先看判断框架，再下钻到项目级硬规则。</h3>
        <p>适合发哥、顾问内部、选校判断和作品集诊断。优先推荐总控总结、横向对比、项目级深挖与问诊工具。</p>
        <div class="entry-links">{''.join(render_mini_doc(d) for d in advisor_docs[:4])}</div>
      </article>
      <article class="entry-panel" data-home-card data-audience="family research" data-bucket="toolkit system">
        <span class="section-kicker">家长 / 学生入口</span>
        <h3>先理解路径差异，再判断适不适合申。</h3>
        <p>适合给学生和家长快速进入，不先被学校名轰炸，而是先建立专业方向、体系差异和准备顺序。</p>
        <div class="entry-links">{''.join(render_mini_doc(d) for d in family_docs[:4])}</div>
      </article>
      <article class="entry-panel" data-home-card data-audience="research" data-bucket="system direction toolkit deepdive">
        <span class="section-kicker">研究员入口</span>
        <h3>按层级浏览，保留证据链与原始附录。</h3>
        <p>适合继续往下补资料。站内保留了原 Markdown、PDF、抓取 HTML 和提取文本，便于二次核验与继续扩写。</p>
        <div class="entry-badges"><span>原文入口</span><span>附录证据</span><span>自动生成</span></div>
      </article>
    </section>
    '''

    spotlight = ''.join(render_doc_chip(doc) for doc in deep_dives)
    featured_cards = ''.join(render_doc_chip(doc) for doc in featured_docs)

    category_blocks = []
    for category in CATEGORY_ORDER:
        group = [d for d in docs if d.category == category]
        if not group:
            continue
        items = ''.join(render_mini_doc(d) for d in group[:8])
        category_blocks.append(
            f'''<section class="home-section-block doc-cluster" data-home-card data-audience="{' '.join(sorted(set(a for d in group for a in d.audiences)))}" data-bucket="{' '.join(sorted(set(d.family_bucket for d in group)))}">
                <div class="section-head">
                    <span class="section-kicker">{escape(category)}</span>
                    <h2>{escape(category)}</h2>
                    <p>{len(group)} 篇文档，适合从这一层开始顺着往下读。</p>
                </div>
                <div class="mini-grid">{items}</div>
            </section>'''
        )

    resource_blocks = []
    for group_name in RESOURCE_ORDER:
        files = resources.get(group_name, [])
        if not files:
            continue
        lis = ''.join(
            f'<li><a href="{escape(f["href"])}" target="_blank">{escape(f["title"])} <span>{escape(f["ext"].upper())}</span></a></li>'
            for f in files
        )
        resource_blocks.append(
            f'''<section class="resource-block">
                <div class="section-head compact">
                    <span class="section-kicker">资源</span>
                    <h3>{escape(group_name)}</h3>
                    <p>{len(files)} 份</p>
                </div>
                <ul class="resource-list">{lis}</ul>
            </section>'''
        )

    return f'''
    <section class="hero-panel">
        <div class="hero-copy">
            <span class="hero-badge">艺术教育体系调研 · 本地网页站 V2</span>
            <h1>把整套调研库，升级成可连续浏览、按用途切换的知识站。</h1>
            <p>这次不是简单把 Markdown 摆上网页，而是把它做成一套能按顾问 / 家长 / 研究者三种用途进入的本地知识库。你可以从总控进，也可以直接从视觉传达、产品设计、空间建筑三个专题包切入。</p>
        </div>
        <div class="hero-stats">
            <div class="stat-card"><span>研究文档</span><strong>{len(docs)}</strong></div>
            <div class="stat-card"><span>累计字数</span><strong>{total_chars:,}</strong></div>
            <div class="stat-card"><span>项目级深挖</span><strong>{len(deep_dives)}</strong></div>
            <div class="stat-card"><span>附录资源</span><strong>{sum(len(v) for v in resources.values())}</strong></div>
        </div>
    </section>

    <section class="home-section-block filter-bar-wrap">
      <div class="section-head compact compact-inline">
        <div>
          <span class="section-kicker">快速切换</span>
          <h3>按你的使用场景筛一遍</h3>
        </div>
        <p id="homeFilterHint">默认显示全部内容。点下面按钮可切换顾问版、家长版、项目级深挖等视角。</p>
      </div>
      <div class="filter-pills">{filter_buttons}</div>
    </section>

    {quick_lanes}

    <section class="home-section-block" data-home-card data-audience="advisor research" data-bucket="deepdive">
        <div class="section-head">
            <span class="section-kicker">专题入口</span>
            <h2>先从三个项目级深挖包切入</h2>
            <p>这是当前最值钱的三块：已经从“资料整理”升级成“申请规则对照”。</p>
        </div>
        <div class="feature-grid">{spotlight}</div>
    </section>

    <section class="home-section-block" data-home-card data-audience="advisor research family" data-bucket="system deepdive">
        <div class="section-head">
            <span class="section-kicker">建议起点</span>
            <h2>先看这几份，最快进入全局</h2>
            <p>如果你只想快速抓全局，先看总结、执行方案、横向对比，再进专业包。</p>
        </div>
        <div class="feature-grid">{featured_cards}</div>
    </section>

    {''.join(category_blocks)}

    <section class="home-section-block resources-wrapper" data-home-card data-audience="research advisor" data-bucket="system toolkit">
        <div class="section-head">
            <span class="section-kicker">附录与证据</span>
            <h2>官方文档与提取文本</h2>
            <p>原始官方文件、抓取页面和提取文本都被打包进站点，方便交叉验证与继续深挖。</p>
        </div>
        <div class="resource-grid">{''.join(resource_blocks)}</div>
    </section>
    '''


def build_nav(docs: list[Doc]) -> str:
    parts = ['<div class="nav-groups">']
    for category in CATEGORY_ORDER:
        group = [d for d in docs if d.category == category]
        if not group:
            continue
        items = ''.join(
            f'''<button class="nav-item" data-doc="{d.id}">
                    <span class="nav-title">{escape(d.title)}</span>
                    <span class="nav-meta">{d.read_minutes} 分钟</span>
                </button>'''
            for d in group
        )
        parts.append(
            f'''<section class="nav-group">
                <div class="nav-group-title">{escape(category)} <span>{len(group)}</span></div>
                {items}
            </section>'''
        )
    parts.append('</div>')
    return ''.join(parts)


def build_site() -> None:
    clean_dir(OUT)
    SOURCE_OUT.mkdir(parents=True, exist_ok=True)
    docs = gather_docs()
    resources = copy_resources()
    data = {
        'docs': [asdict(d) for d in docs],
        'home_html': build_home(docs, resources),
    }
    json_blob = json.dumps(data, ensure_ascii=False).replace('</', '<\\/')
    nav_html = build_nav(docs)

    html = f'''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>艺术教育体系调研网页站</title>
  <style>
    :root {{
      --bg: #0f0d14;
      --panel: rgba(18, 18, 26, 0.88);
      --panel-2: rgba(245, 239, 229, 0.96);
      --ink: #f4efe6;
      --muted: #b8b0a3;
      --accent: #e8a84f;
      --accent-2: #87d6c3;
      --accent-3: #f3d7aa;
      --line: rgba(255,255,255,0.08);
      --shadow: 0 24px 60px rgba(0,0,0,0.35);
      --mono: "SF Mono", "Fira Code", monospace;
      --serif: "Iowan Old Style", "Baskerville", "Times New Roman", serif;
      --sans: "Avenir Next", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", sans-serif;
    }}
    * {{ box-sizing: border-box; }}
    html, body {{ margin: 0; min-height: 100%; background:
      radial-gradient(circle at top left, rgba(135,214,195,0.12), transparent 28%),
      radial-gradient(circle at top right, rgba(232,168,79,0.14), transparent 24%),
      linear-gradient(180deg, #14111a 0%, #0b0b10 100%);
      color: var(--ink); font-family: var(--sans); }}
    body::before {{ content: ""; position: fixed; inset: 0; pointer-events: none; opacity: .18;
      background-image: radial-gradient(rgba(255,255,255,.55) .55px, transparent .55px);
      background-size: 12px 12px; mix-blend-mode: soft-light; }}
    a {{ color: inherit; text-decoration: none; }}
    button, input {{ font: inherit; }}
    .app {{ display: grid; grid-template-columns: 320px minmax(0, 1fr) 280px; min-height: 100vh; gap: 0; }}
    .sidebar {{ position: sticky; top: 0; height: 100vh; padding: 26px 20px; border-right: 1px solid var(--line); background: linear-gradient(180deg, rgba(255,255,255,0.035), rgba(255,255,255,0.02)); backdrop-filter: blur(20px); overflow: auto; }}
    .brand {{ margin-bottom: 18px; }}
    .brand .eyebrow {{ display: inline-flex; padding: 6px 10px; border: 1px solid rgba(232,168,79,.28); border-radius: 999px; color: var(--accent); font-size: 12px; letter-spacing: .08em; text-transform: uppercase; }}
    .brand h1 {{ font-family: var(--serif); font-size: 28px; line-height: 1.05; margin: 14px 0 10px; letter-spacing: -.02em; }}
    .brand p {{ margin: 0; color: var(--muted); font-size: 14px; line-height: 1.6; }}
    .search-wrap {{ margin: 18px 0 20px; }}
    .search-wrap input {{ width: 100%; padding: 14px 16px; border-radius: 18px; border: 1px solid rgba(255,255,255,0.08); background: rgba(255,255,255,0.04); color: var(--ink); outline: none; }}
    .search-wrap input::placeholder {{ color: #948b7f; }}
    .nav-groups {{ display: grid; gap: 18px; }}
    .nav-group-title {{ display: flex; justify-content: space-between; align-items: center; color: var(--accent-2); font-size: 12px; text-transform: uppercase; letter-spacing: .12em; margin-bottom: 10px; }}
    .nav-item {{ width: 100%; text-align: left; display: grid; gap: 4px; padding: 12px 12px 13px; border-radius: 16px; border: 1px solid transparent; background: transparent; color: var(--ink); cursor: pointer; transition: .2s ease; }}
    .nav-item:hover {{ background: rgba(255,255,255,0.05); border-color: rgba(255,255,255,0.08); transform: translateX(2px); }}
    .nav-item.active {{ background: linear-gradient(180deg, rgba(232,168,79,0.16), rgba(232,168,79,0.07)); border-color: rgba(232,168,79,0.28); }}
    .nav-title {{ font-size: 14px; line-height: 1.45; }}
    .nav-meta {{ color: var(--muted); font-size: 12px; }}
    .content {{ padding: 34px 40px 80px; min-width: 0; }}
    .content-shell {{ max-width: 1060px; margin: 0 auto; }}
    .topbar {{ display: flex; justify-content: space-between; gap: 18px; align-items: center; margin-bottom: 26px; }}
    .topbar .crumb {{ color: var(--muted); font-size: 13px; letter-spacing: .08em; text-transform: uppercase; }}
    .topbar .actions {{ display: flex; gap: 10px; flex-wrap: wrap; }}
    .ghost-btn {{ padding: 10px 14px; border-radius: 999px; border: 1px solid rgba(255,255,255,0.08); background: rgba(255,255,255,0.04); color: var(--ink); cursor: pointer; }}
    .paper {{ background: var(--panel-2); color: #201a17; border-radius: 34px; box-shadow: var(--shadow); overflow: hidden; }}
    .paper-header {{ padding: 42px 42px 28px; background: linear-gradient(180deg, rgba(32,25,21,0.045), rgba(255,255,255,0)); border-bottom: 1px solid rgba(32,25,21,0.08); }}
    .doc-eyebrow {{ display: inline-flex; gap: 10px; align-items: center; color: #8b5f16; font-size: 12px; letter-spacing: .11em; text-transform: uppercase; }}
    .doc-eyebrow::before {{ content: ""; width: 22px; height: 1px; background: currentColor; opacity: .65; }}
    .paper-header h2 {{ font-family: var(--serif); margin: 14px 0 12px; font-size: clamp(32px, 4.5vw, 58px); line-height: 0.98; letter-spacing: -.03em; }}
    .doc-meta, .doc-chip-row {{ display: flex; gap: 12px; flex-wrap: wrap; color: #7b7267; font-size: 14px; }}
    .doc-chip-row {{ margin-top: 10px; }}
    .doc-chip {{ display:inline-flex; align-items:center; padding:6px 10px; border-radius:999px; background:rgba(24,18,14,.06); color:#6a584d; font-size:12px; text-transform:uppercase; letter-spacing:.08em; }}
    .doc-body {{ padding: 18px 42px 24px; font-size: 17px; line-height: 1.88; }}
    .doc-footer-nav {{ display:flex; justify-content:space-between; gap:16px; padding: 0 42px 40px; }}
    .doc-footer-link {{ flex:1; padding:16px 18px; border-radius:18px; background:rgba(24,18,14,.05); border:1px solid rgba(24,18,14,.08); }}
    .doc-footer-link small {{ display:block; color:#8c7f75; margin-bottom:6px; text-transform:uppercase; letter-spacing:.08em; }}
    .doc-footer-link strong {{ font-size:15px; line-height:1.5; color:#211a17; }}
    .doc-body h1, .doc-body h2, .doc-body h3, .doc-body h4 {{ font-family: var(--serif); line-height: 1.12; color: #17110e; margin-top: 1.8em; margin-bottom: .7em; scroll-margin-top: 24px; }}
    .doc-body h1 {{ font-size: 2.2rem; }}
    .doc-body h2 {{ font-size: 1.7rem; }}
    .doc-body h3 {{ font-size: 1.32rem; }}
    .doc-body p {{ margin: 0 0 1em; }}
    .doc-body ul, .doc-body ol {{ padding-left: 1.4em; margin: 0 0 1.1em; }}
    .doc-body li {{ margin: .22em 0; }}
    .doc-body blockquote {{ margin: 1.5em 0; padding: 16px 18px 16px 20px; border-left: 3px solid var(--accent); background: rgba(232,168,79,.10); border-radius: 0 16px 16px 0; color: #4d4038; }}
    .doc-body code {{ font-family: var(--mono); background: rgba(18,18,26,.08); padding: .12em .38em; border-radius: 6px; font-size: .88em; }}
    .doc-body pre {{ overflow: auto; padding: 18px; background: #17151b; color: #efe8df; border-radius: 16px; }}
    .doc-body pre code {{ background: transparent; padding: 0; }}
    .doc-body table {{ width: 100%; border-collapse: collapse; margin: 1.6em 0; font-size: 14px; }}
    .doc-body th, .doc-body td {{ border: 1px solid rgba(24,18,14,0.12); padding: 12px 10px; text-align: left; vertical-align: top; }}
    .doc-body th {{ background: rgba(24,18,14,0.06); }}
    .doc-body hr {{ border: 0; border-top: 1px solid rgba(24,18,14,0.12); margin: 2em 0; }}
    .doc-body a {{ color: #135e57; text-decoration: underline; text-underline-offset: 3px; }}
    .hero-panel {{ display: grid; grid-template-columns: 1.3fr .95fr; gap: 28px; padding: 30px; background: linear-gradient(180deg, rgba(255,255,255,.04), rgba(255,255,255,.02)); border: 1px solid rgba(255,255,255,.08); border-radius: 32px; box-shadow: var(--shadow); }}
    .hero-copy h1 {{ font-family: var(--serif); font-size: clamp(34px, 5vw, 72px); line-height: .96; margin: 16px 0; letter-spacing: -.04em; }}
    .hero-copy p {{ margin: 0; color: var(--muted); font-size: 16px; line-height: 1.8; max-width: 54ch; }}
    .hero-badge, .eyebrow, .section-kicker {{ display: inline-flex; align-items: center; gap: 8px; color: var(--accent); border: 1px solid rgba(232,168,79,.28); padding: 7px 12px; border-radius: 999px; font-size: 12px; letter-spacing: .09em; text-transform: uppercase; }}
    .hero-stats {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }}
    .stat-card {{ padding: 18px; border-radius: 24px; background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.08); display: grid; gap: 8px; }}
    .stat-card span {{ font-size: 12px; color: var(--muted); text-transform: uppercase; letter-spacing: .1em; }}
    .stat-card strong {{ font-family: var(--serif); font-size: 34px; line-height: 1; }}
    .home-section-block {{ margin-top: 34px; }}
    .section-head {{ margin-bottom: 18px; }}
    .section-head h2, .section-head h3 {{ margin: 14px 0 8px; font-family: var(--serif); font-size: clamp(28px, 4vw, 42px); line-height: 1.02; }}
    .section-head p {{ margin: 0; color: var(--muted); max-width: 68ch; line-height:1.8; }}
    .section-head.compact h3 {{ font-size: 24px; }}
    .compact-inline {{ display:flex; justify-content:space-between; gap:18px; align-items:end; }}
    .filter-pills {{ display:flex; flex-wrap:wrap; gap:10px; }}
    .filter-pill {{ padding:11px 16px; border-radius:999px; border:1px solid rgba(255,255,255,.08); background:rgba(255,255,255,.03); color:var(--ink); cursor:pointer; transition:.2s ease; }}
    .filter-pill.active, .filter-pill:hover {{ background:linear-gradient(180deg, rgba(232,168,79,.18), rgba(232,168,79,.08)); border-color:rgba(232,168,79,.28); }}
    .quicklane-grid {{ display:grid; grid-template-columns:repeat(3,minmax(0,1fr)); gap:16px; }}
    .entry-panel {{ padding:24px; border-radius:28px; border:1px solid rgba(255,255,255,.08); background:linear-gradient(180deg, rgba(255,255,255,.05), rgba(255,255,255,.025)); box-shadow: var(--shadow); }}
    .entry-panel h3 {{ font-family:var(--serif); font-size:30px; line-height:1.04; margin:16px 0 10px; }}
    .entry-panel p {{ margin:0 0 14px; color:var(--muted); line-height:1.8; }}
    .entry-links {{ display:grid; gap:10px; }}
    .entry-badges {{ display:flex; gap:8px; flex-wrap:wrap; }}
    .entry-badges span, .doc-tag, .mini-kicker {{ display:inline-flex; align-items:center; padding:6px 10px; border-radius:999px; background:rgba(255,255,255,.06); color:var(--accent-3); font-size:11px; letter-spacing:.08em; text-transform:uppercase; }}
    .feature-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }}
    .feature-card {{ display: grid; gap: 12px; padding: 22px; border-radius: 24px; background: linear-gradient(180deg, rgba(255,255,255,.05), rgba(255,255,255,.03)); border: 1px solid rgba(255,255,255,.08); transition: .22s ease; }}
    .feature-card:hover {{ transform: translateY(-4px); border-color: rgba(232,168,79,.25); box-shadow: 0 18px 42px rgba(0,0,0,.24); }}
    .feature-card-top {{ display:flex; justify-content:space-between; gap:12px; align-items:flex-start; }}
    .tag-row {{ display:flex; gap:6px; flex-wrap:wrap; justify-content:flex-end; }}
    .feature-card h3 {{ margin: 0; font-family: var(--serif); font-size: 28px; line-height: 1.08; }}
    .feature-card p {{ margin: 0; color: var(--muted); line-height: 1.78; }}
    .meta-line {{ display: flex; justify-content: space-between; gap: 12px; color: #9b9286; font-size: 13px; }}
    .mini-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 12px; }}
    .mini-doc {{ display: grid; gap: 7px; padding: 16px 18px; border-radius: 18px; background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.06); transition: .2s ease; }}
    .mini-doc:hover {{ border-color: rgba(135,214,195,.28); transform: translateY(-2px); }}
    .mini-doc strong {{ font-size: 15px; line-height: 1.5; }}
    .mini-doc span:last-child {{ color: var(--muted); font-size: 12px; }}
    .resource-grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; }}
    .resource-block {{ padding: 20px; border-radius: 24px; background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.07); }}
    .resource-list {{ list-style: none; padding: 0; margin: 14px 0 0; display: grid; gap: 8px; }}
    .resource-list li a {{ display: flex; justify-content: space-between; gap: 12px; padding: 10px 12px; border-radius: 14px; background: rgba(255,255,255,.035); color: var(--ink); }}
    .resource-list li a span {{ color: var(--accent); font-size: 12px; letter-spacing: .1em; text-transform: uppercase; }}
    .home-hidden {{ display:none !important; }}
    .aside {{ position: sticky; top: 0; height: 100vh; padding: 34px 22px 30px; border-left: 1px solid var(--line); background: linear-gradient(180deg, rgba(255,255,255,.028), rgba(255,255,255,.015)); overflow: auto; }}
    .aside-card {{ padding: 18px; border-radius: 22px; background: rgba(255,255,255,.04); border: 1px solid rgba(255,255,255,.07); margin-bottom: 16px; }}
    .aside-card h3 {{ margin: 0 0 10px; font-size: 13px; color: var(--accent-2); letter-spacing: .12em; text-transform: uppercase; }}
    .aside-card p, .aside-card li {{ margin: 0; color: var(--muted); font-size: 14px; line-height: 1.7; }}
    .toc-list {{ list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }}
    .toc-list button {{ width: 100%; text-align: left; background: transparent; color: #ddd4c7; border: 0; padding: 0; cursor: pointer; }}
    .toc-level-1 {{ font-weight: 700; }}
    .toc-level-2 {{ padding-left: 10px; }}
    .toc-level-3 {{ padding-left: 20px; color: #b4ac9f; }}
    .doc-empty {{ color: var(--muted); }}
    @media (max-width: 1180px) {{
      .app {{ grid-template-columns: 300px minmax(0,1fr); }}
      .aside {{ display: none; }}
      .quicklane-grid {{ grid-template-columns:1fr; }}
    }}
    @media (max-width: 900px) {{
      .app {{ grid-template-columns: 1fr; }}
      .sidebar {{ position: relative; height: auto; border-right: 0; border-bottom: 1px solid var(--line); }}
      .content {{ padding: 22px 16px 56px; }}
      .content-shell {{ max-width: 100%; }}
      .paper-header, .doc-body, .doc-footer-nav {{ padding-left: 20px; padding-right: 20px; }}
      .hero-panel {{ grid-template-columns: 1fr; padding: 22px; }}
      .compact-inline {{ display:block; }}
      .doc-footer-nav {{ flex-direction:column; }}
    }}
  </style>
</head>
<body>
  <div class="app">
    <aside class="sidebar">
      <div class="brand">
        <span class="eyebrow">Research Web</span>
        <h1>艺术教育体系调研站</h1>
        <p>把散落的研究文档、深挖包与附录证据，整理成能连续阅读、按用途切换的本地网页站。</p>
      </div>
      <div class="search-wrap">
        <input id="searchInput" type="search" placeholder="搜索标题、路径、关键词…" />
      </div>
      <button class="nav-item active" id="homeNavBtn" data-doc="__home__">
        <span class="nav-title">首页总览</span>
        <span class="nav-meta">进入研究全景</span>
      </button>
      {nav_html}
    </aside>

    <main class="content">
      <div class="content-shell">
        <div class="topbar">
          <div class="crumb" id="crumb">研究总览 / Home</div>
          <div class="actions">
            <a class="ghost-btn" href="source/" target="_blank">查看原文件目录</a>
            <button class="ghost-btn" id="copyLinkBtn">复制当前地址</button>
          </div>
        </div>
        <div id="mount"></div>
      </div>
    </main>

    <aside class="aside">
      <div class="aside-card">
        <h3>当前模式</h3>
        <p id="modeHint">首页会显示按用途整理好的知识入口；切换到单篇时，右侧会显示文档目录和推荐阅读顺序。</p>
      </div>
      <div class="aside-card">
        <h3>当前文档结构</h3>
        <ul class="toc-list" id="toc"></ul>
      </div>
      <div class="aside-card">
        <h3>说明</h3>
        <p>站点为本地静态网页生成版。后续新增 Markdown 文档后，只需重新运行生成脚本即可自动更新整站。</p>
      </div>
    </aside>
  </div>

  <script id="site-data" type="application/json">{json_blob}</script>
  <script>
    const data = JSON.parse(document.getElementById('site-data').textContent);
    const docs = data.docs;
    const docsById = Object.fromEntries(docs.map(doc => [doc.id, doc]));
    const docOrder = docs.map(doc => doc.id);
    const mount = document.getElementById('mount');
    const toc = document.getElementById('toc');
    const crumb = document.getElementById('crumb');
    const modeHint = document.getElementById('modeHint');
    const navButtons = Array.from(document.querySelectorAll('.nav-item[data-doc]'));
    const searchInput = document.getElementById('searchInput');
    const copyLinkBtn = document.getElementById('copyLinkBtn');
    let homeFilter = 'all';

    function setActive(docId) {{
      navButtons.forEach(btn => btn.classList.toggle('active', btn.dataset.doc === docId));
    }}

    function bindDocLinks(scope=document) {{
      scope.querySelectorAll('[data-doc]').forEach(el => {{
        el.addEventListener('click', evt => {{
          evt.preventDefault();
          location.hash = el.dataset.doc;
        }});
      }});
    }}

    function applyHomeFilter(filter) {{
      homeFilter = filter;
      mount.querySelectorAll('[data-home-filter]').forEach(btn => btn.classList.toggle('active', btn.dataset.homeFilter === filter));
      mount.querySelectorAll('[data-home-card]').forEach(card => {{
        const audiences = (card.dataset.audience || '').split(/\s+/).filter(Boolean);
        const buckets = (card.dataset.bucket || '').split(/\s+/).filter(Boolean);
        let visible = true;
        if (filter === 'advisor') visible = audiences.includes('advisor');
        else if (filter === 'family') visible = audiences.includes('family');
        else if (filter === 'deepdive') visible = buckets.includes('deepdive');
        else if (filter === 'system') visible = buckets.includes('system');
        else if (filter === 'toolkit') visible = buckets.includes('toolkit');
        card.classList.toggle('home-hidden', !visible);
      }});
      const map = {{
        all: '当前显示全部内容。',
        advisor: '当前只显示更适合顾问决策、选校判断与作品集诊断的入口。',
        family: '当前只显示更适合家长 / 学生理解路径与决策的入口。',
        deepdive: '当前只显示项目级深挖入口。',
        system: '当前聚焦体系框架与总控文件。',
        toolkit: '当前聚焦问诊、时间线、模板与工具型内容。'
      }};
      const hint = document.getElementById('homeFilterHint');
      if (hint) hint.textContent = map[filter] || map.all;
    }}

    function renderHome() {{
      crumb.textContent = '研究总览 / Home';
      modeHint.textContent = '首页会显示按用途整理好的知识入口；可以切换顾问版、家长版、项目深挖等视角。';
      mount.innerHTML = data.home_html;
      toc.innerHTML = '<li class="doc-empty">首页不显示文档目录</li>';
      setActive('__home__');
      bindDocLinks(mount);
      mount.querySelectorAll('[data-home-filter]').forEach(btn => {{
        btn.addEventListener('click', () => applyHomeFilter(btn.dataset.homeFilter));
      }});
      applyHomeFilter(homeFilter);
    }}

    function renderDoc(docId) {{
      const doc = docsById[docId];
      if (!doc) return renderHome();
      const index = docOrder.indexOf(docId);
      const prev = index > 0 ? docsById[docOrder[index - 1]] : null;
      const next = index < docOrder.length - 1 ? docsById[docOrder[index + 1]] : null;
      const chips = [...(doc.labels || []), ...(doc.audiences || []).map(v => v === 'advisor' ? '顾问适用' : v === 'family' ? '家长/学生' : '研究')]
        .slice(0, 5)
        .map(label => `<span class="doc-chip">${{label}}</span>`).join('');
      const prevHtml = prev
        ? `<a class="doc-footer-link" href="#${{prev.id}}" data-doc="${{prev.id}}"><small>上一份</small><strong>${{prev.title}}</strong></a>`
        : '<div></div>';
      const nextHtml = next
        ? `<a class="doc-footer-link" href="#${{next.id}}" data-doc="${{next.id}}"><small>下一份</small><strong>${{next.title}}</strong></a>`
        : '<div></div>';
      crumb.textContent = `${{doc.category}} / ${{doc.title}}`;
      modeHint.textContent = '当前为单篇阅读模式。右侧可按目录跳转，底部可继续顺序阅读前后文档。';
      mount.innerHTML = `
        <article class="paper">
          <header class="paper-header">
            <div class="doc-eyebrow">${{doc.category}}</div>
            <h2>${{doc.title}}</h2>
            <div class="doc-meta">
              <span>${{doc.read_minutes}} 分钟阅读</span>
              <span>${{doc.words.toLocaleString()}} 字</span>
              <span>${{doc.rel_path}}</span>
              <a href="${{doc.source_href}}" target="_blank">查看原 Markdown</a>
            </div>
            <div class="doc-chip-row">${{chips}}</div>
          </header>
          <div class="doc-body">${{doc.html}}</div>
          <div class="doc-footer-nav">
            ${{prevHtml}}
            ${{nextHtml}}
          </div>
        </article>
      `;
      setActive(docId);
      bindDocLinks(mount);
      renderToc(doc);
    }}

    function renderToc(doc) {{
      if (!doc.headings || !doc.headings.length) {{
        toc.innerHTML = '<li class="doc-empty">当前文档没有可提取目录</li>';
        return;
      }}
      toc.innerHTML = doc.headings
        .filter(item => item.level <= 3)
        .map(item => `
          <li>
            <button class="toc-level-${{item.level}}" data-anchor="${{item.slug}}">${{item.text}}</button>
          </li>
        `).join('');
      toc.querySelectorAll('[data-anchor]').forEach(btn => {{
        btn.addEventListener('click', () => {{
          const el = document.getElementById(btn.dataset.anchor);
          if (el) el.scrollIntoView({{ behavior: 'smooth', block: 'start' }});
        }});
      }});
    }}

    function route() {{
      const id = location.hash.replace('#', '');
      if (!id || id === '__home__') renderHome();
      else renderDoc(id);
    }}

    navButtons.forEach(btn => {{
      btn.addEventListener('click', () => {{
        location.hash = btn.dataset.doc;
      }});
    }});

    searchInput.addEventListener('input', () => {{
      const q = searchInput.value.trim().toLowerCase();
      navButtons.forEach(btn => {{
        const id = btn.dataset.doc;
        if (id === '__home__') {{
          btn.style.display = '';
          return;
        }}
        const doc = docsById[id];
        const hay = `${{doc.title}} ${{doc.rel_path}} ${{doc.excerpt}} ${{(doc.labels || []).join(' ')}}`.toLowerCase();
        btn.style.display = hay.includes(q) ? '' : 'none';
      }});
      document.querySelectorAll('.nav-group').forEach(group => {{
        const visible = Array.from(group.querySelectorAll('.nav-item')).some(item => item.style.display !== 'none');
        group.style.display = visible ? '' : 'none';
      }});
    }});

    copyLinkBtn.addEventListener('click', async () => {{
      try {{
        await navigator.clipboard.writeText(location.href);
        copyLinkBtn.textContent = '已复制';
        setTimeout(() => copyLinkBtn.textContent = '复制当前地址', 1200);
      }} catch (err) {{
        copyLinkBtn.textContent = '复制失败';
        setTimeout(() => copyLinkBtn.textContent = '复制当前地址', 1200);
      }}
    }});

    window.addEventListener('hashchange', route);
    route();
  </script>
</body>
</html>'''
    (OUT / 'index.html').write_text(html, encoding='utf-8')


if __name__ == '__main__':
    build_site()
    print(f'Built site at: {OUT}')
