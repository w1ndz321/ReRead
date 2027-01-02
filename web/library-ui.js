"use strict";
// The public shelf only distributes the empty kit. All write actions are
// enabled by the separately started, loopback-only personal library.
function action(text, fn, style = "") {
  const button = node("button", style, text);
  button.type = "button";
  button.onclick = fn;
  return button;
}

function dialogBody(title) {
  const dialog = $("library-dialog");
  const label = node("h2", "", title);
  label.id = "dialog-title";
  const close = action("×", () => dialog.close(), "dialog-close");
  close.setAttribute("aria-label", t("关闭"));
  const body = node("div", "dialog-body");
  dialog.replaceChildren(label, close, body);
  if (!dialog.open) dialog.showModal();
  return body;
}

function field(title, input) {
  const label = node("label", "local-field");
  label.append(node("span", "", title), input);
  return label;
}

function options(map, selected) {
  const select = node("select");
  for (const [value, title] of Object.entries(map)) {
    const opt = node("option", "", title);
    opt.value = value;
    select.append(opt);
  }
  select.value = selected;
  return select;
}

function copyBlock(text, en, label) {
  const group = node("div", "copy-block");
  const area = node("textarea");
  area.readOnly = true;
  area.value = text;
  area.setAttribute("aria-label", en ? "AI assistant instructions" : "AI 助手指令");
  area.rows = text.length > 100 ? 5 : 3;
  const copy = action(label, async () => {
    try {
      await navigator.clipboard.writeText(area.value);
      copy.textContent = en ? "Copied" : "已复制";
    } catch {
      area.focus();
      area.select();
      copy.textContent = en ? "Select and copy" : "已选中，按快捷键复制";
    }
  }, "solid");
  group.append(area, copy);
  return group;
}

function starterDialog() {
  const en = language === "en";
  const body = dialogBody(en ? "Your own ReRead library" : "创建个人论文库");
  const kit = new URL("reread-starter.zip", document.baseURI).href;
  const prompt = en
    ? "Create an independent ReRead folder for my papers in this workspace. Use the empty starter at " + kit + ". Follow its AGENTS.md, install the local dependencies and open my empty library. Keep it private."
    : "请在当前工作区新建独立的「我的论文库」文件夹。从 " + kit + " 获取空白模板，按其中的 AGENTS.md 配置本地环境，启动并打开我的空书架。已有文件保留，资料只存本地。";
  body.append(node("p", "hint", en ? "Open your chosen folder in an AI assistant that can access local files, then send this instruction." :
    "在支持读写本地文件的 AI 工具中打开你想存放论文的位置，发送这段指令。"),
    copyBlock(prompt, en, en ? "Copy for AI assistant" : "复制给 AI 助手"));
  const links = node("div", "dialog-links");
  const download = link(en ? "Download starter" : "下载空白模板", "reread-starter.zip");
  download.download = "reread-starter.zip";
  links.append(download, link(en ? "How it works ↗" : "查看框架图 ↗", "workflow.svg", "", true));
  body.append(links);
}

const readingModes = {card:"短卡", bilingual:"中英对照 PDF", both:"短卡和对照 PDF"};
const paperTypes = {auto:"自动识别", method:"方法", benchmark:"评测基准", discovery:"发现与实证"};
const preferenceLabels = {focus:"通用偏好", method:"方法", benchmark:"评测基准", discovery:"发现与实证", translation:"精译"};

async function localApi(url, body, headers = {}) {
  const res = await fetch("api/" + url, body ? {method:"POST", body, headers:{"X-ReRead":"local", ...headers}} : {});
  const result = await res.json();
  if (!res.ok) throw new Error(result.error || "请确认本机书架已启动。");
  return result;
}

