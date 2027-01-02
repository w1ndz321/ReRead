#!/usr/bin/env python3
"""Create an opt-in, read-only file:// entry for a built ReRead dist."""
from __future__ import annotations

import argparse
import base64
from contextlib import contextmanager
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import stat
import sys
from uuid import uuid4


ROOT = Path(__file__).resolve().parents[1]
MIB = 1024 * 1024
DIRECTORY = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
SLUG = r"[a-z0-9]+(?:-[a-z0-9]+)*"
COMPONENT = r"[a-zA-Z0-9][a-zA-Z0-9_.-]{0,119}"
SHA256 = re.compile(r"[0-9a-f]{64}")
PDF_HEADER = re.compile(rb"%PDF-[12]\.[0-9]")
MARKDOWN_LINK = re.compile(r"(!?)\[([^\[\]\r\n]*)\]\(([^\r\n)]*)\)")
EMAIL = re.compile(r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}")
RUNTIME = ("index.html", "style.css", "locale.js", "app.js", "library-ui.js")
OPTIONAL_OFFLINE_RUNTIME = ("excerpts.js", "excerpts.css")
INDEX_ASSETS = RUNTIME[1:] + OPTIONAL_OFFLINE_RUNTIME + ("pdf-search.js",)
ENTRY_FIELDS = ("id origin title title_zh authors year paper_type topics subtopics collections tags aliases "
                "one_liner one_liner_en context context_en source_pages added_at updated_at verified_at "
                "note note_en")
PDF_TYPES = {"attachments": "原文 PDF", "editions": "中文阅读版 PDF", "translations": "中文译稿 PDF"}


class ExportError(ValueError):
    pass


def select(record, fields):
    if not isinstance(record, dict):
        raise ExportError("索引或翻译映射格式无效。")
    return {key: record[key] for key in fields.split() if key in record}


def clean_text(value):
    if not isinstance(value, str):
        raise ExportError("索引或翻译文字格式无效。")
    return EMAIL.sub("[地址省略]", value)


def clean_tree(value):
    if isinstance(value, str):
        return clean_text(value)
    if isinstance(value, list):
        return [clean_tree(item) for item in value]
    if isinstance(value, dict):
        return {clean_text(key): clean_tree(item) for key, item in value.items()}
    return value



def clean_index_fields(record, keys):
    result = select(record, keys)
    for key, value in result.items():
        if key in ("authors", "topics", "subtopics", "collections", "tags", "aliases", "points"):
            if not isinstance(value, list):
                raise ExportError("索引列表格式无效。")
            result[key] = [clean_text(item) for item in value]
        elif key == "source_pages":
            if not isinstance(value, list) or not all(map(valid_page, value)):
                raise ExportError("索引页码格式无效。")
        elif key == "year":
            if type(value) is not int:
                raise ExportError("索引年份格式无效。")
        else:
            result[key] = clean_text(value)
    return result


def clean_config(raw):
    if raw.get("personal"):
        raise ExportError("此工具接受静态构建产物，不接受交互式个人库服务索引。")
    config = clean_index_fields(raw, "name research_topic")
    for group in ("topics", "topic_aliases", "subtopic_aliases"):
        config[group] = {key: clean_text(value) for key, value in raw.get(group, {}).items()
                         if re.fullmatch(SLUG, key)}
    for group in ("axes", "subtopics", "topic_guides", "collections"):
        config[group] = {}
        for key, item in raw.get(group, {}).items():
            if not re.fullmatch(SLUG, key):
                continue
            entry = clean_index_fields(item, "label topic axis summary points")
            if group in ("topic_guides", "collections"):
                entry.setdefault("points", [])
                entry["reading_order"] = [clean_index_fields(step, "id label")
                                          for step in item.get("reading_order", [])]
            config[group][key] = entry
    config["translations"] = {"en": {clean_text(label): clean_text(value)
                                     for label, value in raw.get("translations", {}).get("en", {}).items()}}
    return config


