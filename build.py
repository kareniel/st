#!/usr/bin/env python3
"""Build a static site: one page per question, and an index for the table of contents."""

import html
import re
import shutil
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ST = ROOT / "st"
OUT = ROOT / "dist"
# Later parts stay listed here; only a page that exists is linked.
PARTS = [
    ("Ia", "Dieu", "ia.html"),
    ("Ia-IIae", "La morale en général", "ia-iiae.html"),
    ("IIa-IIae", "La morale en particulier", "iia-iiae.html"),
    ("IIIa", "Le Christ", None),
    ("Supplément", "Les sacrements et les fins dernières", None),
]
# Full book line on each part’s table-of-contents page (<h1 class="part-title">).
PART_BOOK_TITLES = {
    "ia.html": "PRIMA PARS — DIEU, LA TRINITÉ, LA CRÉATION",
    "ia-iiae.html": "PRIMA SECUNDAE — LA MORALE EN GÉNÉRAL",
    "iia-iiae.html": "SECUNDA SECUNDAE — LA MORALE EN PARTICULIER",
}
TOC_PAGE = "iia-iiae.html"
ST_PAGE = "st.html"
NE_PAGE = "ne.html"
EN_PAGE = "ethique.html"
EN_ROOT = ROOT / "en"
HOME_TITLE = "Œuvres"
WORKS = [
    ("ST", "Somme théologique", ST_PAGE),
    ("NE", "Commentaire de l’Éthique à Nicomaque", NE_PAGE),
    ("EN", "Éthique à Nicomaque", EN_PAGE),
]
# Pelletier’s complete translation. Book 6 takes its subject from Dandenault;
# the Pelletier heading does not name one.
NE_BOOKS = [
    ("I", "Le bien et le bonheur", "livre-01.html"),
    ("II", "La vertu", "livre-02.html"),
    ("III", "Le volontaire et l’involontaire. La force et la tempérance", "livre-03.html"),
    ("IV", "Les vertus annexes", "livre-04.html"),
    ("V", "La justice", "livre-05.html"),
    ("VI", "Les vertus de l’intelligence", "livre-06.html"),
    ("VII", "La tempérance et le plaisir", "livre-07.html"),
    ("VIII", "L’amitié", "livre-08.html"),
    ("IX", "L’amitié, suite", "livre-09.html"),
    ("X", "Le plaisir, la vie contemplative, le bonheur", "livre-10.html"),
]


def clean_word(markup):
    """Drop Word export markup: Office tags, language spans, duplicate bookmarks."""
    markup = re.sub(
        r"<o:p>(?:\s|&nbsp;|&#160;|\xa0)*</o:p>",
        "",
        markup,
        flags=re.I,
    )
    markup = re.sub(r"</?o:p\b[^>]*>", "", markup, flags=re.I)
    markup = re.sub(r'\s+class="Mso[^"]*"', "", markup)
    markup = re.sub(r'\s+target="[^"]*"', "", markup)
    markup = re.sub(r'<a\b[^>]*\bhref="e:[^"]*"[^>]*>\s*</a>', "", markup)
    markup = re.sub(r"<st1:\w+\b[^>]*>(.*?)</st1:\w+>", r"\1", markup, flags=re.S | re.I)
    markup = re.sub(r"</?w:\w+[^>]*>", "", markup, flags=re.I)
    markup = re.sub(
        r'\s+style="[^"]*"',
        "",
        markup,
        flags=re.I,
    )

    def center_paragraph(match):
        tag = match.group(0)
        if 'align="center"' not in tag:
            return re.sub(r'\s+align="[^"]*"', "", tag)
        tag = re.sub(r'\s+align="center"', "", tag)
        if re.search(r'class="[^"]*\bcenter\b', tag):
            return tag
        if "class=" in tag:
            return re.sub(r'class="([^"]*)"', r'class="\1 center"', tag, count=1)
        return tag[:-1] + ' class="center">'

    markup = re.sub(r"<p\b[^>]*>", center_paragraph, markup)

    def word_span_attrs(attrs):
        rest = re.sub(
            r'\s+(?:lang|xml:lang|class|style)="[^"]*"',
            "",
            attrs,
            flags=re.I,
        )
        return rest.strip() == ""

    span_re = re.compile(r"<span\b([^>]*)>((?:(?!</?span\b).)*)</span>", re.S)

    def unwrap_span(match):
        if word_span_attrs(match.group(1)):
            return match.group(2)
        return match.group(0)

    previous = None
    while previous != markup:
        previous = markup
        markup = span_re.sub(unwrap_span, markup)

    # Second Word TOC (_Toc530…) sits beside the anchors the index actually uses.
    anchor_re = re.compile(r"(<a\b[^>]*>)((?:(?!</?a\b).)*)</a>", re.S)

    def unwrap_bookmark(match):
        tag = match.group(1)
        name = re.search(r'\bname="(_Toc(?:530|203|862|110877)[^"]*)"', tag)
        if name and "href=" not in tag:
            return match.group(2)
        return match.group(0)

    previous = None
    while previous != markup:
        previous = markup
        markup = anchor_re.sub(unwrap_bookmark, markup)

    empty_inline = re.compile(r"<(b|i|u|span|em|strong)>(\s*)</\1>", re.I)
    previous = None
    while previous != markup:
        previous = markup
        markup = empty_inline.sub(r"\2", markup)

    def visible(inner):
        text = re.sub(r"<[^>]+>", "", inner)
        text = html.unescape(text).replace("\xa0", " ")
        return bool(text.strip())

    def drop_empty(tag, markup):
        def repl(match):
            inner = match.group(2)
            if visible(inner):
                return match.group(0)
            if re.search(r'\bname="_Toc123', inner):
                return match.group(0)
            return ""

        return re.sub(
            rf"(<{tag}\b[^>]*>)(.*?)</{tag}>",
            repl,
            markup,
            flags=re.S,
        )

    for tag in ("h1", "h2", "h3", "p"):
        markup = drop_empty(tag, markup)

    markup = markup.replace("&nbsp;", " ")
    markup = re.sub(r"\n{3,}", "\n\n", markup)
    return markup.strip() + "\n"


def strip_word(markup):
    return clean_word(markup)


def slugify(text):
    text = unicodedata.normalize("NFKD", html.unescape(text))
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or "section"


def readable_anchors(markup, page):
    """Replace Word bookmark ids with names a reader can recognize."""
    mapping = {}
    used = set()

    def take(name):
        base = name
        number = 2
        while name in used:
            name = f"{base}-{number}"
            number += 1
        used.add(name)
        return name

    for tag, inner in re.findall(r"<(h[12])\b[^>]*>(.*?)</\1>", markup, re.S):
        found = re.search(r'\bname="(_Toc[^"]+)"', inner)
        if not found:
            continue
        text = re.sub(r"<[^>]+>", "", inner)
        text = re.sub(r"[\s\u00a0]+", " ", html.unescape(text.replace("\xa0", " "))).strip()
        article = re.match(r"Article\s+(\d+|UNIQUE)\b", text, re.I)
        if article:
            number = "1" if article.group(1).upper() == "UNIQUE" else str(int(article.group(1)))
            name = f"article-{number}"
        elif tag == "h1" and page.endswith("prologue.html"):
            name = "prologue"
        elif tag == "h1" and re.search(r"question-\d+\.html$", page):
            name = "question"
        elif tag == "h1":
            name = "introduction"
        else:
            name = slugify(text)
        mapping[found.group(1)] = take(name)

    for old in re.findall(r'name="(_Toc[^"]+)"', markup):
        mapping.setdefault(old, take("note"))
    return mapping


