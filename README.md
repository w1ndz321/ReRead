# ReRead · 重读

[对照阅读](https://w1ndz321.github.io/paper-atlas/) · [全部论文](https://w1ndz321.github.io/paper-atlas/?status=all) · [中文解读](https://w1ndz321.github.io/paper-atlas/?status=guide)

点开论文，左边是原文，右边是按原文页码排好的中文 PDF。支持同步滚动、缩放和选取文字。手机默认打开中文，可切换原文或双栏。阅读位置只保存在当前浏览器。

| 阅读标记 | 中文内容 |
| --- | --- |
| 全文中译 | 逐页中译，参考文献保留原始书目信息 |
| 正文中译 | 正文和图表，部分论文另附附录提要 |
| 逐页译注 | 每页都有中文内容，部分表格、提示词或参考文献为提要 |
| 中文解读 | 挑选关键原文页，讲解问题、方法、实验结果与适用范围 |

只看原文时可以连续阅读整篇论文。右上角菜单可以打开卡片、原文 PDF、中文阅读版和已有的独立译本。

## 精选解读

选自已经精读、能核对原文版本和结果出处的论文。每个方向选两个可以放在一起读的问题。其余卡片与待精读的索引保留在全部论文里。

| 研究方向 | 一起读 |
| --- | --- |
| 科研智能体评测 | [DiscoveryBench](https://w1ndz321.github.io/paper-atlas/#paper/discoverybench/bilingual) 怎样判断结论是否相符？[ScienceAgentBench](https://w1ndz321.github.io/paper-atlas/#paper/scienceagentbench/bilingual) 怎样检查程序交付的结果？ |
| 智能体改进 | [Reflexion](https://w1ndz321.github.io/paper-atlas/#paper/reflexion/bilingual) 如何保留失败经验？[Darwin Gödel Machine](https://w1ndz321.github.io/paper-atlas/#paper/darwin-godel-machine/bilingual) 如何把改过的工具用于下一轮？ |
| 模型可解释性 | [ROME](https://w1ndz321.github.io/paper-atlas/#paper/rome/bilingual) 如何定位和改写事实？[思维链的忠实性](https://w1ndz321.github.io/paper-atlas/#paper/measuring-cot-faithfulness/bilingual) 如何检验一段推理是否影响答案？ |

## 维护

在 Codex 打开仓库，上传论文或提供官方链接，提出阅读、收录和发布要求。项目以静态文件提供阅读，无需模型密钥。使用 Python 3.11+ 和 Node.js 可在本地检查与预览。

```sh
python -m pip install -r requirements.txt
python scripts/kb.py validate
python scripts/kb.py render --check
python -m unittest discover -s tests -v
node --check web/app.js
node --check web/locale.js
python scripts/kb.py build
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

精读卡片在 `papers/`，译文短卡在 `briefs/`，待精读索引在 `reading_lists.json`。按同一论文 id 合并展示，保留已有链接。翻译正文、独立译本和原始对照关系保存在 `translations/`。

[阅读版清单](editions/manifest.json)把每一张中文页映射到原文物理页。解读源稿在 [editions/guides](editions/guides)，每节标题以原文页码开头。更新时同步替换同名 PDF，并更新清单中的来源、内容和文件摘要。构建会校验范围、页序、页数、尺寸和文件版本。只发布通过检查的阅读版。

已获授权的原稿保存在 `attachments/`。从官方来源下载的原文只作[本地缓存](pdfs/README.md)，网站按版本从 arXiv 读取，需能访问该站点。阅读器随站点提供 [PDF.js 4.10.38](web/vendor/pdfjs/LICENSE)，保留 Apache 2.0 许可。
