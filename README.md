# ReRead

[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f?style=for-the-badge)](LICENSE) [![Validate and publish](https://github.com/w1ndz321/ReRead/actions/workflows/pages.yml/badge.svg?style=for-the-badge)](https://github.com/w1ndz321/ReRead/actions/workflows/pages.yml) [![Live demo](https://img.shields.io/badge/site-live-1f6feb?style=for-the-badge)](https://w1ndz321.github.io/ReRead/)

把读过的论文变成一个随时能翻的私人书架：**不精读就看一分钟 card，要精读就看逐页 bilingual 对照**。一次翻译永久保存，不用每次让 AI 重译花 token，也不用另开 Zotero——直接把 PDF 或论文链接发给你常用的 AI 工具，成果自动收进本地静态网页，打开浏览器就能回看。card 会按论文类型调整关注点，译稿按原页与英文逐页对照，方便学别人是怎么把论文写清楚的。MIT 许可，网页端无需配置模型 API。

<picture>
  <source media="(max-width: 680px)" srcset="docs/workflow-mobile.svg">
  <img src="docs/workflow.svg" alt="把 PDF 或链接交给 AI 助手，生成 card 或逐页 bilingual 对照 PDF。每篇论文一个文件夹，研究领域和阅读重点可以自己设置。">
</picture>

[看 card](https://w1ndz321.github.io/ReRead/?status=short) · [看 bilingual](https://w1ndz321.github.io/ReRead/#paper/many-ai-analysts/bilingual) · [下载空白模板](https://w1ndz321.github.io/ReRead/reread-starter.zip)

## 怎么用

1. 打开[示例书架](https://w1ndz321.github.io/ReRead/)，点「创建个人库」，把指令发给 AI 工具。
2. 用 AI 工具打开建好的文件夹（支持读写本地文件即可，如 Codex、Claude Code、Cursor 等），发 PDF 或论文链接，告诉它你想看什么。

> 这篇只想知道做了什么，给我一张 card。
> 这篇要精读，做一份逐页 bilingual 对照稿，顺便标一下作者是怎么把故事讲清楚的。

card 按论文类型看重点：方法类看动机、做法、有效性证明和实验结果；基准类看它解决什么问题、创新在场景还是评测方式；发现类看主图主表和还有没有别的解释。这些都能在书架「设置」里按你的习惯改（[提示词](starter/prompts/)）。

[使用说明](starter/README.md) · [开发说明](demo/README.md#从源码运行) · [MIT](LICENSE) · [llms.txt](llms.txt)

**贡献者**　[w1ndz321](https://github.com/w1ndz321) · 与 AI 助手协作整理