def rename_anchors(markup, anchor_names):
    def repl(match):
        return f'name="{anchor_names.get(match.group(1), match.group(1))}"'

    return re.sub(r'\bname="(_Toc[^"]+)"', repl, markup)


def add_anchor_ids(markup):
    def repl(match):
        tag = match.group(0)
        name = re.search(r'\bname="([^"]+)"', tag)
        if not name or re.search(r"\bid=", tag):
            return tag
        return tag[:-1] + f' id="{name.group(1)}">'

    return re.sub(r"<a\b[^>]*>", repl, markup)


def rewrite_hrefs(markup, real_anchors, anchor_to_page, section_to_page, anchor_names):
    def repl(match):
        anchor = match.group(1)
        if anchor in real_anchors:
            name = anchor_names.get(anchor, anchor)
            return f'href="{anchor_to_page[anchor]}#{name}"'
        page = section_to_page.get(anchor)
        if page:
            return f'href="{page}"'
        return match.group(0)

    return re.sub(r'href="#(_Toc[^"]+)"', repl, markup)


def article_entries(markup):
    """Return (anchor id, title html) for each article heading, in order."""
    entries = []
    for inner in re.findall(r"<h2\b[^>]*>(.*?)</h2>", markup, flags=re.S):
        label = re.sub(r"</?(?:a|span)\b[^>]*>", "", inner)
        label = re.sub(r"\s+", " ", label).strip()
        text = re.sub(r"<[^>]+>", "", label)
        text = html.unescape(text.replace("\xa0", " "))
        text = re.sub(r"[\s\u00a0]+", " ", text).strip()
        if not text.lower().startswith("article"):
            continue
        anchor = re.search(r'\b(?:id|name)="([^"]+)"', inner)
        if anchor:
            entries.append((anchor.group(1), label))
    return entries


def strip_article_number(label):
    """Drop a leading 'Article 12 – ' so the list number stands alone."""
    stripped = re.sub(r"^(?:&nbsp;|[\s\u00a0])+", "", label)
    stripped = re.sub(
        r"^Article\s+(?:\d+|UNIQUE)\s*(?:&#821[01];|[–—-])\s*",
        "",
        stripped,
        count=1,
        flags=re.IGNORECASE,
    )
    return stripped or label


def link_article_list(markup):
    """Replace a question's article list with the article titles on that page."""
    entries = article_entries(markup)
    if not entries or 'class="article-list"' not in markup:
        return markup
    items = "\n".join(
        f'<li><a href="#{anchor}">{strip_article_number(label)}</a></li>'
        for anchor, label in entries
    )
    rebuilt = f'<ol class="article-list">\n{items}\n</ol>'
    return re.sub(
        r'<ol class="article-list">.*?</ol>',
        rebuilt,
        markup,
        count=1,
        flags=re.S,
    )


def apply_article_titles(toc_html, titles):
    def repl(match):
        label = titles.get(match.group(2))
        if label is None:
            return match.group(0)
        return match.group(1) + strip_article_number(label) + match.group(4)

    return re.sub(
        r'(<a href="([^"]+)"><span class="toc-title">)(.*?)(</span>)',
        repl,
        toc_html,
        flags=re.S,
    )


def consolidate_summa_headings(markup):
    """One _Toc123 anchor per h1/h2; drop duplicate Word bookmarks."""
    markup = re.sub(
        r'(<h[12]\b[^>]*>)\s*<a\b[^>]*name="(_Toc123\d+)"[^>]*>\s*<a\b[^>]*name="_Toc[^"]*"[^>]*>',
        lambda m: f'{m.group(1)}<a name="{m.group(2)}">',
        markup,
        flags=re.I,
    )

    def fix_heading(match):
        level, inner = match.group(1), match.group(2)
        toc = re.search(r'name="(_Toc123\d+)"', inner)
        if not toc or inner.count('name="_Toc') < 2:
            return match.group(0)
        anchor = toc.group(1)
        inner = re.sub(r'<a\b[^>]*name="_Toc[^"]*"[^>]*>\s*</a>\s*', "", inner, flags=re.I)
        inner = re.sub(r'<a\b[^>]*name="_Toc123\d+"[^>]*>\s*</a>\s*', "", inner, flags=re.I)
        for _ in range(6):
            updated = re.sub(
                r'<a\b[^>]*name="_Toc[^"]*"[^>]*>(.*?)</a>',
                r"\1",
                inner,
                flags=re.S | re.I,
            )
            if updated == inner:
                break
            inner = updated
        inner = re.sub(r"^[\s\u00a0]+", "", inner.strip())
        return f'<h{level}><a name="{anchor}">{inner}</a></h{level}>'

    return re.sub(r"<h([12])\b[^>]*>(.*?)</h\1>", fix_heading, markup, flags=re.S | re.I)


def drop_duplicate_synopsis(markup):
    if 'class="article-list"' not in markup:
        return markup

    def drop(match):
        text = re.sub(r"<[^>]+>", " ", match.group(0))
        text = re.sub(r"[\s\u00a0]+", " ", html.unescape(text)).strip()
        if not re.search(r"\b1\.\s", text) or not re.search(r"\b2\.\s", text):
            return match.group(0)
        if len(re.findall(r"\b\d+\.\s", text)) < 2 or "Objections" in text:
            return match.group(0)
        return ""

    return re.sub(r"<p\b[^>]*>.*?</p>", drop, markup, flags=re.S | re.I)


def prepare(markup, real_anchors, anchor_to_page, section_to_page, anchor_names):
    markup = strip_word(markup)
    markup = consolidate_summa_headings(markup)
    markup = drop_duplicate_synopsis(markup)
    markup = rename_anchors(markup, anchor_names)
    markup = rewrite_hrefs(
        add_anchor_ids(markup),
        real_anchors,
        anchor_to_page,
        section_to_page,
        anchor_names,
    )
    return link_article_list(markup)


def classify_toc(paragraph):
    text = re.sub(r"<[^>]+>", "", paragraph)
    text = html.unescape(text.replace("\xa0", " "))
    text = re.sub(r"\s+", " ", text).strip()
    if text.startswith("Article"):
        return "toc-article"
    if text.startswith("QUESTION"):
        return "toc-question"
    if text.startswith("TABLE"):
        return "toc-heading"
    if re.match(r"(?i)prologue\b", text):
        return "toc-prologue"
    return "toc-section"


def split_page_number(paragraph):
    """Keep the entry title and drop the printed page number."""
    def repl(match):
        label = match.group(1)
        return f'<span class="toc-title">{label}</span></a>'

    cleaned = re.sub(
        r">([^<]*?)\s+(\d+)</a>",
        lambda m: ">" + repl(m),
        paragraph,
        count=1,
    )

    def scrub_title(match):
        title = re.sub(r"\s+_\s*$", "", match.group(1))
        return f'><span class="toc-title">{title}</span></a>'

    return re.sub(
        r'><span class="toc-title">([^<]*)</span></a>',
        scrub_title,
        cleaned,
        count=1,
    )


