"""Local PDF store. One directory per source version. No remote services."""
from datetime import date
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import re
import tempfile
import unicodedata
from urllib.parse import urlparse
from urllib.request import Request, urlopen

TYPES = ("method", "benchmark", "discovery")
MODES = ("card", "bilingual", "both")
PROMPTS = ("focus", *TYPES, "translation")
LIMIT = 80 * 1024 * 1024
ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
TITLE = {"method": "方法", "benchmark": "评测基准", "discovery": "发现与实证"}


def require(test, message):
    if not test:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = value if isinstance(value, bytes) else (
        value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False) + "\n"
    ).encode()
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(data)
    os.replace(temp.name, path)


def digest(data):
    return sha256(data).hexdigest()


def normalized(text):
    return "".join(unicodedata.normalize("NFKC", text).split()).replace("\u00ad", "")


def pdf_reader(data):
    try:
        from pypdf import PdfReader
    except ImportError as error:
        raise ValueError("请先运行 python -m pip install -r requirements.txt") from error
    try:
        pdf = PdfReader(BytesIO(data))
        if pdf.is_encrypted or not len(pdf.pages):
            raise ValueError()
        return pdf
    except Exception as error:
        raise ValueError("PDF 为空、加密或损坏，请提供可打开的原文。") from error


def download(url):
    # Only invoked by the CLI in response to a source URL. The browser never
    # passes arbitrary URLs to a server-side fetch.
    address = urlparse(url)
    require(address.scheme == "https" and address.hostname and not address.username, "请使用官方 HTTPS 链接。")
    target = re.sub(r"^https://arxiv\.org/abs/", "https://arxiv.org/pdf/", url)
    with urlopen(Request(target, headers={"User-Agent": "ReRead/1.0"}), timeout=60) as response:
        require(response.url.startswith("https://"), "重定向目标需为 HTTPS。")
        return response.read(LIMIT + 1)


