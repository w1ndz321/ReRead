"""Independent Chromium acceptance. Run only in an already disconnected sandbox."""
import argparse
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from time import monotonic
from urllib.parse import quote, urlsplit

from offline_fixture import PAPER, QUERY, ROOT, fixture

sys.path.insert(0, str(ROOT))
from scripts.export_offline import export


@contextmanager
def page_at(browser, directory, width, suffix="", *, scripts=True, storage=True, baseline=False):
    file = directory / ("index.html" if baseline else "offline.html")
    allowed = {file.as_uri()}
    if baseline:
        allowed.update((directory / name).as_uri() for name in (
            "locale.js", "app.js", "library-ui.js", "style.css", "excerpts.js", "excerpts.css", "pdf-search.js", "data.json"))
    else:
        allowed.update((directory / f"{folder}/{PAPER}.pdf").as_uri()
                       for folder in ("attachments", "editions", "translations"))
    context = browser.new_context(offline=not baseline, java_script_enabled=scripts, service_workers="block",
                                  accept_downloads=True, viewport={"width": width, "height": 800},
                                  device_scale_factor=1, has_touch=width < 600)
    blocked, errors = [], []

    def guard(route):
        parsed = urlsplit(route.request.url)
        name = parsed._replace(query="", fragment="").geturl()
        # When Chrome opens a PDF in a tab, its built-in viewer loads resources
        # under browser-internal origins. No ordinary extension or network URL
        # is allowed. The PDF itself still has to match the fixture allowlist.
        viewer_asset = (
            (parsed.scheme == "chrome-extension" and
             parsed.netloc == "mhjfbmdgcfjbbpaeojofohoefgiehjai")
            or (parsed.scheme == "chrome" and parsed.netloc in ("resources", "theme"))
        ) and route.request.resource_type in ("script", "stylesheet", "font", "image")
        if parsed.scheme == "data" or name in allowed or viewer_asset:
            route.continue_()
        else:
            blocked.append(True)
            route.abort()

    try:
        context.route("**/*", guard)
        if not storage:
            context.add_init_script('Object.defineProperty(window, "localStorage", {get() { throw new DOMException("disabled", "SecurityError"); }});')
        page = context.new_page()
        page.set_default_timeout(6000)
        page.on("pageerror", lambda _error: errors.append(True))
        page.goto(file.as_uri() + suffix, wait_until="load")
        yield page
        assert not blocked, f"{len(blocked)} unexpected request(s) blocked"
        assert not errors, f"{len(errors)} uncaught page error(s)"
    finally:
        context.close()


def no_horizontal_scroll(page):
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "horizontal viewport overflow"


def check_pdf_access(page, link, dist, relative, retained, expect, *, ignore_download=False):
    pdf = dist / relative
    expect(link).to_have_attribute("href", relative)
    expect(link).to_have_attribute("download", pdf.name)
    expect(link).to_have_attribute("target", "_blank")
    expect(link).to_have_attribute("rel", "noopener noreferrer")
    expect(link.locator("xpath=following-sibling::code[1]")).to_have_text(relative)
    if ignore_download:
        link.evaluate("link => link.removeAttribute('download')")

    start_url = page.url
    downloads, popups, navigations = [], [], []
    def on_download(download):
        downloads.append(download)

    def on_popup(popup):
        popups.append(popup)

    def on_navigation(frame):
        if frame == page.main_frame:
            navigations.append(frame.url)

    page.on("download", on_download)
    page.context.on("page", on_popup)
    page.on("framenavigated", on_navigation)
    try:
        link.click()
        deadline = monotonic() + 6
        while not (downloads or popups or navigations or page.is_closed()) and monotonic() < deadline:
            page.wait_for_timeout(50)
        assert not page.is_closed() and not navigations and page.url == start_url, "original reading page navigated or closed"
        if downloads:
            assert not ignore_download, "removed download hint must exercise the PDF tab fallback"
            assert len(downloads) == 1 and not popups, "expected exactly one download and no popup"
            download = downloads[0]
            assert download.url == pdf.as_uri()
            assert download.suggested_filename == pdf.name
            assert download.failure() is None, "PDF download failed"
            assert download.path().read_bytes() == pdf.read_bytes(), "downloaded bytes are not the fixture PDF"
            outcome = "download"
        else:
            assert len(popups) == 1, "expected exactly one PDF download or new tab"
            popup = popups[0]
            popup.wait_for_url(pdf.as_uri(), wait_until="domcontentloaded", timeout=6000)
            assert popup.evaluate("window.opener === null"), "PDF tab can access its opener"
            assert popup.evaluate("""expected => location.href === expected && (
                document.contentType === 'application/pdf' ||
                document.querySelector('embed[type="application/pdf"], pdf-viewer') !== null
            )""", pdf.as_uri()), "new tab did not display the expected local PDF"
            assert len(popups) == 1 and not downloads, "expected only the PDF tab"
            popup.close()
            outcome = "new-tab"
        assert not page.is_closed() and not navigations and page.url == start_url, "original reading page was not retained"
        expect(retained).to_be_visible()
        assert page.context.pages == [page], "unexpected extra tab after PDF access"
        return outcome
    finally:
        page.remove_listener("download", on_download)
        page.context.remove_listener("page", on_popup)
        page.remove_listener("framenavigated", on_navigation)


