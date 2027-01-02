import base64
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZIP_STORED, ZipFile
import zlib

from offline_fixture import DIGEST, PAPER, PNG, ROOT, fixture, png_chunk, write_json
from test_export_offline import EntryParser

sys.path.insert(0, str(ROOT))
from scripts import export_offline as offline
from scripts import export_selection as selection


BRIEF = "z-selected-brief"
OTHER = "unselected-sentinel"
REFERENCE = "unread-sentinel"


class SelectionExportTests(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory(dir=Path.cwd(), prefix="selection-test.")
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name).resolve()
        self.dist = self.root / "合成 dist #"
        self.output = self.root / "读书会.zip"
        self.data = fixture(self.dist)
        self.paper, self.other = self.data["papers"]
        self.other.update(id=OTHER, title="Unselected Title Sentinel", authors=["Unselected Author Sentinel"])
        self.other["sections"] = {"results": {"text": "Unselected Body Sentinel"}}
        self.data["reading_lists"]["references"][0].update(id=REFERENCE, title="Unselected Reference Sentinel")
        self.data["config"].update(name="Unselected Config Sentinel", topics={OTHER: "Unselected Topic Sentinel"},
                                   topic_guides={OTHER: {"reading_order": [{"id": OTHER, "label": "Unselected Guide Sentinel"}]}})
        self.data["sections"]["results"] = "Unselected Section Label Sentinel"
        self.paper.update(topics=[OTHER], tags=[OTHER], aliases=[OTHER], note="Unselected Note Sentinel",
                          excerpt_revision=DIGEST, related=[{"id": OTHER, "reason": "Unselected Relation Sentinel"}])
        self.paper["sections"]["results"]["text"] += f"\n\n[Unselected Route Sentinel](#paper/{OTHER})"
        self.paper["sections"]["results"]["private"] = "Unselected Annotation Sentinel"
        self.paper["evidence"][0]["quote"] = "Unselected Evidence Quote Sentinel"
        self.paper["translations"] = {"en": {"source_sha256": DIGEST, "one_liner": "Selected English summary",
            "sections": {"results": "Selected English card body"}, "locators": {"p2": "Selected English locator",
                         OTHER: "Unselected Locator Sentinel"}, "related": {OTHER: "Unselected English Relation Sentinel"}}}
        self.brief = {"id": BRIEF, "title": "Selected Brief", "authors": ["Selected Brief Author"], "year": 2027,
                      "paper_type": "method", "added_at": "2027-01-02", "one_liner": "短卡简介",
                      "one_liner_en": "Selected brief summary", "context": "短卡正文要点", "context_en": "Selected brief body",
                      "source_pages": [1], "source": {"format": "text", "page_count": 1, "sha256": DIGEST}}
        self.data["briefs"] = [self.brief]
        self.data["annotations"] = {OTHER: "Unselected Global Annotation Sentinel"}
        (self.dist / "unrelated.bin").write_text("Unselected Loose File Sentinel", encoding="utf-8")
        self.write_index()

    def write_index(self):
        write_json(self.dist / "data.json", self.data)

    def export(self, *ids, language="zh", output=None):
        return selection.export(self.dist, output or self.output, ids, language)

    def read(self, path=None):
        with ZipFile(path or self.output) as archive:
            self.assertEqual(archive.namelist(), ["offline.html", "manifest.json"])
            self.assertIsNone(archive.testzip())
            for member in archive.infolist():
                self.assertTrue(stat.S_ISREG(member.external_attr >> 16))
                self.assertEqual(member.date_time, (1980, 1, 1, 0, 0, 0))
                self.assertEqual(member.compress_type, ZIP_STORED)
                self.assertEqual(member.extra, b"")
            html = archive.read("offline.html")
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
        self.assertEqual(manifest["entry"], {"path": "offline.html", "bytes": len(html),
                                             "sha256": hashlib.sha256(html).hexdigest()})
        return html.decode("utf-8"), manifest

    def test_selection_is_projected_and_reads_only_expected_dist_files(self):
        expected = {"data.json", *offline.RUNTIME, f"translations/{PAPER}.json", f"figures/{PAPER}/sample.png"}
        read = offline.Dist.open_file
        opened = []

        def guarded(dist, name):
            self.assertIn(name, expected)
            opened.append(name)
            return read(dist, name)

        with patch.object(offline.Dist, "open_file", guarded):
            actual = self.export(BRIEF, PAPER, language="en")
        self.assertCountEqual(opened, expected)
        self.assertFalse((self.dist / "offline.html").exists())
        html, manifest = self.read()
        self.assertEqual(actual, manifest)
        self.assertEqual(manifest["cards"], [{"id": PAPER, "kind": "paper", "translation_pages": 2},
                                             {"id": BRIEF, "kind": "brief", "translation_pages": 0}])
        self.assertEqual(manifest["pdfs"], 0)
        self.assertEqual(manifest["embedded_images"], 1)
        self.assertEqual(manifest["unavailable_images"], 0)
        parser = EntryParser(html)
        pack = parser.pack
        self.assertEqual(pack["pdfs"], [])
        self.assertEqual(set(pack["docs"]), {PAPER})
        self.assertEqual(pack["library"]["reading_lists"], {"lists": {}, "references": []})
        self.assertEqual(pack["library"]["config"]["topics"], {})
        self.assertEqual(pack["library"]["papers"][0]["related"], [])
        self.assertEqual(pack["library"]["papers"][0]["translations"]["en"]["related"], {})
        self.assertEqual(pack["library"]["briefs"][0]["context"], "短卡正文要点")
        self.assertEqual(pack["images"], {"0": "data:image/png;base64," + base64.b64encode(PNG).decode("ascii")})
        self.assertIn("译文二", pack["docs"][PAPER][1]["markdown"])
        self.assertIn("Selected English card body", html)
        self.assertNotIn("Unselected", html)
        for absent in (OTHER, REFERENCE, "offline-unread", "offline-other", "excerpt_revision", "window.localStorage",
                       "excerpts.css", "offline-probe.invalid/original", f"attachments/{PAPER}.pdf"):
            self.assertFalse(absent in html, f"意外保留内容：{absent}")
        self.assertFalse(any(tag == "script" and "src" in attrs for tag, attrs in parser.tags))
        self.assertFalse(any(tag == "link" and not attrs.get("href", "").startswith("data:") for tag, attrs in parser.tags))
        self.assertFalse(any(tag == "img" for tag, _attrs in parser.tags))
        self.assertIn("connect-src 'none'", html)

    def test_reproducible_across_paths_order_and_unrelated_changes(self):
        self.export(PAPER, BRIEF)
        other_dist = self.root / "迁移 dist"
        shutil.copytree(self.dist, other_dist)
        self.other["title"] = "Changed unrelated title"
        self.data["papers"].reverse()
        self.data["config"]["name"] = "Changed unrelated config"
        write_json(other_dist / "data.json", self.data)
        another = self.root / "另一选读包.zip"
        selection.export(other_dist, another, (BRIEF, PAPER))
        self.assertEqual(self.output.read_bytes(), another.read_bytes())

    def test_cached_index_runtime_matches_but_mismatched_runtime_fails(self):
        index_path = self.dist / "index.html"
        text = index_path.read_text(encoding="utf-8")
        for asset in offline.INDEX_ASSETS:
            revision = hashlib.sha256((self.dist / asset).read_bytes()).hexdigest()[:12]
            text = text.replace(f'"{asset}"', f'"{asset}?v={revision}"')
        index_path.write_text(text, encoding="utf-8")
        self.export(PAPER)
        (self.dist / "app.js").write_text("invalid runtime fixture", encoding="utf-8")
        with self.assertRaisesRegex(offline.ExportError, "版本不一致"):
            self.export(PAPER, output=self.root / "rejected.zip")
        self.assertFalse((self.root / "rejected.zip").exists())

    def test_selects_brief_without_optional_short_card_and_no_pdf_only_mapping(self):
        self.brief.update(translation_scope="body", translation_pdf=f"translations/{BRIEF}.pdf")
        self.write_index()
        write_json(self.dist / f"translations/{BRIEF}.json", {"id": BRIEF, "source_sha256": DIGEST,
                   "pdf_sha256": DIGEST, "pages": [{"page": 1, "label": "PDF 专用映射", "source_range": [1, 1]}]})
        actual = self.export(BRIEF)
        html, manifest = self.read()
        self.assertEqual(actual, manifest)
        self.assertEqual(manifest["cards"], [{"id": BRIEF, "kind": "brief", "translation_pages": 0}])
        pack = EntryParser(html).pack
        self.assertEqual(pack["library"]["briefs"][0]["context"], "短卡正文要点")
        self.assertEqual(pack["docs"], {})
        self.assertNotIn("translation_scope", pack["library"]["briefs"][0])
        self.assertNotIn(PAPER, html)

    def test_invalid_unknown_duplicate_and_unread_ids(self):
        cases = [(("missing",), "未知"), ((REFERENCE,), "未知"), ((), "有效"), ((PAPER, PAPER), "重复"),
                 (("../escape",), "有效"), (("../escape/",), "有效"), (("a%2fb",), "有效"),
                 (("a\\b",), "有效"), (("a--b",), "有效"), (("读书会",), "有效"), (("x" * 106,), "有效")]
        for ids, reason in cases:
            with self.subTest(ids=ids), self.assertRaisesRegex(offline.ExportError, reason):
                self.export(*ids)
        self.assertFalse(self.output.exists())

    def test_invalid_or_duplicate_index_id_and_duplicate_json_key(self):
        for value, reason in ((PAPER, "重复卡片 ID"), ("../bad", "无效卡片 ID")):
            self.brief["id"] = value
            self.write_index()
            with self.subTest(value=value), self.assertRaisesRegex(offline.ExportError, reason):
                self.export(PAPER)
        (self.dist / "data.json").write_text('{"papers": [], "papers": []}', encoding="utf-8")
        with self.assertRaisesRegex(offline.ExportError, "重复 JSON 字段"):
            self.export(PAPER)
        self.assertFalse(self.output.exists())

    def test_malformed_selected_fields_and_personal_index_are_rejected(self):
        original = deepcopy(self.paper)
        for mutate in (lambda row: row.update(title={"unexpected": "data"}),
                       lambda row: row["sections"]["results"].update(evidence=[OTHER]),
                       lambda row: row["card"]["sections"][0].update(page=True)):
            self.paper.clear()
            self.paper.update(deepcopy(original))
            mutate(self.paper)
            self.write_index()
            with self.assertRaises(offline.ExportError):
                self.export(PAPER)
        self.data["config"]["personal"] = True
        self.write_index()
        with self.assertRaisesRegex(offline.ExportError, "公开静态"):
            self.export(BRIEF)
        self.assertFalse(self.output.exists())

    def test_bad_translation_id_digest_or_pages_never_publish(self):
        path = self.dist / f"translations/{PAPER}.json"
        original = json.loads(path.read_text(encoding="utf-8"))
        for change in (lambda doc: doc.update(id=OTHER), lambda doc: doc.update(source_sha256="0" * 64),
                       lambda doc: doc["pages"][0].update(markdown={"no": "object"}),
                       lambda doc: doc["pages"][0].update(source_range=[1, 100]),
                       lambda doc: doc["pages"][1].update(page=1), lambda doc: doc.update(pages=[])):
            doc = deepcopy(original)
            change(doc)
            write_json(path, doc)
            with self.assertRaises(offline.ExportError):
                self.export(PAPER)
            self.assertFalse(self.output.exists())
        path.unlink()
        with self.assertRaisesRegex(offline.ExportError, "缺少必需"):
            self.export(PAPER)

    def write_mapping(self, numbers, *, text_rows=(), pdf=True):
        self.paper["source"]["page_count"] = max(numbers)
        self.write_index()
        pages = [{"page": number, "label": f"合成页 {index}", "source_range": [number, number]}
                 for index, number in enumerate(numbers)]
        for index in text_rows:
            pages[index]["markdown"] = f"保留文本 {index}"
        doc = {"id": PAPER, "source_sha256": DIGEST, "pages": pages}
        if pdf:
            doc["pdf_sha256"] = DIGEST
        write_json(self.dist / f"translations/{PAPER}.json", doc)

    def test_pdf_only_mapping_rejects_descending_anchor(self):
        self.write_mapping([1, 3, 2, 4])
        with self.assertRaisesRegex(offline.ExportError, "顺序"):
            self.export(PAPER)
        self.assertFalse(self.output.exists())

    def test_mixed_mapping_validates_order_across_both_directions(self):
        for text_rows in ((0, 1, 3), (0, 2, 3)):
            with self.subTest(text_rows=text_rows):
                self.write_mapping([1, 3, 2, 4], text_rows=text_rows)
                output = self.root / f"mixed-order-{text_rows[1]}.zip"
                with self.assertRaisesRegex(offline.ExportError, "顺序"):
                    self.export(PAPER, output=output)
                self.assertFalse(output.exists())

    def test_mixed_mapping_rejects_duplicate_text_anchor(self):
        for text_rows in ((0,), (1,), (2,)):
            with self.subTest(text_rows=text_rows):
                self.write_mapping([1, 1, 1, 2], text_rows=text_rows)
                output = self.root / f"mixed-duplicate-{text_rows[0]}.zip"
                with self.assertRaisesRegex(offline.ExportError, "重复"):
                    self.export(PAPER, output=output)
                self.assertFalse(output.exists())

    def test_pdf_only_entry_still_requires_valid_pdf_digest(self):
        self.write_mapping([1, 2], text_rows=(0,), pdf=False)
        with self.assertRaisesRegex(offline.ExportError, "缺少文本"):
            self.export(PAPER)
        self.assertFalse(self.output.exists())

    def test_ordered_pdf_only_mapping_allows_multiple_sheets_per_source_page(self):
        self.write_mapping([1, 1, 2, 3])
        self.export(PAPER)
        html, manifest = self.read()
        self.assertEqual(EntryParser(html).pack["docs"], {})
        self.assertEqual(manifest["cards"][0]["translation_pages"], 0)
        self.assertNotIn("合成页", html)

    def test_ordered_mixed_mapping_exports_only_text_and_keeps_gaps(self):
        self.write_mapping([1, 2, 2, 4, 5], text_rows=(0, 3))
        self.export(PAPER)
        html, manifest = self.read()
        docs = EntryParser(html).pack["docs"][PAPER]
        self.assertEqual([(page["page"], page["markdown"]) for page in docs], [(1, "保留文本 0"), (4, "保留文本 3")])
        self.assertEqual(manifest["cards"][0]["translation_pages"], 2)
        self.assertNotIn("合成页 1", html)

    def assert_exported_markdown(self, source, expected, *, absent=()):
        self.paper["sections"]["results"]["text"] = source
        self.write_index()
        self.export(PAPER)
        html, manifest = self.read()
        actual = EntryParser(html).pack["library"]["papers"][0]["sections"]["results"]["text"]
        self.assertEqual(actual, expected)
        for marker in absent:
            self.assertNotIn(marker, html)
        return manifest

    def test_markdown_balanced_and_adjacent_links_keep_chinese_labels(self):
        self.assert_exported_markdown(
            "前文[label](https://example.invalid/a(b)c)[中文](deep(a(b)c)d)[简单](plain-target)尾文",
            "前文label中文简单尾文", absent=("https://example.invalid/a(b)c", "deep(a(b)c)d", "plain-target"))

    def test_markdown_targets_with_padding_spaces_and_three_title_delimiters(self):
        self.assert_exported_markdown(
            '[双引号](  target(a) "标题含 ) 字符"  )[单引号](target \'单引号标题 (甲)\')'
            '[括号](target (括号标题 (乙)))[空格](<path with space (丙)> "角括号标题")[旧空格](legacy bare path)',
            "双引号单引号括号空格旧空格", absent=("标题含", "单引号标题", "括号标题", "角括号标题", "legacy bare path"))

    def test_markdown_backslash_escapes_do_not_close_delimiters_early(self):
        self.assert_exported_markdown(
            r'前[标\[签\]](path\(part\)\) "含\"号的标题")[角](<path\>part>)后',
            "前标[签]角后", absent=(r"path\(part", "号的标题", r"path\>part"))

    def test_markdown_cross_card_reference_is_removed_from_translation(self):
        path = self.dist / f"translations/{PAPER}.json"
        doc = json.loads(path.read_text(encoding="utf-8"))
        doc["pages"][1]["markdown"] = (
            f'译文前[跨卡标签](  <#paper/{OTHER}/part(foo)> "跳转标题")[图](path(part))译文后')
        write_json(path, doc)
        self.export(PAPER)
        html, _manifest = self.read()
        self.assertEqual(EntryParser(html).pack["docs"][PAPER][1]["markdown"], "译文前图译文后")
        for marker in (OTHER, "跨卡标签", "跳转标题", "path(part)"):
            self.assertNotIn(marker, html)

    def test_markdown_images_keep_allowlist_with_titles_and_parentheses(self):
        (self.dist / f"figures/{PAPER}/sample(part).png").write_bytes(PNG)
        manifest = self.assert_exported_markdown(
            f'前![合法图](  <figures/{PAPER}/sample.png> "合法标题 (甲)")'
            f'![禁止图](figures/{PAPER}/sample(part).png)'
            rf'![转义禁止图](figures/{PAPER}/sample\(part\).png)后',
            "前![合法图](offline-image:0)后", absent=("合法标题", "禁止图", "sample(part).png", r"sample\(part\).png"))
        self.assertEqual(manifest["embedded_images"], 1)
        self.assertEqual(manifest["unavailable_images"], 0)

    def test_malformed_markdown_keeps_prose_and_resumes_at_next_construct(self):
        self.assert_exported_markdown(
            f'前[未闭合](孤立( 仍在此![合成图](figures/{PAPER}/sample.png)后\n'
            '[坏标题](坏的 "未闭合\n独立段落[正常](normal(nested))末\n'
            r'\[字面标签](字面括号)',
            '前[未闭合](孤立( 仍在此![合成图](offline-image:0)后\n'
            '[坏标题](坏的 "未闭合\n独立段落正常末\n'
            r'\[字面标签](字面括号)', absent=("normal(nested)",))

    def test_markdown_is_sanitized_in_english_and_short_card_sections(self):
        self.paper["translations"]["en"]["sections"]["results"] = 'Before [English](english(a) "Optional title") after'
        self.paper["card"]["sections"][0]["text"] = f'短卡[合成链接](short(b))![合成图](figures/{PAPER}/sample.png)'
        self.write_index()
        self.export(PAPER, language="en")
        html, _manifest = self.read()
        card = EntryParser(html).pack["library"]["papers"][0]
        self.assertEqual(card["translations"]["en"]["sections"]["results"], "Before English after")
        self.assertEqual(card["card"]["sections"][0]["text"], "短卡合成链接![合成图](offline-image:0)")
        for marker in ("english(a)", "short(b)", "Optional title"):
            self.assertNotIn(marker, html)

    def test_backslash_parity_and_escaped_brackets_in_image_label(self):
        self.assert_exported_markdown(
            r'前\\[偶数转义](paired(a))[右括号](path\\)'
            rf'![图\[甲\]](figures/{PAPER}/sample.png "图题")后',
            r'前\\偶数转义右括号![图［甲］](offline-image:0)后', absent=("paired(a)", "图题"))

    def test_long_malformed_and_deeply_balanced_markdown_preserve_prose(self):
        malformed = "[断](" * 30_000 + "(" * 15_000 + "a" * 80_000 + ")@末"
        balanced = "(" * 20_000 + "合成路径" + ")" * 20_000
        self.assert_exported_markdown(
            f"{malformed}\n前[可读]({balanced})尾", f"{malformed}\n前可读尾", absent=("合成路径",))

    def test_oversized_markdown_is_rejected_without_publishing(self):
        self.paper["sections"]["results"]["text"] = "a" * (256 * 1024 + 1)
        self.write_index()
        with self.assertRaisesRegex(offline.ExportError, "256 Ki"):
            self.export(PAPER)
        self.assertFalse(self.output.exists())

    def test_strict_scope_for_links_and_same_filenames_for_distinct_cards(self):
        self.brief.update(translation_scope="body")
        (self.dist / f"figures/{BRIEF}").mkdir()
        other_image = PNG[:33] + png_chunk(b"IDAT", zlib.compress(b"\x00\x99\x22\x44")) + PNG[-12:]
        (self.dist / f"figures/{BRIEF}/sample.png").write_bytes(other_image)
        write_json(self.dist / f"translations/{BRIEF}.json", {"id": BRIEF, "source_sha256": DIGEST,
                   "pages": [{"page": 1, "label": "短卡名同而图不同", "markdown": f"![第二幅](figures/{BRIEF}/sample.png)"}]})
        self.paper["sections"]["results"]["text"] += (
            f"\n![Other image label](figures/{OTHER}/sample.png)\n![foreign selected image](figures/{BRIEF}/sample.png)"
            f"\n![Traversal](figures/{PAPER}/../sample.png)\n![Encoded](figures/{PAPER}/%73ample.png)"
            f"\n![Query](figures/{PAPER}/sample.png?keep=no)\n![Fragment](figures/{PAPER}/sample.png#no)"
            f"\n![backslash](figures\\{PAPER}\\sample.png)\n![width]( figures/{PAPER}/sample.png )"
            "\n[unsafe](file:///synthetic-only.pdf)\n![forged](offline-image:0)\n![raw](data:image/png;base64,QQ==)"
            f"\n![Duplicate valid image](figures/{PAPER}/sample.png)\n![missing raster](figures/{PAPER}/missing.png)"
            f"\n![wrong magic](figures/{PAPER}/wrong.png)\n![unsupported SVG](figures/{PAPER}/unknown.svg)")
        (self.dist / f"figures/{PAPER}/wrong.png").write_bytes(b"synthetic non-image payload")
        self.write_index()
        self.export(BRIEF, PAPER)
        html, manifest = self.read()
        pack = EntryParser(html).pack
        self.assertEqual(manifest["embedded_images"], 2)
        self.assertEqual(manifest["unavailable_images"], 3)
        self.assertEqual(pack["images"], {"0": f"data:image/png;base64,{base64.b64encode(PNG).decode()}",
                                           "1": f"data:image/png;base64,{base64.b64encode(other_image).decode()}"})
        self.assertNotIn(OTHER, html)
        for absent in ("file:///synthetic-only.pdf", "javascript:syntheticProbe", "../sample.png", "%73ample.png",
                       "raw](data:", "foreign selected image", "forged](offline-image", "keep=no", "sample.png#no"):
            self.assertFalse(absent in html, f"意外保留内容：{absent}")
        self.assertIn("![Duplicate valid image](offline-image:0)", html)
        self.assertEqual(pack["docs"][BRIEF][0]["markdown"], "![第二幅](offline-image:1)")

    def test_input_files_reject_symlink_hardlink_fifo_and_directories(self):
        for relative in ("data.json", f"translations/{PAPER}.json", f"figures/{PAPER}/sample.png"):
            path = self.dist / relative
            dest = self.root / "synthetic-anchor"
            path.rename(dest)
            for make_link in (lambda: path.symlink_to(dest), lambda: os.link(dest, path), lambda: os.mkfifo(path)):
                make_link()
                with self.subTest(relative=relative), self.assertRaisesRegex(offline.ExportError, "普通文件"):
                    self.export(PAPER)
                path.unlink()
            path.mkdir()
            with self.assertRaisesRegex(offline.ExportError, "普通文件"):
                self.export(PAPER)
            path.rmdir()
            dest.rename(path)
        self.assertFalse(self.output.exists())

    def test_directory_links_and_invalid_output_names_are_rejected(self):
        alias = self.root / "alias"
        alias.symlink_to(self.dist, target_is_directory=True)
        with self.assertRaises(offline.ExportError):
            selection.export(alias, self.output, (PAPER,))
        original = self.dist / "translations"
        moved = self.root / "translations"
        original.rename(moved)
        original.symlink_to(moved, target_is_directory=True)
        with self.assertRaises(offline.ExportError):
            self.export(PAPER)
        original.unlink()
        moved.rename(original)
        for output in (alias / "new.zip", self.dist / "new.zip", self.root / ".." / "outside.zip",
                       self.root / "a\\b.zip", self.root / "CON.info.zip", self.root / "file.pdf"):
            with self.subTest(output=output.name), self.assertRaises(offline.ExportError):
                self.export(PAPER, output=output)
        self.assertFalse((self.dist / "new.zip").exists())

    def test_existing_destination_and_atomic_race_never_overwrite(self):
        sentinel = self.root / "existing"
        sentinel.write_bytes(b"original output")
        self.output.symlink_to(sentinel)
        with self.assertRaisesRegex(offline.ExportError, "不覆盖"):
            self.export(PAPER)
        self.assertTrue(self.output.is_symlink())
        self.assertEqual(sentinel.read_bytes(), b"original output")
        self.output.unlink()
        self.output.mkdir()
        with self.assertRaisesRegex(offline.ExportError, "不覆盖"):
            self.export(PAPER)
        self.output.rmdir()
        link = os.link

        def collision(source, destination, **kwargs):
            self.output.write_bytes(b"concurrent output")
            link(source, destination, **kwargs)

        with patch.object(offline.os, "link", collision), self.assertRaisesRegex(offline.ExportError, "不覆盖"):
            self.export(PAPER)
        self.assertEqual(self.output.read_bytes(), b"concurrent output")
        self.assertFalse(list(self.root.glob("*.tmp")))
        with self.assertRaisesRegex(offline.ExportError, "不覆盖"):
            self.export(PAPER)
        self.assertEqual(self.output.read_bytes(), b"concurrent output")

    def test_publication_failure_cleans_temp_and_oversized_image_does_not_publish(self):
        with patch.object(offline.os, "link", side_effect=OSError), self.assertRaises(offline.ExportError):
            self.export(PAPER)
        self.assertFalse(list(self.root.glob("*.tmp")))
        self.assertFalse(self.output.exists())
        path = self.dist / f"figures/{PAPER}/sample.png"
        with path.open("ab") as stream:
            stream.truncate(2 * offline.MIB + 1)
        with self.assertRaisesRegex(offline.ExportError, "大小限制"):
            self.export(PAPER)
        self.assertFalse(self.output.exists())

    def test_cli_and_utf8_unzip_in_separate_directory(self):
        run = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/export_selection.py"),
                              "--dist", str(self.dist), "--output", str(self.output), PAPER, BRIEF],
                             cwd=self.root, encoding="utf-8", capture_output=True, check=True)
        self.assertIn("2 张卡，2 页文本译文，1 张内嵌图", run.stdout)
        extracted = self.root / "移到别处"
        with ZipFile(self.output) as archive:
            archive.extractall(extracted)
        self.assertEqual({path.name for path in extracted.iterdir()}, {"offline.html", "manifest.json"})
        self.assertIn("离线合成样例", (extracted / "offline.html").read_text(encoding="utf-8"))
        failed = subprocess.run([sys.executable, "-B", str(ROOT / "scripts/export_selection.py"),
                                 "--dist", str(self.dist), "--output", str(self.root / "new.zip"), "unknown"],
                                cwd=self.root, encoding="utf-8", capture_output=True, check=False)
        self.assertEqual(failed.returncode, 1)
        self.assertIn("未知卡片 ID", failed.stderr)
        self.assertFalse((self.root / "new.zip").exists())

    @unittest.skipUnless(shutil.which("node"), "需要 Node 模拟阅读器交互")
    def test_extracted_reader_renders_all_selected_cards_and_translation_offline(self):
        self.export(PAPER, BRIEF, language="en")
        extracted = self.root / "detached"
        with ZipFile(self.output) as archive:
            archive.extractall(extracted)
        program = r'''
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const { harness, flatten } = vm.runInNewContext(source + "\n({harness, flatten})", {require, module: {}, URL, URLSearchParams});
(async () => {
  const reader = harness(process.argv[2]);
  await reader.finished;
  assert.equal(reader.document.documentElement.lang, "en");
  assert.equal(reader.rows().length, 2);
  assert.ok(reader.rows().some(row => row.textContent.includes("Selected Brief")));
  reader.route("#paper/z-selected-brief");
  assert.match(reader.controls.reader.textContent, /Selected brief body/);
  reader.route("#paper/offline-example");
  assert.match(reader.controls.reader.textContent, /Selected English card body/);
  assert.match(reader.controls.reader.textContent, /contains no PDFs/);
  reader.route("#paper/offline-example/short");
  assert.match(reader.controls.reader.textContent, /短卡特有检索短语/);
  reader.route("#paper/offline-example/bilingual/2");
  assert.match(reader.controls.reader.textContent, /译文二/);
  const previous = flatten(reader.controls.reader).find(el => el.tagName === "BUTTON" && /Previous page/.test(el.textContent));
  previous.onclick();
  assert.match(reader.controls.reader.textContent, /译文一/);
  assert.match(flatten(reader.controls.reader).find(el => el.tagName === "IMG").src, /^data:image\/png;base64,/);
  assert.ok(flatten(reader.controls.reader).every(el => !el.download));
  reader.route("#paper/unselected-sentinel");
  assert.match(reader.controls.reader.textContent, /not found|could not find/i);
  reader.route("");
  reader.controls["language-toggle"].onclick();
  assert.equal(reader.document.documentElement.lang, "zh-CN");
  reader.mode("content");
  reader.input("离线证据计数");
  assert.equal(reader.rows().length, 1);
  assert.equal(reader.network(), 0);
})().catch(error => { console.error(error); process.exitCode = 1; });
'''
        run = subprocess.run(["node", "-e", program, str(ROOT / "tests/offline_reader.cjs"),
                              str(extracted / "offline.html")], cwd=extracted, text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 0, run.stderr)
