"""Replay excerpts in an authorized, offline Chromium without a listener or PDF bytes."""

import argparse
from contextlib import contextmanager
from copy import deepcopy
import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


ORIGIN = "http://reread.invalid"
SHELF = ORIGIN + "/demo/"
ASSETS = {
    "index.html": "text/html", "app.js": "text/javascript", "locale.js": "text/javascript",
    "library-ui.js": "text/javascript", "excerpts.js": "text/javascript", "pdf-search.js": "text/javascript", "style.css": "text/css",
    "excerpts.css": "text/css",
}
QUERY = "3,303 次通过审核"
FIRST = "many-ai-analysts"
SECOND = "agentsuite"
THIRD = "circuit-tracing"
KEY = "reread-excerpts:demo:/demo/"
CLIPBOARD_FALLBACK = """Object.defineProperty(navigator, 'clipboard', {value: undefined});"""
STORAGE_BLOCKED = """Object.defineProperty(window, 'localStorage', {get() { throw new Error('fixture denial'); }});"""
PDF_STUB = """export const GlobalWorkerOptions = {};
export function getDocument() {
  return {promise: Promise.reject(new Error('PDF bytes deliberately not loaded')), destroy: async () => {}};
}
"""


@contextmanager
def session(browser, assets, data, width, *, scripts=True, blocked=False):
    context = browser.new_context(viewport={"width": width, "height": 780}, java_script_enabled=scripts,
                                  service_workers="block", has_touch=width < 500, is_mobile=width < 500)
    refused, errors = [], []
    runtime = {"data": deepcopy(data)}

    def respond(route):
        address = urlsplit(route.request.url)
        name = address.path.removeprefix("/demo/") or "index.html"
        if (address.scheme != "http" or address.netloc != "reread.invalid" or
                not address.path.startswith("/demo/") or route.request.method != "GET"):
            refused.append(True)
            return route.abort()
        if name == "data.json":
            return route.fulfill(json=runtime["data"], headers={"cache-control": "no-store"})
        if name == "vendor/pdfjs/build/pdf.min.mjs":
            return route.fulfill(body=PDF_STUB, content_type="text/javascript")
        if name not in assets:
            refused.append(True)
            return route.abort()
        route.fulfill(status=200, content_type=ASSETS[name] + "; charset=utf-8", body=assets[name])

    try:
        context.add_init_script(CLIPBOARD_FALLBACK + (STORAGE_BLOCKED if blocked else ""))
        context.route("**/*", respond)
        page = context.new_page()
        page.set_default_timeout(3500)
        page.on("pageerror", lambda _error: errors.append(True))
        yield page, runtime
        assert not refused and not errors, (len(refused), len(errors))
    finally:
        context.close()


def goto(page, suffix=""):
    page.goto(SHELF + suffix, wait_until="domcontentloaded")
    expect(page.locator(".header-links .excerpt-entry")).to_be_visible()


def follow(page, hash):
    page.evaluate("hash => { location.hash = hash; }", hash)
    expect(page.locator("#reader")).to_be_visible()


def board(page):
    page.locator(".header-links .excerpt-entry").click()
    dialog = page.locator("#excerpt-dialog")
    expect(dialog).to_be_visible()
    return dialog


def select_text(paragraph, value):
    selected = paragraph.evaluate("""(paragraph, value) => {
        const offset = paragraph.textContent.indexOf(value);
        if (offset < 0) return '';
        const walker = document.createTreeWalker(paragraph, NodeFilter.SHOW_TEXT);
        const range = document.createRange();
        let start = false;
        let count = 0;
        while (walker.nextNode()) {
            const text = walker.currentNode;
            const next = count + text.length;
            if (!start && offset < next) { range.setStart(text, offset - count); start = true; }
            if (offset + value.length <= next) { range.setEnd(text, offset + value.length - count); break; }
            count = next;
        }
        const selection = window.getSelection();
        selection.removeAllRanges();
        selection.addRange(range);
        return selection.toString();
    }""", value)
    assert selected == value


