"""Independent library tests use a synthetic, searchable two-page PDF."""
from io import BytesIO
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from scripts.create_library import ROOT, archive, create
from starter.library import Library, check_card, check_translation, download, put, read

TEXT = ["The baseline uses ten trials.", "The intervention uses ten trials."]


def example_pdf():
    writer = PdfWriter()
    font = DictionaryObject({NameObject(k): NameObject(v) for k, v in
                             [("/Type", "/Font"), ("/Subtype", "/Type1"), ("/BaseFont", "/Helvetica")]})
    fonts = DictionaryObject({NameObject("/F1"): writer._add_object(font)})
    for text in TEXT:
        page = writer.add_blank_page(width=612, height=792)
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): fonts})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 40 740 Td ({text}) Tj ET".encode())
        page[NameObject("/Contents")] = writer._add_object(stream)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


def card():
    return {"reviewed": True, "summary": "比较方法时两组尝试次数相同。",
            "sections": [{"heading": "对照", "text": "基线有十次机会。", "page": 1, "quote": TEXT[0]}],
            "claims": [{"claim": "尝试次数相同", "test": "逐组检查", "result": "均为十次",
                        "limit": "没有比较运行时间", "page": 2, "quote": TEXT[1]}]}


def translation():
    return {"reviewed": True, "pages": [
        {"page": 1, "markdown": "基线尝试十次。", "quote": TEXT[0]},
        {"page": 2, "markdown": "干预组尝试十次。", "quote": TEXT[1]}]}


class PersonalLibraryTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = create(Path(temp.name) / "library", name="我的实验", author="小林")
        self.lib = Library(self.root)
        self.pdf = example_pdf()
        self.pid = "example"
        self.folder = self.root / "papers" / self.pid
        self.draft = self.root / ".work" / self.pid

    def add(self, **kwargs):
        self.lib.add(self.pdf, "example.pdf", pid=self.pid, **kwargs)
        self.lib.prepare(self.pid)

    def test_empty_and_standalone(self):
        self.assertEqual(self.lib.index()["papers"], [])
        self.assertEqual(self.lib.config["name"], "我的实验")
        self.assertEqual(self.lib.config["author"], "小林")
        self.assertFalse((self.root / ".git").exists())
        self.assertTrue((self.root / ".agents/skills/reread/SKILL.md").exists())
        self.assertEqual((self.root / ".gitignore").read_text().strip(), "*")
        with self.assertRaises(ValueError):
            create(self.root)
        with self.assertRaises(ValueError):
            create(ROOT / "personal")
        self.assertEqual(self.lib.config["name"], "我的实验")

    @unittest.skipUnless(shutil.which("node"), "需要 Node 验证个人短卡内容检索")
    def test_personal_content_search_from_installed_template(self):
        self.add(mode="card", kind="method")
        self.lib.add(self.pdf + b"\n", "Awaiting card.pdf", pid="pending", mode="card")
        draft = card()
        draft["sections"][0]["text"] += ' <em data-probe="literal">试验标记</em>'
        put(self.draft / "card.json", draft)
        self.lib.finish(self.pid)
        library = self.lib.index()
        completed = next(paper for paper in library["papers"] if paper["id"] == self.pid)
        completed["card"].pop("summary")
        subprocess.run(["node", str(ROOT / "tests/content_search.cjs"), "personal", str(self.root / "web")],
                       input=json.dumps(library), text=True, check=True)

    def test_excerpt_scope_and_revision_do_not_cross_installed_libraries(self):
        first_scope = self.lib.index()["config"]["excerpt_scope"]
        other = Library(create(self.root.parent / "other", name="我的实验", author="小林"))
        self.assertRegex(first_scope, r"^[0-9a-f]{64}$")
        self.assertEqual(first_scope, Library(self.root).index()["config"]["excerpt_scope"])
        self.assertNotEqual(first_scope, other.index()["config"]["excerpt_scope"])
        for library in (self.lib, other):
            for name in ("excerpts.js", "excerpts.css"):
                self.assertEqual((library.root / "web" / name).read_bytes(), (ROOT / "web" / name).read_bytes())
            meta, _ = library.add(self.pdf, "example.pdf", pid=self.pid, kind="method")
            completed = {**card(), "author": "合成整理人", "source_sha256": meta["sha256"]}
            put(library.folder(self.pid) / "card.json", completed)

        def version(library):
            return library.index()["papers"][0].get("excerpt_revision")

        first = version(self.lib)
        self.assertRegex(first, r"^[0-9a-f]{64}$")
        self.assertEqual(version(self.lib), first)
        self.assertNotEqual(first, version(other))
        completed["sections"][0]["text"] += "这是换版测试。"
        put(self.folder / "card.json", completed)
        self.assertNotEqual(first, version(self.lib))
        completed["source_sha256"] = "0" * 64
        put(self.folder / "card.json", completed)
        self.assertIsNone(version(self.lib))

    def test_public_archive_is_empty_and_complete(self):
        path = self.root.parent / "kit.zip"
        archive(path)
        with ZipFile(path) as kit:
            names = set(kit.namelist())
            expected = {"ReRead/" + p.relative_to(self.root).as_posix()
                        for p in self.root.rglob("*") if p.is_file()}
            self.assertEqual(names, expected | {"ReRead/papers/"})
            self.assertNotIn("ReRead/.github", names)
            self.assertIn("ReRead/web/vendor/pdfjs/build/pdf.worker.min.mjs", names)
            self.assertIn("ReRead/vendor/katex/LICENSE", names)
            self.assertEqual(json.loads(kit.read("ReRead/library.json"))["author"], "")
            self.assertFalse(any(n.endswith(".pdf") or "attachments/" in n for n in names))

    def test_dedup_by_content_and_frozen_source(self):
        self.add(focus="只看对照")
        meta, added = self.lib.add(self.pdf, "other.pdf", focus="其他关注点")
        self.assertFalse(added)
        self.assertEqual(meta["id"], self.pid)
        self.assertEqual((self.folder / "focus.md").read_text(), "只看对照")
        self.assertEqual(self.lib.validate(), 1)
        put(self.folder / "paper.pdf", self.pdf + b"\n")
        with self.assertRaisesRegex(ValueError, "版本"):
            self.lib.validate()

    def test_custom_type_and_paper_prompts(self):
        prefs = self.lib.settings()
        prefs.update(author="新署名", default_mode="both")
        prefs["prompts"].update(focus="关注预算", method="看机制", benchmark="看评分", discovery="看不确定性",
                                translation="保留原图")
        self.lib.configure(prefs)
        self.add(focus="实验三")
        self.assertTrue((self.draft / "source.txt").exists())
        self.assertFalse((self.draft / "instructions.md").exists())
        for kind in ("benchmark", "method", "discovery"):
            task = Path(self.lib.prepare(self.pid, kind=kind)).read_text()
            self.assertIn(prefs["prompts"][kind], task)
            self.assertIn("关注预算", task)
            self.assertIn("保留原图", task)
            self.assertTrue(task.strip().endswith("实验三"))
        self.assertTrue((self.draft / "card.json").exists())
        self.assertTrue((self.draft / "translation.json").exists())

    def test_changed_prompt_needs_a_new_review(self):
        self.add(kind="method")
        put(self.draft / "card.json", card())
        put(self.root / "prompts/method.md", "新问题")
        with self.assertRaisesRegex(ValueError, "提示词"):
            self.lib.finish(self.pid)
        self.lib.prepare(self.pid)
        old = read(self.draft / "card.json")
        self.assertEqual(old["summary"], card()["summary"])
        self.assertFalse(old["reviewed"])

    def test_card_and_later_translation_keep_both_outputs(self):
        self.add(kind="method")
        put(self.draft / "card.json", card())
        self.lib.finish(self.pid)
        with self.assertRaisesRegex(ValueError, "未覆盖"):
            self.lib.finish(self.pid)
        original = (self.folder / "card.md").read_bytes()
        self.assertIn("paper.pdf#page=2", original.decode())
        self.assertIn("小林", original.decode())
        entry = self.lib.index()["papers"][0]
        self.assertNotIn("quote", entry["card"]["claims"][0])
        self.assertNotIn("edition", entry)
        self.lib.prepare(self.pid, mode="bilingual")
        tr = translation()
        for page in tr["pages"]:
            page["size"] = [612, 792]
        put(self.draft / "translation.json", tr)
        with patch("starter.typeset.render", return_value=self.pdf):
            self.lib.finish(self.pid)
        self.assertEqual(original, (self.folder / "card.md").read_bytes())
        self.assertEqual(self.lib.index()["papers"][0]["edition"]["pages"], [1, 2])
        self.assertEqual(self.lib.validate(), 1)
        put(self.folder / "zh.pdf", self.pdf + b"\n")
        with self.assertRaisesRegex(ValueError, "中文 PDF"):
            self.lib.validate()

    def test_direct_translation_skips_card_and_type(self):
        self.add(mode="bilingual")
        self.assertFalse((self.draft / "card.json").exists())
        self.assertEqual(len(read(self.draft / "translation.json")["pages"]), 2)
        self.assertNotIn("科学问题", (self.draft / "instructions.md").read_text())
        with self.assertRaises(ValueError):
            self.lib.finish(self.pid)
        self.assertFalse((self.folder / "zh.pdf").exists())

    def test_evidence_and_claim_fields(self):
        for changes in ({"page": 1}, {"page": 9}, {"quote": "no such sentence"}, {"limit": ""}):
            item = card()
            item["claims"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check_card(item, TEXT)

    def test_translation_coverage_and_language(self):
        check_translation(translation(), TEXT)
        for changes in ({"page": 2}, {"columns": 3}, {"quote": TEXT[1]}, {"markdown": "Only English."}):
            item = translation()
            item["pages"][0].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                check_translation(item, TEXT)
        item = translation()
        item["pages"].pop()
        with self.assertRaises(ValueError):
            check_translation(item, TEXT)

    def test_reject_invalid_inputs(self):
        for bad in ("../example", "a/b", ".", "", "a" * 91):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.lib.folder(bad)
        with self.assertRaises(ValueError):
            download("file:///tmp/not-an-official-link.pdf")
        with self.assertRaises(ValueError):
            self.lib.add(b"html", "not.pdf")
        self.assertEqual(self.lib.validate(), 0)

    def test_demo_cards_match_originals(self):
        types = set()
        for sample in (ROOT / "demo/papers").glob("*/card.json"):
            data = read(sample)
            types.add(data["type"])
            source = read(sample.parent / "review.json")["source"]
            self.assertEqual(source["sha256"], data["source_sha256"])
            self.assertTrue(data["reviewed"])
            self.assertGreaterEqual(len(data["sections"]), 3)
            for section in data["sections"] + data["claims"]:
                self.assertTrue(1 <= section["page"] <= source["page_count"])
        self.assertEqual(types, {"method", "discovery", "benchmark"})


class CompactPdfTest(unittest.TestCase):
    def test_dedupes_and_preserves_pages_and_fallback(self):
        from io import BytesIO
        from pypdf import PdfReader, PdfWriter
        from starter.typeset import compact_pdf
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        writer.add_blank_page(width=612, height=792)
        buf = BytesIO()
        writer.write(buf)
        raw = buf.getvalue()
        out = compact_pdf(raw)
        self.assertLessEqual(len(out), len(raw))
        self.assertEqual(len(PdfReader(BytesIO(out)).pages), 2)
        self.assertEqual(compact_pdf(b"not a pdf"), b"not a pdf")


class SourceLayoutTest(unittest.TestCase):
    def fake_reader(self, cols_enabled):
        class Page:
            cropbox = type("Box", (), {"width": 612.0, "height": 792.0, "left": 0.0})()

            def extract_text(self, visitor_text=None):
                for col, enabled in enumerate(cols_enabled):
                    if not enabled:
                        continue
                    x0 = 108 if col == 0 else 320
                    for y in range(700, 100, -12):
                        visitor_text("a full body text line of words here", [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, x0, y], None, 10.0)

        class Reader:
            pages = [Page() for _ in range(4)]

        return Reader()

    def test_detects_single_column_and_margin(self):
        from starter.typeset import source_layout
        layout = source_layout(self.fake_reader([True, False]))
        self.assertEqual(layout["columns"], 1)
        self.assertAlmostEqual(layout["margin_ratio"], 108 / 612, places=3)

    def test_detects_two_columns(self):
        from starter.typeset import source_layout
        # Second column starts at x=320/612 = 0.523 in the right-line-start band.
        reader = self.fake_reader([True, True])
        layout = source_layout(reader)
        self.assertEqual(layout["columns"], 2)
        self.assertEqual(layout["page_columns"], [2, 2, 2, 2])

    def test_midline_chunks_do_not_trigger_two_columns_and_mixed_appendix_switches(self):
        from starter.typeset import source_layout

        class OneColWithMidline:
            cropbox = type("Box", (), {"width": 612.0, "height": 792.0, "left": 0.0})()
            rotation = 0

            def extract_text(self, visitor_text=None):
                for y in range(700, 140, -14):
                    visitor_text("A single column body sentence continues across the center ", [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 72, y], None, 10.0)
                    visitor_text("and wraps normally to the right margin.", [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 312, y], None, 10.0)

        class TwoColPage:
            cropbox = type("Box", (), {"width": 612.0, "height": 792.0, "left": 0.0})()
            rotation = 0

            def extract_text(self, visitor_text=None):
                for y in range(700, 140, -14):
                    visitor_text("left column body line here", [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 56, y], None, 10.0)
                    visitor_text("right column body line here", [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, 314, y], None, 10.0)

        single = type("Reader", (), {"pages": [OneColWithMidline() for _ in range(4)]})()
        self.assertEqual(source_layout(single)["columns"], 1)
        self.assertEqual(source_layout(single)["page_columns"], [1, 1, 1, 1])

        mixed = type("Reader", (), {"pages": [TwoColPage(), TwoColPage(), OneColWithMidline(), OneColWithMidline()]})()
        self.assertEqual(source_layout(mixed)["page_columns"], [2, 2, 1, 1])

    def test_currency_dollars_are_not_math(self):
        from starter.typeset import MATH_RE
        out = MATH_RE.sub("[MATH]", r"成本从 $30 降至 $18.3，时薪 $7.5。公式 $x^2$ 保留。")
        self.assertIn("$30", out)
        self.assertIn("$18.3", out)
        self.assertIn("$7.5", out)
        self.assertEqual(out.count("[MATH]"), 1)
        self.assertIn("公式 [MATH] 保留。", out)

    def test_math_layout_guards(self):
        from starter.typeset import CSS, FIT
        # Chinese mixed with inline math must stay left-aligned; justify stretches
        # character gaps whenever a wide formula forces an awkward line break.
        self.assertIn("text-align:left", CSS)
        self.assertNotIn("text-align:justify", CSS)
        # Display formulas must stay inside their column rather than spanning all columns.
        self.assertNotIn('.tex[data-display="2"]{break-inside:avoid;column-span:all}', CSS)
        self.assertIn("figure.span-all{column-span:all}", CSS)
        # Display formulas are measured via a Range over MathML contents (including \tag cells).
        self.assertIn("createRange()", FIT)
        self.assertIn('data-display="2"', FIT)
        self.assertIn("const over =", FIT)

    def test_markup_groups_captions_fences_and_cjk_bold(self):
        try:
            import markdown_it  # noqa: F401
        except ImportError:
            self.skipTest("markdown-it-py optional dependency not installed")
        from starter.typeset import markup

        # Single-column vs full-width figure crop + caption stays below image
        narrow = markup(Path("."), "![图 1](crop:0.50,0.10,0.90,0.40)\n\n**图 1：** 单栏图注。")
        self.assertIn('<figure class="img-fig">', narrow)
        self.assertNotIn("span-all", narrow)
        self.assertLess(narrow.index("<img"), narrow.index("<figcaption>"))

        wide = markup(Path("."), "![图 2](crop:0.10,0.10,0.90,0.40)\n\n**图 2：** 通栏图注。")
        self.assertIn('<figure class="img-fig span-all">', wide)
        self.assertLess(wide.index("<img"), wide.index("<figcaption>"))

        # Table captions preserve original above vs below placement
        above = markup(Path("."), "**表 1：** 标题在上。\n\n| A | B |\n|---|---|\n| 1 | 2 |")
        self.assertIn('<figure class="tbl-fig"><figcaption>', above)
        self.assertLess(above.index("<figcaption>"), above.index("<table>"))

        below = markup(Path("."), "| A | B |\n|---|---|\n| 1 | 2 |\n\n**表 2.** 标题在下。")
        self.assertIn('<figure class="tbl-fig"><table>', below)
        self.assertLess(below.index("</table>"), below.index("<figcaption>"))

        code_tbl = markup(Path("."), "```text\n[Question]\n```\n\n**表 3.** 代码框表题在下。")
        self.assertIn('<figure class="tbl-fig"><pre>', code_tbl)
        self.assertLess(code_tbl.index("</pre>"), code_tbl.index("<figcaption>"))

        # Legacy ::: containers and [[p:...]] anchors do not leak raw syntax
        fenced = markup(Path("."), ":::figure 图 3｜概览 [[p:3@0.1|查看原图 ⇄]]\n说明内容。\n:::")
        self.assertNotIn(":::", fenced)
        self.assertNotIn("[[p:", fenced)
        self.assertIn("fig-box", fenced)

        # CJK punctuation-adjacent **...** bold does not leak or invert pairing
        cjk = markup(Path("."), "通过**探索（exploration）**与**选择（selection）**两个环节。**(a) 定义：**说明。")
        self.assertNotIn("**", cjk)
        self.assertIn("<strong>探索（exploration）</strong>与<strong>选择（selection）</strong>", cjk)
        self.assertIn("<strong>(a) 定义：</strong>说明", cjk)