@contextmanager
def open_directory(base, parts, *, excluded=None):
    fd = os.dup(base) if base is not None else os.open(os.sep, DIRECTORY)
    try:
        for part in parts:
            next_fd = os.open(part, DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = next_fd
            if excluded is not None:
                info = os.fstat(fd)
                if (info.st_dev, info.st_ino) == excluded:
                    raise ExportError("请将 ZIP 输出到构建目录之外。")
        yield fd
    finally:
        os.close(fd)


def regular_file(info):
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise ExportError("产物必须是普通文件，不能是链接或特殊文件。")


class Dist:
    def __init__(self, fd):
        self.fd = fd
        self.remaining = 32 * MIB

    @contextmanager
    def open_file(self, name):
        parts = name.split("/")
        if not all(re.fullmatch(COMPONENT, part) for part in parts):
            raise ExportError("产物路径格式无效。")
        try:
            with open_directory(self.fd, parts[:-1]) as parent:
                before = os.stat(parts[-1], dir_fd=parent, follow_symlinks=False)
                regular_file(before)
                file_fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
                with os.fdopen(file_fd, "rb") as stream:
                    info = os.fstat(stream.fileno())
                    regular_file(info)
                    if (before.st_dev, before.st_ino) != (info.st_dev, info.st_ino):
                        raise ExportError("产物在读取前被替换；请使用稳定的构建目录。")
                    yield stream, info
        except FileNotFoundError:
            raise
        except OSError:
            raise ExportError("产物不可安全读取；检查目录权限、链接和文件类型。") from None

    def read(self, name, limit, *, optional=False, head=False):
        try:
            with self.open_file(name) as (stream, info):
                if head:
                    return stream.read(limit)
                limit = min(limit, self.remaining)
                if info.st_size > limit:
                    raise ExportError("索引、译文或图超过离线导出大小限制。")
                data = stream.read(limit + 1)
                if len(data) > limit:
                    raise ExportError("索引、译文或图超过离线导出大小限制。")
                self.remaining -= len(data)
                return data
        except FileNotFoundError:
            if optional:
                return None
            raise ExportError("缺少必需的构建产物。") from None

    def original_pdf_matches(self, name, expected):
        try:
            with self.open_file(name) as (stream, info):
                header = stream.read(8)
                if not PDF_HEADER.fullmatch(header) or info.st_size < len(header):
                    return False
                digest = hashlib.sha256(header)
                remaining = info.st_size - len(header)
                while remaining:
                    chunk = stream.read(min(remaining, MIB))
                    if not chunk:
                        return False
                    digest.update(chunk)
                    remaining -= len(chunk)
                if stream.read(1):
                    return False
                after = os.fstat(stream.fileno())
                return (after.st_size == info.st_size and after.st_nlink == 1
                        and after.st_mtime_ns == info.st_mtime_ns and after.st_ctime_ns == info.st_ctime_ns
                        and digest.hexdigest() == expected)
        except FileNotFoundError:
            return False

    def json(self, name, limit, *, optional=False, object_pairs_hook=None):
        data = self.read(name, limit, optional=optional)
        if data is None:
            return None
        value = json.loads(data.decode("utf-8"), parse_constant=reject_constant, object_pairs_hook=object_pairs_hook)
        if not isinstance(value, dict):
            raise ExportError("索引或翻译映射格式无效。")
        return value


def reject_constant(_value):
    raise ExportError("索引含无效 JSON 数值。")


def raster_type(name, data):
    suffix = name.rsplit(".", 1)[-1].lower()
    if suffix == "png" and data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if suffix in ("jpg", "jpeg") and data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if suffix == "gif" and data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if suffix == "webp" and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


class Edition:
    def __init__(self, dist):
        self.dist = dist
        self.docs = {}
        self.pdfs = set()
        self.images = {}
        self.images_by_path = {}
        self.missing = 0

    def pdf(self, raw, folder, paper_id, *, source=None):
        if raw is None or raw == "":
            return ""
        canonical = f"{folder}/{paper_id}.pdf"
        version = r"(?:\?v=[0-9a-f]{12})?" if folder == "editions" else ""
        if not isinstance(raw, str) or not re.fullmatch(re.escape(canonical) + version, raw):
            self.missing += 1
            return ""
        if source is not None:
            digest = source.get("sha256")
            available = (source.get("format") == "pdf" and valid_digest(digest)
                         and self.dist.original_pdf_matches(canonical, digest))
        else:
            header = self.dist.read(canonical, 8, optional=True, head=True)
            available = bool(header and PDF_HEADER.fullmatch(header))
        if not available:
            self.missing += 1
            return ""
        self.pdfs.add(canonical)
        return canonical

    def rich(self, value, paper_id):
        def replace(match):
            image, label, target = match.groups()
            label = label or ("图" if image else "附件")
            target = target.strip()
            if not image:
                path, separator, fragment = target.partition("#")
                if path in self.pdfs and (not separator or re.fullmatch(r"page=[1-9][0-9]{0,5}", fragment)):
                    return f"[{label}](offline-pdf:{target})"
                return label
            if not re.fullmatch(rf"(?:figures|assets|translations)/{re.escape(paper_id)}/{COMPONENT}", target):
                return label
            asset = self.image(target)
            return f"![{label}](offline-image:{asset})" if asset is not None else label

        text = clean_text(value)
        if len(text) > 256 * 1024:
            raise ExportError("单段卡片或译文超过 256 Ki 字符限制。")
        return MARKDOWN_LINK.sub(replace, text)

    def image(self, target):
        if target not in self.images_by_path:
            asset = None
            if re.search(r"\.(png|jpe?g|gif|webp)$", target, re.I):
                data = self.dist.read(target, 2 * MIB, optional=True)
                media = raster_type(target, data) if data is not None else None
                if media:
                    asset = str(len(self.images))
                    self.images[asset] = f"data:{media};base64,{base64.b64encode(data).decode('ascii')}"
            self.images_by_path[target] = asset
            if asset is None:
                self.missing += 1
        return self.images_by_path[target]

    def entries(self, rows, fields, *, references=False):
        result = []
        seen = set()
        for record in rows:
            copy = clean_index_fields(record, fields)
            paper_id = copy.get("id")
            if not isinstance(paper_id, str) or not re.fullmatch(SLUG, paper_id) or len(paper_id) > 105 or paper_id in seen:
                raise ExportError("索引条目标识无效或重复。")
            seen.add(paper_id)
            if not references:
                source = record["source"]
                copy["source"] = clean_tree(select(source, "format page_count"))
                digest = source.get("sha256")
                if valid_digest(digest):
                    copy["source"]["sha256"] = digest
                revision = record.get("excerpt_revision")
                if valid_digest(revision):
                    copy["excerpt_revision"] = revision
                attachment = source.get("attachment")
                original = self.pdf(attachment, "attachments", paper_id, source=source)
                if original:
                    copy["source"]["attachment"] = original
                elif attachment is not None and attachment != "":
                    copy["source"]["attachment_unavailable"] = True
                pdf = self.pdf(record.get("translation_pdf"), "translations", paper_id)
                if pdf:
                    copy["translation_pdf"] = pdf
                self.translation(record, copy, paper_id)
            result.append(copy)
        return result

    def translation(self, record, copy, paper_id):
        edition = record.get("edition")
        if edition:
            path = self.pdf(edition.get("url"), "editions", paper_id)
            if path:
                page_numbers = edition.get("pages")
                if not isinstance(page_numbers, list) or not page_numbers or not all(valid_page(page) for page in page_numbers):
                    raise ExportError("中文阅读版页码映射无效。")
                copy["edition"] = {"url": path, "pages": page_numbers, "scope": clean_text(edition.get("scope", "full"))}
        if record.get("translation_scope") or record.get("has_fulltext_zh"):
            document = self.dist.json(f"translations/{paper_id}.json", 8 * MIB, optional=True)
            if document is None:
                self.missing += 1
            else:
                if document.get("id") != paper_id or not copy["source"].get("sha256") or document.get("source_sha256") != copy["source"]["sha256"]:
                    raise ExportError("译文与当前索引的原文版本不一致。")
                pages = []
                for page in document["pages"]:
                    item = clean_tree(select(page, "page label kind markdown"))
                    start, end = page.get("source_range", [item.get("page"), item.get("page")])
                    if not all(map(valid_page, (start, end, item.get("page")))) or not start <= item["page"] <= end:
                        raise ExportError("译文页码映射无效。")
                    if "markdown" in item or "translation_pdf" in copy:
                        item["range"] = [start, end]
                        pages.append(item)
                if pages:
                    self.docs[paper_id] = pages
        if paper_id in self.docs or "edition" in copy or "translation_pdf" in copy:
            copy["translation_scope"] = clean_text(record.get("translation_scope") or copy.get("edition", {}).get("scope", "full"))
            if record.get("has_fulltext_zh") is True:
                copy["has_fulltext_zh"] = True

    def card(self, record, copy):
        paper_id = copy["id"]
        if "sections" in record:
            copy["sections"] = {}
            for key, section in record["sections"].items():
                if re.fullmatch(r"[a-z][a-z_]*", key):
                    view = clean_tree(select(section, "evidence"))
                    view["text"] = self.rich(section["text"], paper_id)
                    copy["sections"][key] = view
            copy["related"] = [clean_tree(select(item, "id reason")) for item in record.get("related", [])]
            copy["evidence"] = [clean_tree(select(item, "id page locator")) for item in record.get("evidence", [])
                                if valid_page(item.get("page"))]
            english = record.get("translations", {}).get("en")
            digest = copy["source"].get("sha256")
            if english and digest and english.get("source_sha256") == digest:
                view = clean_tree(select(english, "source_sha256 one_liner locators related"))
                view["sections"] = {key: self.rich(text, paper_id) for key, text in english["sections"].items()
                                    if key in copy["sections"]}
                copy["translations"] = {"en": view}
        if "card" in record:
            short = record["card"]
            view = clean_tree(select(short, "summary type"))
            view["sections"] = []
            for section in short["sections"]:
                item = clean_tree(select(section, "heading page"))
                item["text"] = self.rich(section["text"], paper_id)
                view["sections"].append(item)
            view["claims"] = [clean_tree(select(item, "claim test result limit page")) for item in short["claims"]]
            copy["card"] = view

    def pack(self, data):
        config = clean_config(data["config"])
        refs = data["reading_lists"]
        papers = self.entries(data["papers"], ENTRY_FIELDS)
        briefs = self.entries(data["briefs"], ENTRY_FIELDS)
        for records, copies in ((data["papers"], papers), (data["briefs"], briefs)):
            for record, copy in zip(records, copies, strict=True):
                self.card(record, copy)
        paper_ids = {paper["id"] for paper in papers}
        for paper in papers:
            if "related" in paper:
                paper["related"] = [item for item in paper["related"] if item.get("id") in paper_ids]
        for paper_id, pages in self.docs.items():
            for page in pages:
                if "markdown" in page:
                    page["markdown"] = self.rich(page["markdown"], paper_id)
        return {
            "library": {"config": config, "papers": papers, "briefs": briefs,
                        "sections": clean_tree(data["sections"]), "reading_lists": {
                            "lists": clean_tree(refs["lists"]),
                            "references": self.entries(refs["references"], ENTRY_FIELDS, references=True)}},
            "docs": self.docs, "pdfs": sorted(self.pdfs), "images": self.images,
        }


def valid_digest(value):
    return isinstance(value, str) and SHA256.fullmatch(value) is not None


def valid_page(page):
    return type(page) is int and 1 <= page <= 999999


def once(text, old, new):
    if text.count(old) != 1:
        raise ExportError("内置阅读界面版本与导出适配器不匹配。")
    return text.replace(old, new, 1)


def between(text, left, right, replacement):
    begin = text.index(left)
    end = text.index(right, begin + len(left))
    return text[:begin] + replacement + text[end:]


def verified_runtime(dist, *, excerpts=True):
    runtime = {name: (ROOT / "web" / name).read_bytes() for name in RUNTIME}
    for name in (OPTIONAL_OFFLINE_RUNTIME if excerpts else ()):
        source = ROOT / "web" / name
        if not source.is_file():
            continue
        content = dist.read(name, MIB, optional=True)
        if content is None:
            continue
        expected = source.read_bytes()
        if content != expected:
            raise ExportError("构建产物的界面与本工具版本不一致；请使用同一版本重新构建。")
        runtime[name] = expected
    for name, content in runtime.items():
        if name != "index.html" and dist.read(name, MIB) != content:
            raise ExportError("构建产物的界面与本工具版本不一致；请使用同一版本重新构建。")

    raw_index = runtime["index.html"]
    expected_index = raw_index
    for name in INDEX_ASSETS:
        source = ROOT / "web" / name
        if source.is_file():
            revision = hashlib.sha256(source.read_bytes()).hexdigest()[:12].encode("ascii")
            expected_index = expected_index.replace(b'"' + name.encode("ascii") + b'"',
                                                    b'"' + name.encode("ascii") + b'?v=' + revision + b'"')
    built_index = dist.read("index.html", MIB)
    if built_index not in (raw_index, expected_index):
        raise ExportError("构建入口与本工具版本不一致；请使用同一版本重新构建。")
    return {name: content.decode("utf-8") for name, content in runtime.items()}


OFFLINE_STYLE = """
#pdf-search-entry { display: none; }
.offline-note { margin-block: 12px; color: inherit; }
.offline-pages { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-block: 12px; }
.offline-pages button, .offline-pages select { max-width: 100%; padding: 5px 9px; }
.reader-rich img, .tr-module-body img { display: block; max-width: 100%; height: auto; }
.offline-entry, .offline-fallback { overflow-wrap: anywhere; }
.offline-file { min-width: 0; max-width: 100%; overflow-wrap: anywhere; }
.offline-file code { display: block; user-select: text; }
.offline-file-help { flex-basis: 100%; margin: 0; }
.offline-fallback a { text-decoration: underline; }
"""


ADAPTER = r'''
const offline = JSON.parse(document.getElementById("offline-data").textContent);
const offlinePdfs = new Set(offline.pdfs);
const offlineText = (zh, en) => language === "en" ? en : zh;
const offlineFiles = (actions, paper) => {
  const files = [
    [paper.source.attachment, "打开本地原文 PDF", "Open local original PDF"],
    [paper.edition?.url, "打开中文阅读版 PDF", "Open reading edition PDF"],
    [paper.translation_pdf, "打开中文译稿 PDF", "Open translated PDF"],
  ].filter(([path]) => offlinePdfs.has(path));
  if (!files.length) return;
  actions.append(node("p", "offline-file-help", offlineText(
    "浏览器可能下载 PDF；若忽略下载提示，会在新标签页打开，保留此阅读页。也可复制链接下方的相对路径，在离线入口所在文件夹内手动查找。",
    "Your browser may download the PDF or open it in a new tab, leaving this reading page open. You can also copy the relative path below the link and find the file in the folder containing this offline entry.")));
  for (const [path, zh, en] of files) {
    const file = node("span", "offline-file");
    file.append(link(offlineText(zh, en), path, "action-secondary"), node("code", "", path));
    actions.append(file);
  }
};
const offlineNotice = paper => node("p", "offline-note", paper.source.attachment
  ? offlineText("离线入口不联动原文。可打开本地原文 PDF，按标注页码阅读。", "Original-page sync is unavailable offline. Open the local original PDF and use the cited page numbers.")
  : paper.source.attachment_unavailable ? offlineText(
    "本地原文 PDF 缺失或未通过校验，不提供链接。译文如有页码，仅对应索引中的原文版本。",
    "The local original PDF is missing or failed verification, so no link is provided. Any translation page references apply only to the indexed source version.")
  : offlineText("离线入口不联动原文；此条目没有本地原文附件。", "Original-page sync is unavailable offline; this entry has no local original attachment."));
function link(text, href, className = "") {
  const [path, fragment, ...extra] = typeof href === "string" ? href.split("#") : [];
  if (offlinePdfs.has(path) && !extra.length && (fragment === undefined || /^page=[1-9][0-9]{0,5}$/.test(fragment))) {
    const el = node("a", className, text);
    el.href = href;
    el.download = path.split("/").at(-1);
    el.target = "_blank";
    el.rel = "noopener noreferrer";
    return el;
  }
  if (typeof href === "string" && /^#paper\/[a-z0-9-]+(?:\/[a-z0-9_-]+)*$/.test(href)) {
    const el = node("a", className, text);
    el.href = href;
    return el;
  }
  return node("span", className, text);
}
function offlineAddress(hash = "", query = location.search) {
  const url = new URL(location.href);
  url.search = query;
  url.hash = hash;
  return url.href;
}
function resolvePdfUrl(paper) {
  return paper.source.attachment || "";
}
function sourceLocation(paper, evidence) {
  return {
    label: offlineText(`原文第 ${evidence.page} 页 · ${evidence.locator}`, `Original, p. ${evidence.page} · ${evidence.locator}`),
    href: resolvePdfUrl(paper),
  };
}
function offlinePdfResultNotice() {
  const notice = node("p", "offline-note", offlineText(
    "此 PDF 搜索结果无法在离线入口定位；离线不支持 PDF 全文检索或命中高亮。",
    "This PDF search result cannot be located offline; PDF full-text search and hit highlighting are unavailable."));
  notice.setAttribute("role", "status");
  return notice;
}
function offlineMappedPage(pages, wanted) {
  return Array.isArray(pages) ? pages.findIndex(page => page.range[0] <= wanted && wanted <= page.range[1]) : -1;
}
function offlineHasResultTranslation(paper, anchor, result) {
  if (!/^[1-9][0-9]{0,5}$/.test(anchor)) return false;
  const wanted = Number(anchor);
  const inEdition = paper.edition?.pages.includes(wanted);
  if (result === "pdf-translation" && !inEdition) return false;
  return inEdition || offlineMappedPage(offline.docs[paper.id], wanted) >= 0;
}
function renderBilingualReader(paper, reader, requestedPage, exactPage = false) {
  const header = node("header", "reader-header offline-entry");
  const up = node("button", "back", t("← 返回论文列表"));
  up.type = "button";
  up.onclick = () => {
    history.pushState(null, "", offlineAddress());
    showRoute();
    restorePaperLink();
  };
  const heading = node("h2", "", paper.title);
  const actions = node("div", "reader-actions");
  actions.append(link(t("查看卡片"), "#paper/" + paper.id, "action-secondary"));
  offlineFiles(actions, paper);
  header.append(heading, offlineNotice(paper), actions);
  reader.append(up, header);
  const pages = offline.docs[paper.id];
  const wantedPage = Number(requestedPage);
  const mappedPage = offlineMappedPage(pages, wantedPage);
  if (!pages?.some(page => typeof page.markdown === "string") ||
      (exactPage && typeof pages?.[mappedPage]?.markdown !== "string")) {
    reader.append(node("p", "feedback", paper.edition || paper.translation_pdf
      ? offlineText("此条目的译文为本地 PDF，请使用上方链接。", "Use the link above to access the local translation PDF.")
      : offlineText("此条目没有可离线阅读的译文。", "No translation is available offline for this entry.")));
    const readingPage = paper.edition?.pages.indexOf(wantedPage) ?? -1;
    const mapped = readingPage >= 0 ? readingPage : paper.translation_pdf ? mappedPage : -1;
    if (mapped >= 0) reader.append(node("p", "offline-note", offlineText(
      `原文第 ${wantedPage} 页对应译文 PDF 第 ${mapped + 1} 页。`, `Original page ${wantedPage} corresponds to translation PDF page ${mapped + 1}.`)));
    focusReaderPart(heading);
    return;
  }
  const controls = node("div", "offline-pages");
  const label = node("label", "", offlineText("译文（原文页码）", "Translation (original page)"));
  label.htmlFor = "offline-page";
  const picker = node("select");
  picker.id = "offline-page";
  const previous = node("button", "", t("上一页"));
  const next = node("button", "", t("下一页"));
  previous.type = next.type = "button";
  const section = node("section", "reader-section offline-entry");
  const title = node("h3");
  title.tabIndex = -1;
  title.setAttribute("aria-live", "polite");
  controls.append(label, picker, previous, next);
  reader.append(controls, section);
  const pageLabel = page => (page.range[0] === page.range[1] ? page.page : page.range.join("–")) + " · " + page.label;
  pages.forEach((page, index) => {
    const option = node("option", "", pageLabel(page));
    option.value = String(index);
    picker.append(option);
  });
  let current = 0;
  const select = (index, replaceHash = false) => {
    current = index;
    const page = pages[index];
    picker.value = String(index);
    previous.disabled = index === 0;
    next.disabled = index === pages.length - 1;
    title.textContent = pageLabel(page);
    const prose = typeof page.markdown === "string" ? renderRichText(page.markdown)
      : node("p", "", offlineText("此页请在译稿 PDF 中阅读。", "Read this page in the translated PDF."));
    prose.lang = "zh-CN";
    section.replaceChildren(title, prose);
    if (replaceHash) history.replaceState(null, "", offlineAddress(`#paper/${paper.id}/bilingual/${page.page}`));
  };
  const closest = wanted => {
    const covered = offlineMappedPage(pages, wanted);
    return covered >= 0 ? covered : pages.reduce((best, page, index) =>
      Math.abs(page.page - wanted) < Math.abs(pages[best].page - wanted) ? index : best, 0);
  };
  previous.onclick = () => select(current - 1, true);
  next.onclick = () => select(current + 1, true);
  picker.onchange = () => select(Number(picker.value), true);
  section.onclick = event => {
    const chip = event.target.closest("[data-jump-page]");
    if (!chip) return;
    select(closest(Number(chip.dataset.jumpPage)), true);
    title.focus();
  };
  select(exactPage ? mappedPage : closest(wantedPage || pages[0].page));
  focusReaderPart(heading);
}
function offlineRichAsset(parent, match) {
  const [, image, label, kind, key] = match;
  if (image && kind === "image" && Object.hasOwn(offline.images, key)) {
    const img = node("img");
    img.src = offline.images[key];
    img.alt = label;
    img.decoding = "async";
    parent.append(img);
  } else if (!image && kind === "pdf") parent.append(link(label, key));
  else parent.append(document.createTextNode(label));
}
'''


def adapt_reader(runtime):
    app = runtime["app.js"]
    app = between(app, "function link(", "function updateQuery(", "")
    app = between(app, "function sourceLocation(", "function focusReaderPart(", "")
    app = between(app, "  if (bilingualCleanup)", "  document.body.classList.toggle(", "")
    app = between(app, '  if (!excerptRoute && paper && routeSub === "bilingual" && /^pdf-(original|translation)$/.test(routePdf) && pdfFinder)',
                  '  if (!excerptRoute && paper && hasTranslation(paper) && routeSub === "bilingual"', '''  if (!excerptRoute && paper && routeSub === "bilingual" && /^pdf-(original|translation)$/.test(routePdf) &&
      location.hash.split("/").length === 5) {
    reader.append(offlinePdfResultNotice());
    if (offlineHasResultTranslation(paper, routePart, routePdf)) {
      renderBilingualReader(paper, reader, routePart, true);
      return;
    }
  }
''')
    app = once(app, '    renderBilingualReader(paper, reader);', '    renderBilingualReader(paper, reader, routePart);')
    app = once(app, '  if (language === "en") query.set("lang", "en");', '  query.set("lang", language);')
    app = once(app, '  const href = location.pathname + (query.size ? "?" + query : "") + hash;',
               '  const href = offlineAddress(hash, query.toString());')
    app = once(app, 'href !== location.pathname + location.search + location.hash', 'href !== location.href')
    if app.count('location.pathname + location.search') != 2:
        raise ExportError("内置阅读路由版本不匹配。")
    app = app.replace('location.pathname + location.search', 'offlineAddress()')
    app = between(app, '    const response = await fetch("data.json"', '    let storage;', '    originalData = offline.library;\n')
    app = once(app, '    setupLibraryUI();\n', '')
    app = once(app, '    $("repo-link").href = data.config.repository_url;\n', '')
    app = once(app, '  language = nextLanguage;',
               '  language = nextLanguage;\n  document.querySelector(".brand").href = "offline.html?lang=" + language;')
    app = once(app, '    loading.textContent =\n      t("知识库暂时无法加载。请刷新重试，或在 GitHub 查看卡片。");',
               '    loading.textContent = offlineText("知识库暂时无法加载。请重新导出离线入口。", "The library could not be loaded. Export the offline entry again.");')
    app = once(app, '    console.error(error);\n', '')
    app = between(app, '  if (paper.translation_pdf)\n    actions.append', '  head.append(actions);', '  offlineFiles(actions, paper);\n')
    app = once(app, '  head.append(actions);', '  head.append(actions, offlineNotice(paper));')
    app = once(app, 'paper.source.attachment + "#page=" + page', 'resolvePdfUrl(paper)')
    app = once(app, 'link(location.label + " ↗", location.href, "", true)', 'link(location.label, location.href)')
    app = once(app, '    const candidates = [];\n    if (jumpMatch)', r'''    const asset = rest.match(/(!?)\[([^\[\]\r\n]*)\]\(offline-(image|pdf):([^\r\n)]+)\)/);
    const candidates = [];
    if (asset) candidates.push({kind: "asset", index: pos + asset.index, end: pos + asset.index + asset[0].length, asset});
    if (jumpMatch)''')
    app = once(app, '    if (next.kind === "jump") {', '    if (next.kind === "asset") offlineRichAsset(parent, next.asset);\n    else if (next.kind === "jump") {')
    short = runtime["library-ui.js"].split('function showPersonalCard(', 1)[1].split('function setupLibraryUI()', 1)[0]
    short = between(short, '  if (paper.edition) controls.append', '  head.append(controls);', '''  if (hasTranslation(paper)) controls.append(link(offlineText("阅读译文 →", "Read translation →"), "#paper/" + paper.id + "/bilingual", "action-bilingual"));
  offlineFiles(controls, paper);
  controls.append(link(t("精读卡片"), "#paper/" + paper.id, "action-secondary"));
''')
    short = once(short, '  head.append(controls);', '  head.append(controls, offlineNotice(paper));')
    short = between(short, '      if (Number.isInteger(item.page)', '      excerptBoard?.attach(', '''      if (Number.isInteger(item.page) && item.page > 0) {
        section.append(link(cite, resolvePdfUrl(paper), "local-original"));
        if (paper.edition?.pages.includes(item.page) ||
            offline.docs[paper.id]?.some(page => page.range[0] <= item.page && item.page <= page.range[1]))
          section.append(link(offlineText("同页译文", "Translation for this page"), `#paper/${paper.id}/bilingual/${item.page}`, "local-original"));
      }
''')
    app = once(app, 'paper.has_fulltext_zh ? "双语对照全文 →" : "对照阅读 →"', '"对照阅读 →"')
    app = once(app, 't("对照阅读 →"), "#paper/" + paper.id', 'offlineText("阅读译文 →", "Read translation →"), "#paper/" + paper.id')
    excerpts = runtime.get("excerpts.js", "")
    return '"use strict";\n' + runtime["locale.js"] + "\n" + excerpts + "\n" + ADAPTER + "\nfunction showPersonalCard(" + short + "\n" + app


def fallback(pack, language, *, selection=False):
    libraries = pack["library"]
    verified = set(pack["pdfs"])
    seen = set()
    entries = []
    for entry in libraries["papers"] + libraries["briefs"] + libraries["reading_lists"]["references"]:
        if entry["id"] in seen:
            continue
        seen.add(entry["id"])
        paths = (entry.get("source", {}).get("attachment"), entry.get("edition", {}).get("url"), entry.get("translation_pdf"))
        files = []
        for path in paths:
            if path not in verified:
                continue
            group = path.split("/", 1)[0]
            label = PDF_TYPES[group] if language == "zh" else {
                "attachments": "Original PDF", "editions": "Reading edition PDF", "translations": "Translated PDF"}[group]
            filename = escape(path.rsplit("/", 1)[1])
            relative = escape(path)
            files.append(f'<div class="offline-file"><a href="{relative}" download="{filename}" '
                         f'target="_blank" rel="noopener noreferrer">{label}</a><code>{relative}</code></div>')
        title = entry.get("title_zh") if language == "zh" else None
        summary = entry.get("one_liner") or ""
        if language == "en":
            summary = (entry.get("translations", {}).get("en", {}).get("one_liner")
                       or entry.get("one_liner_en") or summary)
        links = "".join(files)
        if entry.get("source", {}).get("attachment_unavailable"):
            links += ("<p>本地原文 PDF 缺失或未通过校验，不提供链接。</p>" if language == "zh"
                      else "<p>The local original PDF is missing or failed verification, so no link is provided.</p>")
        elif not links:
            links = "<p>此条目未附本地 PDF。</p>" if language == "zh" else "<p>No local PDF is attached to this entry.</p>"
        excerpt = f"<p>{escape(summary)}</p>" if summary else ""
        entries.append(f'<li>{escape(title or entry["title"])}{excerpt}{links}</li>')
    help_text = ("启用 JavaScript 后可搜索、阅读卡片和逐页译文。这里仅列标题、简介和已附的本地 PDF。"
                 "浏览器可能下载 PDF；若忽略下载提示，会在新标签页打开，保留此页。"
                 "也可复制链接下方的相对路径，在离线入口所在文件夹内手动查找。" if language == "zh" else
                 "Enable JavaScript to search and read cards and translations. Only titles, summaries, and attached local PDFs are listed here. "
                 "Your browser may download the PDF or open it in a new tab, leaving this page open. "
                 "You can also copy the relative path below the link and find the file in the folder containing this offline entry.")
    if selection:
        help_text = ("此选读包不含 PDF。启用 JavaScript 后可搜索和阅读选中的卡片与文本译文。" if language == "zh" else
                     "This selection contains no PDFs. Enable JavaScript to search and read the selected cards and text translations.")
    return f'<noscript><section class="offline-fallback"><p class="feedback">{help_text}</p><ul>{"".join(entries)}</ul></section></noscript>'


def script_data(value):
    return json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":")).translate(
        str.maketrans({"<": r"\u003c", ">": r"\u003e", "&": r"\u0026"}))


