# ReRead · 我的论文库

两种读法：不打算精读的，做一张一分钟 card，按论文类型看该看的重点；要精读、想学别人怎么写论文的，做一份逐页 bilingual 对照，一次翻译永久保存，随时回看，不用反复让 AI 重译。

直接用支持读写本地文件的 AI 工具（如 Codex、Claude Code 等）打开解压后的这个文件夹，附上 PDF，说“按我的偏好做一张卡片，帮我打开本地书架”。也可以说“把这篇逐页翻成中文，保留图表”，或“给上次的论文补译，不要改原卡片”。

使用 Python 3.11 以上版本。在这个目录运行以下命令即可启动本机书架。虚拟环境在 Windows 上使用 .venv\Scripts\activate 激活。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python reread.py serve
```

打开 http://127.0.0.1:8765/ 。可以拖入 PDF，选阅读方式，复制任务给在该目录打开的 AI 助手。设置里可修改库名、整理人署名、默认阅读方式和提示词。内容生成后刷新页面。浏览器本身不调用模型。

首次生成中文 PDF 时再安装排版组件。若电脑已安装 Chrome，可跳过第二行。系统需要中文字体，例如思源宋体。

```sh
python -m pip install -r translation-requirements.txt
python -m playwright install chromium
```

在书架切到「短卡」快速浏览结论，点卡片里的页码回到证据。「对照阅读」左边是原文，右边是逐页重排的中文译文。已完成短卡的论文可以补译，已翻译的论文在阅读器右上角菜单里进入「论文详情」即可补卡。

记不清标题时，在搜索框下选择「卡片内容」，输入短卡里的结果或方法词，例如 `十次`。结果会在能准确定位时高亮关键词；点结果可打开对应段落，再点页码看原文。只有标题等信息的论文仍可按书目信息找到，默认是「标题等」。搜索只读本地书架已有的文字，不搜索 PDF 全文。

每篇论文保存在 `papers/ID/`。原文是 `paper.pdf`，书目信息在 `meta.json`，单篇关注点在 `focus.md`。卡片保存在 `card.json` 和 `card.md`，逐页译文保存在 `translation.json` 和 `zh.pdf`。核对草稿与提取文本留在 `.work/`。备份整个目录便可迁移，虚拟环境可在新设备重建。

书架只在本机提供文件，不关联上游 GitHub。提交给 AI 助手的材料由你使用的 AI 工具环境处理。原文摘录与页码自动核对，译文完整性、主张和实验的对应关系仍要对照原稿复核。

[AI 助手操作说明](.agents/skills/reread/SKILL.md) · [个人偏好](prompts/focus.md) · [方法类示例提示词](prompts/method.md)