def question_number(part):
    if 'class="toc-question"' not in part:
        return None
    match = re.search(r'href="[^"]*question-(\d+)\.html"', part)
    return int(match.group(1)) if match else None


def heading_text(summary):
    text = re.sub(r"<[^>]+>", " ", summary)
    text = unicodedata.normalize("NFKD", html.unescape(text))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text).strip().upper()


def section_span(summary):
    """Questions a heading keeps. The rest stay in the treatise already open."""
    text = heading_text(summary)
    if "RELIGION" in text:
        return 100
    if "VICES CONTRAIRES" in text and "LIBERAL" in text:
        return 119
    if "PECHE ORIGINEL" in text:
        return 165
    return None


def heading_kind(summary):
    if heading_text(summary) == "LA JUSTICE":
        return "JUSTICE"
    return None


# The four parts named in the justice treatise. Questions stay in that part,
# without a further group.
JUSTICE_GROUPS = {
    "JUSTICE": (
        (57, 60, "I. La justice (Questions 57-60)", None),
        (61, 120, "II. Ses parties (Questions 61-120)", None),
        (121, 121, "III. Le don qui s’y rattache (Question 121)", None),
        (122, 122, "IV. Les préceptes qui la concernent (Question 122)", None),
    ),
}


def group_toc(parts, special=False):
    """Wrap each treatise and the questions under it so it can be collapsed."""
    blocks = []
    frames = []

    def render(summary, children):
        if not children:
            return summary
        label = re.sub(r"^<p\b[^>]*>|</p>$", "", summary)
        href = re.search(r'href="([^"]+)"', label)
        intro = ""
        # The title only folds the list. The section page gets its own link.
        if href and not re.search(r"question-\d+\.html", href.group(1)):
            intro = (
                f'<p class="toc-intro"><a href="{href.group(1)}">'
                f'<span class="toc-title">Introduction</span></a></p>\n'
            )
        label = re.sub(r"</?a\b[^>]*>", "", label)
        body = intro + "\n".join(children)
        return (
            "<details class=\"toc-block\">\n"
            f"<summary>{label}</summary>\n"
            f"{body}\n"
            "</details>"
        )

    def close_frame():
        frame = frames.pop()
        block = render(frame["summary"], frame["children"])
        if frames:
            frames[-1]["children"].append(block)
        else:
            blocks.append(block)

    def close_all():
        while frames:
            close_frame()

    def open_group(number):
        """Give a question the subcategory the treatise assigns it."""
        if not frames:
            return
        groups = JUSTICE_GROUPS.get(frames[-1]["kind"])
        if not groups:
            return
        for start, end, title, kind in groups:
            if start <= number <= end:
                frames.append({
                    "summary": (
                        '<p class="toc-section"><span class="toc-title">'
                        f"{html.escape(title)}</span></p>"
                    ),
                    "children": [],
                    "span": end,
                    "kind": kind,
                })
                return

    for part in parts:
        if 'class="toc-prologue"' in part:
            close_all()
            blocks.append(part)
            continue
        if 'class="toc-heading"' in part or 'class="toc-section"' in part:
            span = section_span(part) if special and 'class="toc-section"' in part else None
            frame = {
                "summary": part,
                "children": [],
                "span": span,
                "kind": heading_kind(part) if special else None,
            }
            if span is not None and frames:
                # Inside justice the four parts stay flat, so a smaller heading
                # does not open another group.
                if any(item["kind"] == "JUSTICE" for item in frames):
                    continue
                frames.append(frame)
            else:
                close_all()
                if 'class="toc-heading"' in part:
                    blocks.append(part)
                else:
                    frame["span"] = None
                    frames.append(frame)
            continue
        number = question_number(part)
        if number is not None:
            while frames and frames[-1]["span"] is not None and number > frames[-1]["span"]:
                close_frame()
            open_group(number)
        if frames:
            frames[-1]["children"].append(part)
        else:
            blocks.append(part)
    close_all()
    return blocks


def page_html(title, top, main, toc_html=None, css_href="style.css", js_href="scroll.js"):
    toc = ""
    if toc_html:
        toc = f'<nav class="toc" id="toc">\n{toc_html}\n</nav>\n'
    return f"""<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<link rel="stylesheet" href="{css_href}">
</head>
<body id="top">
{top}
<main>
{main}
</main>
{toc}<a class="to-top" href="#top" aria-label="Retour en haut">↑</a>
<script src="{js_href}"></script>
</body>
</html>
"""


def choice_html(title, entries, credits=""):
    items = []
    for siglum, name, href in entries:
        sig = html.escape(siglum)
        label = html.escape(name)
        inner = (
            f'<span class="part-id">{sig}</span>'
            f'<span class="part-name">{label}</span>'
        )
        if href:
            items.append(f'<li><a class="part" href="{href}">{inner}</a></li>')
        else:
            items.append(f'<li><div class="part">{inner}</div></li>')
    return (
        f"<h1>{html.escape(title)}</h1>\n"
        + credits
        + f"<ul class=\"parts\">\n"
        + "\n".join(items)
        + "\n</ul>\n"
    )


def site_credits():
    return (
        '<div class="credits credits-lead">'
        "<p>Ce site a pour but de rendre plus facile l’utilisation du texte par les étudiants en philosophie.</p>"
        "<p>Les éditions et traductions sont indiquées au début de chaque œuvre.</p>"
        "</div>"
    )


def st_credits():
    return (
        '<div class="credits credits-lead">'
        "<p>De la Ia à la IIIa, la traduction est celle d’Aimon-Marie Roguet, "
        "publiée au Cerf de 1984 à 1986. "
        "Le Supplément est la traduction des dominicains de la Revue des Jeunes, "
        "parue dans les années 1930.</p>"
        "<p>Texte repris du projet "
        "<a href=\"http://docteurangelique.free.fr/\">Docteur Angélique</a>.</p>"
        "</div>"
    )


def ne_credits():
    return (
        '<div class="credits credits-lead">'
        "<p>La traduction est celle du professeur Yvan Pelletier, "
        "de l’Université Laval, vers 1999 (complétant celle de l’abbé Germain "
        "Dandenault).</p>"
        "<p>Texte repris du projet "
        "<a href=\"http://docteurangelique.free.fr/\">Docteur Angélique</a>.</p>"
        "</div>"
    )


def toc_label(inner):
    """Lesson title from a Word contents line, without the printed page number."""
    text = re.sub(r"<[^>]+>", "", inner)
    text = html.unescape(text.replace("\xa0", " "))
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"(?:\s|_)*\d+\s*$", "", text)
    return text.strip(" _")


def ne_original_text():
    matches = sorted((ROOT / "ne").glob("SAINT THOMAS*.html"))
    if len(matches) != 1:
        raise SystemExit(f"Expected one commentary source in {ROOT / 'ne'}")
    return matches[0].read_text(encoding="utf-8")