def capture(section, *, quote=None, source=None, choose=False):
    if quote is not None:
        paragraph = section.locator(".reader-rich p").filter(has_text=quote).first
        paragraph.scroll_into_view_if_needed()
        select_text(paragraph, quote)
    add = section.locator(".excerpt-add")
    if choose:
        add.focus()
        add.press("Enter")
    else:
        add.click()
    dialog = section.page.locator("#excerpt-dialog")
    expect(dialog.get_by_role("heading", name="摘录到对照栏")).to_be_focused()
    if quote is not None:
        assert dialog.locator(".excerpt-quote").text_content() == quote
    else:
        picker = dialog.get_by_label("选段")
        if picker.input_value() == "":
            picker.select_option("0")
        expect(dialog.locator(".excerpt-quote")).to_be_visible()
    if source is not None:
        dialog.get_by_label("核查页").select_option(str(source))
    else:
        expect(dialog.get_by_label("核查页")).to_have_count(0)
    save = dialog.get_by_role("button", name="存入对照")
    if choose:
        save.focus()
        save.press("Enter")
    else:
        save.click()
    expect(dialog).not_to_be_visible()
    expect(add).to_be_focused()


def bibliography_flow(page, width):
    goto(page, "?lang=zh")
    scope = page.locator("#search-mode")
    expect(scope).to_have_value("title")
    expect(board(page)).to_contain_text("还没有摘录")
    page.keyboard.press("Escape")
    expect(page.locator(".header-links .excerpt-entry")).to_be_focused()
    scope.select_option("content")
    page.locator("#search").fill(QUERY)
    hit = page.locator(f'.paper-row[href="#paper/{FIRST}/results"]')
    expect(hit).to_have_count(1)
    hit.focus()
    hit.press("Enter")
    first_section = page.locator("#reader #results")
    expect(first_section).to_be_focused()
    capture(first_section, quote=QUERY, source=6)
    follow(page, f"#paper/{SECOND}/results")
    capture(page.locator("#reader #results"), source=6, choose=True)
    follow(page, f"#paper/{THIRD}/results")
    capture(page.locator("#reader #results"), choose=True)

    dialog = board(page)
    rows = dialog.locator(".excerpt-item")
    expect(rows).to_have_count(3)
    expect(rows.nth(2).get_by_role("link")).to_have_count(1)
    assert rows.first.locator("blockquote").text_content() == QUERY
    hostile_note = '<style>body{display:none}</style>\n![remote](https://untrusted.invalid/asset)'
    rows.nth(1).get_by_label("短注").fill(hostile_note)
    rows.nth(1).get_by_role("button", name="上移").press("Enter")
    expect(rows.first.get_by_role("heading")).to_contain_text("AgentSuite")
    expect(rows.first.get_by_role("button", name="下移")).to_be_focused()
    expect(rows.first.get_by_label("短注")).to_have_value(hostile_note)
    expect(rows.first.locator("style,img")).to_have_count(0)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    bounds = dialog.bounding_box()
    assert bounds["x"] >= 0 and bounds["x"] + bounds["width"] <= width + 1
    if width < 500:
        assert rows.first.get_by_role("button", name="移除").bounding_box()["height"] >= 44
    rows.first.get_by_role("button", name="复制引用").click()
    citation = dialog.get_by_label("待复制文字").input_value()
    assert citation.endswith("/demo/attachments/agentsuite.pdf#page=6") and "非论文原文" in citation
    dialog.get_by_role("button", name="复制 Markdown").click()
    markdown = dialog.get_by_label("待复制文字").input_value()
    assert markdown.index("AgentSuite") < markdown.index("Many AI Analysts")
    assert markdown.count("https://arxiv.org/abs/2602.18710v2") == 1
    assert "&#60;style&#62;" in markdown and "<style>" not in markdown and "https://untrusted.invalid" not in markdown
    expect(rows.nth(1).get_by_role("link", name="原文第 6 页")).to_have_attribute("href", "https://arxiv.org/pdf/2602.18710v2#page=6")

    rows.first.get_by_role("link", name="双语第 6 页").click()
    expect(page).to_have_url(re.compile(r"#paper/agentsuite/bilingual/6$"))
    pager = page.locator(".spread-nav input")
    expect(pager).to_have_value("6")
    page.locator(".spread-pane").focus()
    page.keyboard.press("ArrowRight")
    expect(pager).to_have_value("7")
    page.keyboard.press("ArrowLeft")
    expect(pager).to_have_value("6")
    page.locator(".spread-links summary").click()
    menu_entry = page.locator(".spread-links .excerpt-entry")
    expect(menu_entry).to_be_visible()
    assert menu_entry.bounding_box()["height"] >= 44
    menu_entry.click()
    expect(dialog).to_be_visible()
    rows.nth(1).get_by_role("link", name="回到片段").click()
    target = page.locator("#reader #results .excerpt-target")
    expect(target).to_be_focused()
    assert page.evaluate("getSelection().toString()") == QUERY
    assert "q=" in urlsplit(page.url).query
    page.go_back()
    expect(pager).to_have_value("6")
    page.go_back()
    expect(page.locator("#results")).to_be_visible()
    expect(page).to_have_url(re.compile(r"#paper/circuit-tracing/results$"))
    page.reload(wait_until="domcontentloaded")
    dialog = board(page)
    expect(dialog.locator(".excerpt-item")).to_have_count(3)
    expect(dialog.locator(".excerpt-item").first.get_by_label("短注")).to_have_value(hostile_note)
    dialog.locator(".excerpt-item").first.get_by_role("button", name="移除").click()
    expect(dialog.locator(".excerpt-item")).to_have_count(2)