async function preferencesDialog() {
  const body = dialogBody("阅读设置");
  const note = node("p", "local-error");
  note.setAttribute("role", "alert");
  body.append(note);
  try {
    const config = await localApi("settings");
    const name = node("input"), author = node("input");
    name.value = config.name;
    author.value = config.author;
    name.maxLength = author.maxLength = 64;
    author.placeholder = "可留空";
    const info = node("div", "dialog-grid");
    info.append(field("库名", name), field("整理人署名", author));
    const mode = options(readingModes, config.default_mode);
    const select = options(preferenceLabels, "focus");
    const prefs = node("textarea", "prompt-editor");
    prefs.setAttribute("aria-label", "自定义阅读提示词");
    prefs.rows = 9;
    const load = () => { prefs.value = config.prompts[select.value]; };
    load();
    select.onchange = load;
    prefs.oninput = () => { config.prompts[select.value] = prefs.value; };
    const controls = node("div","dialog-grid");
    controls.append(field("默认阅读方式", mode), field("编辑提示词", select));
    const save = action("保存设置", async () => {
      save.disabled = true;
      try {
        await localApi("settings", JSON.stringify({...config, name:name.value, author:author.value, default_mode:mode.value}));
        location.reload();
      } catch (error) { note.textContent = error.message; save.disabled = false; }
    }, "solid");
    body.prepend(info, controls, prefs);
    body.append(save);
  } catch (error) { note.textContent = error.message; }
}

function taskDialog(pid, mode, type, duplicate = false, focus = "", refresh = false) {
  const body = dialogBody(duplicate ? "已找到相同原文" : "交给 AI 阅读");
  const prompt = "请在当前 ReRead 库中处理 " + pid + "，" +
    (type === "auto" ? "根据主要贡献选择论文类型" : "按" + paperTypes[type] + "类阅读") +
    "，生成" + readingModes[mode] + "。按库内 AGENTS.md 完成阅读、核对与预览，保留已有其他成果。" +
    (focus ? "\n本篇尤其关注 " + focus : "");
  body.append(node("p","hint","在 AI 工具中打开这个库的文件夹，发送指令。完成后刷新书架。"),
    copyBlock(prompt, false, "复制任务"),
    link("打开原文 ↗", "papers/" + pid + "/paper.pdf", "local-original", true));
  if (refresh) $("library-dialog").addEventListener("close", () => {
    location.assign(location.pathname);
  }, {once:true});
}

function paperDialog(file, paper) {
  const body = dialogBody(paper ? "继续阅读" : "添加论文");
  const input = node("input");
  input.type = "file";
  input.accept = ".pdf,application/pdf";
  const drop = node("label", "pdf-drop");
  const choose = node("span", "", "选择 PDF 或拖到这里");
  drop.append(input, choose);
  function chooseFile(next) {
    file = next;
    choose.textContent = file?.name || "选择 PDF 或拖到这里";
  }
  chooseFile(file);
  input.onchange = () => chooseFile(input.files[0]);
  drop.ondragover = e => e.preventDefault();
  drop.ondrop = e => {
    e.preventDefault(); e.stopPropagation();
    chooseFile(e.dataTransfer.files[0]);
  };
  const mode = options(readingModes, paper?.card && !paper.edition ? "bilingual" :
    paper?.edition && !paper.card ? "card" : paper?.mode || data.config.default_mode);
  const kind = options(paperTypes, paper?.paper_type || "auto");
  const grid = node("div","dialog-grid");
  grid.append(field("阅读方式",mode), field("论文类型",kind));
  const focus = node("textarea");
  focus.rows = 3;
  focus.maxLength = 1000;
  focus.placeholder = "例如，哪些实验真正验证了作者的核心主张？";
  const note = node("p","local-error");
  note.setAttribute("role", "alert");
  const submit = action(paper ? "生成任务指令" : "添加到本机书架", async () => {
    try {
      if (paper) return taskDialog(paper.id, mode.value, kind.value, false, focus.value.trim());
      if (!file) { note.textContent = "请先选择论文 PDF。"; return; }
      if (file.size > 80*1024*1024) { note.textContent = "PDF 请控制在 80 MB 以内。"; return; }
      submit.disabled = true;
      const result = await localApi("import", file, {"X-Filename":encodeURIComponent(file.name),
        "X-Focus":encodeURIComponent(focus.value.trim()), "X-Mode":mode.value,"X-Type":kind.value});
      taskDialog(result.id, mode.value, kind.value, !result.added, focus.value.trim(), result.added);
    } catch (error) { note.textContent = error.message; submit.disabled = false; }
  }, "solid");
  body.append(paper ? node("p","hint",paper.title) : drop, grid, field("本篇关注点（可选）",focus), note, submit);
}

function showEmptyLibrary() {
  const hint = $("feedback");
  hint.replaceChildren(node("h2", "", "添加第一篇论文"),
    node("p", "", "拖入 PDF，或在 AI 工具中直接发送论文。"),
    action("选择 PDF", () => paperDialog(), "solid"));
}