def ne_lesson_entries(source, anchor_to_page):
    """Lessons in contents order, pointed at the book page that holds each anchor."""
    cut = source.find('name="_Toc198465459"')
    toc = source[:cut] if cut != -1 else source
    entries = []
    total = 0
    for kind, inner in re.findall(r'<p class="(MsoToc[12])">(.*?)</p>', toc, re.S):
        if kind != "MsoToc2":
            continue
        href = re.search(r'href="#([^"]+)"', inner)
        if not href:
            continue
        anchor = href.group(1)
        page = anchor_to_page.get(anchor)
        label = toc_label(inner)
        if label.lower().startswith("texte d’aristote"):
            continue
        total += 1
        if page and label:
            entries.append((page, anchor, label))
    return entries, total


def ne_toc_html(entries):
    by_page = {}
    for page, anchor, label in entries:
        by_page.setdefault(page, []).append((anchor, label))
    blocks = []
    for siglum, name, page in NE_BOOKS:
        items = [
            f'<p class="toc-intro"><a href="{page}">'
            f'<span class="toc-title">Livre</span></a></p>'
        ]
        for anchor, label in by_page.get(page, []):
            items.append(
                f'<p class="toc-article"><a href="{page}#{html.escape(anchor)}">'
                f'<span class="toc-title">{html.escape(label)}</span></a></p>'
            )
        title = html.escape(f"Livre {siglum}. {name}")
        blocks.append(
            '<details class="toc-block">\n'
            f'<summary><span class="toc-title">{title}</span></summary>\n'
            + "\n".join(items)
            + "\n</details>"
        )
    return "\n".join(blocks)


def book_lesson_nav(entries, page):
    rows = [
        f'<p class="toc-article"><a href="#{html.escape(anchor)}">'
        f'<span class="toc-title">{html.escape(label)}</span></a></p>'
        for owner, anchor, label in entries
        if owner == page
    ]
    if not rows:
        return ""
    return (
        '<nav class="toc section-toc">\n<h2>Table</h2>\n'
        + "\n".join(rows)
        + "\n</nav>\n"
    )


def lesson_headings(markup):
    """A paragraph that only says 'Leçon 3' is the lesson's heading."""

    def repl(match):
        before = match.group(1)
        inner = match.group(2)
        text = re.sub(r"<[^>]+>", "", inner)
        text = html.unescape(text.replace("\xa0", " "))
        text = re.sub(r"\s+", " ", text).strip()
        if not re.fullmatch(r"Leçon\s+\d+", text):
            return match.group(0)
        return f"<h2>{before}{inner.strip()}</h2>"

    markup = re.sub(
        r"((?:<a\b[^>]*>\s*</a>\s*)*)<p\b[^>]*>(.*?)</p>",
        repl,
        markup,
        flags=re.S,
    )
    # The Word file left this lesson's title blank. The contents still call it Leçon 15.
    return re.sub(
        r'(<a\b[^>]*\bid="_Toc198465477"[^>]*>\s*</a>)',
        r"<h2>\1Leçon 15</h2>",
        markup,
        count=1,
    )


def insert_after_h1(body, block):
    if not block:
        return body
    match = re.search(r"</h1>", body, re.I)
    if not match:
        return block + body
    return body[: match.end()] + "\n" + block + body[match.end() :]


def build_ne(css_href, js_href):
    """One page per book. The contents point at that page and at the lesson anchor."""
    files = sorted((ROOT / "ne").glob("livre-*.ejs"))
    if len(files) != len(NE_BOOKS):
        raise SystemExit(f"Expected {len(NE_BOOKS)} books in {ROOT / 'ne'}, found {len(files)}")

    anchor_book = en_collect_bekker_anchor_books()
    page_to_livre, _livre_siglum = en_collect_bekker_livres()
    books = []
    anchor_to_page = {}
    for (siglum, name, page), path in zip(NE_BOOKS, files):
        if path.with_suffix(".html").name != page:
            raise SystemExit(f"{path.name} does not match {page}")
        body = add_anchor_ids(clean_word(path.read_text(encoding="utf-8")))
        if page == "livre-01.html":
            body = lesson_headings(body)
        body = ne_link_bekker_refs(body, anchor_book, page_to_livre)
        for anchor in re.findall(r'\b(?:id|name)="([^"]+)"', body):
            anchor_to_page.setdefault(anchor, page)
        books.append({
            "page": page,
            "body": body,
            "title": f"Livre {siglum}. {name}",
        })

    entries, total = ne_lesson_entries(ne_original_text(), anchor_to_page)
    works_top = '<header class="top"><div><a href="index.html">Œuvres</a></div></header>'
    main = (
        "<h1>Commentaire de l’Éthique à Nicomaque</h1>\n"
        + ne_credits()
        + f'<nav class="toc" id="toc">\n{ne_toc_html(entries)}\n</nav>\n'
    )
    (OUT / NE_PAGE).write_text(
        page_html(
            "Commentaire de l’Éthique à Nicomaque",
            works_top,
            main,
            css_href=css_href,
            js_href=js_href,
        ),
        encoding="utf-8",
    )

    for index, book in enumerate(books):
        links = [
            '<a href="index.html">Œuvres</a>',
            f'<a href="{EN_PAGE}">Texte</a>',
            f'<a href="{NE_PAGE}">Commentaire</a>',
        ]
        if index:
            links.append(f'<a href="{books[index - 1]["page"]}">Précédente</a>')
        if index + 1 < len(books):
            links.append(f'<a href="{books[index + 1]["page"]}">Suivante</a>')
        top = '<header class="top"><div>' + "".join(links) + "</div></header>"
        body = insert_after_h1(book["body"], book_lesson_nav(entries, book["page"]))
        (OUT / book["page"]).write_text(
            page_html(book["title"], top, body, css_href=css_href, js_href=js_href),
            encoding="utf-8",
        )
    return len(entries), total


CHAPTER_HEADER_RE = re.compile(
    r'<header class="entete-chapitre"\s+id="([^"]+)"[^>]*>\s*'
    r'<p class="numero-chapitre">(\d+)</p>\s*'
    r"<h1>(.*?)</h1>",
    re.S,
)
CHAPTER_BEKKER_PLAGE_RE = re.compile(
    r'\s*<span class="bekker-plage">\([^)]*\)</span>'
)
PAGE_IMPRIMEE_RE = re.compile(r'<p class="page-imprimee"[^>]*>.*?</p>\s*', re.S)
NOTES_FOOTER_RE = re.compile(
    r'<footer class="notes-bas-de-page">\s*<ol class="notes">(.*?)</ol>\s*</footer>\s*',
    re.S,
)
NOTE_ITEM_RE = re.compile(r"<li\b[^>]*>.*?</li>", re.S)


def en_strip_chapter_bekker_plage(markup):
    return CHAPTER_BEKKER_PLAGE_RE.sub("", markup)


def en_prepare_chapter_markup(markup):
    """Drop printed book page numbers; pull footnotes for the book-level block."""
    markup = PAGE_IMPRIMEE_RE.sub("", markup)
    note_items = []

    def strip_footer(match):
        note_items.extend(
            item.strip() for item in NOTE_ITEM_RE.findall(match.group(1))
        )
        return ""

    markup = NOTES_FOOTER_RE.sub(strip_footer, markup)
    return markup.strip(), note_items