def csp_hash(text):
    return "'sha256-" + base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii") + "'"


def make_html(runtime, pack, language, *, selection=False):
    script = adapt_reader(runtime)
    if selection:
        script = once(script, '    try { storage = window.localStorage; } catch { /* Storage can be unavailable in private sessions. */ }\n', '')
        script = once(script, '  try { window.localStorage.setItem("paper-atlas-language", language); } catch { /* Language switching also works without storage. */ }\n', '')
        script = once(script, '  return ["topic", "subtopic", "collection", "q", "type"].some((key) => state.has(key)) ? "" : "bilingual";',
                      '  return "";')
        script = once(script, '离线入口不联动原文；此条目没有本地原文附件。', '选读包不含任何 PDF；原文页码仅作定位参考。')
        script = once(script, 'Original-page sync is unavailable offline; this entry has no local original attachment.',
                      'This selection contains no PDFs. Original page numbers are for reference only.')
    script = once(script, 'preferredLanguage(location.search, storage)',
                  f'preferredLanguage(location.search, storage, "{language}")')
    script = once(script, 'function preferredLanguage(search, storage)', 'function preferredLanguage(search, storage, fallback)')
    script = once(script, 'return storage.getItem("paper-atlas-language") === "en" ? "en" : "zh";',
                  'const saved = storage.getItem("paper-atlas-language");\n    return saved === "en" || saved === "zh" ? saved : fallback;')
    script = once(script, '  } catch {\n    return "zh";\n  }', '  } catch {\n    return fallback;\n  }')
    if selection:
        script = once(script, 'const saved = storage.getItem("paper-atlas-language");',
                      'const saved = storage?.getItem("paper-atlas-language");')
        script = once(script, 'const nextLanguage = state.get("lang") === "en" ? "en" : "zh";',
                      f'const nextLanguage = preferredLanguage(location.search, undefined, "{language}");')
    style = runtime["style.css"] + runtime.get("excerpts.css", "") + OFFLINE_STYLE
    if re.search(r'</script\b|<!--', script, re.I) or re.search(r'</style\b', style, re.I):
        raise ExportError("内置脚本或样式含不安全的嵌入边界。")
    policy = (f"default-src 'none'; script-src {csp_hash(script)}; style-src {csp_hash(style)}; img-src data:; "
              "base-uri 'none'; form-action 'none'; object-src 'none'; connect-src 'none'; script-src-attr 'none'")
    index = runtime["index.html"]
    if selection:
        index = once(index, '    <link rel="stylesheet" href="excerpts.css" />\n', '')
    index = once(index, '    <meta charset="utf-8" />',
                 f'    <meta charset="utf-8" />\n    <meta http-equiv="Content-Security-Policy" content="{escape(policy, quote=False)}" />')
    if language == "en":
        index = once(index, '<html lang="zh-CN">', '<html lang="en">')
    index = once(index, '    <link rel="stylesheet" href="style.css" />', f'    <style>{style}</style>')
    index = once(index, 'class="brand" href="./"', 'class="brand" href="offline.html"')
    index = between(index, '        <a\n          id="repo-link"', '      </div>\n    </header>', '')
    index = between(index, '        <noscript>', '\n        <section id="library"',
                    '        ' + fallback(pack, language, selection=selection))
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    return between(index, '    <script src="locale.js"', '  </body>',
                   f'    <!--\n{license_text}--><script type="application/json" id="offline-data">{script_data(pack)}</script>\n'
                   f'    <script>{script}</script>\n')


