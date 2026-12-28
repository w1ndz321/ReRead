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
    """Infer paper column count and outer text margin from source PDF glyph positions.

    LaTeX papers keep a fixed column grid across pages (even a trailing page whose
    right column is left blank), so pool line-start positions across the document.
    """
    pooled = []
    for page in reader.pages:
        w, h = float(page.cropbox.width), float(page.cropbox.height)
        left = float(page.cropbox.left)
        xs = []

        def visitor(text, cm, tm, font_dict, font_size):
            if text and text.strip():
                # Map text space through tm then cm; pypdf font_size is in text units.
                x = cm[0] * tm[4] + cm[2] * tm[5] + cm[4] - left
                y = cm[1] * tm[4] + cm[3] * tm[5] + cm[5]
                a, b = cm[0] * tm[0] + cm[2] * tm[1], cm[1] * tm[0] + cm[3] * tm[1]
                scale = (a * a + b * b) ** 0.5
                size = float(font_size or 0) * scale
                if size >= 8.5 and h * 0.07 <= y <= h * 0.91 and scale and abs(b) / scale < 0.05:
                    xs.append(x)

        try:
            page.extract_text(visitor_text=visitor)
        except Exception:
            continue
        pooled.append((w, xs))
    if not pooled:
        return {"columns": 1, "margin_ratio": 0.084, "fallback": True}
    l_count = sum(sum(1 for x in xs if 0.07 * w <= x <= 0.22 * w) for w, xs in pooled)
    r_count = sum(sum(1 for x in xs if 0.48 * w <= x <= 0.53 * w) for w, xs in pooled)
    columns = 2 if l_count + r_count >= 40 and r_count / max(1, l_count) >= 0.20 else 1
    ref_w = pooled[0][0]
    lefts = sorted(x * ref_w / w for w, xs in pooled for x in xs if 0.06 * w <= x <= 0.20 * w)
    best_n, best_x, j = 0, ref_w * 0.084, 0
    for i, x in enumerate(lefts):
        while x - lefts[j] > 4:
            j += 1
        if i - j + 1 > best_n:
            best_n, best_x = i - j + 1, x
    margin_ratio = max(0.06, min(0.20, best_x / ref_w))
    return {"columns": columns, "margin_ratio": margin_ratio, "fallback": False}


# Pandoc-style inline math: closing $ is not followed by a digit, so currency
# amounts like "$30 and $18.3" stay plain text instead of pairing as math.
MATH_RE = re.compile(r"(?<!\\)\$\$[\s\S]+?\$\$|(?<!\\)\$(?!\s)[^\n$]+?(?<!\s)\$(?!\d)")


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
    raw = re.sub(r"!\[([^\]\n]*)\]\(([^)\n]+)\)", image, raw)
    raw = MATH_RE.sub(math, raw)
    parser = MarkdownIt("commonmark", {"html": False}).enable("table").disable("image")
    text = parser.render(raw)
    return re.sub(r"REREADPART(\d+)END", lambda m: parts[int(m[1])-1], text)


CSS = """
*{box-sizing:border-box}
html,body{margin:0;background:white;color:#182622;print-color-adjust:exact}
article{position:relative;break-after:page;overflow:hidden}
article:last-child{break-after:auto}
main{font:11pt/1.32 "Times New Roman","Songti SC","Noto Serif CJK SC","Microsoft YaHei",serif;
 text-align:left;display:flow-root;column-gap:1.5em;overflow-wrap:anywhere}
h1,h2,h3,h4,strong,th{font-family:Arial,"PingFang SC","Noto Sans CJK SC",sans-serif}
h1,h2,h3,h4{line-height:1.3;margin:.6em 0 .4em;break-after:avoid;text-align:left}
h1{text-align:center;column-span:all;font-size:1.58em;margin:0 0 .75em}
h2{font-size:1.2em}h3,h4{font-size:1.05em}
p,ul,ol{margin:0 0 .48em;orphans:2;widows:2}
ol,ul{padding-left:1.4em}
figure,table,p:has(>img),.tex[data-display="2"]{break-inside:avoid;column-span:all}
img{display:block;margin:.4em auto;max-width:100%;max-height:31em}
table{border-collapse:collapse;width:100%;font-size:.8em;line-height:1.3;text-align:left;margin:.5em auto}
th,td{padding:.24em .34em;border-bottom:.5pt solid #b8c8c3}th{background:#edf4f2}
main.tight table{font-size:.74em;line-height:1.22}main.tight th,td{padding:.18em .25em}
main.tight p,main.tight ul,main.tight ol{margin-bottom:.3em}
main.tight h2,main.tight h3,main.tight h4{margin:.35em 0 .22em}
main.tight table{margin:.32em auto}
code,pre{white-space:pre-wrap;font: .86em/1.3 monospace}
.tex[data-display="2"]{display:block;text-align:center;margin:.22em auto;max-width:100%;break-inside:avoid;line-height:1.1}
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
    const colW = cols > 1 ? (main.clientWidth - (cols - 1) * 14) / cols : main.clientWidth;
    // MathML display math is a full-width block; a Range over its contents gives
    // the real glyph width (including \tag) for both plain and tagged equations.
    const texWidth = (el) => {
      const m = el.querySelector('math');
      if(!m) return 0;
      const r = document.createRange();
      r.selectNodeContents(m);
      return r.getBoundingClientRect().width;
    };
    const scaleTex = () => {
      for(const el of main.querySelectorAll('.tex[data-display="2"]')) {
        el.style.fontSize = '';
        const w = texWidth(el);
        if(w > colW - 4) el.style.fontSize = (((colW - 6) / w) * 100).toFixed(2) + '%';
      }
    };
    const fits = () => {
      scaleTex();
      const rect=main.getBoundingClientRect();
      const over = [...main.querySelectorAll('.tex[data-display="2"]')].some(t => texWidth(t) > colW + 1);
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
      for(const [fsize, lo0, hi0] of [[7.5,1.1,1.32],[7.0,1.06,1.18]]) {
        let lo=lo0, hi=hi0;
        for(let i=0;i<10;i++) {
          const x=(lo+hi)/2;
          if(tryFit(fsize,x,true)) hi=x; else lo=x;
        }
        if(tryFit(fsize,hi,true)) { ok = true; break; }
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
    for p, original in zip(pages, source.pages, strict=True):
        p["size"] = page_size(original)
        w, h = p["size"]
        n = p["page"]
        # Column count and outer measure follow the original PDF; never widen or
        # split a single-column source into two columns just to fit more text.
        cols = p.get("columns", layout["columns"]) if layout["fallback"] else layout["columns"]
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
            js = Path(__file__).parent / "web/vendor/pdfjs/build"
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
