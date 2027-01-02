<p align="center">
  <img src="docs/logo-rr.svg?v=4" alt="ReRead 像素风双 R 徽章" width="96">
</p>
<h1 align="center">ReRead: saving your tokens on re-translating papers</h1>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-2ea44f?style=flat" alt="License: MIT"></a>
  <a href="https://github.com/w1ndz321/ReRead/actions/workflows/pages.yml"><img src="https://img.shields.io/github/actions/workflow/status/w1ndz321/ReRead/pages.yml?branch=main&style=flat" alt="Validate and publish"></a>
  <a href="https://w1ndz321.github.io/ReRead/"><img src="https://img.shields.io/badge/site-live-1f6feb?style=flat" alt="Live demo"></a>
</p>

让ai读过的、翻译过的论文，下次直接就能看。

不精读就看一张 card；想精读，或者想学别人怎么写方法、怎么做实验，就开逐页的 bilingual 对照，左边英文原文，右边同页中文。card 和译文都存在你自己电脑上的静态网页里，不用装 Zotero，也不用每次找出来再让 AI 翻一遍。

![ReRead bilingual 阅读界面实拍：左边英文原文第 1 页，右边同页中文译文](docs/bilingual-preview.jpg)

[在线体验书架](https://w1ndz321.github.io/ReRead/) · [直接看 bilingual](https://w1ndz321.github.io/ReRead/#paper/many-ai-analysts/bilingual) · [直接看 card](https://w1ndz321.github.io/ReRead/#paper/many-ai-analysts) · [下载空白模板](https://w1ndz321.github.io/ReRead/reread-starter.zip)

## 怎么用

1. 打开[示例书架](https://w1ndz321.github.io/ReRead/)，点右上角「创建个人库」，把生成的指令发给你的 AI 工具。Codex、Claude Code、Cursor 这种能读写本地文件的都行。
2. 让它打开刚建好的文件夹，丢给它 PDF 或论文链接，直接说：

   > 这篇只想知道做了什么，给我一张 card。  
   > 这篇要精读，做一份逐页 bilingual 对照稿，顺便标一下作者是怎么把故事讲清楚的。

跑完打开本地网页就能看，点 card 里的页码能跳回对应的原文页。card 想问什么、译文怎么翻，在网页「设置」里都能自己改（[提示词](starter/prompts/)）。网页本身只是用来看的，不用接 API key。

只记得一个结果？把搜索框下的「搜索范围」切到「卡片内容」，例如在演示库输入 `3,303 次通过审核`。点命中结果可到对应卡片章节，再点原文页码查看证据。默认仍按标题、作者和标签等查找；卡片内容模式不查 PDF。[检索说明](docs/interaction.md) · [离线导出](docs/offline.md)

要找 PDF 里的原句？点书架搜索框下或论文页的「搜 PDF 原文/译文」（对照阅读页在「⋯」中）。选「当前论文」或「全库」，选原文、译文或两者，再点「开始检索」。结果显示命中片段、版别和 PDF 页码；用 Tab 或结果列表内的 ↑ / ↓ 选择，按 Enter 打开对应页，点阅读器的「搜索结果」回到原查询和所选结果。支持中英文，不区分大小写，忽略标点、空格和词内换行。每个命中页显示首个匹配片段，跨页或复杂排版可能漏查。

检索按批进行，可继续或取消。只查书架提供的同站 PDF，不请求外部原文链接，不上传、不保存检索词或 PDF 文本。查看「文件检索情况」，可区分未读完、无法打开、无可提取文字或超出限制的文件或页。译文按阅读器当前提供的 PDF 版别检索；对应原文页仅在有版次映射时显示。扫描件不做 OCR；单文件上限为 32 MiB、5,000 页，单次查看最多 240 个命中页。

要把两篇论文放在一起看？在一张精读卡的正文里选一句话，点章节下的「摘录」，核对页码后存入对照。打开另一张卡重复操作。用页面顶部的「对照栏」并排查看、写短注、复制引用或导出 Markdown。双语阅读页从「⋯」打开对照栏。[查看回跳与本地保存说明](docs/interaction.md#跨论文对照)

## 背后怎么做的

<picture>
  <source media="(max-width: 680px)" srcset="docs/workflow-mobile.svg?v=4">
  <img src="docs/workflow.svg?v=4" alt="把 PDF 或链接交给 AI 助手，生成 card 或逐页 bilingual 对照 PDF。每篇论文一个文件夹，论文主题、分类和速览信息都可以自己设置。">
</picture>

不同类型的论文看的重点不一样：方法类看动机、做法、有效性证明和实验结果；基准类看它解决什么问题、新意在场景还是评测方式；发现类看主图主表，顺便看有没有别的解释。这些默认提示词都可以改。

[使用说明](starter/README.md) · [开发说明](demo/README.md#从源码运行) · [MIT](LICENSE) · [llms.txt](llms.txt)

**贡献者**　[w1ndz321](https://github.com/w1ndz321)
