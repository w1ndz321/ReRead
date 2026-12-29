"""Typeset reviewed Chinese pages locally with the source PDF's page geometry."""
import base64
import html
from pathlib import Path
import re

if __package__:
    from .library import pdf_reader, require
else:
    from library import pdf_reader, require


def page_size(page):
    w, h = float(page.cropbox.width), float(page.cropbox.height)
    if page.rotation % 180:
        w, h = h, w
    return [round(w, 3), round(h, 3)]


def source_layout(reader):
    """Infer per-page column counts and outer text margin from source PDF glyph positions.

    Groups text chunks into visual lines by y-coordinate so mid-line chunks in a
    single-column paper are never mistaken for a second column, while genuine
    two-column to one-column switches (e.g. ICML/PMLR appendices) are preserved.
    """
    page_info = []
    all_lefts = []
    ref_w = None
    for page in reader.pages:
        w, h = float(page.cropbox.width), float(page.cropbox.height)
        if getattr(page, "rotation", 0) % 180:
            w, h = h, w
        left = float(page.cropbox.left)
        if ref_w is None:
            ref_w = w
        spans = []

        def visitor(text, cm, tm, font_dict, font_size):
            if text and text.strip():
                # Map text space through tm then cm; pypdf font_size is in text units.
                x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4] - left
                y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
                a, b = cm[0] * tm[0] + cm[2] * tm[1], cm[1] * tm[0] + cm[3] * tm[1]
                scale = (a * a + b * b) ** 0.5
                size = float(font_size or 0) * scale
                if size >= 8.0 and h * 0.07 <= y <= h * 0.91 and scale and abs(b) / scale < 0.05:
                    txt = text.strip()
                    est_w = max(size * 0.4, len(txt) * size * 0.42)
                    spans.append((round(y / 3.0), x, x + est_w, txt))

        try:
            page.extract_text(visitor_text=visitor)
        except Exception:
            page_info.append((w, 0, 0, 0, 0))
            continue

        lines = {}
        for yb, x0, x1, txt in spans:
            lines.setdefault(yb, []).append((x0, x1, txt))

        left_starts, right_starts = [], []
        one_col_lines = two_col_lines = 0
        for segs in lines.values():
            segs.sort()
            merged = []
            for x0, x1, txt in segs:
                if merged and x0 - merged[-1][1] < 18:
                    merged[-1] = (merged[-1][0], max(merged[-1][1], x1), merged[-1][2] + " " + txt)
                else:
                    merged.append((x0, x1, txt))
            for x0, x1, txt in merged:
                if 0.06 * w <= x0 <= 0.22 * w:
                    left_starts.append(x0)
                if 0.48 * w <= x0 <= 0.55 * w:
                    right_starts.append(x0)
            crosses = any(x0 < 0.42 * w and x1 > 0.56 * w and len(txt) >= 20 for x0, x1, txt in merged)
            has_l = any(0.06 * w <= x0 <= 0.22 * w and x1 < 0.53 * w for x0, x1, txt in merged)
            has_r = any(0.48 * w <= x0 <= 0.55 * w for x0, x1, txt in merged)
            if crosses:
                one_col_lines += 1
            elif has_l and has_r:
                two_col_lines += 2
            elif has_r:
                two_col_lines += 1

        def cluster_max(xs):
            xs.sort()
            best = j = 0
            for i, x in enumerate(xs):
                while x - xs[j] > 4.0:
                    j += 1
                best = max(best, i - j + 1)
            return best

        l_cluster = cluster_max(left_starts)
        r_cluster = cluster_max(right_starts)
        all_lefts.extend(x * ref_w / w for x in left_starts if 0.06 * w <= x <= 0.20 * w)
        page_info.append((w, one_col_lines, two_col_lines, l_cluster, r_cluster))

    if not page_info:
        return {"columns": 1, "margin_ratio": 0.084, "fallback": True, "page_columns": []}

    raw_cols = []
    for _w, c1, c2, lc, rc in page_info:
        if rc >= 8 and lc >= 8 and c2 >= c1 * 1.5:
            raw_cols.append(2)
        elif c1 >= 8 and c1 >= rc * 1.2:
            raw_cols.append(1)
        elif rc >= 6 and c1 <= 2:
            raw_cols.append(2)
        else:
            raw_cols.append(None)

    n2 = sum(1 for c in raw_cols if c == 2)
    n1 = sum(1 for c in raw_cols if c == 1)
    columns = 2 if n2 > 0 and n2 >= n1 * 0.4 else 1

    page_cols = list(raw_cols)
    for i, c in enumerate(page_cols):
        if c is not None:
            continue
        found = None
        for d in range(1, len(page_cols)):
            if i - d >= 0 and raw_cols[i - d] is not None:
                found = raw_cols[i - d]
                break
            if i + d < len(page_cols) and raw_cols[i + d] is not None:
                found = raw_cols[i + d]
                break
        page_cols[i] = found if found is not None else columns

    # Suppress isolated single-page flips (e.g. a lone table/figure page).
    smoothed = list(page_cols)
    for i in range(1, len(smoothed) - 1):
        if smoothed[i - 1] == smoothed[i + 1] and smoothed[i] != smoothed[i - 1]:
            smoothed[i] = smoothed[i - 1]
    if len(smoothed) >= 2 and smoothed[0] != smoothed[1] and raw_cols[0] is None:
        smoothed[0] = smoothed[1]
    if len(smoothed) >= 2 and smoothed[-1] != smoothed[-2] and raw_cols[-1] is None:
        smoothed[-1] = smoothed[-2]

    all_lefts.sort()
    best_n, best_x, j = 0, ref_w * 0.084, 0
    for i, x in enumerate(all_lefts):
        while x - all_lefts[j] > 4:
            j += 1
        if i - j + 1 > best_n:
            best_n, best_x = i - j + 1, x
    margin_ratio = max(0.06, min(0.20, best_x / ref_w))
    return {"columns": columns, "margin_ratio": margin_ratio, "fallback": False, "page_columns": smoothed}