class Library:
    def __init__(self, root):
        self.root = Path(root).resolve()
        require((self.root / "library.json").is_file(), "请先在独立目录创建个人库。")
        self.papers = self.root / "papers"
        self.work = self.root / ".work"
        self.prompts = self.root / "prompts"
        for path in (self.papers, self.work, self.prompts):
            require(not path.is_symlink(), "库目录不能是符号链接。")

    def folder(self, pid):
        require(isinstance(pid, str) and ID.fullmatch(pid) and len(pid) <= 90, "论文 id 请使用小写字母、数字和连字符。")
        for base in (self.papers, self.work):
            require(not (base / pid).is_symlink(), "论文目录不能是符号链接。")
        return self.papers / pid

    @property
    def config(self):
        return read(self.root / "library.json")

    def settings(self):
        return {**self.config, "prompts": {k: (self.prompts / f"{k}.md").read_text(encoding="utf-8") for k in PROMPTS}}

    def configure(self, value):
        name, author, default = value["name"].strip(), value["author"].strip(), value["default_mode"]
        require(name and max(len(name), len(author)) <= 64 and default in MODES, "请检查库名、署名和默认阅读方式。")
        for key in PROMPTS:
            text = value["prompts"][key]
            require(isinstance(text, str) and len(text) <= 32000 and (key == "focus" or text.strip()), "分类提示词不得为空，单项限 32,000 字。")
        for key in PROMPTS:
            put(self.prompts / f"{key}.md", value["prompts"][key])
        put(self.root / "library.json", {**self.config, "name": name, "author": author, "default_mode": default})

    def records(self):
        for path in sorted(self.papers.glob("*/meta.json")):
            if path.parent.is_symlink() or path.is_symlink():
                continue
            record = read(path)
            require(self.folder(record["id"]) == path.parent, "论文目录名与 id 不符。")
            yield record

    def add(self, data, filename, pid=None, mode=None, kind="auto", focus="", url=""):
        mode = mode or self.config["default_mode"]
        require(mode in MODES and kind in (*TYPES, "auto"), "阅读方式或论文类型不正确。")
        require(len(data) <= LIMIT and data.startswith(b"%PDF-"), "请选择不超过 80 MB 的 PDF 原文。")
        require(isinstance(focus, str) and len(focus) <= 4000, "单篇关注点限 4,000 字。")
        sha = digest(data)
        for existing in self.records():
            if existing["sha256"] == sha:
                return existing, False
        pdf = pdf_reader(data)
        title = (pdf.metadata.title if pdf.metadata else "") or Path(filename).stem or "未命名论文"
        slug = re.sub("[^a-z0-9]+", "-", Path(filename).stem.lower()).strip("-")[:42].strip("-")
        pid = pid or (slug or "paper") + "-" + sha[:8]
        dest = self.folder(pid)
        require(not dest.exists(), "同名记录已存在。请更换 id，原版及译稿会保留。")
        meta = {"id": pid, "sha256": sha, "title": str(title)[:400], "authors": [], "year": None,
                "tags": [], "type": kind, "mode": mode, "url": url, "created": str(date.today()),
                "pages": len(pdf.pages)}
        dest.mkdir(parents=True)
        put(dest / "paper.pdf", data)
        put(dest / "focus.md", focus)
        put(dest / "meta.json", meta)
        return meta, True

    def source(self, pid):
        folder = self.folder(pid)
        meta = read(folder / "meta.json")
        data = (folder / "paper.pdf").read_bytes()
        require(meta["id"] == pid and digest(data) == meta["sha256"], "原始 PDF 版本发生变化，请独立导入新版。")
        return meta, pdf_reader(data)

    def extract(self, pid):
        meta, pdf = self.source(pid)
        pages = [page.extract_text() or "" for page in pdf.pages]
        require(len(pages) == meta["pages"], "原文页数不匹配。")
        put(self.work / pid / "source.txt", "\n\n".join(
            f"=== PAGE {n} ===\n{text}" for n, text in enumerate(pages, 1)))
        require(any(text.strip() for text in pages), "未提取到正文，请先 OCR 后核对原文。")
        return meta, pages

    def prepare(self, pid, kind=None, mode=None, focus=None):
        folder, temp = self.folder(pid), self.work / pid
        meta, pages = self.extract(pid)
        previous = read(temp / "request.json") if (temp / "request.json").is_file() else {}
        mode, kind = mode or previous.get("mode", meta["mode"]), kind or previous.get("type", meta["type"])
        require(mode in MODES, "请指定阅读方式。")
        require(kind in (*TYPES, "auto"), "请指定论文类型。")
        if focus is not None:
            require(len(focus) <= 4000, "单篇关注点限 4,000 字。")
            put(folder / "focus.md", focus)
        if kind == "auto" and mode != "bilingual":
            put(temp / "request.json", {"mode": mode, "type": kind})
            return "请先阅读 source.txt，按主要贡献用 --type method、benchmark 或 discovery 再运行 prepare。"
        prompt = self.instructions(folder, mode, kind)
        put(temp / "instructions.md", prompt)
        # Keep drafts on retries. Switching from card to translation must not
        # erase either already-finished work or uncommitted translation pages.
        request = {"mode": mode, "type": kind, "sha256": meta["sha256"],
                   "prompt_sha256": digest(prompt.encode())}
        if request != previous:
            for name in ("card.json", "translation.json"):
                if (temp / name).is_file():
                    draft = read(temp / name)
                    draft["reviewed"] = False
                    put(temp / name, draft)
        put(temp / "request.json", request)
        if not (temp / "metadata.json").exists():
            put(temp / "metadata.json", {k: meta[k] for k in ("title", "authors", "year", "tags")})
        if mode != "bilingual" and not (temp / "card.json").exists():
            put(temp / "card.json", {"summary": "", "sections": [
                {"heading": "", "text": "", "page": 1, "quote": ""}], "claims": [], "reviewed": False})
        if mode != "card" and not (temp / "translation.json").exists():
            put(temp / "translation.json", {"pages": [
                {"page": n, "kind": "text", "markdown": "", "quote": ""}
                for n in range(1, len(pages)+1)], "reviewed": False})
        return str(temp / "instructions.md")

    def instructions(self, folder, mode, kind):
        prefs = self.settings()["prompts"]
        settings = [("通用偏好", prefs["focus"])]
        if mode != "bilingual":
            settings.append((TITLE[kind], prefs[kind]))
        if mode != "card":
            settings.append(("逐页翻译", prefs["translation"]))
        settings.append(("本篇优先", (folder / "focus.md").read_text(encoding="utf-8")))
        return "\n\n".join(f"## {k}\n\n{v.strip()}" for k, v in settings if v.strip()) + "\n"

    def finish(self, pid, replace=False):
        folder, temp = self.folder(pid), self.work / pid
        meta, pages = self.extract(pid)
        req = read(temp / "request.json")
        mode, kind = req["mode"], req["type"]
        require(mode in MODES and (kind in TYPES or (kind == "auto" and mode == "bilingual")), "请重新准备阅读任务。")
        require(req["sha256"] == meta["sha256"] and req["prompt_sha256"] ==
                digest((temp / "instructions.md").read_bytes()) == digest(self.instructions(folder, mode, kind).encode()),
                "阅读来源或提示词已变动，请重新运行 prepare。")
        info = read(temp / "metadata.json")
        require(isinstance(info["title"], str) and info["title"].strip(), "请核对标题。")
        require(all(isinstance(info[key], list) and all(isinstance(x, str) and x.strip() for x in info[key])
                    for key in ("authors", "tags")), "作者与标签须为文字列表。")
        require(info["year"] is None or (type(info["year"]) is int and 1000 <= info["year"] <= 9999), "年份应为整数或 null。")
        meta.update({k: info[k] for k in ("title", "authors", "year", "tags")})
        meta.update(type=kind, mode=mode)
        revision = {"source_sha256": meta["sha256"], "prompt_sha256": req["prompt_sha256"],
                    "date": str(date.today()), "author": self.config["author"]}
        outputs = {}
        if mode != "bilingual":
            card = read(temp / "card.json")
            check_card(card, pages)
            card.update(revision, type=kind)
            outputs["card.json"] = card
            outputs["card.md"] = markdown_card(meta, card)
        if mode != "card":
            tr = read(temp / "translation.json")
            check_translation(tr, pages)
            tr.update(revision)
            outputs["translation.json"] = tr
            if mode == "bilingual" and (folder / "card.json").is_file():
                # A translation upgrade must leave a previously verified card intact.
                require(meta["title"] == read(folder / "meta.json")["title"],
                        "补译时请沿用现有标题。如需更名，请同时更新短卡。")
        if not replace:
            require(not any((folder / k).exists() for k in outputs) and not (
                mode != "card" and (folder / "zh.pdf").exists()), "已有同类成果，未覆盖。确认修订时再加 --replace。")
        if mode != "card":
            if __package__:
                from .typeset import render
            else:
                from typeset import render
            pdf = self.source(pid)[1]
            result = render(folder, tr["pages"], pdf, meta["title"])
            tr["pdf_sha256"] = digest(result)
            outputs["zh.pdf"] = result
        for key, content in outputs.items():
            put(folder / key, content)
        put(folder / "meta.json", meta)
        return [folder / k for k in outputs]

    def index(self):
        root_stat = self.root.stat()
        identity = [str(self.root), root_stat.st_dev, root_stat.st_ino, getattr(root_stat, "st_birthtime", None)]
        scope = digest(json.dumps(identity).encode())
        config = {"personal": True, "excerpt_scope": scope, **{key: self.config[key] for key in ("name","author","default_mode")},
                  "research_topic": self.config["name"], "repository_url": "", "topics": {}, "subtopics": {},
                  "collections": {}, "axes": {}, "topic_aliases": {}, "subtopic_aliases": {}, "topic_guides": {}}
        papers = []
        for meta in self.records():
            pid = meta["id"]
            folder = self.folder(pid)
            entry = {"id": pid, "title": meta["title"], "year": meta["year"], "authors": meta["authors"],
                     "tags": meta["tags"], "added_at": meta["created"], "paper_type": meta["type"],
                     "mode": meta["mode"], "topics": [], "collections": [], "subtopics": [], "related": [],
                     "source": {"attachment": f"papers/{pid}/paper.pdf", "page_count": meta["pages"],
                                "sha256": meta["sha256"], "format": "pdf"}}
            card = tr = None
            if (folder / "card.json").is_file():
                card = read(folder / "card.json")
                entry["card"] = {"summary": card["summary"], "author": card["author"]}
                for key in ("sections", "claims"):
                    entry["card"][key] = [{k: v for k, v in item.items() if k != "quote"} for item in card.get(key, [])]
            if (folder / "zh.pdf").is_file() and (folder / "translation.json").is_file():
                tr = read(folder / "translation.json")
                entry["edition"] = {"scope": "full", "url": f"papers/{pid}/zh.pdf?v=" + tr["pdf_sha256"][:12],
                                    "pages": [p["page"] for p in tr["pages"]],
                                    "sizes": [p["size"] for p in tr["pages"]]}
                entry["edition"]["width"], entry["edition"]["height"] = entry["edition"]["sizes"][0]
                entry["has_fulltext_zh"] = True
            if card and card.get("source_sha256") == meta["sha256"] and (not tr or tr.get("source_sha256") == meta["sha256"]):
                paths = [folder / "paper.pdf"] + ([folder / "zh.pdf"] if tr else [])
                if all(path.is_file() and not path.is_symlink() for path in paths):
                    stamps = [(part.st_size, part.st_mtime_ns) for part in (path.stat() for path in paths)]
                    version = [scope, entry, stamps, tr["pdf_sha256"] if tr else None]
                    entry["excerpt_revision"] = digest(json.dumps(version, ensure_ascii=False, sort_keys=True).encode())
            papers.append(entry)
        return {"config": config, "papers": papers, "sections": {}}

    def validate(self):
        for meta in self.records():
            pid = meta["id"]
            folder = self.folder(pid)
            if not any((folder / filename).exists() for filename in ("card.json", "translation.json", "zh.pdf")):
                self.source(pid)
                continue
            _, pages = self.extract(pid)
            if (folder / "card.json").exists():
                card = read(folder / "card.json")
                require(card["source_sha256"] == meta["sha256"], "卡片来源不符。")
                check_card(card, pages)
                require(markdown_card(meta, card) == (folder / "card.md").read_text(encoding="utf-8"), "Markdown 卡片未同步。")
            if (folder / "translation.json").exists() or (folder / "zh.pdf").exists():
                tr = read(folder / "translation.json")
                check_translation(tr, pages)
                require(tr["source_sha256"] == meta["sha256"], "译稿来源不符。")
                data = (folder / "zh.pdf").read_bytes()
                require(tr["pdf_sha256"] == digest(data) and len(pdf_reader(data).pages) == len(pages), "中文 PDF 版本或页数不符。")
        return len(self.index()["papers"])