def synthetic_cases(browser, dist, expect):
    checks = 0
    outcomes = Counter()
    for width in (320, 390, 1280):
        with page_at(browser, dist, width, "?status=all", storage=False) as page:
            search = page.locator("#search")
            shelf = page.locator("#papers .paper-row")
            expect(search).to_be_visible()
            expect(page.locator("html")).to_have_attribute("lang", "en")
            no_horizontal_scroll(page)
            checks += 1
            search.fill("Offline Synthetic Example")
            expect(shelf).to_have_count(1)
            # Like the served library, title hits with an edition open the paired reader.
            expect(shelf.first).to_have_attribute("href", f"#paper/{PAPER}/bilingual")
            search.fill(QUERY)
            expect(shelf).to_have_count(0)
            page.locator("#search-mode").select_option("content")
            expect(shelf).to_have_count(2)
            expect(shelf.first).to_have_attribute("href", f"#paper/{PAPER}/results")
            expect(shelf.first.locator("mark").first).to_be_visible()
            checks += 1
            shelf.first.press("Enter")
            target = page.locator("#reader #results")
            expect(target).to_be_focused()
            expect(target).to_have_class(re.compile(r"\bis-highlighted\b"))
            expect(target).to_contain_text("</ScRiPt><img")
            expect(target.locator("img, [onerror], [href^='javascript:']")).to_have_count(0)
            assert page.evaluate("window.syntheticProbe === undefined")
            no_horizontal_scroll(page)
            checks += 1
            page.go_back(wait_until="domcontentloaded")
            expect(search).to_have_value(QUERY)
            expect(shelf.first).to_be_focused()
            shelf.first.press("Enter")
            page.locator("#reader button.back").press("Enter")
            expect(shelf.first).to_be_focused()
            expect(page.locator("#search-mode")).to_have_value("content")
            checks += 1
            page.locator("#language-toggle").press("Enter")
            expect(page.locator("html")).to_have_attribute("lang", "zh-CN")
            assert "lang=zh" in page.url
            page.reload(wait_until="domcontentloaded")
            expect(page.locator("html")).to_have_attribute("lang", "zh-CN")
            expect(search).to_have_value(QUERY)
            checks += 1
            if width < 960:
                toggle = page.locator("#sidebar-toggle")
                toggle.press("Enter")
                expect(toggle).to_have_attribute("aria-expanded", "true")
                page.keyboard.press("Escape")
                expect(toggle).to_have_attribute("aria-expanded", "false")
                expect(toggle).to_be_focused()
                checks += 1
    with page_at(browser, dist, 390, f"?lang=en#paper/{PAPER}/bilingual/2", storage=False) as page:
        expect(page.locator("#reader")).to_contain_text("Original-page sync is unavailable offline")
        expect(page.locator("#reader")).to_contain_text("译文二")
        page.get_by_role("button", name="Previous page").press("Enter")
        expect(page.locator("#reader")).to_contain_text("译文一")
        image = page.get_by_role("img", name="合成图")
        expect(image).to_be_visible()
        assert image.evaluate("image => image.complete && image.naturalWidth === 1")
        no_horizontal_scroll(page)
        original = page.get_by_role("link", name="Open local original PDF")
        outcomes[check_pdf_access(page, original, dist, f"attachments/{PAPER}.pdf", image, expect)] += 1
        assert page.url.endswith(f"#paper/{PAPER}/bilingual/1")
        checks += 1
    with page_at(browser, dist, 390, f"?lang=zh#paper/{PAPER}") as page:
        reader = page.locator("#reader")
        expect(reader).to_contain_text("在新标签页打开，保留此阅读页")
        for folder, label in (("editions", "打开中文阅读版 PDF"), ("translations", "打开中文译稿 PDF")):
            outcomes[check_pdf_access(page, reader.get_by_role("link", name=label), dist,
                                      f"{folder}/{PAPER}.pdf", reader.locator("h2"), expect)] += 1
            checks += 1
        original = reader.get_by_role("link", name="打开本地原文 PDF")
        outcomes["forced-ignored-hint-" + check_pdf_access(page, original, dist, f"attachments/{PAPER}.pdf",
                                                           reader.locator("h2"), expect, ignore_download=True)] += 1
        checks += 1
    with page_at(browser, dist, 320, scripts=False) as page:
        fallback = page.locator("noscript .offline-fallback")
        expect(fallback).to_contain_text("Only titles, summaries, and attached local PDFs")
        expect(fallback).to_contain_text("open it in a new tab, leaving this page open")
        no_pdf = fallback.locator("li").filter(has_text="Offline comparison")
        expect(no_pdf).to_contain_text("No local PDF is attached to this entry.")
        expect(no_pdf.locator("a, code")).to_have_count(0)
        expect(page.locator("#search")).to_be_hidden()
        original = fallback.locator(f'a[href="attachments/{PAPER}.pdf"]')
        expect(original).to_be_visible()
        outcomes[check_pdf_access(page, original, dist, f"attachments/{PAPER}.pdf", no_pdf, expect)] += 1
        no_horizontal_scroll(page)
        checks += 1
    with page_at(browser, dist, 390, "#paper/offline-other") as page:
        expect(page.locator("#reader")).to_contain_text("has no local original attachment")
        expect(page.locator("#reader a[download]")).to_have_count(0)
        expect(page.locator('#reader a[target="_blank"], #reader .offline-file, #reader .offline-file-help')).to_have_count(0)
        checks += 1
    with page_at(browser, dist, 390, baseline=True) as page:
        expect(page.locator("#library-loading")).to_contain_text("知识库暂时无法加载")
        expect(page.locator("#search")).to_be_hidden()
        checks += 1
    return checks, outcomes


