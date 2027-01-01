"""Build a synthetic static dist for offline-reader checks, without pypdf."""
import argparse
import hashlib
import json
import struct
import zlib
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
QUERY = "离线证据计数 37"
PAPER = "offline-example"
PROBE = '<img src="https://offline-probe.invalid/image" onerror="window.syntheticProbe=1">'
def png_chunk(kind, payload):
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", zlib.crc32(kind + payload))


PNG = (b"\x89PNG\r\n\x1a\n" + png_chunk(b"IHDR", struct.pack(">2I5B", 1, 1, 8, 2, 0, 0, 0))
       + png_chunk(b"IDAT", zlib.compress(b"\x00\x22\x66\x33")) + png_chunk(b"IEND", b""))


def write_json(path, content):
    path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")


def blank_pdf():
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    page = b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 72 72] >>"
    for number, entry in enumerate((b"<< /Type /Catalog /Pages 2 0 R >>",
                                     b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>", page, page), 1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode() + entry + b"\nendobj\n")
    pointer = len(pdf)
    pdf.extend(b"xref\n0 5\n0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(f"trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n{pointer}\n%%EOF\n".encode())
    return bytes(pdf)


DIGEST = hashlib.sha256(blank_pdf()).hexdigest()


def fixture(directory):
    directory.mkdir()
    for name in ("index.html", "style.css", "locale.js", "app.js", "library-ui.js", "excerpts.js", "excerpts.css", "pdf-search.js"):
        shutil.copyfile(ROOT / "web" / name, directory / name)
    for name in ("attachments", "translations", "editions", f"figures/{PAPER}"):
        (directory / name).mkdir(parents=True)
    (directory / f"figures/{PAPER}/sample.png").write_bytes(PNG)
    (directory / f"attachments/{PAPER}.pdf").write_bytes(blank_pdf())
    (directory / f"editions/{PAPER}.pdf").write_bytes(blank_pdf())
    (directory / f"translations/{PAPER}.pdf").write_bytes(blank_pdf())
    pages = [{"page": 1, "label": "合成第一页", "markdown": f"译文一。\n\n![合成图](figures/{PAPER}/sample.png)"},
             {"page": 2, "label": "合成第二页", "markdown": "译文二。\n\n[[p:1|回到第一页]]"}]
    write_json(directory / f"translations/{PAPER}.json", {"id": PAPER, "source_sha256": DIGEST, "pages": pages})
    paper = {
        "id": PAPER, "title": "Offline Synthetic Example", "title_zh": "离线合成样例", "authors": ["Synthetic Author"],
        "year": 2027, "topics": ["synthetic"], "subtopics": [], "collections": [], "tags": ["合成"],
        "one_liner": "离线验收专用合成卡片。", "paper_type": "method", "added_at": "2027-01-01", "updated_at": "2027-01-01",
        "source": {"attachment": f"attachments/{PAPER}.pdf", "url": "https://offline-probe.invalid/original",
                   "format": "pdf", "page_count": 2, "sha256": DIGEST},
        "sections": {"results": {"text": f"{QUERY}。\n\n</ScRiPt>{PROBE}\n\n"
                                  "[被拒的链接](javascript:syntheticProbe)\n\n[越界链接](../../not-in-dist.pdf)\n\n"
                                  f"[已核验原文](attachments/{PAPER}.pdf#page=2)", "evidence": ["p2"]}},
        "evidence": [{"id": "p2", "page": 2, "locator": "合成结果"}], "related": [],
        "translation_scope": "full", "has_fulltext_zh": True,
        "translation_pdf": f"translations/{PAPER}.pdf", "edition": {"pages": [1, 2], "url": f"editions/{PAPER}.pdf?v=123456abcdef"},
        "card": {"summary": "短卡样例。", "type": "method", "sections": [{"heading": "短卡结果", "page": 2,
                  "text": "短卡特有检索短语"}], "claims": []},
    }
    other = {key: value for key, value in paper.items()
             if key not in ("edition", "translation_pdf", "translation_scope", "has_fulltext_zh", "card", "title_zh")}
    other.update(id="offline-other", title="Offline comparison", source={"url": "https://offline-probe.invalid/other"},
                 one_liner=f"{QUERY} 对照内容。", sections={"results": {"text": "不含检索词。"}})
    reference = {"id": "offline-unread", "title": "Offline Reference", "year": 2025, "authors": [], "paper_type": "method",
                 "verified_at": "2027-01-01", "one_liner": "合成文献索引", "context": "此处无本地原文。",
                 "source_url": "https://offline-probe.invalid/reference"}
    data = {"config": {"name": "ReRead", "research_topic": "Synthetic", "topics": {"synthetic": "合成主题"},
                       "collections": {}, "topic_guides": {}, "axes": {}, "subtopics": {}, "topic_aliases": {},
                       "subtopic_aliases": {}, "repository_url": "https://offline-probe.invalid/repository"},
            "sections": {"results": "关键结果与实验条件"}, "papers": [paper, other], "briefs": [],
            "reading_lists": {"lists": {"synthetic": [reference["id"]]}, "references": [reference]}}
    write_json(directory / "data.json", data)
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    fixture(parser.parse_args().output)