def en_note_nums_linked_from_body(markup):
    nums = set(re.findall(r'href="#fn-(\d+)"', markup))
    nums.update(re.findall(r'id="fnref-(\d+)"', markup))
    return nums


def en_ensure_note_backlinks(note_items, linked_nums):
    """Add ↑ back to text when the body cites the note but the li had no renvoi-texte."""
    out = []
    backlink = (
        '<a href="#fnref-{num}" class="renvoi-texte" aria-label="Retour au texte">↑</a>'
    )
    for item in note_items:
        match = re.match(r'<li id="fn-(\d+)"', item)
        if not match:
            out.append(item)
            continue
        num = match.group(1)
        if "renvoi-texte" in item or num not in linked_nums:
            out.append(item)
            continue
        insert = backlink.format(num=num)
        out.append(
            re.sub(r"(<li id=\"fn-\d+\"[^>]*>\s*)", r"\1" + insert + "\n      ", item, count=1)
        )
    return out


def en_book_notes_footer(note_items):
    if not note_items:
        return ""
    rows = "\n    ".join(note_items)
    return (
        '<footer class="notes-bas-de-page notes-livre">\n'
        f"  <ol class=\"notes\">\n    {rows}\n  </ol>\n"
        "</footer>\n"
    )


def en_collect_book_note_ids(folder):
    note_ids = set()
    for path in folder.glob("chapitre-*.ejs"):
        note_ids.update(re.findall(r'id="fn-(\d+)"', path.read_text(encoding="utf-8")))
    return note_ids


FOOTNOTE_GLUED_RE = re.compile(
    r"([A-Za-zÀ-ÖØ-öø-ÿ])(\d{1,3})(?=[\s,.;:)\]»\"'\—–-]|$)"
)
FOOTNOTE_SPACED_RE = re.compile(
    r"(?<=[a-zàâäéèêëïîôùûüç])\s+(\d{1,3})\s+(?=[a-zàâäéèêëïîôùûüç])"
)


def en_footnote_link(num, note_ids, fnref_ids_used):
    if num not in note_ids:
        return None
    id_attr = ""
    if num not in fnref_ids_used:
        fnref_ids_used.add(num)
        id_attr = f' id="fnref-{num}"'
    return (
        f'<a href="#fn-{num}"{id_attr} class="renvoi-note">'
        f"<sup>{num}</sup></a>"
    )


def en_link_footnote_refs(markup, note_ids, fnref_ids_used):
    """Turn note markers in the body into links to the book footnotes block."""
    if not note_ids:
        return markup

    fnref_ids_used.update(re.findall(r'id="fnref-(\d+)"', markup))

    def bare_sup(match):
        link = en_footnote_link(match.group(1), note_ids, fnref_ids_used)
        return link if link else match.group(0)

    markup = re.sub(r"<sup>(\d+)</sup>", bare_sup, markup)

    parts = re.split(r"(<[^>]+>)", markup)
    out = []
    for part in parts:
        if part.startswith("<"):
            out.append(part)
            continue

        def glued(match):
            link = en_footnote_link(match.group(2), note_ids, fnref_ids_used)
            if not link:
                return match.group(0)
            return match.group(1) + link

        text = FOOTNOTE_GLUED_RE.sub(glued, part)

        def spaced(match):
            link = en_footnote_link(match.group(1), note_ids, fnref_ids_used)
            if not link:
                return match.group(0)
            return " " + link + " "

        text = FOOTNOTE_SPACED_RE.sub(spaced, text)
        out.append(text)
    return "".join(out)


def parse_chapter_ejs(markup):
    match = CHAPTER_HEADER_RE.search(markup)
    if not match:
        return None
    anchor, numero, title = match.groups()
    title = re.sub(
        r'<a\b[^>]*\bclass="renvoi-note"[^>]*>.*?</a>',
        "",
        title,
        flags=re.S,
    )
    title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", title))).strip()
    return {
        "anchor": anchor,
        "numero": numero,
        "title": title,
    }


def en_chapter_nav(chapters):
    rows = [
        f'<p class="toc-article"><a href="#{html.escape(ch["anchor"])}">'
        f'<span class="toc-title">Chapitre {html.escape(ch["numero"])}. '
        f'{html.escape(ch["title"])}</span></a></p>'
        for ch in chapters
    ]
    if not rows:
        return ""
    return (
        '<nav class="toc section-toc">\n<h2>Chapitres</h2>\n'
        + "\n".join(rows)
        + "\n</nav>\n"
    )


def en_toc_html(books):
    blocks = []
    for book in books:
        siglum, name, page, chapters = (
            book["siglum"],
            book["name"],
            book["page"],
            book["chapters"],
        )
        items = [
            f'<p class="toc-intro"><a href="{page}">'
            f'<span class="toc-title">Livre {html.escape(siglum)}</span></a></p>'
        ]
        for ch in chapters:
            items.append(
                f'<p class="toc-article"><a href="{page}#{html.escape(ch["anchor"])}">'
                f'<span class="toc-title">Chapitre {html.escape(ch["numero"])}. '
                f'{html.escape(ch["title"])}</span></a></p>'
            )
        title = html.escape(f"Livre {siglum}. {name}")
        blocks.append(
            '<details class="toc-block">\n'
            f'<summary><span class="toc-title">{title}</span></summary>\n'
            + "\n".join(items)
            + "\n</details>"
        )
    return "\n".join(blocks)


def en_credits():
    return (
        '<div class="credits credits-lead">'
        "<p>Texte grec établi par I. Bywater. Traduction, introduction et notes "
        "par Jules Tricot (Vrin, 1959 ; rééd.).</p>"
        "</div>"
    )


EN_ROMAN_TO_NUM = {
    "I": 1,
    "II": 2,
    "III": 3,
    "IV": 4,
    "V": 5,
    "VI": 6,
    "VII": 7,
    "VIII": 8,
    "IX": 9,
    "X": 10,
}
CHAPTER_BEKKER_RANGE_RE = re.compile(r'data-bekker="(\d+[ab])(?:-(\d+[ab]))?"')
BEKKER_PAGE_MARK_RE = re.compile(r'<span class="bekker-page">(\d+[ab])</span>')


def bekker_sort_key(page):
    number, column = int(page[:-1]), page[-1]
    return number, 0 if column == "a" else 1


def bekker_next_column(page):
    number, column = int(page[:-1]), page[-1]
    if column == "a":
        return f"{number}b"
    return f"{number + 1}a"


def expand_bekker_range(start, end):
    pages = []
    current = start
    while True:
        pages.append(current)
        if current == end:
            break
        current = bekker_next_column(current)
    return pages


def en_collect_bekker_livres():
    """Map each Bekker column in the Ethics to a book (1–10)."""
    page_to_livre = {}
    livre_siglum = {}
    for siglum, _name, _ne_page in NE_BOOKS:
        book_num = EN_ROMAN_TO_NUM[siglum]
        livre_siglum[book_num] = siglum
        folder = EN_ROOT / f"livre-{book_num:02d}"
        for path in sorted(folder.glob("chapitre-*.ejs")):
            match = CHAPTER_BEKKER_RANGE_RE.search(path.read_text(encoding="utf-8"))
            if not match:
                raise SystemExit(f"No data-bekker range in {path}")
            start, end = match.groups()
            end = end or start
            for page in expand_bekker_range(start, end):
                page_to_livre[page] = book_num
    return page_to_livre, livre_siglum


