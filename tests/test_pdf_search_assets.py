import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import importlib
import sys

from scripts import create_library, kb
from starter import library


ROOT = Path(__file__).resolve().parents[1]


class PdfSearchAssetsTests(unittest.TestCase):
    def test_demo_build_copies_and_cache_versions_the_search_module(self):
        content = (ROOT / "web/pdf-search.js").read_bytes()
        version = hashlib.sha256(content).hexdigest()[:12]
        with tempfile.TemporaryDirectory(prefix=".pdf-assets-", dir=ROOT) as folder:
            root = Path(folder)
            kb.write(root / "demo/config.json", {"name": "Synthetic shelf", "research_topic": "Synthetic",
                     "description": "Synthetic", "topics": {"synthetic": "Synthetic"}, "repository_url": "https://example.invalid/"})
            (root / "web").mkdir()
            for name in ("index.html", "locale.js", "app.js", "style.css", "pdf-search.js"):
                (root / "web" / name).write_bytes((ROOT / "web" / name).read_bytes())
            kb.build(root / "site", root)
            self.assertEqual((root / "site/pdf-search.js").read_bytes(), content)
            index = (root / "site/index.html").read_text(encoding="utf-8")
            self.assertIn(f'"pdf-search.js?v={version}"', index)
            self.assertLess(index.index("pdf-search.js?"), index.index("app.js?"))

    def test_personal_template_archive_and_http_asset_allowlist_agree(self):
        with tempfile.TemporaryDirectory(prefix=".pdf-assets-", dir=ROOT) as folder:
            path = Path(folder) / "starter.zip"
            create_library.archive(path)
            with ZipFile(path) as archive:
                self.assertEqual(archive.read("ReRead/web/pdf-search.js"), (ROOT / "web/pdf-search.js").read_bytes())
                self.assertIn(b'src="pdf-search.js" defer', archive.read("ReRead/web/index.html"))
                self.assertFalse(any(name.endswith(".pdf") for name in archive.namelist()))
        with patch.dict(sys.modules, {"library": library}):
            server = importlib.import_module("starter.reader_server")
        self.assertEqual(server.ASSETS["pdf-search.js"], "text/javascript; charset=utf-8")
