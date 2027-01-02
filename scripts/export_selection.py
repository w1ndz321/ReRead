#!/usr/bin/env python3
"""Export explicitly selected cards from a public built ReRead dist to an offline ZIP."""
from __future__ import annotations

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import re
import stat
from string import punctuation
from zipfile import ZIP_STORED, ZipFile, ZipInfo

if __package__:
    from . import export_offline as offline
    from .kb import SECTIONS, TYPES
else:
    import export_offline as offline
    from kb import SECTIONS, TYPES


CARD_FIELDS = "id title title_zh authors year paper_type one_liner one_liner_en added_at"
ENTRY = "offline.html"
MANIFEST = "manifest.json"
PUNCTUATION = re.escape(punctuation)
ESCAPED = re.compile(rf"\\([{PUNCTUATION}])")
INLINE_START = re.compile(rf"\\[{PUNCTUATION}]|!?\[")
INLINE_SPACE = re.compile(r"[ \t]*")
TITLE_END = {'"': '"', "'": "'", "(": ")"}
RICH_EMAIL = re.compile(rf"{offline.EMAIL.pattern}|[a-zA-Z0-9._%+\-]+")
IMAGE_LABEL_BRACKETS = str.maketrans("[]", "［］")


def valid_id(value):
    return isinstance(value, str) and len(value) <= 105 and re.fullmatch(offline.SLUG, value) is not None


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise offline.ExportError("索引或译文含重复 JSON 字段。")
        result[key] = value
    return result


def array(value):
    if not isinstance(value, list):
        raise offline.ExportError("卡片索引或译文列表格式无效。")
    return value


def selected_rows(index, ids):
    config = offline.select(index["config"], "personal")
    if config.get("personal"):
        raise offline.ExportError("选读包只接受获准分享的公开静态构建产物。")
    registry = {}
    for group in ("papers", "briefs"):
        for row in array(index[group]):
            paper_id = offline.select(row, "id").get("id")
            if not valid_id(paper_id):
                raise offline.ExportError("索引含无效卡片 ID。")
            if paper_id in registry:
                raise offline.ExportError("索引含重复卡片 ID（包括精读卡与译文短卡之间）。")
            registry[paper_id] = (group, row)
    selection = {"papers": [], "briefs": []}
    for paper_id in sorted(ids):
        if paper_id not in registry:
            raise offline.ExportError("请求包含未知卡片 ID；文献索引条目不是卡片。")
        group, row = registry[paper_id]
        selection[group].append(project_card(row, group))
    return selection


def project_card(row, group):
    result = offline.clean_index_fields(row, CARD_FIELDS)
    if (not {"title", "authors", "year", "paper_type", "one_liner", "added_at"}.issubset(result)
            or not result["title"].strip() or result["paper_type"] not in TYPES):
        raise offline.ExportError("选中卡片缺少有效的文献信息。")
    source = offline.select(row["source"], "format page_count sha256")
    if "format" in source and source["format"] not in ("pdf", "html", "text"):
        raise offline.ExportError("选中卡片的来源格式无效。")
    if "page_count" in source and not offline.valid_page(source["page_count"]):
        raise offline.ExportError("选中卡片的原文页数无效。")
    result["source"] = source
    result.update(topics=[], subtopics=[], collections=[])
    result["source_pages"] = offline.clean_index_fields(row, "source_pages").get("source_pages", [])
    result.update(offline.select(row, "translation_scope has_fulltext_zh"))
    if group == "papers":
        project_sections(row, result)
    else:
        result.update(offline.clean_index_fields(row, "context context_en"))
        if not result.get("context", "").strip():
            raise offline.ExportError("选中译文短卡缺少正文要点。")
        result.setdefault("context_en", result["context"])
        result.setdefault("one_liner_en", result["one_liner"])
    if "card" in row:
        raw = row["card"]
        card = offline.clean_index_fields(raw, "summary type")
        for name, fields in (("sections", "heading text"), ("claims", "claim test result limit")):
            card[name] = []
            for item in array(raw[name]):
                projected = offline.clean_index_fields(item, fields)
                if "page" in item:
                    if not offline.valid_page(item["page"]):
                        raise offline.ExportError("选中短卡的页码无效。")
                    projected["page"] = item["page"]
                card[name].append(projected)
        result["card"] = card
    return result


