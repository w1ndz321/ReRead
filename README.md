# ReRead · 重读

[对照阅读](https://w1ndz321.github.io/paper-atlas/) · [短卡示例](https://w1ndz321.github.io/paper-atlas/?status=short) · [下载空白模板](https://w1ndz321.github.io/paper-atlas/reread-starter.zip) · [使用说明](starter/README.md) · [MIT](LICENSE)

把读过的论文留在自己的文件夹里。第一次读，告诉 Codex 你想看什么，做一张能回到原文的短卡。想精读时，随时给同一篇补上逐页中文 PDF。下次打开，左边原文，右边译文。

![ReRead 工作流。原文进入个人库后，可按论文类型制作短卡、逐页精译，或两者都做。每篇论文独立存放。](docs/workflow.svg)

## 在自己的电脑上开始

用 Codex 打开想存放论文的位置，发送下面这段话。也可以在[演示书架](https://w1ndz321.github.io/paper-atlas/)点「创建个人库」复制指令。

```text
请在当前目录新建独立的「我的论文库」文件夹，保留已有文件。
下载 https://w1ndz321.github.io/paper-atlas/reread-starter.zip 并解压。
按模板里的 AGENTS.md 配置环境，启动本地书架并打开。不要发布我的资料。
```

以后直接用 Codex 打开新建的库，附上 PDF 或论文官方链接。也可以在本地书架拖入 PDF，选好阅读方式，把生成的指令复制给 Codex。阅读和翻译由当前 Codex 会话完成，书架负责保存、检索和阅读，无需在网页填写模型密钥。

> 先给这篇做张方法卡。重点看作者说“更准”时，用了哪些基线，计算预算是否相同。
>
> 给上次那篇补一份逐页中文 PDF，保留公式、图表和附录，原卡片不动。

## 让卡片回答你的问题

在书架「设置」里改库名、署名、默认阅读方式和[提示词](starter/prompts)。[通用偏好](starter/prompts/focus.md)适用于所有论文，类型模板决定卡片重点，单篇关注点优先。可以让 Codex 按主要贡献选类型，也可手动指定。

| 类型 | 默认会追问什么 | 真实示例 |
| --- | --- | --- |
| [方法](starter/prompts/method.md) | 科学问题和已有缺口是什么？新机制为何可能有效？哪项实验支持哪条主张，还缺什么对照？ | [ROME](https://w1ndz321.github.io/paper-atlas/#paper/rome/short) |
| [评测基准](starter/prompts/benchmark.md) | 给一道真题。模型看到什么，交付什么，怎样计分？高分能说明什么？ | [DiscoveryBench](https://w1ndz321.github.io/paper-atlas/#paper/discoverybench/short) |
| [发现与实证](starter/prompts/discovery.md) | 效应有多大？不确定性和替代解释是什么？结论能推到哪里？ | [Many AI Analysts](https://w1ndz321.github.io/paper-atlas/#paper/many-ai-analysts/short) |

点击卡片的页码回到证据。也可以跳过卡片直接[精译](starter/prompts/translation.md)。[对照阅读](https://w1ndz321.github.io/paper-atlas/#paper/many-ai-analysts/bilingual)支持同步翻页、缩放、选择文字与记住进度，手机默认中文。译文按原文物理页重排，图表和公式仍需逐页复核。

## 一篇论文一个目录

```text
我的论文库/
├── library.json                库名、整理人、默认阅读方式
├── prompts/                    自定义阅读与翻译偏好
└── papers/<id>/
    ├── paper.pdf               原文
    ├── meta.json               作者、年份、标签、来源和版本
    ├── focus.md                只针对本篇的问题
    ├── card.md  ·  card.json   可直接阅读的短卡与结构化数据
    └── zh.pdf  ·  translation.json   中文 PDF 与可编辑的逐页译稿
```

同一文件重复导入会回到原记录，不同版本分开保存。个人库仅在本机提供网页，不关联演示仓库。备份整个库即可迁移。交给 Codex 阅读的内容由你的 Codex 环境处理。私密文稿请先确认使用环境适合。

## 从源码创建或维护

已克隆此仓库时，用 Python 3.11+ 在仓库外初始化个人库。不会复制演示论文或覆盖非空目录。

```sh
python3 scripts/create_library.py ../MyPapers --name "我的论文库" --author "小林"
```

接着按[个人库说明](starter/README.md)启动。个人库的 [Codex 工作流](starter/.agents/skills/reread/SKILL.md)与公开演示分开。模板源文件在 `starter/`，两者共用 `web/` 阅读器。公开演示的历史内容包含完整译本、正文译本、逐页译注、选页解读和文献索引，按实际覆盖范围标注。部分原文从 arXiv 加载。

开发者可在仓库根目录检查并预览演示。构建会同时生成 `dist/reread-starter.zip`。

```sh
python -m pip install -r requirements.txt
python scripts/kb.py validate
python scripts/kb.py render --check
python -m unittest discover -s tests
node --check web/app.js && node --check web/library-ui.js && node --check web/locale.js
python scripts/kb.py build
python -m http.server 8000 --bind 127.0.0.1 --directory dist
```

[交互设计](docs/interaction.md) · [对照页清单](editions/manifest.json) · [原文缓存说明](pdfs/README.md)

**贡献者**　[w1ndz321](https://github.com/w1ndz321) · [Codex](https://github.com/codex)（AI 助手）

项目代码采用 [MIT](LICENSE) 许可。[PDF.js](web/vendor/pdfjs/LICENSE) 和 [KaTeX](starter/vendor/katex/LICENSE) 保留各自许可。示例论文与图表的权利归原权利人。
