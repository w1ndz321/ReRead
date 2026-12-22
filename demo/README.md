# 公开演示

[在线阅读](https://w1ndz321.github.io/ReRead/) · [论文目录](papers/) · [待阅清单](reading_lists.json) · [个人库模板](../starter/)

每篇论文放在 `papers/<id>/`，只保留已有的材料。可以看 [ROME 的解读](papers/rome/)或 [Many AI Analysts 的译稿](papers/many-ai-analysts/)。

| 内容 | 文件 |
| --- | --- |
| 论文记录 | 精读记录 `review.json` 和自动生成的 `README.md`，或译文简介 `brief.json` |
| 短卡 | `card.json` |
| 原文与中文阅读版 | `paper.pdf`、`zh.pdf` |
| 译稿或解读 | `translation.json`、独立译本 `translation.pdf` 或 `guide.md` |

[主题配置](config.json)和[收录提示词](prompts/)只用于演示库。[对照页清单](editions.json)记录阅读版与原文的页码对应。运行 `python scripts/kb.py queue` 可列出未完成精读的清单条目及本地任务。

只有获准公开的原文附件才存入论文目录。官方下载的原文留在仓库根目录的 `.local/<id>/paper.pdf`，不提交或发布。[来源清单](sources.json)保留下载链接、日期、文件哈希和页数。网页继续使用原有的原文、译文和阅读版地址。