# Pandoc-style inline math: closing $ is not followed by a digit, so currency
# amounts like "$30 and $18.3" stay plain text instead of pairing as math.
MATH_RE = re.compile(r"(?<!\\)\$\$[\s\S]+?\$\$|(?<!\\)\$(?!\s)[^\n$]+?(?<!\s)\$(?!\d)")
FENCE_OPEN_RE = re.compile(r"^\s*:::(figure|table|excerpt|prompt|refs|note)(?:[ \t]+(.*?))?\s*$")
PAGE_LINK_RE = re.compile(r"[ \t]*\[\[p:[^\]]+\]\]")
FIG_CAP_TEXT_RE = re.compile(
    r"^(?:(?:图|附图|Figure|Fig\.?)\s*(?:S?\d+|[A-Z]\.?\d+)(?:\s*[（(][^)）]{1,12}[)）])?\s*(?:[:：.。|｜]|$)|"
    r"图\s*(?:S?\d+|[A-Z]\.?\d+)\s*图注)"
)
TBL_CAP_TEXT_RE = re.compile(
    r"^(?:表|附表|Table|Tab\.?)\s*(?:S?\d+|[A-Z]\.?\d+)(?:\s*[（(][^)）]{1,12}[)）])?\s*(?:[:：.。|｜]|$)"
)
FIG_CAP_BOLD_RE = re.compile(r"^<p>\s*<(?:strong|em)>\s*(?:图|附图|Figure|Fig\.?)\s*(?:S?\d+|[A-Z]\.?\d+)\b")
TBL_CAP_BOLD_RE = re.compile(r"^<p>\s*<(?:strong|em)>\s*(?:表|附表|Table|Tab\.?)\s*(?:S?\d+|[A-Z]\.?\d+)\b")
IMG_ONLY_P_RE = re.compile(r"^<p>\s*(?:<img\b[^>]*>\s*)+</p>$")
CROP_ATTR_RE = re.compile(r'data-crop="([^"]+)"')
TOP_BLOCK_RE = re.compile(
    r"<(h[1-6]|p|table|figure|aside|ul|ol|blockquote|pre)\b[^>]*>[\s\S]*?</\1>|<hr\s*/?>",
    re.I,
)
FENCE_TAGS = {
    "figure": "图例", "table": "表格", "excerpt": "摘录",
    "prompt": "提示词", "refs": "参考文献", "note": "译注",
}


def _plain_text(block):
    return html.unescape(re.sub(r"<[^>]+>", "", block)).strip()


def _is_fig_caption(block):
    if not block.startswith("<p>") or "<img" in block or 'data-display="2"' in block:
        return False
    return bool(FIG_CAP_TEXT_RE.match(_plain_text(block)) or FIG_CAP_BOLD_RE.match(block))