def en_collect_bekker_anchor_books():
    """Book whose HTML page holds #PAGE for each column (first in-text marker)."""
    anchor_book = {}
    for siglum, _name, _ne_page in NE_BOOKS:
        book_num = EN_ROMAN_TO_NUM[siglum]
        folder = EN_ROOT / f"livre-{book_num:02d}"
        for path in sorted(folder.glob("chapitre-*.ejs")):
            for page in BEKKER_PAGE_MARK_RE.findall(path.read_text(encoding="utf-8")):
                anchor_book.setdefault(page, book_num)
    return anchor_book


def bekker_page_href(page, anchor_book, current_book):
    book = anchor_book.get(page, current_book)
    if book == current_book:
        return f"#{page}"
    return f"ethique-livre-{book:02d}.html#{page}"


def ethique_bekker_href(page, anchor_book, page_to_livre):
    """Link from commentary pages to the Tricot text."""
    if page not in page_to_livre:
        return None
    book = anchor_book.get(page, page_to_livre[page])
    return f"ethique-livre-{book:02d}.html#{page}"


NE_BEKKER_IN_TEXT_RE = re.compile(
    r"(?<![#/\w])"
    r"(\d{4})([ab])"
    r"(?:(\d+)|\s+(\d+))?"
    r"(?![ab])"
)


def ne_link_bekker_refs(markup, anchor_book, page_to_livre):
    """Link Aristotle Ethics Bekker markers in the commentary."""

    def link_chunk(text):
        def repl(match):
            page = match.group(1) + match.group(2)
            href = ethique_bekker_href(page, anchor_book, page_to_livre)
            if not href:
                return match.group(0)
            line = match.group(3) or match.group(4) or ""
            label = html.escape(page + line)
            return f'<a class="ref-bekker" href="{html.escape(href)}">{label}</a>'

        return NE_BEKKER_IN_TEXT_RE.sub(repl, text)

    parts = re.split(r"(<[^>]+>)", markup)
    return "".join(link_chunk(part) if not part.startswith("<") else part for part in parts)


def en_link_bekker_markup(markup, current_book, anchor_book, assigned_ids):
    """Turn bekker page markers into links; one id anchor per column in reading order."""

    def link_page(page):
        href = bekker_page_href(page, anchor_book, current_book)
        label = html.escape(page)
        if page not in assigned_ids:
            assigned_ids.add(page)
            return (
                f'<a class="bekker-page" id="{html.escape(page)}" '
                f'href="{html.escape(href)}">{label}</a>'
            )
        return f'<a class="bekker-page" href="{html.escape(href)}">{label}</a>'

    return BEKKER_PAGE_MARK_RE.sub(lambda m: link_page(m.group(1)), markup)


def write_en_bekker_index():
    page_to_livre, livre_siglum = en_collect_bekker_livres()

    lines = [
        "# Index Bekker → livre (Éthique à Nicomaque)",
        "# Format : page<TAB>livre<TAB>sigle",
        "#   page  — colonne Bekker (ex. 1094a)",
        "#   livre — numéro du livre 1–10 (découpage Tricot)",
        "#   sigle — chiffre romain I–X",
        "# Aux limites entre livres, la colonne est rattachée au livre qui l’ouvre.",
        "# Ancre HTML : ethique-livre-NN.html#PAGE (ex. #1094a).",
        "# Généré par build.py ; régénérer avec : python3 build.py",
        "",
    ]
    for page in sorted(page_to_livre, key=bekker_sort_key):
        livre = page_to_livre[page]
        lines.append(f"{page}\t{livre}\t{livre_siglum[livre]}")
    path = EN_ROOT / "bekker-livres.txt"
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def build_ethique(css_href, js_href):
    """One page per book; each chapter is an anchor in the Tricot translation."""
    anchor_book = en_collect_bekker_anchor_books()
    assigned_bekker_ids = set()
    books = []
    for siglum, name, _ne_page in NE_BOOKS:
        book_num = EN_ROMAN_TO_NUM[siglum]
        folder = EN_ROOT / f"livre-{book_num:02d}"
        paths = sorted(folder.glob("chapitre-*.ejs"))
        if not paths:
            raise SystemExit(f"No chapters in {folder}")
        chapters = []
        parts = []
        book_notes = []
        book_note_ids = en_collect_book_note_ids(folder)
        fnref_ids_used = set()
        for path in paths:
            markup = path.read_text(encoding="utf-8").strip()
            markup = en_strip_chapter_bekker_plage(markup)
            markup = en_link_bekker_markup(
                markup, book_num, anchor_book, assigned_bekker_ids
            )
            markup, note_items = en_prepare_chapter_markup(markup)
            markup = en_link_footnote_refs(markup, book_note_ids, fnref_ids_used)
            book_notes.extend(note_items)
            meta = parse_chapter_ejs(markup)
            if not meta:
                raise SystemExit(f"Could not parse chapter header in {path}")
            chapters.append(meta)
            parts.append(
                f'<section class="ethique-chapitre">\n{markup}\n</section>'
            )
        ethique_texte = '<div class="ethique-texte">\n' + "\n".join(parts) + "\n</div>\n"
        linked_notes = en_note_nums_linked_from_body(ethique_texte)
        book_notes = en_ensure_note_backlinks(book_notes, linked_notes)
        page = f"ethique-livre-{book_num:02d}.html"
        body = (
            f"<h1>Livre {siglum}. {html.escape(name)}</h1>\n"
            + en_chapter_nav(chapters)
            + ethique_texte
            + en_book_notes_footer(book_notes)
        )
        books.append({
            "siglum": siglum,
            "name": name,
            "page": page,
            "chapters": chapters,
            "body": body,
            "title": f"Livre {siglum}. {name}",
        })

    works_top = '<header class="top"><div><a href="index.html">Œuvres</a></div></header>'
    main = (
        "<h1>Éthique à Nicomaque</h1>\n"
        + en_credits()
        + f'<nav class="toc" id="toc">\n{en_toc_html(books)}\n</nav>\n'
    )
    (OUT / EN_PAGE).write_text(
        page_html(
            "Éthique à Nicomaque",
            works_top,
            main,
            css_href=css_href,
            js_href=js_href,
        ),
        encoding="utf-8",
    )

    for index, book in enumerate(books):
        links = [
            '<a href="index.html">Œuvres</a>',
            f'<a href="{EN_PAGE}">Éthique</a>',
            f'<a href="{NE_PAGE}">Commentaire</a>',
        ]
        if index:
            links.append(f'<a href="{books[index - 1]["page"]}">Précédente</a>')
        if index + 1 < len(books):
            links.append(f'<a href="{books[index + 1]["page"]}">Suivante</a>')
        top = '<header class="top"><div>' + "".join(links) + "</div></header>"
        (OUT / book["page"]).write_text(
            page_html(book["title"], top, book["body"], css_href=css_href, js_href=js_href),
            encoding="utf-8",
        )

    write_en_bekker_index()
    return sum(len(book["chapters"]) for book in books)