def revision_and_isolation(page, runtime):
    goto(page, f"?lang=zh#paper/{FIRST}/results")
    capture(page.locator("#results"), quote=QUERY, source=6)
    dialog = board(page)
    old = dialog.get_by_role("link", name="回到片段").get_attribute("href")
    page.keyboard.press("Escape")
    original = runtime["data"]
    entry = next(item for item in original["papers"] if item["id"] == FIRST)
    entry["excerpt_revision"] = ("b" if entry["excerpt_revision"].startswith("a") else "a") * 64
    page.goto(old, wait_until="domcontentloaded")
    page.reload(wait_until="domcontentloaded")
    expect(page.locator("#reader .excerpt-status")).to_contain_text("未定位旧摘录")
    expect(page.locator(".excerpt-target")).to_have_count(0)
    dialog = board(page)
    expect(dialog.locator(".excerpt-item")).to_contain_text("已失效")
    expect(dialog.get_by_role("button", name="复制 Markdown")).to_be_disabled()
    expect(dialog.get_by_role("link")).to_have_count(0)
    page.keyboard.press("Escape")

    for identity in ("c", "d"):
        data = deepcopy(original)
        data["config"].update(personal=True, excerpt_scope=identity * 64, name="合成验收库")
        data["papers"] = [{"id": "synthetic", "title": "合成实验", "authors": [], "topics": [], "subtopics": [],
                           "paper_type": "method", "tags": [], "added_at": "2026-01-01", "collections": [],
                           "source": {"format": "pdf", "attachment": "papers/synthetic/paper.pdf", "page_count": 2,
                                      "sha256": "e" * 64}, "excerpt_revision": identity * 64,
                           "card": {"sections": [{"heading": "对照", "text": "这是合成片段。", "page": 2}]}}]
        data["briefs"] = []
        data["reading_lists"] = {"references": [], "lists": {}}
        runtime["data"] = data
        goto(page, f"?fixture={identity}#paper/synthetic/section-1")
        expect(board(page).locator(".excerpt-item")).to_have_count(0)
        page.keyboard.press("Escape")
        if identity == "c":
            capture(page.locator(".short-card .reader-section"), source=2, choose=True)
            expect(board(page).locator(".excerpt-item")).to_have_count(1)
    runtime["data"] = original
    goto(page)
    expect(board(page).locator(".excerpt-item")).to_have_count(1)