def _is_tbl_caption(block):
    if not block.startswith("<p>") or "<img" in block or 'data-display="2"' in block:
        return False
    return bool(TBL_CAP_TEXT_RE.match(_plain_text(block)) or TBL_CAP_BOLD_RE.match(block))


def _is_wide_img(fragment):
    crops = CROP_ATTR_RE.findall(fragment)
    if not crops:
        return False
    for raw in crops:
        rect = [float(x) for x in raw.split(",")]
        if rect[2] - rect[0] > 0.52:
            return True
    return False


CJK_PUNCT_RE = re.compile(r"[（《「『【“‘(\[：。）》」』】”’！？、，；）】]")


def _preparse_cjk_bold(raw, capture):
    """Handle **...** spans adjacent to CJK/full-width punctuation before CommonMark.

    CommonMark §6.2 rejects closing ** preceded by punctuation and followed by CJK,
    or opening ** preceded by CJK and followed by punctuation, causing either raw **
    leaks or inverted bold pairing between consecutive bold spans.
    """
    # Protect fenced and inline code spans first so ** inside code is untouched.
    code_parts = []

    def hide_code(m):
        code_parts.append(m.group(0))
        return f"REREADCODE{len(code_parts)}END"

    protected = re.sub(r"```[\s\S]*?```|`[^`\n]+`", hide_code, raw)

    def repl(m):
        inner = m.group(1)
        start, end = m.start(), m.end()
        before = protected[start - 1] if start > 0 else " "
        after = protected[end] if end < len(protected) else " "
        touches_edge_punct = (
            bool(CJK_PUNCT_RE.match(inner[0])) or bool(CJK_PUNCT_RE.match(inner[-1]))
            or bool(CJK_PUNCT_RE.match(before)) or bool(CJK_PUNCT_RE.match(after))
        )
        if not touches_edge_punct:
            return m.group(0)
        escaped = html.escape(inner)
        def restore_code(cm):
            tok = code_parts[int(cm[1]) - 1]
            if tok.startswith("`") and tok.endswith("`") and not tok.startswith("```"):
                return f"<code>{html.escape(tok[1:-1])}</code>"
            return html.escape(tok)
        restored = re.sub(r"REREADCODE(\d+)END", restore_code, escaped)
        return capture(f"<strong>{restored}</strong>")

    protected = re.sub(r"(?<!\*)\*\*([^\s*](?:[^*\n]*?[^\s*])?)\*\*(?!\*)", repl, protected)
    return re.sub(r"REREADCODE(\d+)END", lambda m: code_parts[int(m[1]) - 1], protected)


def _group_figures_and_tables(rendered):
    """Bind captions to their adjacent figures/tables inside <figure> blocks."""
    blocks = []
    pos = 0
    for m in TOP_BLOCK_RE.finditer(rendered):
        gap = rendered[pos:m.start()].strip()
        if gap:
            blocks.append(gap)
        blocks.append(m.group(0))
        pos = m.end()
    tail = rendered[pos:].strip()
    if tail:
        blocks.append(tail)

    out = []
    i = 0
    n = len(blocks)
    while i < n:
        blk = blocks[i]
        # Image-only paragraph -> <figure class="img-fig [span-all]"> with adjacent caption
        if IMG_ONLY_P_RE.match(blk):
            imgs = blk[3:-4].strip()
            cls = "img-fig span-all" if _is_wide_img(imgs) else "img-fig"
            if i + 1 < n and _is_fig_caption(blocks[i + 1]):
                cap = blocks[i + 1][3:-4].strip()
                out.append(f'<figure class="{cls}">{imgs}<figcaption>{cap}</figcaption></figure>')
                i += 2
            elif out and _is_fig_caption(out[-1]):
                cap = out.pop()[3:-4].strip()
                out.append(f'<figure class="{cls}"><figcaption>{cap}</figcaption>{imgs}</figure>')
                i += 1
            else:
                out.append(f'<figure class="{cls}">{imgs}</figure>')
                i += 1
            continue

        # Table containing images (multi-panel figure strip, e.g. 2 or 3 side-by-side figures)
        if blk.startswith("<table") and "<img" in blk:
            caps = []
            j = i + 1
            while j < n and _is_fig_caption(blocks[j]):
                caps.append(f'<figcaption>{blocks[j][3:-4].strip()}</figcaption>')
                j += 1
            out.append(f'<figure class="img-fig img-grid span-all">{blk}{"".join(caps)}</figure>')
            i = j
            continue

        # Data table(s) -> <figure class="tbl-fig"> with caption above or below matching source
        if blk.startswith("<table"):
            tables = [blk]
            j = i + 1
            while j < n and blocks[j].startswith("<table") and "<img" not in blocks[j]:
                tables.append(blocks[j])
                j += 1
            tbl_html = "".join(tables)
            if out and _is_tbl_caption(out[-1]):
                cap = out.pop()[3:-4].strip()
                out.append(f'<figure class="tbl-fig"><figcaption>{cap}</figcaption>{tbl_html}</figure>')
                i = j
            elif j < n and _is_tbl_caption(blocks[j]):
                cap = blocks[j][3:-4].strip()
                out.append(f'<figure class="tbl-fig">{tbl_html}<figcaption>{cap}</figcaption></figure>')
                i = j + 1
            else:
                out.append(f'<figure class="tbl-fig">{tbl_html}</figure>')
                i = j
            continue

        # Preformatted box (e.g. prompt template table) with adjacent table caption
        if blk.startswith("<pre"):
            if out and _is_tbl_caption(out[-1]):
                cap = out.pop()[3:-4].strip()
                out.append(f'<figure class="tbl-fig"><figcaption>{cap}</figcaption>{blk}</figure>')
                i += 1
                continue
            if i + 1 < n and _is_tbl_caption(blocks[i + 1]):
                cap = blocks[i + 1][3:-4].strip()
                out.append(f'<figure class="tbl-fig">{blk}<figcaption>{cap}</figcaption></figure>')
                i += 2
                continue

        out.append(blk)
        i += 1
    return "\n".join(out)


