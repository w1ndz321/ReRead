import base64
import hashlib
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from offline_fixture import DIGEST, PAPER, PNG, ROOT, blank_pdf, fixture, write_json

sys.path.insert(0, str(ROOT))
from scripts import export_offline as offline


class EntryParser(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.tags = []
        self.scripts = []
        self.styles = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        if not self.tags or not data.strip():
            return
        tag, attrs = self.tags[-1]
        if tag == "script":
            self.scripts.append((attrs, data))
        if tag == "style" and not self.styles:
            self.styles.append(data)

    @property
    def pack(self):
        return json.loads(next(text for attrs, text in self.scripts if attrs.get("id") == "offline-data"))


class OfflineExportTests(unittest.TestCase):
    def setUp(self):
        self.scratch = TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        self.root = Path(self.scratch.name).resolve()
        self.dist = self.root / "阅读 dist #"
        self.data = fixture(self.dist)
        self.entry = self.dist / "offline.html"

    def export(self, *args):
        offline.export(self.dist, *args)
        return EntryParser(self.entry.read_text(encoding="utf-8"))

    def save_data(self):
        write_json(self.dist / "data.json", self.data)

    def test_only_new_read_only_entry_reuses_built_code_and_keeps_licenses(self):
        files = {path: path.read_bytes() for path in self.dist.rglob("*") if path.is_file()}
        result = offline.export(self.dist)
        self.assertEqual(result, (2, 0, 1, 3, 1, 0))
        self.assertEqual(set(self.dist.rglob("*")) - {self.entry} - set(files),
                         {path for path in self.dist.rglob("*") if path.is_dir()})
        self.assertEqual(files, {path: path.read_bytes() for path in files})
        self.assertEqual(self.entry.stat().st_mode & 0o777, 0o600)
        payload = self.entry.read_text(encoding="utf-8")
        self.assertIn((ROOT / "LICENSE").read_text(encoding="utf-8"), payload)
        self.assertNotIn("%PDF-1.4", payload)
        parsed = EntryParser(payload)
        active = next(text for attrs, text in parsed.scripts if not attrs)
        app = (ROOT / "web/app.js").read_text(encoding="utf-8")
        for start, end in (("function titleSearchTerms", "function translationLabel"),
                           ("function renderList", "const mathSymbols"),
                           ("function focusReaderPart", "function showRoute")):
            self.assertIn(app[app.index(start):app.index(end)], active)
        self.assertIn("ReReadExcerpts", active)
        self.assertIn(".excerpt-dialog", parsed.styles[0])
        self.assertNotIn("fetch(", active)
        self.assertNotIn("import(", active)
        self.assertNotIn("XMLHttpRequest", active)
        self.assertNotIn("pdf.worker", active)

    def test_csp_matches_raw_runtime_and_data_cannot_close_script(self):
        parsed = self.export()
        self.assertEqual(len(parsed.scripts), 2)
        data, active = [value for _, value in parsed.scripts]
        self.assertNotIn("<", data)
        self.assertNotIn("script src", self.entry.read_text(encoding="utf-8"))
        self.assertIn("</ScRiPt>", parsed.pack["library"]["papers"][0]["sections"]["results"]["text"])
        self.assertFalse(any(attrs.get("src") or attrs.get("onerror") for _, attrs in parsed.tags))
        csp = next(attrs["content"] for tag, attrs in parsed.tags if attrs.get("http-equiv") == "Content-Security-Policy")
        for block in (active, parsed.styles[0]):
            digest = base64.b64encode(hashlib.sha256(block.encode()).digest()).decode("ascii")
            self.assertIn(f"'sha256-{digest}'", csp)
        for defense in ("default-src 'none'", "connect-src 'none'", "form-action 'none'", "script-src-attr 'none'"):
            self.assertIn(defense, csp)

    def test_reads_only_indexed_maps_and_never_serializes_internal_fields(self):
        self.data["draft"] = "unpublished-root-marker"
        self.data["papers"][0]["review"] = {"private": "unpublished-review-marker"}
        self.data["papers"][0]["source"]["path"] = "../private-source-marker.pdf"
        self.data["papers"][0]["evidence"][0]["quote"] = "unpublished-evidence-marker"
        self.save_data()
        (self.dist / "translations/orphan.json").write_text("unpublished-orphan-marker", encoding="utf-8")
        (self.dist / "attachments/orphan.pdf").write_bytes(b"%PDF-1.4\nunpublished-pdf-marker")
        parsed = self.export()
        html = self.entry.read_text(encoding="utf-8")
        self.assertNotRegex(html, r"unpublished-\w+-marker|private-source-marker|not-in-dist\.pdf|javascript:syntheticProbe")
        self.assertEqual(list(parsed.pack["docs"]), [PAPER])
        self.assertEqual(list(parsed.pack["images"].values()), ["data:image/png;base64," + base64.b64encode(PNG).decode()])
        self.assertNotIn("figures/", parsed.scripts[0][1])
        self.assertNotIn("/original", parsed.scripts[0][1])
        self.assertNotIn("/reference", parsed.scripts[0][1])

    def test_bad_links_filtered_before_file_access(self):
        asset = self.dist / f"figures/{PAPER}/test.svg"
        asset.write_text('<svg onload="window.syntheticProbe=1"/>', encoding="utf-8")
        mapped = self.dist / f"translations/{PAPER}.json"
        write_json(mapped, {"id": PAPER, "source_sha256": DIGEST, "pages": [{"page": 1, "label": "图", "markdown": "\n".join((
            "![网络图](//offline-probe.invalid/x.png)", "![越界](../other.png)",
            f"![编码越界](figures/{PAPER}/%2e%2e.png)", f"![SVG](figures/{PAPER}/test.svg)",
            f"![偷换](figures/{PAPER}/fake.png)", "![源文件](file:///outside.png)",
            "[运行](javascript:syntheticProbe)", "[注入](data:text/html,marker)",
            f"[下载](attachments/{PAPER}.pdf#page=2)",
        ))}]})
        (asset.parent / "fake.png").write_bytes(b"<html>synthetic marker</html>")
        self.data["papers"][1]["source"]["attachment"] = "../fixture-outside.pdf"
        self.save_data()
        parsed = self.export()
        self.assertFalse(parsed.pack["images"])
        self.assertEqual(parsed.pack["docs"][PAPER][0]["markdown"].splitlines(),
                         ["网络图", "越界", "编码越界", "SVG", "偷换", "源文件", "运行", "注入",
                          f"[下载](offline-pdf:attachments/{PAPER}.pdf#page=2)"])
        self.assertNotIn("fixture-outside.pdf", parsed.scripts[0][1])

    def test_symlink_in_dist_path_refused(self):
        alias = self.root / "alias"
        alias.symlink_to(self.dist, target_is_directory=True)
        with self.assertRaisesRegex(offline.ExportError, "符号链接"):
            offline.export(alias)
        self.assertFalse(self.entry.exists())

    def test_symlink_in_index_refused(self):
        index = self.dist / "data.json"
        other = self.root / "synthetic-index.json"
        index.rename(other)
        index.symlink_to(other)
        with self.assertRaises(offline.ExportError):
            self.export()
        self.assertFalse(self.entry.exists())

    def test_linked_directory_in_mapped_assets_refused(self):
        folder = self.dist / "translations"
        other = self.root / "synthetic-translations"
        folder.rename(other)
        folder.symlink_to(other, target_is_directory=True)
        with self.assertRaises(offline.ExportError):
            self.export()
        self.assertFalse(self.entry.exists())

    def test_symlink_in_referenced_image_refused(self):
        image = self.dist / f"figures/{PAPER}/sample.png"
        other = self.root / "other.png"
        image.rename(other)
        image.symlink_to(other)
        with self.assertRaises(offline.ExportError):
            self.export()
        self.assertFalse(self.entry.exists())

    def test_hardlink_and_nonregular_index_refused(self):
        index = self.dist / "data.json"
        os.link(index, self.root / "unrelated-index.json")
        with self.assertRaises(offline.ExportError):
            self.export()
        index.unlink()
        os.mkfifo(index)
        with self.assertRaises(offline.ExportError):
            self.export()
        self.assertFalse(self.entry.exists())

    def test_tampered_static_code_and_html_refused(self):
        for name in ("app.js", "index.html", "style.css", "library-ui.js", "locale.js"):
            with self.subTest(name=name):
                path = self.dist / name
                original = path.read_bytes()
                path.write_bytes(original + b"\nSYNTHETIC MARKER")
                with self.assertRaisesRegex(offline.ExportError, "版本"):
                    self.export()
                path.write_bytes(original)
        self.assertFalse(self.entry.exists())

    def test_missing_pdf_and_fake_pdf_fail_closed_without_losing_card(self):
        (self.dist / f"attachments/{PAPER}.pdf").unlink()
        (self.dist / f"editions/{PAPER}.pdf").write_bytes(b"<html>not a PDF</html>")
        parsed = self.export()
        self.assertNotIn("attachment", parsed.pack["library"]["papers"][0]["source"])
        self.assertNotIn("edition", parsed.pack["library"]["papers"][0])
        self.assertEqual(parsed.pack["pdfs"], [f"translations/{PAPER}.pdf"])
        self.assertTrue(parsed.pack["docs"][PAPER])
        raw = self.entry.read_text(encoding="utf-8")
        self.assertIn(f"<code>translations/{PAPER}.pdf</code>", raw)
        self.assertNotIn(f"attachments/{PAPER}.pdf", raw)
        self.assertNotIn(f"editions/{PAPER}.pdf", raw)

    def test_accepts_kb_hashed_asset_entry(self):
        index = (self.dist / "index.html").read_text(encoding="utf-8")
        for name in ("style.css", "locale.js", "app.js", "library-ui.js", "excerpts.js", "excerpts.css", "pdf-search.js"):
            digest = hashlib.sha256((ROOT / "web" / name).read_bytes()).hexdigest()[:12]
            index = index.replace(f'"{name}"', f'"{name}?v={digest}"')
        (self.dist / "index.html").write_text(index, encoding="utf-8")
        result = self.export()
        self.assertEqual(result.pack["library"]["papers"][0]["id"], PAPER)

    def test_snapshot_map_version_mismatch_refuses_export(self):
        write_json(self.dist / f"translations/{PAPER}.json", {"id": PAPER, "source_sha256": "wrong", "pages": []})
        with self.assertRaisesRegex(offline.ExportError, "不一致"):
            self.export()
        self.assertFalse(self.entry.exists())

    def test_missing_translation_mapping_is_not_reported_as_available(self):
        (self.dist / f"translations/{PAPER}.json").unlink()
        (self.dist / f"translations/{PAPER}.pdf").unlink()
        (self.dist / f"editions/{PAPER}.pdf").unlink()
        packed = self.export().pack
        self.assertNotIn("translation_scope", packed["library"]["papers"][0])
        self.assertFalse(packed["docs"])

    def test_no_overwrite_including_dangling_symlink(self):
        with self.subTest("ordinary"):
            self.entry.write_text("retain", encoding="utf-8")
            with self.assertRaisesRegex(offline.ExportError, "不覆盖"):
                self.export()
            self.assertEqual(self.entry.read_text(encoding="utf-8"), "retain")
        self.entry.unlink()
        with self.subTest("dangling"):
            outside = self.root / "never-create.html"
            self.entry.symlink_to(outside)
            with self.assertRaisesRegex(offline.ExportError, "不覆盖"):
                self.export()
            self.assertFalse(outside.exists())
            self.assertTrue(self.entry.is_symlink())

    def test_concurrent_output_creation_does_not_replace_file_or_leave_scratch(self):
        real_link = os.link

        def collision(src, dst, **kwargs):
            self.entry.write_text("other output", encoding="utf-8")
            return real_link(src, dst, **kwargs)

        with patch.object(offline.os, "link", collision), self.assertRaisesRegex(offline.ExportError, "不覆盖"):
            self.export()
        self.assertEqual(self.entry.read_text(encoding="utf-8"), "other output")
        self.assertFalse(list(self.dist.glob("offline-*.tmp")))

    def test_size_limit_and_unsafe_id_refused(self):
        with patch.object(offline, "MIB", 1024), self.assertRaisesRegex(offline.ExportError, "大小限制"):
            self.export()
        self.data["papers"][0]["id"] = "../escape"
        self.save_data()
        with self.assertRaisesRegex(offline.ExportError, "标识无效"):
            self.export()
        self.assertFalse(self.entry.exists())

    def test_explicit_language_and_no_script_links(self):
        parsed = self.export("en")
        self.assertIn(("html", {"lang": "en"}), parsed.tags)
        for path in parsed.pack["pdfs"]:
            self.assertIn(("a", {"href": path, "download": f"{PAPER}.pdf", "target": "_blank",
                                 "rel": "noopener noreferrer"}), parsed.tags)
        raw = self.entry.read_text(encoding="utf-8")
        self.assertRegex(raw, re.compile(r'<noscript>.*Only titles, summaries, and attached local PDFs', re.S))
        for language, behavior, missing in (
            ("en", "open it in a new tab, leaving this page open", "No local PDF is attached to this entry."),
            ("zh", "在新标签页打开，保留此页", "此条目未附本地 PDF。"),
        ):
            with self.subTest(language=language):
                fallback = offline.fallback(parsed.pack, language)
                self.assertIn(behavior, fallback)
                self.assertIn(missing, fallback)
                for path in parsed.pack["pdfs"]:
                    self.assertIn(f"<code>{path}</code>", fallback)
        self.assertNotIn('id="repo-link"', raw)

    @unittest.skipUnless(shutil.which("node"), "需要 Node 验证生成的离线脚本")
    def test_generated_reader_search_navigation_translation_and_no_storage(self):
        self.export("en")
        subprocess.run(["node", str(ROOT / "tests/offline_reader.cjs"), str(self.dist), "synthetic"], check=True)


if __name__ == "__main__":
    unittest.main()


class OfflineVerificationTests(unittest.TestCase):
    export = OfflineExportTests.export
    save_data = OfflineExportTests.save_data

    def setUp(self):
        OfflineExportTests.setUp(self)
        self.paper = self.data["papers"][0]
        self.original = self.dist / f"attachments/{PAPER}.pdf"
        self.mapping = self.dist / f"translations/{PAPER}.json"
        self.document = json.loads(self.mapping.read_text(encoding="utf-8"))
        self.original_bytes = self.original.read_bytes()
        self.digest = hashlib.sha256(self.original_bytes).hexdigest()
        self.paper["source"]["sha256"] = self.digest
        self.document["source_sha256"] = self.digest
        self.save_data()
        write_json(self.mapping, self.document)

    def test_matching_original_and_independent_derivative_pdfs(self):
        for folder, box in (("translations", b"0 0 81 72"), ("editions", b"0 0 90 72")):
            other_bytes = self.original_bytes.replace(b"0 0 72 72", box)
            self.assertNotEqual(hashlib.sha256(other_bytes).hexdigest(), self.digest)
            (self.dist / f"{folder}/{PAPER}.pdf").write_bytes(other_bytes)
        verify = offline.Dist.original_pdf_matches
        with patch.object(offline.Dist, "original_pdf_matches", autospec=True, side_effect=verify) as checked:
            self.assertEqual(offline.export(self.dist), (2, 0, 1, 3, 1, 0))
        checked.assert_called_once()
        self.assertEqual(checked.call_args.args[1:], (f"attachments/{PAPER}.pdf", self.digest))
        parsed = EntryParser(self.entry.read_text(encoding="utf-8"))
        self.assertEqual(parsed.pack["library"]["papers"][0]["source"]["attachment"], f"attachments/{PAPER}.pdf")
        self.assertEqual(parsed.pack["pdfs"], [f"{folder}/{PAPER}.pdf" for folder in ("attachments", "editions", "translations")])
        self.assertTrue(parsed.pack["docs"][PAPER])

    def test_same_header_same_size_substitution_omits_all_original_links(self):
        changed = self.original_bytes.replace(b"0 0 72 72", b"0 0 36 72")
        self.assertEqual(changed[:8], self.original_bytes[:8])
        self.assertEqual(len(changed), len(self.original_bytes))
        self.assertNotEqual(hashlib.sha256(changed).hexdigest(), self.digest)
        self.original.write_bytes(changed)
        for folder, box in (("editions", b"0 0 80 72"), ("translations", b"0 0 96 72")):
            derivative = blank_pdf().replace(b"0 0 72 72", box)
            self.assertNotIn(hashlib.sha256(derivative).hexdigest(), (self.digest, hashlib.sha256(changed).hexdigest()))
            (self.dist / f"{folder}/{PAPER}.pdf").write_bytes(derivative)
        self.document["pages"][0]["markdown"] += f"\n\n[原文锚点](attachments/{PAPER}.pdf#page=1)"
        write_json(self.mapping, self.document)

        self.assertEqual(offline.export(self.dist, "en"), (2, 0, 1, 2, 1, 1))
        raw = self.entry.read_text(encoding="utf-8")
        packed = EntryParser(raw).pack
        paper = packed["library"]["papers"][0]
        self.assertNotIn("attachment", paper["source"])
        self.assertTrue(paper["source"]["attachment_unavailable"])
        self.assertEqual(paper["source"]["sha256"], self.digest)
        self.assertIn("已核验原文", paper["sections"]["results"]["text"])
        self.assertIn("原文锚点", packed["docs"][PAPER][0]["markdown"])
        self.assertEqual(packed["pdfs"], [f"editions/{PAPER}.pdf", f"translations/{PAPER}.pdf"])
        self.assertNotIn(f"attachments/{PAPER}.pdf", raw)
        for language, warning in (("en", "missing or failed verification"), ("zh", "缺失或未通过校验")):
            with self.subTest(language=language):
                self.assertIn(warning, offline.fallback(packed, language))
                self.assertIn(warning, raw.split("</noscript>", 1)[1])

    def test_missing_and_malformed_original_digest_never_link(self):
        for digest in (None, "invalid SHA-256", "f" * 63, [self.digest]):
            with self.subTest(digest=digest):
                source = self.paper["source"]
                source.pop("sha256", None)
                if digest is not None:
                    source["sha256"] = digest
                self.save_data()
                with self.assertRaisesRegex(offline.ExportError, "译文.*原文版本不一致"):
                    self.export()
                self.assertFalse(self.entry.exists())
        self.paper.pop("has_fulltext_zh")
        self.paper.pop("translation_scope")
        self.save_data()
        packed = self.export().pack
        self.assertTrue(packed["library"]["papers"][0]["source"]["attachment_unavailable"])
        self.assertNotIn(f"attachments/{PAPER}.pdf", packed["pdfs"])
        self.assertFalse(packed["docs"])

    def test_verified_original_refuses_symlink_hardlink_and_fifo(self):
        other = self.root / "original.pdf"
        self.original.rename(other)
        for mode in ("symlink", "hardlink", "fifo"):
            with self.subTest(mode=mode):
                if mode == "symlink":
                    self.original.symlink_to(other)
                elif mode == "hardlink":
                    os.link(other, self.original)
                else:
                    os.mkfifo(self.original)
                with self.assertRaisesRegex(offline.ExportError, "安全读取|不能是链接"):
                    self.export()
                self.assertFalse(self.entry.exists())
                self.assertFalse(list(self.dist.glob("offline-*.tmp")))
                self.original.unlink()
        self.assertEqual(other.read_bytes(), self.original_bytes)

    def test_pdf_hashing_uses_multiple_bounded_reads_and_leaves_pack_budget(self):
        with offline.open_directory(None, self.dist.parts[1:]) as descriptor, patch.object(offline, "MIB", 23):
            dist = offline.Dist(descriptor)
            original_open = dist.open_file
            reads = []

            @offline.contextmanager
            def tracked_open(name):
                with original_open(name) as (stream, info):
                    read = stream.read

                    def tracked_read(size):
                        reads.append(size)
                        return read(size)

                    with patch.object(stream, "read", tracked_read):
                        yield stream, info

            with patch.object(dist, "open_file", tracked_open):
                self.assertTrue(dist.original_pdf_matches(f"attachments/{PAPER}.pdf", self.digest))
            self.assertGreater(len(reads), 3)
            self.assertEqual(max(reads), 23)
            self.assertEqual(dist.remaining, 32 * 23)

    def test_interruption_before_publication_does_not_leave_output(self):
        for target, method in ((offline.Dist, "original_pdf_matches"), (offline.os, "link")):
            with self.subTest(method=method), patch.object(target, method, side_effect=KeyboardInterrupt):
                with self.assertRaises(KeyboardInterrupt):
                    self.export()
                self.assertFalse(self.entry.exists())
                self.assertFalse(list(self.dist.glob("offline-*.tmp")))
                self.assertEqual(self.original.read_bytes(), self.original_bytes)

    def test_fallback_uses_current_english_card_and_primary_title(self):
        self.paper["one_liner_en"] = "Flat English compatibility summary"
        self.paper["translations"] = {"en": {
            "source_sha256": self.digest, "one_liner": "Reviewed English <summary>",
            "sections": {"results": "English results."}, "locators": {"p2": "English locator"}, "related": {},
        }}
        self.data["reading_lists"]["references"][0]["one_liner_en"] = "Standalone English reference summary"
        self.save_data()
        parsed = self.export("en")

        def no_script(html):
            return html.split("<noscript>", 1)[1].split("</noscript>", 1)[0]

        english = no_script(self.entry.read_text(encoding="utf-8"))
        self.assertIn("Offline Synthetic Example<p>Reviewed English &lt;summary&gt;</p>", english)
        self.assertNotIn("离线合成样例", english)
        self.assertNotIn("Flat English compatibility summary", english)
        self.assertIn("Standalone English reference summary", english)
        self.assertIn("对照内容", english)
        chinese = no_script(offline.fallback(parsed.pack, "zh"))
        self.assertIn("离线合成样例<p>离线验收专用合成卡片。</p>", chinese)
        self.assertNotIn("Reviewed English", chinese)

        self.entry.unlink()
        self.paper["translations"]["en"]["source_sha256"] = hashlib.sha256(b"previous synthetic edition").hexdigest()
        self.save_data()
        packed = self.export("en").pack
        self.assertNotIn("translations", packed["library"]["papers"][0])
        english = no_script(self.entry.read_text(encoding="utf-8"))
        self.assertIn("Offline Synthetic Example<p>Flat English compatibility summary</p>", english)
        self.assertNotIn("Reviewed English", english)

    def test_keeps_only_well_formed_excerpt_revisions(self):
        revision = hashlib.sha256(b"synthetic public card revision").hexdigest()
        self.paper["excerpt_revision"] = revision
        self.data["papers"][1]["excerpt_revision"] = "not-a-revision-marker"
        self.save_data()
        parsed = self.export()
        self.assertEqual(parsed.pack["library"]["papers"][0]["excerpt_revision"], revision)
        self.assertNotIn("excerpt_revision", parsed.pack["library"]["papers"][1])
        self.assertNotIn("not-a-revision-marker", parsed.scripts[0][1])
        self.assertIn("excerptBoard?.attach", parsed.scripts[1][1])

    def test_public_fixture_declares_its_two_page_blank_pdf_digest(self):
        fixture_bytes = blank_pdf()
        self.assertTrue(fixture_bytes.startswith(b"%PDF-1.4\n"))
        self.assertIn(b"/Kids [3 0 R 4 0 R] /Count 2", fixture_bytes)
        xref = int(re.search(rb"startxref\n(\d+)\n%%EOF", fixture_bytes)[1])
        self.assertEqual(fixture_bytes[xref:xref + 4], b"xref")
        self.assertEqual(DIGEST, hashlib.sha256(fixture_bytes).hexdigest())
        fresh = self.root / "untouched-fixture"
        data = fixture(fresh)
        self.assertEqual((fresh / f"attachments/{PAPER}.pdf").read_bytes(), fixture_bytes)
        self.assertEqual(data["papers"][0]["source"]["sha256"], DIGEST)
        document = json.loads((fresh / f"translations/{PAPER}.json").read_text(encoding="utf-8"))
        self.assertEqual(document["source_sha256"], DIGEST)

    @unittest.skipUnless(shutil.which("node"), "需要 Node 验证旧书签、链接与摘录交互")
    def test_pdf_links_legacy_bookmarks_and_card_excerpt_controls(self):
        original = f"attachments/{PAPER}.pdf"
        rejected = {
            "空片段": original + "#", "零页": original + "#page=0", "前导零": original + "#page=02",
            "超长数字": original + "#page=1000000", "附加命令": original + "#page=2&zoom=50",
            "转义片段": original + "#page=%32", "双片段": original + "#page=2#page=1",
            "自定义片段": original + "#nameddest=results", "未列附件": "attachments/unlisted.pdf#page=2",
        }
        self.paper["sections"]["results"]["text"] += "\n\n" + "\n\n".join(
            f"[{label}]({target})" for label, target in rejected.items())
        self.paper["excerpt_revision"] = hashlib.sha256(b"synthetic public card with excerpts").hexdigest()
        one_page_pdf = blank_pdf().replace(b"3 0 R 4 0 R", b"3 0 R      ").replace(b"/Count 2", b"/Count 1")
        self.paper["edition"]["pages"] = [2]
        (self.dist / f"editions/{PAPER}.pdf").write_bytes(one_page_pdf)

        for paper_id in ("offline-bare", "offline-pdf-only"):
            extra = dict(self.paper, id=paper_id, title=paper_id,
                         source={"format": "pdf", "page_count": 2, "sha256": self.digest})
            if paper_id == "offline-bare":
                extra.pop("edition")
                extra["translation_pdf"] = f"translations/{paper_id}.pdf"
                (self.dist / extra["translation_pdf"]).write_bytes(blank_pdf())
                pages = self.document["pages"]
            else:
                extra.pop("translation_pdf")
                extra["edition"] = {"pages": [2], "url": f"editions/{paper_id}.pdf"}
                (self.dist / extra["edition"]["url"]).write_bytes(one_page_pdf)
                pages = self.document["pages"][:1]
            write_json(self.dist / f"translations/{paper_id}.json", dict(self.document, id=paper_id, pages=pages))
            self.data["papers"].append(extra)
        self.save_data()

        parsed = self.export("en")
        rich = parsed.pack["library"]["papers"][0]["sections"]["results"]["text"]
        self.assertIn(f"[已核验原文](offline-pdf:{original}#page=2)", rich)
        for label, target in rejected.items():
            with self.subTest(label=label):
                self.assertIn(label, rich)
                self.assertNotIn(f"[{label}]", rich)
                self.assertNotIn(f"offline-pdf:{target})", rich)
        subprocess.run(["node", str(ROOT / "tests/offline_reader.cjs"), str(self.dist), "compatibility"], check=True)

    @unittest.skipUnless(shutil.which("node"), "需要 Node 验证生成的离线脚本")
    def test_verified_fixture_full_node_reader_regression(self):
        self.export("en")
        subprocess.run(["node", str(ROOT / "tests/offline_reader.cjs"), str(self.dist), "synthetic"], check=True)
