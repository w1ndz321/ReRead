# ReRead

[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f?style=for-the-badge)](LICENSE) [![Validate and publish](https://github.com/w1ndz321/ReRead/actions/workflows/pages.yml/badge.svg?style=for-the-badge)](https://github.com/w1ndz321/ReRead/actions/workflows/pages.yml) [![Live demo](https://img.shields.io/badge/site-live-1f6feb?style=for-the-badge)](https://w1ndz321.github.io/ReRead/)

**把 PDF 丢给你的 AI 工具，得到一座永远不用再重译的私人论文书架。**

左英文右中文逐页对照 · 一分钟 card 速览 · 一次翻译永久保存，不用 Zotero、不重复花 token

![ReRead bilingual 阅读界面实拍：左边英文原文第 1 页，右边同页中文译文](docs/bilingual-preview.jpg)

[在线体验书架](https://w1ndz321.github.io/ReRead/) · [直接看 bilingual](https://w1ndz321.github.io/ReRead/#paper/many-ai-analysts/bilingual) · [直接看 card](https://w1ndz321.github.io/ReRead/#paper/many-ai-analysts) · [下载空白模板](https://w1ndz321.github.io/ReRead/reread-starter.zip)

## 怎么用

1. 打开[示例书架](https://w1ndz321.github.io/ReRead/)，点右上角「创建个人库」，把生成的指令发给你的 AI 工具（能读写本地文件即可，如 Codex、Claude Code、Cursor）。
2. 在 AI 工具里打开建好的文件夹，发 PDF 或论文链接，直接复制这句话：

   > 这篇只想知道做了什么，给我一张 card。  
   > 这篇要精读，做一份逐页 bilingual 对照稿，顺便标一下作者是怎么把故事讲清楚的。

完成后打开本地网页就能随时翻，还能点 card 里的页码跳回原文。网页端无需配置模型 API；想改 card 重点或译法，在书架「设置」里改提示词即可。

## 它是怎么工作的

<picture>
  <source media="(max-width: 680px)" srcset="docs/workflow-mobile.svg">
  <img src="docs/workflow.svg" alt="把 PDF 或链接交给 AI 助手，生成 card 或逐页 bilingual 对照 PDF。每篇论文一个文件夹，研究领域和阅读重点可以自己设置。">
</picture>

card 按论文类型看重点：方法类看动机、做法、有效性证明和实验结果；基准类看它解决什么问题、创新在场景还是评测方式；发现类看主图主表和还有没有别的解释。

[使用说明](starter/README.md) · [开发说明](demo/README.md#从源码运行) · [MIT](LICENSE) · [llms.txt](llms.txt)

**贡献者**　[w1ndz321](https://github.com/w1ndz321) · 与 AI 助手协作整理