def project_sections(row, result):
    result["sections"] = offline.select(row["sections"], " ".join(SECTIONS))
    if not result["sections"]:
        raise offline.ExportError("选中精读卡缺少卡片正文。")
    evidence = {}
    for item in array(row.get("evidence", [])):
        locator = offline.clean_index_fields(item, "id locator")
        key = locator["id"]
        if not re.fullmatch(r"[ep][1-9][0-9]{0,5}", key) or key in evidence or not offline.valid_page(item["page"]):
            raise offline.ExportError("选中卡片的证据 ID 或页码无效。")
        evidence[key] = {**locator, "page": item["page"]}
    for key, item in result["sections"].items():
        text = offline.select(item, "text")["text"]
        refs = array(item.get("evidence", []))
        if any(not isinstance(ref, str) or ref not in evidence for ref in refs):
            raise offline.ExportError("选中卡片的证据引用无效。")
        result["sections"][key] = {"text": text, "evidence": refs}
    result["evidence"] = list(evidence.values())
    english = offline.select(row.get("translations", {}), "en").get("en")
    if english is not None:
        view = offline.select(english, "source_sha256")
        digest = result["source"].get("sha256")
        if offline.valid_digest(digest) and view.get("source_sha256") == digest:
            keys = tuple(result["sections"])
            sections = offline.select(english["sections"], " ".join(keys))
            locators = offline.clean_index_fields(english.get("locators", {}), " ".join(evidence))
            if set(sections) != set(keys):
                raise offline.ExportError("选中卡片的英文版本缺少对应章节。")
            view.update(one_liner=offline.clean_text(english["one_liner"]), sections=sections, related={},
                        locators={key: locators.get(key, item["locator"]) for key, item in evidence.items()})
            result["translations"] = {"en": view}


def inline_end(text, start, closing, *, before_title=False):
    """Stop at the closing delimiter, a title separator, or the next recovery point."""
    depth = 0
    pos = start
    while pos < len(text):
        char = text[pos]
        if char in "\r\n[" or text.startswith("![", pos):
            break
        if char == "\\" and (escape := ESCAPED.match(text, pos)):
            pos = escape.end()
            continue
        if char == closing:
            if not depth:
                break
            depth -= 1
        elif closing == ")" and char == "(":
            depth += 1
        elif before_title and not depth and char in " \t":
            following = INLINE_SPACE.match(text, pos).end()
            if text[following:following + 1] in TITLE_END:
                break
            pos = following
            continue
        pos += 1
    return pos


def inline_target(text, pos):
    start = INLINE_SPACE.match(text, pos).end()
    if text.startswith("<", start):
        start += 1
        end = inline_end(text, start, ">")
        if not text.startswith(">", end):
            return end, None
        pos = end + 1
        target = text[start:end]
    else:
        pos = inline_end(text, start, ")", before_title=True)
        target = text[start:pos].rstrip(" \t")
    following = INLINE_SPACE.match(text, pos).end()
    if following > pos and (closing := TITLE_END.get(text[following:following + 1])):
        title_end = inline_end(text, following + 1, closing)
        if not text.startswith(closing, title_end):
            return title_end, None
        following = INLINE_SPACE.match(text, title_end + 1).end()
    if not text.startswith(")", following):
        return following, None
    return following + 1, ESCAPED.sub(r"\1", target)


def inline_links(text):
    """Yield supported same-line links and images without rescanning failed spans."""
    pos = 0
    while marker := INLINE_START.search(text, pos):
        pos = marker.end()
        if marker[0].startswith("\\"):
            continue
        label_end = inline_end(text, pos, "]")
        if not text.startswith("](", label_end):
            pos = label_end
            continue
        label_start = pos
        pos, target = inline_target(text, label_end + 2)
        if target is not None:
            label = ESCAPED.sub(r"\1", text[label_start:label_end])
            yield marker.start(), pos, marker[0] == "![", label, target