function showPersonalCard(paper, reader, part = "", excerptRoute) {
  const card = paper.card;
  const head = node("header","reader-header");
  const authors = [...paper.authors, paper.year].filter(Boolean).join(" · ");
  head.append(node("h2","",paper.title));
  if (authors) head.append(node("p","author",authors));
  if (card?.summary) head.append(node("p","lead",card.summary));
  const controls = node("div","reader-actions");
  if (paper.edition) controls.append(link(t("对照阅读 →"),"#paper/" + paper.id + "/bilingual","action-bilingual"));
  if (pdfFinder) controls.append(pdfSearchButton(paper));
  controls.append(link(t("原文 PDF") + " ↗",resolvePdfUrl(paper),"action-secondary",true));
  if (paper.personal) {
    const label = !card ? (paper.edition ? "生成短卡" : "交给 AI 整理") : !paper.edition ? "补充译稿" : "调整阅读任务";
    controls.append(action(label, () => paperDialog(null,paper), "solid"));
  } else controls.append(link(t("精读卡片"), "#paper/" + paper.id, "action-secondary"));
  head.append(controls);
  reader.append(head);
  let target;
  if (card) {
    const article = node("div","short-card");
    const sections = card.sections || [], claims = card.claims || [];
    for (const [index, item] of [...sections, ...claims].entries()) {
      const section = node("section","reader-section");
      const key = index < sections.length ? `section-${index + 1}` : `claim-${index - sections.length + 1}`;
      if (key === part) target = section;
      section.append(node("h3","",item.heading || item.claim));
      const content = item.heading ? renderRichText(item.text) : node("dl", "claim-evidence");
      if (!item.heading) {
        for (const [k,label] of [["test","实验与对照"],["result","观察结果"],["limit","证据边界"]])
          content.append(node("dt","",t(label)),node("dd","",item[k]));
      }
      section.append(content);
      const cite = language === "en" ? "Original · p. " + item.page : "原文第 " + item.page + " 页";
      if (Number.isInteger(item.page) && item.page > 0) section.append(paper.edition?.pages.includes(item.page)
        ? link(cite, "#paper/" + paper.id + "/bilingual/" + item.page, "local-original")
        : link(cite + " ↗",resolvePdfUrl(paper) + "#page=" + item.page,"local-original",true));
      excerptBoard?.attach(paper, paper.personal ? "personal" : "short", key, section, content);
      article.append(section);
    }
    if (card.author) article.append(node("p","author","整理人 · " + card.author));
    reader.append(article);
  }
  if (!excerptBoard?.restore(reader, paper, excerptRoute)) focusReaderPart(target);
}

function setupLibraryUI() {
  const dialog = $("library-dialog");
  dialog.onclick = event => {
    if (event.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    if (event.clientX < r.left || event.clientX > r.right || event.clientY < r.top || event.clientY > r.bottom) dialog.close();
  };
  if (!data.config.personal) {
    $("get-library").hidden = false;
    $("get-library").onclick = starterDialog;
    return;
  }
  document.body.classList.add("personal");
  document.querySelector(".brand").setAttribute("aria-label",data.config.name);
  document.querySelector(".brand span").textContent = data.config.name;
  $("sidebar-toggle").hidden = $("language-toggle").hidden = $("repo-link").hidden = true;
  $("preferences").hidden = $("import-paper").hidden = false;
  $("preferences").onclick = preferencesDialog;
  $("import-paper").onclick = () => paperDialog();
  $("search").placeholder = "搜索论文、作者或标签";
  $("search").setAttribute("aria-label",$("search").placeholder);
  $("shelves").prepend($("all"));
  const status = $("read-status");
  status.replaceChildren();
  for (const [key,label] of Object.entries({"":"全部内容",short:"短卡",bilingual:"中英对照",pending:"待阅读"})) {
    const option = node("option","",label);
    option.value = key;
    status.append(option);
  }
  window.addEventListener("dragover", e => {
    if (e.dataTransfer.types.includes("Files")) e.preventDefault();
  });
  window.addEventListener("drop", e => {
    if (!e.dataTransfer.files.length) return;
    e.preventDefault();
    if (!dialog.open && !pdfFinder?.open) paperDialog(e.dataTransfer.files[0]);
  });
}