def damaged_and_session(browser, assets, data):
    with session(browser, assets, data, 390) as (page, _runtime):
        goto(page, "?lang=en")
        expect(page.locator(".header-links .excerpt-entry")).to_have_text("Compare")
        page.evaluate("key => localStorage.setItem(key, '{')", KEY)
        page.reload(wait_until="domcontentloaded")
        dialog = board(page)
        expect(dialog).to_contain_text("Nothing was overwritten")
        assert page.evaluate("key => localStorage.getItem(key)", KEY) == "{"
        dialog.get_by_role("button", name="Reset damaged records").click()
        assert page.evaluate("key => localStorage.getItem(key)", KEY) is None
    with session(browser, assets, data, 320, blocked=True) as (page, _runtime):
        goto(page, f"#paper/{FIRST}/results")
        capture(page.locator("#results"), quote=QUERY, source=6)
        dialog = board(page)
        expect(dialog).to_contain_text("本次改动只保留在此页面")
        dialog.get_by_role("link", name="回到片段").click()
        expect(page.locator(".excerpt-target")).to_be_focused()
        expect(board(page).locator(".excerpt-item")).to_have_count(1)
        page.reload(wait_until="domcontentloaded")
        expect(board(page).locator(".excerpt-item")).to_have_count(0)
    with session(browser, assets, data, 320, scripts=False) as (page, _runtime):
        page.goto(SHELF, wait_until="domcontentloaded")
        expect(page.locator("noscript p")).to_be_visible()
        expect(page.locator(".excerpt-entry")).to_have_count(0)


def baseline(browser, assets, data):
    legacy = dict(assets)
    legacy["index.html"], removed = re.subn(rb'<script src="excerpts\.js(?:\?[^"]*)?" defer></script>', b"", assets["index.html"])
    assert removed == 1
    with session(browser, legacy, data, 390) as (page, _runtime):
        page.goto(SHELF + "?lang=zh", wait_until="domcontentloaded")
        expect(page.locator("#search-mode")).to_have_value("title")
        page.locator("#search-mode").select_option("content")
        page.locator("#search").fill(QUERY)
        page.locator(f'.paper-row[href="#paper/{FIRST}/results"]').click()
        expect(page.locator("#results")).to_be_focused()
        expect(page.locator("#results .source-locations a").first).to_have_attribute("href", re.compile(r"#page=6$"))
        expect(page.locator(".excerpt-entry, .excerpt-add")).to_have_count(0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True, help="isolated, fresh kb.py build output")
    parser.add_argument("--chrome", type=Path, required=True, help="explicitly authorized, already installed Chromium executable")
    parser.add_argument("--scratch", type=Path, required=True, help="writable isolated directory; do not use a user profile")
    args = parser.parse_args()
    assets = {name: (args.assets / name).read_bytes() for name in ASSETS}
    data = json.loads((args.assets / "data.json").read_bytes())
    with TemporaryDirectory(dir=args.scratch, prefix="reread-excerpts-") as directory:
        os.environ.update(HOME=directory, CFFIXED_USER_HOME=directory, TMPDIR=directory)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=args.chrome.resolve(), headless=True, timeout=8000, args=[
                "--disable-background-networking", "--disable-component-update", "--disable-sync", "--use-mock-keychain",
                "--host-resolver-rules=MAP * ~NOTFOUND", "--renderer-process-limit=1",
            ])
            try:
                baseline(browser, assets, data)
                print("same-build comparison with excerpt asset disabled passed")
                for width in (1280, 390, 320):
                    with session(browser, assets, data, width) as (page, _runtime):
                        bibliography_flow(page, width)
                    print(f"offline compare / page round-trip: {width}px passed (PDF bodies stubbed)")
                with session(browser, assets, data, 390) as (page, runtime):
                    revision_and_isolation(page, runtime)
                print("offline revision / same-origin isolation passed")
                damaged_and_session(browser, assets, data)
                print("offline damaged / no-storage / no-script passed")
            finally:
                browser.close()


if __name__ == "__main__":
    main()
