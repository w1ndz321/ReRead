#!/usr/bin/env python3
"""ReRead personal library. Run inside the folder created by the AI assistant."""
import argparse
from pathlib import Path
from library import Library, MODES, TYPES, LIMIT, download, require


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    new = sub.add_parser("add", help="导入 PDF，保存阅读偏好")
    source = new.add_mutually_exclusive_group(required=True)
    source.add_argument("--pdf", type=Path)
    source.add_argument("--url")
    new.add_argument("--id")
    prep = sub.add_parser("prepare", help="提取原文，合成阅读指令，准备草稿")
    prep.add_argument("id")
    for command in (new, prep):
        command.add_argument("--mode", choices=MODES)
        command.add_argument("--type", choices=(*TYPES, "auto"))
        command.add_argument("--focus")
    finish = sub.add_parser("finish", help="核对证据与页码，输出卡片或译稿")
    finish.add_argument("id")
    finish.add_argument("--replace", action="store_true", help="修订现有成果")
    sub.add_parser("list")
    sub.add_parser("validate")
    serve = sub.add_parser("serve", help="只在本机打开个人库")
    serve.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    try:
        lib = Library(Path(__file__).parent)
        if args.command == "add":
            if args.pdf:
                require(args.pdf.stat().st_size <= LIMIT, "PDF 超过 80 MB。")
                data, name = args.pdf.read_bytes(), args.pdf.name
            else:
                data, name = download(args.url), args.url.split("/")[-1] + ".pdf"
            meta, new = lib.add(data, name, args.id, args.mode, args.type or "auto", args.focus or "", args.url or "")
            print(meta["id"], "已导入" if new else "已有同版原文，使用此 id 继续")
            print(lib.prepare(meta["id"], args.type, args.mode, args.focus))
        elif args.command == "prepare":
            print(lib.prepare(args.id, args.type, args.mode, args.focus))
        elif args.command == "finish":
            for path in lib.finish(args.id, args.replace):
                print(path)
        elif args.command == "list":
            for p in lib.index()["papers"]:
                print(p["id"], p["title"], "卡片" if p.get("card") else "", "译本" if p.get("edition") else "")
        elif args.command == "validate":
            print(f"已检查 {lib.validate()} 篇论文")
        else:
            from reader_server import serve
            serve(lib, args.port)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