def redact_rich_text(text):
    """Keep the existing redaction, consuming whole unmatched ASCII runs at once."""
    if "@" not in text:
        return text
    return RICH_EMAIL.sub(lambda match: "[地址省略]" if "@" in match[0] else match[0], text)


class Selection(offline.Edition):
    def pdf(self, *_args, **_kwargs):
        return ""

    def translation(self, record, copy, paper_id):
        scope = record.get("translation_scope")
        fulltext = record.get("has_fulltext_zh", False)
        if (scope is not None and scope not in ("full", "body", "annotated")) or type(fulltext) is not bool:
            raise offline.ExportError("选中卡片的译文范围无效。")
        if scope is None and not fulltext:
            return
        doc = self.dist.json(f"translations/{paper_id}.json", 8 * offline.MIB, object_pairs_hook=unique_object)
        digest = copy["source"].get("sha256")
        if doc.get("id") != paper_id or not digest or doc.get("source_sha256") != digest:
            raise offline.ExportError("选中译文的标识或来源版本与索引不一致。")
        raw_pages = array(doc["pages"])
        if not raw_pages:
            raise offline.ExportError("选中译文缺少页映射。")
        pages = []
        previous = 0
        previous_pdf_only = False
        pdf_mapping = offline.valid_digest(doc.get("pdf_sha256"))
        for page in raw_pages:
            item = offline.select(page, "page label markdown source_range")
            number = item["page"]
            bounds = array(item.get("source_range", [number, number]))
            if (len(bounds) != 2 or not all(map(offline.valid_page, [number, *bounds]))
                    or not bounds[0] <= number <= bounds[1] <= copy["source"].get("page_count", 999999)):
                raise offline.ExportError("选中译文的页码映射无效。")
            pdf_only = "markdown" not in item
            if number < previous or (number == previous and not (pdf_only and previous_pdf_only)):
                raise offline.ExportError("选中译文的页码顺序错误，或文本页码重复。")
            previous, previous_pdf_only = number, pdf_only
            if pdf_only:
                if not pdf_mapping:
                    raise offline.ExportError("选中译文的页映射缺少文本。")
                continue
            label, markdown = offline.clean_text(item["label"]), item["markdown"]
            if not label.strip() or not isinstance(markdown, str) or not markdown.strip():
                raise offline.ExportError("选中译文的文本页标签或内容无效。")
            pages.append({"page": number, "range": bounds, "label": label, "markdown": markdown})
        if pages:
            self.docs[paper_id] = pages
            copy["translation_scope"] = scope or "full"

    def rich(self, value, paper_id):
        if not isinstance(value, str):
            raise offline.ExportError("索引或翻译文字格式无效。")
        if len(value) > 256 * 1024:
            raise offline.ExportError("单段选中卡片或译文超过 256 Ki 字符限制。")
        image_path = re.compile(rf"(?:figures|assets|translations)/{re.escape(paper_id)}/{offline.COMPONENT}")
        parts = []
        previous = 0
        for start, end, image, label, target in inline_links(value):
            parts.append(value[previous:start])
            previous = end
            if image:
                if not image_path.fullmatch(target):
                    continue
                key = self.image(target)
                if key is not None:
                    alt = redact_rich_text(label).translate(IMAGE_LABEL_BRACKETS)
                    label = f"![{alt}](offline-image:{key})"
            elif target.strip().startswith("#paper/"):
                continue
            parts.append(label)
        parts.append(value[previous:])
        return redact_rich_text("".join(parts))