def check_anchor(item, pages):
    page = item["page"]
    require(type(page) is int and 1 <= page <= len(pages), "原文页码越界。")
    quote = item.get("quote")
    require(isinstance(quote, str) and len(normalized(quote)) >= 8 and normalized(quote) in normalized(pages[page-1]),
            f"第 {page} 页找不到原文摘录。")


def check_card(card, pages):
    require(card.get("reviewed") is True and isinstance(card["summary"], str) and card["summary"].strip(), "卡片还没有摘要或尚未复核。")
    require(isinstance(card["sections"], list) and card["sections"], "卡片缺少正文。")
    require(isinstance(card.get("claims", []), list), "请逐项填写主张和实验。")
    for name, fields in (("sections", ("heading","text")), ("claims", ("claim","test","result","limit"))):
        for item in card.get(name, []):
            require(all(isinstance(item.get(k), str) and item[k].strip() for k in fields), "卡片字段缺失。")
            check_anchor(item, pages)


def check_translation(tr, pages):
    require(tr.get("reviewed") is True and isinstance(tr["pages"], list) and len(tr["pages"]) == len(pages),
            "请逐页翻译、复核后再生成中文 PDF。")
    for n, item in enumerate(tr["pages"], 1):
        require(item["page"] == n and type(item["page"]) is int and
                type(item.get("columns", 1)) is int and item.get("columns", 1) in (1, 2), f"请核对第 {n} 页页码和栏数。")
        kind, text = item.get("kind", "text"), item["markdown"]
        require(kind in ("text", "references", "figure") and isinstance(text, str) and text.strip(), f"第 {n} 页为空或类型错误。")
        require(kind == "references" or re.search(r"[\u3400-\u9fff]", text), f"第 {n} 页缺少中文内容。")
        if kind == "figure" and not normalized(pages[n-1]):
            require("![" in text, "纯图片页须提供图片和中文图注。")
        else:
            check_anchor(item, pages)


def markdown_card(meta, card):
    lines = ["# " + meta["title"], "", card["summary"]]
    for item in card["sections"]:
        lines += ["", "## " + item["heading"], "", item["text"], "", anchor(item)]
    for item in card.get("claims", []):
        lines += ["", "## " + item["claim"], "", item["test"], "", item["result"], "", item["limit"], "", anchor(item)]
    if card.get("author"):
        lines += ["", "整理人 · " + card["author"]]
    return "\n".join(lines) + "\n"


def anchor(item):
    return f"[原文第 {item['page']} 页](paper.pdf#page={item['page']})"