def format_section(body):
    """Turn outline paragraphs into lists. The wording stays as written."""
    blocks = re.findall(r"<h1\b[^>]*>.*?</h1>|<p\b[^>]*>.*?</p>", body, re.S)

    def tidy(text):
        return re.sub(r"\s+", " ", text).strip()

    def clean(text):
        return re.sub(r"\s*;\s*$", "", tidy(text))

    def plan(lead, parts):
        items = [clean(part) for part in parts if clean(part)]
        if len(items) >= 2:
            return tidy(lead), items, False
        return None

    def explode(paragraph):
        inner = re.sub(r"^<p\b[^>]*>|</p>$", "", paragraph, flags=re.S)
        inner = inner.replace("&nbsp;", " ").replace("\xa0", " ").strip()
        if inner.startswith("-") or re.search(r"\s-\s+", inner):
            parts = re.split(r"(?:^|(?<=\s))-\s+", inner)
            if inner.startswith("-"):
                items = [clean(part) for part in parts if clean(part)]
                if items:
                    return "", items, len(items) == 1
            else:
                items = [clean(part) for part in parts[1:] if clean(part)]
                if items and (
                    len(items) >= 2
                    or re.match(r"(\d|I{1,3}V?|IV|VI{0,3}|IX|X|l°)", items[0])
                ):
                    return tidy(parts[0]), items, False
        markers = list(re.finditer(r"(?:(?<=:)|(?<=;))\s*\d+\s*°", inner))
        if len(markers) >= 2:
            rest = inner[markers[0].start() :]
            listed = plan(inner[: markers[0].start()], re.split(r";\s*(?=\d+\s*°)", rest))
            if listed:
                return listed
        if inner.count(";") >= 1 and len(re.findall(r"Question", inner, re.I)) >= 2:
            step = re.match(
                r"^(.*?[.!?])\s+((?:Et\s+)?(?:[Dd]['’]abord|Ensuite|Puis)\b.*)$",
                inner,
                re.S,
            )
            if step and ";" in step.group(2):
                listed = plan(step.group(1), step.group(2).split(";"))
                if listed:
                    return listed
            listed = plan("", inner.split(";"))
            if listed and all(re.search(r"Question", part, re.I) for part in listed[1]):
                return listed
        step = re.match(
            r"^(.*\b[Dd]['’]abord\b.*?)\.\s+(Ensuite\b.*)$",
            inner,
            re.S,
        )
        if step:
            return "", [clean(step.group(1)), clean(step.group(2))], False
        return None

    pieces = []
    for block in blocks:
        if block.startswith("<h1"):
            pieces.append(("html", block.strip(), False))
            continue
        if re.search(r'class="center"', block):
            inner = re.sub(r"^<p\b[^>]*>|</p>$", "", block, flags=re.S)
            inner = re.sub(r"</?b>", "", inner)
            pieces.append(("html", f"<h2>{tidy(inner)}</h2>", False))
            continue
        exploded = explode(block)
        if exploded is None:
            pieces.append(("html", block.strip(), False))
            continue
        lead, items, mergeable = exploded
        if lead:
            pieces.append(("html", f"<p>{lead}</p>", False))
        pieces.append(("items", items, mergeable))

    merged = []
    for kind, value, mergeable in pieces:
        if (
            kind == "items"
            and mergeable
            and merged
            and merged[-1][0] == "items"
        ):
            merged[-1][1].extend(value)
        else:
            merged.append([kind, value])

    out = []
    for kind, value in merged:
        if kind == "html":
            out.append(value)
            continue
        lines = "\n".join(f"<li>{item}</li>" for item in value)
        out.append(f'<ul class="outline">\n{lines}\n</ul>')
    return "\n\n".join(out)


def section_blocks(toc_html):
    """Each collapsible block, including one nested inside another."""
    token = re.compile(r'<details class="toc-block">|</details>')
    blocks = []

    def walk(html, start):
        while True:
            match = token.search(html, start)
            if not match or not match.group(0).startswith("<details"):
                return
            depth = 1
            cursor = match.end()
            while depth:
                nxt = token.search(html, cursor)
                if not nxt:
                    return
                depth += 1 if nxt.group(0).startswith("<details") else -1
                cursor = nxt.end()
                if depth == 0:
                    inner = html[match.end(): nxt.start()]
                    blocks.append(inner)
                    walk(inner, 0)
                    start = nxt.end()
                    break

    walk(toc_html, 0)
    return blocks


def ranged_table(toc_html, start, end):
    """Questions from a flat list, for a section page that no longer folds them."""
    chosen = []
    include = False
    for part in re.findall(r'<p class="toc-(?:question|article)\b.*?</p>', toc_html, re.S):
        number = question_number(part)
        if number is not None:
            include = start <= number <= end
        if include:
            chosen.append(part)
    if not chosen:
        return None
    return (
        '<nav class="toc section-toc">\n<h2>Table</h2>\n'
        + "\n".join(chosen)
        + "\n</nav>"
    )


def section_tables(toc_html):
    """The questions and articles that belong under each section page."""
    tables = {}
    for block in section_blocks(toc_html):
        intro = re.search(r'<p class="toc-intro"><a href="([^"]+)"', block)
        if not intro:
            continue
        body = re.sub(r"<summary>.*?</summary>\s*", "", block, count=1, flags=re.S)
        body = re.sub(r'<p class="toc-intro">.*?</p>\s*', "", body, count=1, flags=re.S)
        tables[intro.group(1)] = (
            '<nav class="toc section-toc">\n<h2>Table</h2>\n'
            + body.strip()
            + "\n</nav>"
        )
    return tables


def question_title(body):
    title_html = re.search(r"<h1\b[^>]*>(.*?)</h1>", body, re.S)
    if not title_html:
        return "Question"
    title = re.sub(r"<[^>]+>", "", title_html.group(1))
    title = html.unescape(title.replace("\xa0", " "))
    return re.sub(r"\s+", " ", title).strip()


def output_name(prefix, filename):
    return f"{prefix}{filename}"