def _split_fences(folder, raw, capture):
    """Parse :::figure|table|note|prompt|excerpt|refs blocks used in rich translations."""
    lines = raw.splitlines()
    out, i, n = [], 0, len(lines)
    while i < n:
        m = FENCE_OPEN_RE.match(lines[i])
        if not m:
            out.append(lines[i])
            i += 1
            continue
        kind = m.group(1)
        header_raw = PAGE_LINK_RE.sub("", (m.group(2) or "")).strip()
        body_lines = []
        i += 1
        while i < n and not re.match(r"^\s*:::\s*$", lines[i]):
            body_lines.append(lines[i])
            i += 1
        if i < n:
            i += 1
        body_html = markup(folder, "\n".join(body_lines)) if any(l.strip() for l in body_lines) else ""
        head_html = ""
        if header_raw:
            sep = "｜" if "｜" in header_raw else ("|" if "|" in header_raw else None)
            if sep:
                tag, title = [part.strip() for part in header_raw.split(sep, 1)]
                title_html = markup(folder, title) if title else ""
                if title_html.startswith("<p>") and title_html.endswith("</p>"):
                    title_html = title_html[3:-4]
                head_html = f'<strong>{html.escape(tag)}</strong>' + (f'：{title_html}' if title_html else '')
            else:
                title_html = markup(folder, header_raw)
                if title_html.startswith("<p>") and title_html.endswith("</p>"):
                    title_html = title_html[3:-4]
                head_html = f'<strong>{title_html}</strong>'
        elif kind in FENCE_TAGS:
            head_html = f'<strong>{FENCE_TAGS[kind]}</strong>'

        if kind == "table":
            # Avoid nesting <figure class="tbl-fig"> inside <figure class="tbl-fig">
            inner = re.sub(r'^<figure class="tbl-fig">([\s\S]*)</figure>$', r"\1", body_html.strip())
            cap = f'<figcaption>{head_html}</figcaption>' if head_html else ""
            block = f'<figure class="tbl-fig">{cap}{inner}</figure>'
        elif kind == "figure":
            cls = "fig-box span-all" if _is_wide_img(body_html) else "fig-box"
            head = f'<div class="fig-box-head">{head_html}</div>' if head_html else ""
            block = f'<figure class="{cls}">{head}{body_html}</figure>'
        else:
            head = f'<div class="callout-head">{head_html}</div>' if head_html else ""
            block = f'<aside class="callout callout-{kind}">{head}{body_html}</aside>'
        out.append("")
        out.append(capture(block))
        out.append("")
    return "\n".join(out)