def publish(fd, value, *, name="offline.html"):
    scratch = f"offline-{uuid4().hex}.tmp"
    mode = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    temp_fd = os.open(scratch, mode, 0o600, dir_fd=fd)
    try:
        with os.fdopen(temp_fd, "wb") as stream:
            stream.write(value)
        os.link(scratch, name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
    finally:
        os.unlink(scratch, dir_fd=fd)


def export(directory, language="zh"):
    target = Path(directory).absolute()
    if ".." in target.parts or language not in ("zh", "en"):
        raise ExportError("请显式指定实际构建目录及 zh 或 en。")
    try:
        with open_directory(None, target.parts[1:]) as fd:
            try:
                os.stat("offline.html", dir_fd=fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise ExportError("offline.html 已存在，不覆盖。")
            dist = Dist(fd)
            runtime = verified_runtime(dist)
            edition = Edition(dist)
            pack = edition.pack(dist.json("data.json", 12 * MIB))
            html = make_html(runtime, pack, language).encode("utf-8")
            if len(html) > 64 * MIB:
                raise ExportError("离线入口超过输出大小限制。")
            publish(fd, html)
            return (len(pack["library"]["papers"]), len(pack["library"]["briefs"]), len(edition.docs),
                    len(edition.pdfs), len(edition.images), edition.missing)
    except FileExistsError:
        raise ExportError("offline.html 已存在，不覆盖。") from None
    except (UnicodeError, TypeError, ValueError, KeyError, AttributeError, RecursionError, IndexError, OverflowError) as error:
        if isinstance(error, ExportError):
            raise
        raise ExportError("索引或翻译映射无效，或构建版本不兼容；未生成入口。") from None
    except OSError:
        raise ExportError("无法安全访问或写入构建目录；拒绝符号链接。") from None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", required=True, type=Path, help="已构建并获授权的本地目录（不能经过符号链接）")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh", help="首次打开时的默认界面语言")
    args = parser.parse_args()
    try:
        papers, briefs, docs, pdfs, images, missing = export(args.dist, args.lang)
    except ExportError as error:
        parser.exit(1, f"导出失败：{error}\n")
    print(f"已生成 offline.html：{papers} 张精读卡、{briefs} 张译文短卡、{docs} 份译文映射、"
          f"{pdfs} 个可访问的本地 PDF、{images} 张本地图；{missing} 个映射项不可用。")


if __name__ == "__main__":
    main()