def build_summa_part(source, prefix, toc_page, part_title, css_href, js_href, nest_justice=False):
    """One contents page, one page per treatise introduction, one page per question."""
    questions_dir = source / "questions"
    question_files = sorted(questions_dir.glob("question-*.ejs"))
    if not question_files:
        raise SystemExit(f"No question files in {questions_dir}")

    toc_src = (source / "toc.ejs").read_text(encoding="utf-8")
    name_re = re.compile(r'\bname="(_Toc[^"]+)"')
    anchor_to_page = {}
    questions = []

    prologue_path = source / "prologue.ejs"
    prologue = None
    if prologue_path.is_file():
        body = prologue_path.read_text(encoding="utf-8")
        prologue = {
            "page": output_name(prefix, "prologue.html"),
            "body": body,
            "title": "Prologue",
        }
        for anchor in name_re.findall(body):
            anchor_to_page.setdefault(anchor, prologue["page"])

    for path in question_files:
        body = path.read_text(encoding="utf-8")
        page = output_name(prefix, path.with_suffix(".html").name)
        for anchor in name_re.findall(body):
            anchor_to_page.setdefault(anchor, page)
        questions.append({"page": page, "body": body, "title": question_title(body)})

    sections = []
    sections_dir = source / "sections"
    if sections_dir.is_dir():
        for path in sorted(sections_dir.glob("*.ejs")):
            body = path.read_text(encoding="utf-8")
            page = output_name(prefix, path.with_suffix(".html").name)
            for anchor in name_re.findall(body):
                anchor_to_page.setdefault(anchor, page)
            sections.append({"page": page, "body": body, "title": question_title(body)})

    anchor_names = {}
    if prologue:
        anchor_names.update(readable_anchors(prologue["body"], prologue["page"]))
    for item in sections + questions:
        anchor_names.update(readable_anchors(item["body"], item["page"]))

    real_anchors = set(anchor_to_page)
    # Unmapped entries point at the next page that does exist.
    toc_hrefs = re.findall(r'href="#(_Toc[^"]+)"', toc_src)
    section_to_page = {}
    pending = []
    for anchor in toc_hrefs:
        if anchor in real_anchors:
            page = anchor_to_page[anchor]
            for earlier in pending:
                section_to_page.setdefault(earlier, page)
            pending.clear()
        else:
            pending.append(anchor)

    toc_html_src = prepare(toc_src, real_anchors, anchor_to_page, section_to_page, anchor_names)
    toc_parts = []
    for paragraph in re.findall(r"<p\b[^>]*>.*?</p>", toc_html_src, flags=re.S):
        kind = classify_toc(paragraph)
        paragraph = re.sub(r'\sclass="[^"]*"', "", paragraph)
        paragraph = paragraph.replace("<p>", f'<p class="{kind}">', 1)
        if kind != "toc-heading":
            paragraph = split_page_number(paragraph)
        if kind in ("toc-question", "toc-section", "toc-prologue"):
            paragraph = re.sub(r'(href="[^"]+\.html)#[^"]*"', r'\1"', paragraph)
        toc_parts.append(paragraph)
    titles = {}
    for question in questions:
        for anchor, label in article_entries(question["body"]):
            name = anchor_names.get(anchor, anchor)
            titles.setdefault(f'{question["page"]}#{name}', label)
    toc_html = apply_article_titles(
        "\n".join(group_toc(toc_parts, special=nest_justice)),
        titles,
    )
    tables = section_tables(toc_html)
    # La religion stays a section page. Its questions sit in the flat list
    # of the justice treatise, and the page still ends with them.
    religion_page = output_name(prefix, "la-religion.html")
    if nest_justice and religion_page not in tables:
        religion = ranged_table(toc_html, 81, 100)
        if religion:
            tables[religion_page] = religion

    toc_top = (
        '<header class="top"><div>'
        '<a href="index.html">Œuvres</a>'
        f'<a href="{ST_PAGE}">Somme</a>'
        "</div></header>"
    )
    toc_main = (
        f'<h1 class="part-title">{html.escape(part_title)}</h1>\n'
        if part_title
        else ""
    )
    (OUT / toc_page).write_text(
        page_html(part_title, toc_top, toc_main, toc_html, css_href, js_href),
        encoding="utf-8",
    )

    by_page = {}
    if prologue:
        by_page[prologue["page"]] = prologue
    for item in sections + questions:
        by_page[item["page"]] = item
    reading = []
    seen = set()
    for anchor in toc_hrefs:
        page = anchor_to_page.get(anchor)
        if page in by_page and page not in seen:
            seen.add(page)
            reading.append(by_page[page])

    for index, item in enumerate(reading):
        links = [
            '<a href="index.html">Œuvres</a>',
            f'<a href="{ST_PAGE}">Somme</a>',
            f'<a href="{toc_page}">Table</a>',
        ]
        if index > 0:
            links.append(f'<a href="{reading[index - 1]["page"]}">Précédente</a>')
        if index + 1 < len(reading):
            links.append(f'<a href="{reading[index + 1]["page"]}">Suivante</a>')
        top = '<header class="top"><div>' + "".join(links) + "</div></header>"
        body = prepare(item["body"], real_anchors, anchor_to_page, section_to_page, anchor_names)
        if item["page"] in tables:
            body = format_section(body) + "\n" + tables[item["page"]]
        (OUT / item["page"]).write_text(
            page_html(item["title"], top, body, css_href=css_href, js_href=js_href),
            encoding="utf-8",
        )

    linked = sum(1 for anchor in toc_hrefs if anchor in real_anchors or anchor in section_to_page)
    return len(reading), linked, len(toc_hrefs)


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    style = ROOT / "style.css"
    if not style.is_file():
        raise SystemExit(f"Missing {style}")
    shutil.copy(style, OUT / "style.css")
    script = ROOT / "scroll.js"
    if not script.is_file():
        raise SystemExit(f"Missing {script}")
    shutil.copy(script, OUT / "scroll.js")
    css_href = f"style.css?v={int(style.stat().st_mtime)}"
    js_href = f"scroll.js?v={int(script.stat().st_mtime)}"

    home_top = '<header class="top"><div></div></header>'
    works_top = '<header class="top"><div><a href="index.html">Œuvres</a></div></header>'
    (OUT / "index.html").write_text(
        page_html(
            HOME_TITLE,
            home_top,
            choice_html(HOME_TITLE, WORKS, site_credits()),
            css_href=css_href,
            js_href=js_href,
        ),
        encoding="utf-8",
    )
    (OUT / ST_PAGE).write_text(
        page_html(
            "Somme théologique",
            works_top,
            choice_html("Somme théologique", PARTS, st_credits()),
            css_href=css_href,
            js_href=js_href,
        ),
        encoding="utf-8",
    )
    ne_linked, ne_total = build_ne(css_href, js_href)
    en_chapters = build_ethique(css_href, js_href)
    iia_pages, iia_linked, iia_total = build_summa_part(
        ST / "iia-iiae",
        "iia-iiae-",
        TOC_PAGE,
        PART_BOOK_TITLES["iia-iiae.html"],
        css_href,
        js_href,
        nest_justice=True,
    )
    ia_prim_pages, ia_prim_linked, ia_prim_total = build_summa_part(
        ST / "ia",
        "ia-",
        "ia.html",
        PART_BOOK_TITLES["ia.html"],
        css_href,
        js_href,
    )
    ia_pages, ia_linked, ia_total = build_summa_part(
        ST / "ia-iiae",
        "ia-iiae-",
        "ia-iiae.html",
        PART_BOOK_TITLES["ia-iiae.html"],
        css_href,
        js_href,
    )
    print(f"pages: {iia_pages + ia_prim_pages + ia_pages + 6 + len(NE_BOOKS) + len(NE_BOOKS)}")
    print(f"iia-iiae toc links: {iia_linked}/{iia_total}")
    print(f"ia toc links: {ia_prim_linked}/{ia_prim_total}")
    print(f"ia-iiae toc links: {ia_linked}/{ia_total}")
    print(f"ne toc links: {ne_linked}/{ne_total}")
    print(f"ethique chapters: {en_chapters}")
    print(f"Site written to {OUT}")


if __name__ == "__main__":
    main()