def markup(folder, raw):
    from markdown_it import MarkdownIt
    # Embed only a crop of this page or a file in this paper's figures folder.
    parts = []

    def capture(s):
        parts.append(s)
        return "REREADPART" + str(len(parts)) + "END"

    def image(match):
        label, name = match.groups()
        if name.startswith("crop:"):
            rect = [float(x) for x in name[5:].split(",")]
            require(len(rect) == 4 and 0 <= rect[0] < rect[2] <= 1 and 0 <= rect[1] < rect[3] <= 1,
                    "裁图需给出左、上、右、下四个 0 至 1 的相对坐标。")
            bounds = ",".join(str(x) for x in rect)
            return capture(f'<img alt="{html.escape(label)}" data-crop="{bounds}">')
        require(re.fullmatch(r"figures/[\w-]+\.(png|jpe?g)", name, re.I), "图片限本篇 figures 目录下的 PNG 或 JPEG。")
        file = (folder / name).resolve()
        require(file.is_relative_to(folder.resolve()) and file.stat().st_size <= 8*1024*1024, "图片路径或大小不正确。")
        mime = "png" if file.suffix.lower() == ".png" else "jpeg"
        data = base64.b64encode(file.read_bytes()).decode("ascii")
        return capture(f'<img alt="{html.escape(label)}" src="data:image/{mime};base64,{data}">')

    def math(match):
        body = match.group()
        n = 2 if body.startswith("$$") else 1
        return capture(f'<span class="tex" data-display="{n}">{html.escape(body[n:-n])}</span>')

    require("REREADPART" not in raw, "稿件含保留标识。")
    raw = PAGE_LINK_RE.sub("", raw)
    raw = _split_fences(folder, raw, capture)
    raw = re.sub(r"!\[([^\]\n]*)\]\(([^)\n]+)\)", image, raw)
    raw = MATH_RE.sub(math, raw)
    raw = _preparse_cjk_bold(raw, capture)
    parser = MarkdownIt("commonmark", {"html": False}).enable("table").disable("image")
    text = parser.render(raw)
    # Substitute placeholders iteratively since captured <strong> may wrap captured math.
    for _ in range(3):
        nxt = re.sub(r"REREADPART(\d+)END", lambda m: parts[int(m[1])-1], text)
        if nxt == text:
            break
        text = nxt
    # Unwrap block elements (<figure>, <aside>) that MarkdownIt wrapped in <p>.
    text = re.sub(r"<p>\s*(<(?:figure|aside)\b[\s\S]*?</(?:figure|aside)>)\s*</p>", r"\1", text)
    return _group_figures_and_tables(text)