def demo_case(browser, dist, expect):
    phrase = "3,303 次通过审核"
    with page_at(browser, dist, 390, f"?lang=zh&status=all&search=content&q={quote(phrase)}", storage=False) as page:
        row = page.locator("#papers .paper-row").first
        expect(row).to_have_attribute("href", "#paper/many-ai-analysts/results")
        row.press("Enter")
        expect(page.locator("#reader #results")).to_be_focused()
        expect(page.locator("#reader")).to_contain_text("离线入口不联动原文")
        page.locator("#reader .back").press("Enter")
        expect(page.locator("#search")).to_have_value(phrase)
        no_horizontal_scroll(page)
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--chromium", type=Path, required=True, help="existing, authorized Chromium executable")
    parser.add_argument("--scratch", type=Path, required=True, help="existing writable isolated directory")
    parser.add_argument("--demo-dist", type=Path, help="optional already-exported public demo dist")
    parser.add_argument("--confirm-isolated", action="store_true", help="confirm OS/network isolation and permission to launch")
    args = parser.parse_args()
    if not args.confirm_isolated:
        parser.error("Run only with real network isolation and authorization to launch Chromium.")
    from playwright.sync_api import expect, sync_playwright

    with TemporaryDirectory(dir=args.scratch) as temp, sync_playwright() as runner:
        original_dist = Path(temp).resolve() / "fixture"
        fixture(original_dist)
        export(original_dist, "en")
        dist = original_dist.rename(original_dist.with_name("移动检查 dist #"))
        profile_root = str(Path(temp).resolve())
        browser = runner.chromium.launch(executable_path=args.chromium, headless=True, chromium_sandbox=True,
                                         downloads_path=profile_root,
                                         env={"HOME": profile_root, "TMPDIR": profile_root, "XDG_CONFIG_HOME": profile_root,
                                              "XDG_CACHE_HOME": profile_root, "LANG": "C.UTF-8"}, args=["--disable-background-networking", "--disable-component-update",
                                               "--no-first-run", "--no-default-browser-check"])
        try:
            checks, outcomes = synthetic_cases(browser, dist, expect)
            if args.demo_dist:
                checks += demo_case(browser, args.demo_dist.resolve(), expect)
        finally:
            browser.close()
    print(f"Chromium: {checks} assertion groups passed; no unexpected page requests or uncaught errors")
    print(f"PDF clicks: {outcomes['download']} downloaded, {outcomes['new-tab']} opened in new tab; "
          f"{outcomes['forced-ignored-hint-new-tab']} opened in new tab with download hint removed")


if __name__ == "__main__":
    main()
