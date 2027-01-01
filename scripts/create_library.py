#!/usr/bin/env python3
"""Create a standalone, local ReRead library without copying any demo records."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
# Allow-list distribution files so local work, Git history, papers and credentials
# can never become part of the public starter archive by accident.
TEMPLATE = (
    "AGENTS.md", "README.md", "gitignore.txt", "reread.py", "library.py", "reader_server.py",
    "typeset.py", "requirements.txt", "translation-requirements.txt",
    ".agents/skills/reread/SKILL.md", ".agents/skills/reread/agents/openai.yaml",
    "prompts/focus.md", "prompts/method.md", "prompts/benchmark.md",
    "prompts/discovery.md", "prompts/translation.md",
    "vendor/katex/katex.min.js", "vendor/katex/LICENSE",
)
WEB = ("index.html", "app.js", "library-ui.js", "locale.js", "style.css", "excerpts.js", "excerpts.css", "pdf-search.js",
       "vendor/pdfjs/LICENSE",
       "vendor/pdfjs/build/pdf.min.mjs", "vendor/pdfjs/build/pdf.worker.min.mjs")


def files(root, name, author):
    if not name.strip() or len(name) > 64 or len(author) > 64:
        raise ValueError("请填写库名，库名和署名各不超过 64 个字符。")
    config = {"name": name.strip(), "author": author.strip(), "default_mode": "card"}
    yield "library.json", (json.dumps(config, indent=2, ensure_ascii=False) + "\n").encode()
    for filename in TEMPLATE:
        yield (".gitignore" if filename == "gitignore.txt" else filename), (root / "starter" / filename).read_bytes()
    for filename in WEB:
        yield "web/" + filename, (root / "web" / filename).read_bytes()
    yield "LICENSE", (root / "LICENSE").read_bytes()


def create(path, name="我的论文库", author="", root=ROOT):
    dest = Path(path).expanduser().resolve()
    if dest.is_relative_to(root.resolve()):
        raise ValueError("请在项目目录之外选择个人库位置。")
    if dest.exists() and (not dest.is_dir() or any(dest.iterdir())):
        raise ValueError("目标不为空，未修改任何文件。请指定新文件夹或空目录。")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp)
        for relative, content in files(root, name, author):
            target = stage / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        (stage / "papers").mkdir()
        dest.mkdir(exist_ok=True)
        if any(dest.iterdir()):
            raise ValueError("目标已被占用。")
        shutil.copytree(stage, dest, dirs_exist_ok=True)
    return dest


def archive(path, root=ROOT):
    with ZipFile(path, "w", ZIP_DEFLATED) as out:
        for relative, content in files(root, "我的论文库", ""):
            out.writestr("ReRead/" + relative, content)
        out.writestr("ReRead/papers/", b"")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path)
    parser.add_argument("--name", default="我的论文库")
    parser.add_argument("--author", default="")
    args = parser.parse_args()
    try:
        print(create(**vars(args)))
    except (OSError, ValueError) as error:
        parser.error(str(error))