def archive_bytes(pack, html, language, missing):
    library = pack["library"]
    manifest = {
        "schema_version": 1, "language": language, "pdfs": 0,
        "cards": [{"id": card["id"], "kind": kind, "translation_pages": len(pack["docs"].get(card["id"], []))}
                  for group, kind in (("papers", "paper"), ("briefs", "brief")) for card in library[group]],
        "embedded_images": len(pack["images"]), "unavailable_images": missing,
        "entry": {"path": ENTRY, "bytes": len(html), "sha256": hashlib.sha256(html).hexdigest()},
    }
    content = (json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    output = BytesIO()
    with ZipFile(output, "w", compression=ZIP_STORED) as archive:
        for name, data in ((ENTRY, html), (MANIFEST, content)):
            member = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            member.create_system = 3
            member.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(member, data)
    return output.getvalue(), manifest


def export(directory, output, ids, language="zh"):
    ids = tuple(ids)
    if not ids or not all(map(valid_id, ids)):
        raise offline.ExportError("请指定一个或多个有效的卡片 ID（小写 ASCII 字母、数字和连字符）。")
    if len(set(ids)) != len(ids):
        raise offline.ExportError("请求包含重复卡片 ID。")
    target, destination = Path(directory).absolute(), Path(output).absolute()
    name = destination.name
    if (".." in target.parts or ".." in destination.parts or language not in ("zh", "en")
            or not name.lower().endswith(".zip") or not name[:-4].strip(" .")
            or re.search(r'[<>:"/\\|?*\x00-\x1f\x7f]', name)
            or re.fullmatch(r"(?:con|prn|aux|nul|com[1-9¹²³]|lpt[1-9¹²³])", name.split(".")[0].rstrip().lower())):
        raise offline.ExportError("请指定实际构建目录、可移植的 .zip 输出文件名及 zh 或 en。")
    if destination.is_relative_to(target):
        raise offline.ExportError("请将 ZIP 输出到构建目录之外。")
    try:
        with offline.open_directory(None, target.parts[1:]) as dist_fd:
            info = os.fstat(dist_fd)
            return export_to(dist_fd, destination, (info.st_dev, info.st_ino), ids, language)
    except FileExistsError:
        raise offline.ExportError("输出 ZIP 已存在，不覆盖。") from None
    except OSError:
        raise offline.ExportError("无法安全访问或发布 ZIP；目录不能经过符号链接，输出文件系统须支持硬链接。") from None
    except (ValueError, TypeError, KeyError, AttributeError, RecursionError, IndexError, OverflowError) as error:
        if isinstance(error, offline.ExportError):
            raise
        raise offline.ExportError("索引、选中卡片或译文格式无效，或构建版本不兼容；未生成 ZIP。") from None


def export_to(dist_fd, destination, excluded, ids, language):
    name = destination.name
    with offline.open_directory(None, destination.parent.parts[1:], excluded=excluded) as output_fd:
        try:
            os.stat(name, dir_fd=output_fd, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            raise FileExistsError
        dist = offline.Dist(dist_fd)
        index = dist.json("data.json", 12 * offline.MIB, object_pairs_hook=unique_object)
        rows = selected_rows(index, ids)
        del index
        runtime = offline.verified_runtime(dist, excerpts=False)
        selection = Selection(dist)
        pack = selection.pack({**rows, "config": {"name": "ReRead"}, "sections": SECTIONS,
                               "reading_lists": {"lists": {}, "references": []}})
        html = offline.make_html(runtime, pack, language, selection=True).encode("utf-8")
        if len(html) > 64 * offline.MIB:
            raise offline.ExportError("选读包入口超过输出大小限制。")
        payload, manifest = archive_bytes(pack, html, language, selection.missing)
        offline.publish(output_fd, payload, name=name)
        return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", required=True, type=Path, help="已构建且获准分享的公开本地目录")
    parser.add_argument("--output", required=True, type=Path, help="构建目录之外、尚不存在的 .zip 文件")
    parser.add_argument("--lang", choices=("zh", "en"), default="zh", help="默认界面语言")
    parser.add_argument("ids", nargs="+", metavar="ID", help="精读卡或译文短卡 ID，以空格分隔")
    args = parser.parse_args()
    try:
        manifest = export(args.dist, args.output, args.ids, args.lang)
    except offline.ExportError as error:
        parser.exit(1, f"选读包导出失败：{error}\n")
    print(f"已生成选读 ZIP：{len(manifest['cards'])} 张卡，"
          f"{sum(card['translation_pages'] for card in manifest['cards'])} 页文本译文，"
          f"{manifest['embedded_images']} 张内嵌图；{manifest['unavailable_images']} 张图不可用；0 个 PDF。")


if __name__ == "__main__":
    main()