CSS = """
*{box-sizing:border-box}
html,body{margin:0;background:white;color:#182622;print-color-adjust:exact}
article{position:relative;break-after:page;overflow:hidden}
article:last-child{break-after:auto}
main{font:11pt/1.32 "Times New Roman","Songti SC","Noto Serif CJK SC","Microsoft YaHei",serif;
 text-align:left;display:flow-root;column-gap:1.5em;overflow-wrap:break-word}
h1,h2,h3,h4,strong,th{font-family:Arial,"PingFang SC","Noto Sans CJK SC",sans-serif}
h1,h2,h3,h4{line-height:1.3;margin:.55em 0 .35em;break-after:avoid;text-align:left}
h1{text-align:center;column-span:all;font-size:1.58em;margin:0 0 .75em}
h2{font-size:1.2em}h3,h4{font-size:1.05em}
p,ul,ol{margin:0 0 .46em;orphans:2;widows:2}
ol,ul{padding-left:1.4em}
figure,aside.callout{margin:.42em 0;break-inside:avoid}
figure.span-all{column-span:all}
figcaption{font-size:.88em;line-height:1.34;margin:.28em 0;text-align:left;color:#22332e}
figure.img-fig img{display:block;margin:0 auto .28em;max-width:100%;max-height:33em}
main.tight figure.img-fig img{max-height:42em}
figure.img-grid table{margin:0 auto .25em;width:100%;border:none;font-size:.82em;line-height:1.3;table-layout:fixed}
figure.img-grid th,figure.img-grid td{border:none;background:transparent;padding:0 .32em .2em;vertical-align:top;text-align:left;font-weight:normal;font-family:inherit;color:#22332e}
figure.img-grid th{vertical-align:bottom;text-align:center}
figure.img-grid td img,figure.img-grid th img{margin:0 auto .2em;max-height:18em}
figure.fig-box{border:.6pt solid #c9d8d3;border-radius:3pt;padding:.38em .55em;background:#f8fbfa}
.fig-box-head{font-size:.9em;line-height:1.32;margin-bottom:.25em;color:#17312b}
aside.callout{border-left:2pt solid #6b9187;padding:.32em .55em;background:#f5f9f7;font-size:.92em}
.callout-head{font-size:.92em;margin-bottom:.2em;color:#17312b}
aside.callout p:last-child,figure.fig-box p:last-child{margin-bottom:0}
table{border-collapse:collapse;width:100%;font-size:.78em;line-height:1.28;text-align:left;margin:.3em auto;break-inside:avoid}
figure.tbl-fig:not(.span-all) table{font-size:.74em;line-height:1.22}
th,td{padding:.22em .32em;border-bottom:.5pt solid #b8c8c3;overflow-wrap:break-word;word-break:normal}th{background:#edf4f2}
figure.tbl-fig:not(.span-all) th,figure.tbl-fig:not(.span-all) td{padding:.18em .24em}
main.tight table{font-size:.72em;line-height:1.2}main.tight th,main.tight td{padding:.16em .22em}
main.tight p,main.tight ul,main.tight ol{margin-bottom:.28em}
main.tight h2,main.tight h3,main.tight h4{margin:.32em 0 .2em}
main.tight figure,main.tight aside.callout{margin:.28em 0}
main.tight figcaption{font-size:.84em;line-height:1.26;margin:.18em 0}
code,pre{white-space:pre-wrap;font:.85em/1.3 monospace;overflow-wrap:anywhere}
figure.tbl-fig pre{background:#f8fbfa;border:.5pt solid #c9d8d3;border-radius:2.5pt;padding:.35em .5em;margin:.25em 0;break-inside:avoid}
.tex[data-display="2"]{display:block;text-align:center;margin:.2em auto;max-width:100%;break-inside:avoid;line-height:1.12}
p:has(>.tex[data-display="2"]){margin:.16em 0}
.katex{font-size:1.04em}
.katex-display{margin:.25em 0}
footer{position:absolute;left:0;right:0;text-align:center;bottom:3.6%;font:9pt Arial;color:#53645f}
"""
CLIP = """async () => {
  const pdfjs = await import('/pdf.min.mjs');
  pdfjs.GlobalWorkerOptions.workerSrc = '/pdf.worker.min.mjs';
  const pdf = await pdfjs.getDocument({url:'/paper.pdf', isEvalSupported:false}).promise;
  for (const img of document.querySelectorAll("img[data-crop]")) {
    const page = await pdf.getPage(Number(img.closest("article").dataset.page));
    const [x,y,right,bottom] = img.dataset.crop.split(",").map(Number);
    const bounds = page.getViewport({scale:1});
    const viewport = page.getViewport({scale:Math.min(3,2200/Math.max(bounds.width,bounds.height))});
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1,Math.round((right-x)*viewport.width));
    canvas.height = Math.max(1,Math.round((bottom-y)*viewport.height));
    await page.render({viewport,canvasContext:canvas.getContext('2d'),
      transform:[1,0,0,1,-x*viewport.width,-y*viewport.height]}).promise;
    img.src = canvas.toDataURL('image/png');
    page.cleanup();
  }
  await pdf.destroy();
}"""
FIT = """async () => {
  for(const el of document.querySelectorAll('.tex')) {
    katex.render(el.textContent, el, {output:'mathml', displayMode:el.dataset.display==='2',
      trust:false, throwOnError:true, maxExpand:800});
  }
  await Promise.all([...document.images].map(img => img.decode()));
  await document.fonts.ready;
  const bad = [];
  for(const main of document.querySelectorAll('main')) {
    const box = main.parentElement;
    const cols = Number(main.style.columnCount) || 1;
    const curColW = () => {
      if (cols <= 1) return main.clientWidth;
      const gap = parseFloat(getComputedStyle(main).columnGap) || 14;
      return (main.clientWidth - (cols - 1) * gap) / cols;
    };
    // Decide which table figures span both columns on 2-column pages:
    // keep single-column tables inside their column; promote tables that either
    // overflow one column or sit at the top/bottom of the page with wide columns.
    if (cols > 1) {
      main.style.fontSize = '9.5pt';
      const colW = curColW();
      const children = [...main.children];
      const isEdgeFloat = (el) => {
        const idx = children.indexOf(el);
        const beforeOk = children.slice(0, idx).every(c => c.matches('h1,figure.span-all,figure.tbl-fig'));
        const afterOk = children.slice(idx + 1).every(c => c.matches('figure.span-all,figure.tbl-fig'));
        return beforeOk || afterOk;
      };
      for (const fig of main.querySelectorAll('figure.tbl-fig, figure.fig-box')) {
        if (fig.classList.contains('span-all')) continue;
        const tables = [...fig.querySelectorAll('table')];
        if (!tables.length) continue;
        let needSpan = false;
        const edge = isEdgeFloat(fig);
        for (const tbl of tables) {
          const nCols = tbl.querySelector('tr')?.children.length || 0;
          const prevW = tbl.style.width;
          tbl.style.width = 'max-content';
          const naturalW = tbl.getBoundingClientRect().width;
          tbl.style.width = prevW;
          const curW = tbl.scrollWidth;
          if (curW > colW + 4) needSpan = true;
          else if (edge && ((nCols >= 5 && naturalW > colW * 0.85) || (nCols >= 4 && naturalW > colW * 1.2))) needSpan = true;
          else if (!edge && nCols >= 6 && naturalW > colW * 1.85) needSpan = true;
        }
        if (needSpan) fig.classList.add('span-all');
      }
    }
    // MathML display math is a full-width block (and \tag uses a 100%-width mtable
    // that clamps Range width); combine Range width with per-mtr mtd cell widths.
    const texWidth = (el) => {
      const m = el.querySelector('math');
      if(!m) return 0;
      const r = document.createRange();
      r.selectNodeContents(m);
      let w = r.getBoundingClientRect().width;
      if (el.scrollWidth > el.clientWidth + 1) w = Math.max(w, el.scrollWidth);
      if (m.scrollWidth > m.clientWidth + 1) w = Math.max(w, m.scrollWidth);
      for (const tr of m.querySelectorAll('mtr')) {
        let rowW = 0;
        for (const td of tr.children) {
          const cr = document.createRange();
          cr.selectNodeContents(td);
          const cw = cr.getBoundingClientRect().width;
          rowW += cw > 0 ? cw + 10 : 10;
        }
        if (rowW > w) w = rowW;
      }
      return w;
    };
    const targetW = (el) => el.closest('.span-all') ? main.clientWidth : curColW();
    const scaleTex = () => {
      for(const el of main.querySelectorAll('.tex[data-display="2"]')) {
        el.style.fontSize = '';
        const tw = targetW(el);
        const w = texWidth(el);
        if(w > tw - 4) {
          let pct = ((tw - 8) / w) * 100;
          el.style.fontSize = pct.toFixed(2) + '%';
          const w2 = texWidth(el);
          if (w2 > tw - 2) {
            pct *= (tw - 6) / w2;
            el.style.fontSize = pct.toFixed(2) + '%';
          }
        }
      }
    };
    const fits = () => {
      scaleTex();
      const rect=main.getBoundingClientRect();
      const over = [...main.querySelectorAll('.tex[data-display="2"]')].some(t => texWidth(t) > targetW(t) + 1);
      return !over && rect.bottom<=box.querySelector('footer').getBoundingClientRect().top-12 &&
        main.scrollWidth<=main.clientWidth+2;
    };
    const tryFit = (size, leading, tight) => {
      main.classList.toggle('tight', tight);
      main.style.fontSize=size+'pt';
      main.style.lineHeight=String(leading);
      return fits();
    };
    let a=7.5,b=12.4;
    for(let i=0;i<11;i++) {
      const x=(a+b)/2;
      if(tryFit(x,1.32,false)) a=x; else b=x;
    }
    if(!tryFit(a,1.32,false)) {
      let ok = false;
      for(const [fsize, lo0, hi0] of [[7.5,1.1,1.32],[7.0,1.06,1.18],[6.5,1.04,1.12]]) {
        let lo=lo0, hi=hi0;
        for(let i=0;i<10;i++) {
          const x=(lo+hi)/2;
          if(tryFit(fsize,x,true)) lo=x; else hi=x;
        }
        if(tryFit(fsize,lo,true)) { ok = true; break; }
      }
      if(!ok) bad.push(box.dataset.page);
    }
  }
  return bad;
}"""


