# 离线导出

离线导出把已经构建好的公开静态库封装成一个可直接双击打开的 `offline.html`。它只纳入索引列出的公开卡片、译文映射和图片，并以相对路径链接通过校验的现有 PDF；不会打包个人库的私有状态。

## 生成

在仓库根目录执行：

```sh
python scripts/kb.py build --output dist
python3 -B scripts/export_offline.py --dist dist
```

完成后直接双击 `dist/offline.html`。导出器不会覆盖已有的 `offline.html`；需要重新导出时，请使用新的构建目录或先由用户明确处理旧入口。

构建入口可以是未加缓存参数的 `index.html`，也可以是 `kb.py build` 生成的本地资源哈希入口。导出器会逐项核对 `web/` 运行时代码与构建产物，入口或资源版本不一致时拒绝生成，不把不兼容结果伪装成成功。

## 能力与边界

- 支持标题、作者、标签和卡片内容的本地检索，命中后跳到卡片正文；已有的 `excerpts.js` 和 `excerpts.css` 会在构建产物存在且字节一致时内嵌。保留格式正确的 `excerpt_revision`，精读卡和短卡可将片段存入对照栏、复制或回跳；旧索引没有该字段时不伪造版本。摘录来自卡片，不是论文原文。
- 支持逐页浏览已导出的译文映射，保留允许的同目录图片；原文页码不启用在线联动。卡片或译文中指向允许的本地 PDF 的 Markdown 链接，可保留 `#page=2` 这样的页码片段（只接受 `page=` 加 1–6 位无前导零的正整数）；其他片段的链接只保留标签文字。导出不解析 PDF 页数，不保证下载器或阅读器跳页；若未跳页，请按标注手动定位。
- 原文 PDF（`attachments/`）仅在路径、文件类型、PDF 头及完整文件的 `source.sha256` 均通过校验时提供链接。导出器只接受索引中 64 位小写十六进制摘要，分块读取原文，不将原文放入内嵌数据。未声明附件与已声明但不可用分别提示；缺失、摘要缺省或无效、摘要不匹配均不链接，即使替换文件的头部和长度完全相同。不可用项计入命令摘要，危险文件类型或不一致的译文映射可直接拒绝导出。
- 阅读版（`editions/`）和译稿（`translations/`）PDF 延用相对路径、普通文件和 PDF 头检查，不套用原文摘要，也不承诺两者的字节完整性。原文不可用时，若译文映射的来源摘要仍与索引一致，译文可独立阅读，页码仅指索引中的版本，不指向替换文件。原文摘要缺省或无效时，已有的译文映射无法核对，导出器拒绝使用该映射并拒绝生成入口。
- 点击已提供的 PDF 链接时，浏览器可能下载文件；若忽略下载提示，则在无权控制原页的新标签页打开 PDF，保留当前阅读页。也可复制链接下方的相对路径，从 `offline.html` 所在文件夹内查找，再用本地 PDF 阅读器打开。移动时应移动整个构建目录。验证仅针对导出时的文件与索引，不认证索引发布者，也不持续监测文件；移动后应保留原文件，更新产物后须重新导出。
- 不内嵌 PDF，也不提供离线 PDF 全文检索；请在浏览器的 PDF 阅读器或本地 PDF 阅读器内查找。打开旧的搜索结果书签（例如 `#paper/quartz/bilingual/2/pdf-original` 或 `…/pdf-translation`）会提示「此 PDF 搜索结果无法在离线入口定位」。只有能按已导出的映射确定对应页时，才显示该页译文或标明译文 PDF 的页码；否则返回卡片，不把邻近页、未映射译稿的物理页或旧高亮当成已定位。
- JavaScript 被禁用时，备用页仍列出标题、简介、可用 PDF 链接和可复制的相对路径。`--lang en` 使用原始标题，优先取与索引来源版本一致的 `translations.en.one_liner`；短卡、文献索引和旧数据可回退到 `one_liner_en`，再回退到 `one_liner`。中文备用页优先显示 `title_zh` 和中文简介。打开行为与普通版相同，不依赖剪贴板权限。页面脚本没有网络请求、远程脚本、表单提交或个人状态导出。

## 自测

在仓库根目录，用 Python 和 Node 的标准库运行合成回归。夹具生成两页空 PDF，索引和译文映射使用其实际 SHA-256；不需要真实文库、PDF.js、浏览器或监听服务。

```sh
python3 -B -m unittest discover -s tests -p test_export_offline.py
node --test tests/pdf_search_recovery.cjs
node --check tests/offline_reader.cjs
```

也可手工生成一份合成离线入口并运行 Node 对照。这里显式用 `--lang en`，与对照测试的默认语言断言一致；正常导出默认 `zh`。

```sh
scratch=$(mktemp -d ./offline-selftest.XXXXXX)
python3 -B tests/offline_fixture.py --output "$scratch/dist"
python3 -B scripts/export_offline.py --dist "$scratch/dist" --lang en
node tests/offline_reader.cjs "$scratch/dist" synthetic
```

Node 对照使用简化 DOM 运行生成脚本，不验证真实浏览器的跳页、下载、布局、键盘或剪贴板权限。真实项目仍应先运行 `kb.py build` 再导出。仅在另获浏览器授权且已隔绝网络的环境中，用现成的 Chromium 和 `tests/browser_offline.py` 验收；真实演示库及需要 PDF.js 的全量用例须由有授权的验收方单独运行。本工具不启动监听服务或浏览器，也不访问网络。
