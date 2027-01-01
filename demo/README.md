# 公开演示

[在线阅读](https://w1ndz321.github.io/ReRead/) · [论文目录](papers/) · [待阅清单](reading_lists.json) · [个人库模板](../starter/)

每篇论文放在 `papers/<id>/`，只保留已有的材料。可以看 [ROME 的解读](papers/rome/)或 [Many AI Analysts 的译稿](papers/many-ai-analysts/)。

| 内容 | 文件 |
| --- | --- |
| 论文记录 | 精读记录 `review.json` 和自动生成的 `README.md`，或译文简介 `brief.json` |
| 短卡 | `card.json` |
| 原文附件与中文阅读版 | 必要时保留 `paper.pdf`（见下）、`zh.pdf` |
| 译稿或解读 | `translation.json`、独立译本 `translation.pdf` 或 `guide.md` |

[主题配置](config.json)和[收录提示词](prompts/)只用于演示库。[对照页清单](editions.json)记录阅读版与原文的页码对应。运行 `python scripts/kb.py queue` 可列出未完成精读的清单条目及本地任务。

官方下载的原文留在仓库根目录的 `.local/<id>/paper.pdf`，不提交或发布；有支持跨域读取的官方 PDF 直链时，网页对照页直接加载该直链（`source.attachment` 留空）。只有获准公开的用户上传附件（或无跨域直链的来源）才存入 `paper.pdf` 并发布到 `attachments/`。[来源清单](sources.json)保留下载链接、日期、文件哈希和页数。派生阅读版与译稿 PDF 在提交前用 `starter/typeset.py` 的 `compact_pdf` 做无损对象去重，避免重复嵌入字体膨胀仓库；`typeset` 按原文 PDF 自动匹配单/双栏栏数与左右版心边距，不随字数多少改动栏数。

## 从源码运行

在仓库根目录使用 Python 3.11 或更高版本。想建自己的库，运行下面这条命令，再按[个人库说明](../starter/README.md)启动。

```sh
python3 scripts/create_library.py ../MyPapers --name "我的论文库" --author "小林"
```

下面的命令可以检查并预览公开演示。检查网页脚本时需要 Node.js。构建时会同时生成空白模板 `dist/reread-starter.zip`。

```sh
python -m pip install -r requirements.txt
python scripts/kb.py validate
python scripts/kb.py render --check
python -m unittest discover -s tests
node --check web/app.js && node --check web/library-ui.js && node --check web/locale.js
python scripts/kb.py build
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

可选的检索浏览器回归使用已具备 Playwright 和 Chromium 的离线环境，不需启动服务器、下载浏览器或访问外部站点。构建后运行 `python tests/browser_content_search.py --assets dist --chrome /path/to/chromium`。它检查组合输入提交、命中上下文、返回与证据链接、三种窗口宽度和个人库；普通单元测试不启动浏览器。

[交互设计](../docs/interaction.md) · [AI 工作流](../starter/.agents/skills/reread/SKILL.md)

项目代码采用 [MIT](../LICENSE) 许可。[PDF.js](../web/vendor/pdfjs/LICENSE) 和 [KaTeX](../starter/vendor/katex/LICENSE) 保留各自许可。示例论文与图表的权利归原权利人。
