# ReRead

[![License: MIT](https://img.shields.io/badge/License-MIT-2ea44f?style=for-the-badge)](LICENSE) [![Validate and publish](https://github.com/w1ndz321/ReRead/actions/workflows/pages.yml/badge.svg?style=for-the-badge)](https://github.com/w1ndz321/ReRead/actions/workflows/pages.yml) [![Live demo](https://img.shields.io/badge/site-live-1f6feb?style=for-the-badge)](https://w1ndz321.github.io/ReRead/)

ReRead 是一个与 Codex 配合的本地论文知识库：发一份 PDF 或论文链接，自动生成带原文页码的论文概括和逐页中英对照译稿；MIT 许可，网页端无需配置模型 API。

<picture>
  <source media="(max-width: 680px)" srcset="docs/workflow-mobile.svg">
  <img src="docs/workflow.svg" alt="把 PDF 或链接发给 Codex，生成论文概括或中英对照 PDF。每篇论文一个文件夹，研究领域和阅读重点可以自己设置。">
</picture>

[看论文概括](https://w1ndz321.github.io/ReRead/?status=short) · [看中英对照](https://w1ndz321.github.io/ReRead/#paper/many-ai-analysts/bilingual) · [下载空白模板](https://w1ndz321.github.io/ReRead/reread-starter.zip)

## 怎么用

1. 打开[示例书架](https://w1ndz321.github.io/ReRead/)，点「创建个人库」，把指令发给 Codex。
2. 用 Codex 打开建好的文件夹，发 PDF 或论文链接，告诉它你想看什么。

> 帮我概括这篇论文。作者说新方法更快，哪组实验能说明这一点？再做一份中英对照 PDF。

在书架「设置」的「通用偏好」里写下研究领域，也可以按论文类型修改[提示词](starter/prompts/)。

[使用说明](starter/README.md) · [开发说明](demo/README.md#从源码运行) · [MIT](LICENSE) · [llms.txt](llms.txt)

**贡献者**　[w1ndz321](https://github.com/w1ndz321) · [Codex](https://github.com/codex)（AI 助手）
