"""Optional offline regression; requires Playwright and an existing Chromium executable."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://reread.invalid"
ASSETS = {"index.html": "text/html", "app.js": "text/javascript", "locale.js": "text/javascript",
          "library-ui.js": "text/javascript", "excerpts.js": "text/javascript", "pdf-search.js": "text/javascript", "style.css": "text/css",
          "excerpts.css": "text/css", "data.json": "application/json"}
QUERY = "3,303 次通过审核"
RESULT = "#paper/many-ai-analysts/results"


@contextmanager
def shelf(browser, assets, width, address="", scripts=True):
    context = browser.new_context(viewport={"width": width, "height": 760}, service_workers="block",
                                  java_script_enabled=scripts)
    refused, errors = [], []

    def respond(route):
        url = urlsplit(route.request.url)
        name = url.path.removeprefix("/") or "index.html"
        if url.scheme == "http" and url.netloc == "reread.invalid" and name in assets:
            route.fulfill(status=200, content_type=ASSETS[name] + "; charset=utf-8", body=assets[name])
        else:
            refused.append(True)
            route.abort()

    try:
        context.route("**/*", respond)
        page = context.new_page()
        page.on("pageerror", lambda _error: errors.append(True))
        page.goto(ORIGIN + "/" + address, wait_until="domcontentloaded")
        if scripts:
            expect(page.locator("#total")).to_have_text(re.compile(r"^\d+ "))
        yield page
        assert not refused and not errors, (len(refused), len(errors))
    finally:
        context.close()


def assert_commit(page, query):
    result = page.locator("#search").evaluate("""(search, query) => {
      const papers = document.querySelector('#papers');
      const observer = new MutationObserver(() => {});
      observer.observe(papers, {childList: true});
      const priorURL = location.href;
      search.dispatchEvent(new CompositionEvent('compositionstart', {bubbles: true}));
      search.value = query;
      search.dispatchEvent(new InputEvent('input', {bubbles: true, isComposing: true}));
      const untouched = priorURL === location.href && !observer.takeRecords().length;
      search.dispatchEvent(new CompositionEvent('compositionend', {bubbles: true, data: query}));
      const committed = new URL(location.href).searchParams.get('q');
      const additions = observer.takeRecords().reduce((sum, record) => sum + record.addedNodes.length, 0);
      const committedURL = location.href;
      search.dispatchEvent(new InputEvent('input', {bubbles: true}));
      const unchanged = committedURL === location.href && !observer.takeRecords().length;
      observer.disconnect();
      return {untouched, committed, additions, unchanged};
    }""", query)
    assert result == {"untouched": True, "committed": query, "additions": 1, "unchanged": True}, result


def demo(browser, assets):
    for width, language in [(320, "zh"), (480, "en"), (960, "zh")]:
        with shelf(browser, assets, width, f"?lang={language}&status=bilingual&sort=year") as page:
            search = page.locator("#search")
            scope = page.get_by_role("combobox", name="Search in" if language == "en" else "搜索范围")
            row = page.locator(".paper-row")
            page.keyboard.press("/")
            expect(search).to_be_focused()
            page.keyboard.press("Tab")
            expect(scope).to_be_focused()
            expect(scope).to_have_value("title")
            assert scope.evaluate("select => getComputedStyle(select).outlineStyle !== 'none'")
            if width <= 760:
                assert scope.bounding_box()["height"] >= 44
            scope.select_option("content")
            expect(page.locator("#content-search-hint")).to_be_visible()
            assert_commit(page, QUERY)
            expect(row).to_have_attribute("href", RESULT)
            expect(row.locator("mark")).to_have_text(QUERY)
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")

            row.focus()
            page.keyboard.press("Enter")
            section = page.locator("#reader #results")
            expect(section).to_be_focused()
            expect(section.locator(".source-locations a").first).to_have_attribute("href", re.compile(r"#page=6$"))
            page.go_back(wait_until="domcontentloaded")
            expect(row).to_be_focused()
            expect(search).to_have_value(QUERY)
            search.dispatch_event("input")
            expect(row).to_be_focused()
            assert parse_qs(urlsplit(page.url).query)["sort"] == ["year"]

            page.locator("#clear-search").click()
            expect(page.locator("#paired")).to_have_attribute("aria-pressed", "true")
            expect(scope).to_have_value("content")
            assert "q" not in parse_qs(urlsplit(page.url).query)
            search.fill("CONFIRMATION\u00a0  SEEKING")
            expect(row.locator("mark")).to_have_text("Confirmation Seeking")

            if width == 960:
                page.locator("#clear-search").click()
                expect(search).to_be_focused()
                session = page.context.new_cdp_session(page)
                draft = "3,303 次"
                prior = page.url
                session.send("Input.imeSetComposition", {"text": draft, "selectionStart": len(draft),
                                                        "selectionEnd": len(draft)})
                expect(search).to_have_value(draft)
                assert page.url == prior
                session.send("Input.insertText", {"text": QUERY})
                expect(search).to_have_value(QUERY)
                expect(row.locator("mark")).to_have_text(QUERY)
                assert parse_qs(urlsplit(page.url).query)["q"] == [QUERY]
                session.detach()


def personal(browser, scratch):
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    from scripts.create_library import create
    from starter.library import Library, put
    from test_library import card, example_pdf

    root = create(scratch / "personal")
    library = Library(root)
    library.add(example_pdf(), "Example.pdf", pid="example", mode="card", kind="method")
    library.prepare("example")
    draft = card()
    draft["sections"][0]["text"] += ' <em data-probe="literal">试验标记</em>'
    put(root / ".work/example/card.json", draft)
    library.finish("example")
    assets = {name: (root / "web" / name).read_bytes() for name in ASSETS if name != "data.json"}
    assets["data.json"] = json.dumps(library.index(), ensure_ascii=False).encode()
    with shelf(browser, assets, 320, "?search=content&status=short&q=试验标记") as page:
        row = page.locator(".paper-row")
        expect(row).to_contain_text('<em data-probe="literal">试验标记</em>')
        expect(row.locator("em, [data-probe]")).to_have_count(0)
        expect(row.locator("mark")).to_have_text("试验标记")
        assert_commit(page, "均为十次")
        assert parse_qs(urlsplit(page.url).query)["status"] == ["short"]
        expect(row).to_have_attribute("href", "#paper/example/claim-1")
        row.click()
        expect(page.locator("#reader .reader-section:focus .local-original")).to_have_attribute(
            "href", re.compile(r"papers/example/paper\.pdf#page=2$"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True, help="fresh output of scripts/kb.py build")
    parser.add_argument("--chrome", type=Path, required=True, help="existing local Chromium executable")
    args = parser.parse_args()
    assets = {name: (args.assets / name).read_bytes() for name in ASSETS}
    with TemporaryDirectory(prefix="reread-search-") as folder:
        os.environ.update(HOME=folder, CFFIXED_USER_HOME=folder, TMPDIR=folder)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=args.chrome.resolve(), timeout=8000, args=[
                "--disable-background-networking", "--disable-component-update", "--disable-sync", "--use-mock-keychain",
                "--host-resolver-rules=MAP * ~NOTFOUND", "--renderer-process-limit=1",
            ])
            try:
                demo(browser, assets)
                personal(browser, Path(folder))
                with shelf(browser, assets, 320, scripts=False) as page:
                    expect(page.locator("noscript p")).to_be_visible()
                    expect(page.locator("#search")).to_be_hidden()
                    expect(page.locator("#library-loading")).to_be_hidden()
            finally:
                browser.close()
    print("Offline browser regression: demo (320/480/960), personal library, and no-script paths passed.")


if __name__ == "__main__":
    main()