def compact_pdf(data):
    """Drop duplicate font/resource objects from browser PDF export without changing pages."""
    from io import BytesIO
    from pypdf import PdfReader, PdfWriter
    try:
        writer = PdfWriter()
        writer.append(PdfReader(BytesIO(data)))
        writer.compress_identical_objects(remove_duplicates=True, remove_unreferenced=True)
        out = BytesIO()
        writer.write(out)
        compacted = out.getvalue()
        return compacted if len(compacted) < len(data) else data
    except Exception:
        return data


def render(folder, pages, source, title):
    try:
        from playwright.sync_api import sync_playwright, Error
        import markdown_it  # noqa: F401
    except ImportError as error:
        raise ValueError("精译需安装 translation-requirements.txt 和 Chromium。") from error
    styles, text = [CSS], []
    layout = source_layout(source)
    page_cols = layout.get("page_columns") or []
    for idx, (p, original) in enumerate(zip(pages, source.pages, strict=True)):
        p["size"] = page_size(original)
        w, h = p["size"]
        n = p["page"]
        # Column count and outer measure follow the original PDF; never widen or
        # split a single-column source into two columns just to fit more text.
        if layout["fallback"]:
            cols = p.get("columns", layout["columns"])
        else:
            cols = page_cols[idx] if idx < len(page_cols) else layout["columns"]
        p["columns"] = cols
        styles.append(f"@page sheet{n} {{size:{w}pt {h}pt;margin:0}}")
        geom = (f"page:sheet{n};width:{w-1}pt;height:{h-1}pt;"
                f"padding:{h*.08}pt {w*layout['margin_ratio']}pt 0")
        content = markup(folder, p["markdown"])
        text.append(f'<article data-page="{n}" style="{geom}"><main style="column-count:{cols}">'
                    f'{content}</main><footer>{n}</footer></article>')
    document = ('<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>' + html.escape(title)
                + '</title><style>' + "\n".join(styles) + '</style><body>' + "".join(text) + '</body></html>')
    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(headless=True)
        except Error:
            try:
                browser = p.chromium.launch(channel="chrome", headless=True)
            except Error as error:
                raise ValueError("请运行 python -m playwright install chromium") from error
        try:
            tab = browser.new_page()
            # Provide a virtual same-origin document for PDF.js workers.
            # All resources are fulfilled from this library's local files.
            origin = "http://reread.invalid/"
            js_candidates = (
                Path(__file__).parent / "web/vendor/pdfjs/build",
                Path(__file__).parent.parent / "web/vendor/pdfjs/build",
            )
            js = next((cand for cand in js_candidates if cand.is_dir()), js_candidates[0])
            if 'data-crop=' in document:
                require(all(p.is_file() for p in (js / "pdf.min.mjs", js / "pdf.worker.min.mjs", folder / "paper.pdf")),
                        "缺少原文或 PDF.js，请从完整个人库中运行排版。")

            def resource(route):
                url = route.request.url
                if url == origin:
                    return route.fulfill(body=document, content_type="text/html; charset=utf-8")
                if url == origin + "paper.pdf":
                    return route.fulfill(path=folder / "paper.pdf", content_type="application/pdf")
                if url in (origin + "pdf.min.mjs", origin + "pdf.worker.min.mjs"):
                    return route.fulfill(path=js / url.rsplit("/", 1)[1], content_type="text/javascript")
                return route.abort()

            tab.route("**/*", resource)
            tab.emulate_media(media="print")
            tab.goto(origin)
            if tab.locator("img[data-crop]").count():
                tab.evaluate(CLIP)
            tab.add_script_tag(path=Path(__file__).parent / "vendor/katex/katex.min.js")
            bad = tab.evaluate(FIT)
            require(not bad, f"第 {', '.join(bad)} 页溢出，请调整分栏、图表与行距后重试，勿删减译文。")
            result = compact_pdf(tab.pdf(prefer_css_page_size=True, print_background=True))
        except Error as error:
            raise ValueError(f"排版失败，请核对公式、图片和浏览器环境。{error}") from error
        finally:
            browser.close()
    sheets = pdf_reader(result).pages
    require(len(sheets) == len(pages), "排版后页数不符。")
    for p, sheet in zip(pages, sheets):
        require(all(abs(a-b) < 1 for a, b in zip(p["size"],page_size(sheet))), "排版后页面尺寸改变。")
        if p.get("kind") != "references":
            require(re.search(r"[\u3400-\u9fff]", sheet.extract_text() or ""), "中文未能正常嵌入，请检查系统中文字体。")
    return result
