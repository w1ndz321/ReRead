"use strict";

const ReReadExcerpts = (() => {
  const LIMIT = 40, QUOTE_LIMIT = 4000, NOTE_LIMIT = 300;
  const token = /^[a-z0-9-]{1,90}$/;
  const revision = /^[a-f0-9]{64}$/;
  const kinds = ["detail", "short", "personal", "brief"];
  const locales = ["zh", "en"];
  const blockSelector = "p, li, blockquote, dd, td, th";
  const messages = {
    "对照栏": "Compare",
    "摘录": "Excerpt",
    "摘录到对照栏": "Add to comparison",
    "关闭": "Close",
    "按卡片摘录对读": "Compare card excerpts",
    "还没有摘录。在卡片中选择一段，再点「摘录」。": "No excerpts yet. Select text in a card, then choose Excerpt.",
    "卡片摘录 · 非论文原文": "Card excerpt · not verbatim from the paper",
    "请选择单段内的文字，或在下方选段。": "Select text within a single block, or choose a block below.",
    "选段": "Text block",
    "请选择": "Choose a block",
    "片段": "Block",
    "片段太长，请回到卡片选取其中一部分。": "This block is too long. Select a shorter passage in the card.",
    "核查页": "Source page to check",
    "只定位片段": "Card context only",
    "原文第 {n} 页": "Original p. {n}",
    "双语第 {n} 页": "Parallel reading p. {n}",
    "存入对照": "Save excerpt",
    "已存入对照栏。": "Added to comparison.",
    "这个片段已收录。": "This excerpt is already saved.",
    "最多保留 40 条摘录，请先移除一条。": "Comparison holds up to 40 excerpts. Remove one first.",
    "版本、语言或位置已变，未定位旧摘录。": "The version, language or location has changed. The old excerpt was not located.",
    "已失效：卡片、来源版本或片段位置已变。请重选或删除。": "Out of date: the card, source version or excerpt location changed. Select it again or remove it.",
    "短注": "Note",
    "上移": "Move up",
    "下移": "Move down",
    "移除": "Remove",
    "回到片段": "Back to excerpt",
    "复制引用": "Copy citation",
    "复制 Markdown": "Copy Markdown",
    "仅导出有效摘录。": "Only current excerpts are exported.",
    "来源": "Sources",
    "核查原文": "Check original",
    "已复制。": "Copied.",
    "剪贴板不可用，请手动复制下方文字。": "Clipboard unavailable. Copy the text below manually.",
    "待复制文字": "Text to copy",
    "存储不可用或已被其他窗口修改；本次改动只保留在此页面。": "Storage is unavailable or changed in another window. Changes stay on this page.",
    "存储记录损坏或版本不受支持，未覆盖原记录。": "Saved records are damaged or use an unsupported format. Nothing was overwritten.",
    "重置损坏记录": "Reset damaged records",
  };

  const text = (value, max) => typeof value === "string" && value.length <= max;
  const matches = (value, pattern) => typeof value === "string" && pattern.test(value);
  const positive = (value) => Number.isSafeInteger(value) && value > 0;
  const index = (value) => Number.isSafeInteger(value) && value >= 0;

  function storageKey(config, address) {
    const base = new URL("./", address);
    if (!["https:", "http:"].includes(base.protocol)) return null;
    if (config.personal === true) return matches(config.excerpt_scope, revision)
      ? `reread-excerpts:personal:${config.excerpt_scope}` : null;
    return `reread-excerpts:demo:${base.pathname}`;
  }

  function recordKey(item) {
    return [item.id, item.revision, item.locale, item.kind, item.section, item.block, item.start, item.end].join("/");
  }

  function validRecord(item) {
    return item && matches(item.id, token) && matches(item.revision, revision) &&
      locales.includes(item.locale) && kinds.includes(item.kind) && matches(item.section, token) &&
      index(item.block) && index(item.start) && positive(item.end) && item.end > item.start &&
      text(item.quote, QUOTE_LIMIT) && item.quote.length === item.end - item.start && item.quote.trim() === item.quote &&
      text(item.title, 1000) && item.title.trim() && text(item.note, NOTE_LIMIT) &&
      (item.page === null || positive(item.page));
  }

  function boardStore(storage, key) {
    let records = [], raw = null, state = key && storage ? "saved" : "session";
    if (state === "saved") {
      try { raw = storage.getItem(key); } catch { state = "session"; }
    }
    if (raw !== null && state === "saved") {
      try {
        if (raw.length > 2_000_000) throw new Error();
        const decoded = JSON.parse(raw);
        if (decoded?.version !== 1 || !Array.isArray(decoded.records) || decoded.records.length > LIMIT ||
            !decoded.records.every(validRecord) || new Set(decoded.records.map(recordKey)).size !== decoded.records.length)
          throw new Error();
        records = decoded.records;
      } catch { state = "damaged"; }
    }
    function write() {
      if (state !== "saved") return;
      try {
        if (storage.getItem(key) !== raw) { state = "session"; return; }
        const next = records.length ? JSON.stringify({version: 1, records}) : null;
        if (next === raw) return;
        if (next === null) storage.removeItem(key);
        else storage.setItem(key, next);
        raw = next;
      } catch { state = "session"; }
    }
    return {
      get state() { return state; },
      get records() { return records; },
      add(item) {
        if (!validRecord(item)) return "invalid";
        if (records.some((value) => recordKey(value) === recordKey(item))) return "duplicate";
        if (records.length >= LIMIT) return "full";
        records.push(item);
        write();
        return "added";
      },
      note(at, value) {
        if (!records[at] || typeof value !== "string") return;
        records[at].note = value.slice(0, NOTE_LIMIT);
        write();
      },
      move(at, by) {
        const next = at + by;
        if (!index(at) || !index(next) || !records[at] || !records[next] || Math.abs(by) !== 1) return false;
        [records[at], records[next]] = [records[next], records[at]];
        write();
        return true;
      },
      remove(at) {
        if (!index(at) || !records[at]) return;
        records.splice(at, 1);
        write();
      },
      resetDamage() {
        if (state !== "damaged") return;
        state = "saved";
        write();
      },
    };
  }

  function safeURL(value, base) {
    if (typeof value !== "string" || !/^https?:\/\//i.test(value) || /[\u0000-\u0020\u007f\\]/.test(value)) return null;
    try {
      const parsed = new URL(value);
      if (parsed.username || parsed.password || !["http:", "https:"].includes(parsed.protocol)) return null;
      if (parsed.protocol === "http:" && parsed.origin !== new URL(base).origin) return null;
      return parsed;
    } catch { return null; }
  }

  function sources(paper, pages, base, personal) {
    const source = paper.source || {};
    const localPath = personal ? `papers/${paper.id}/paper.pdf` : `attachments/${paper.id}.pdf`;
    const local = matches(paper.id, token) && source.attachment === localPath;
    const canonical = local ? safeURL(new URL(localPath, new URL("./", base)).href, base) : safeURL(source.url, base);
    if (!canonical) return {source: "", pages: []};
    const arxiv = canonical.origin === "https://arxiv.org" && !canonical.search &&
      canonical.pathname.match(/^\/(?:abs|pdf)\/(\d{4}\.\d{4,5}v[1-9]\d*)(?:\.pdf)?$/);
    canonical.hash = "";
    const pinnable = source.format === "pdf" && positive(source.page_count) && matches(source.sha256, revision) && (local || arxiv);
    const pdf = pinnable ? new URL(canonical) : null;
    if (arxiv && pdf) pdf.pathname = `/pdf/${arxiv[1]}`;
    return {
      source: canonical.href,
      pages: !pdf ? [] : [...new Set(pages)].filter((page) => positive(page) && page <= source.page_count)
        .map((page) => ({page, href: pdf.href + "#page=" + page})),
    };
  }

  function sectionHash(item) {
    const root = `#paper/${item.id}`;
    if (item.kind === "short") return `${root}/short/${item.section}`;
    if (item.kind === "brief") return root;
    return `${root}/${item.section}`;
  }

  function returnURL(item, address) {
    const url = new URL(address);
    url.username = url.password = "";
    url.search = item.kind === "personal" ? "" : `?lang=${item.locale}`;
    url.hash = sectionHash(item) + `/~clip/${item.revision}/${item.locale}/${item.block}/${item.start}-${item.end}`;
    return url.href;
  }

  function route(hash) {
    const marker = hash.indexOf("/~clip/");
    if (marker < 0 || !hash.startsWith("#paper/")) return null;
    const parts = hash.slice(marker + 7).match(/^([a-f0-9]{64})\/(zh|en)\/(\d+)\/(\d+)-(\d+)$/);
    return {hash: hash.slice(0, marker), anchor: parts && {
      revision: parts[1], locale: parts[2], block: Number(parts[3]), start: Number(parts[4]), end: Number(parts[5]),
    }};
  }

  function current(item, entry, blocks, sourceOptions) {
    if (!entry || entry.excerpt_revision !== item.revision || entry.title !== item.title) return false;
    const block = blocks?.[item.block];
    return typeof block === "string" && item.end <= block.length && block.slice(item.start, item.end) === item.quote &&
      (item.page === null || sourceOptions.pages.some((option) => option.page === item.page));
  }

  function markdownText(value) {
    return value.replace(/[&<>!"'()*+\-./:;=[\]\\_`{|}~#$@^%]/g, (char) => `&#${char.charCodeAt(0)};`);
  }

  function markdownLink(label, href) {
    return `[${markdownText(label)}](<${href.replace(/[<>\s\\]/g, (char) => encodeURIComponent(char))}>)`;
  }

  function exportMarkdown(entries, labels) {
    const lines = [`# ${labels.heading}`, "", labels.cardOnly, ""];
    const bibliography = new Map();
    for (const item of entries) {
      const key = item.source;
      if (key && !bibliography.has(key)) bibliography.set(key, {id: bibliography.size + 1, title: item.title});
      lines.push(`## ${markdownText(item.title.replace(/\s+/g, " "))}`, "",
        ...item.quote.split(/\r\n?|\n/).map((line) => `> ${markdownText(line)}`), "",
        markdownLink(labels.context, item.context));
      if (key) lines.push(`${labels.sources}: [${bibliography.get(key).id}]`);
      if (item.original) lines.push(markdownLink(labels.page(item.page), item.original));
      if (item.note.trim()) lines.push("", `${labels.note}:`, ...item.note.split(/\r\n?|\n/).map((line) => `> ${markdownText(line)}`));
      lines.push("");
    }
    if (bibliography.size) {
      lines.push(`## ${labels.sources}`, "");
      for (const [href, item] of bibliography) lines.push(`${item.id}. ${markdownLink(item.title.replace(/\s+/g, " "), href)}`);
    }
    return lines.join("\n").trimEnd() + "\n";
  }

  function blocksIn(root) {
    return [root, ...root.querySelectorAll(blockSelector)].filter((el) =>
      el.matches(blockSelector) && !el.querySelector(blockSelector) && contentText(el).trim());
  }

  function contentParts(root) {
    const walker = root.ownerDocument.createTreeWalker(root, 5);
    const parts = [];
    while (walker.nextNode()) {
      const part = walker.currentNode;
      if (part.nodeType === 3) parts.push({node: part, text: part.data});
      else if (part.tagName === "BR") parts.push({node: part, text: "\n"});
    }
    return parts;
  }

  const contentText = (root) => contentParts(root).map((part) => part.text).join("");

  function spanFor(root, start, end) {
    const range = root.ownerDocument.createRange();
    let offset = 0, found = false;
    for (const part of contentParts(root)) {
      const next = offset + part.text.length;
      if (!found && start >= offset && start < next) {
        if (part.node.nodeType === 3) range.setStart(part.node, start - offset);
        else range.setStartBefore(part.node);
        found = true;
      }
      if (found && end > offset && end <= next) {
        if (part.node.nodeType === 3) range.setEnd(part.node, end - offset);
        else range.setEndAfter(part.node);
        return range;
      }
      offset = next;
    }
    return null;
  }

  function selectedSpan(blocks) {
    const selection = window.getSelection();
    if (!selection?.rangeCount || selection.isCollapsed) return {};
    if (selection.rangeCount !== 1) return {invalid: true};
    const range = selection.getRangeAt(0);
    const block = blocks.findIndex((el) => el.contains(range.startContainer) && el.contains(range.endContainer));
    if (block < 0) return {invalid: true};
    const prefix = document.createRange();
    prefix.selectNodeContents(blocks[block]);
    prefix.setEnd(range.startContainer, range.startOffset);
    const start = contentText(prefix.cloneContents()).length;
    const value = contentText(range.cloneContents());
    const quote = value.trim();
    if (!quote || quote.length > QUOTE_LIMIT) return {invalid: true, long: quote.length > QUOTE_LIMIT};
    const position = start + value.length - value.trimStart().length;
    return {block, start: position, end: position + quote.length, quote};
  }

  function start({data, localized, lang, renderRichText, focus, navigate}) {
    const personal = data.config.personal === true;
    let storage;
    try { storage = window.localStorage; } catch { storage = null; }
    const store = boardStore(storage, storageKey(data.config, location.href));
    const cache = new Map();
    const toolbar = document.querySelector(".header-links");
    const node = (tag, className, label) => {
      const element = document.createElement(tag);
      if (className) element.className = className;
      if (label !== undefined) element.textContent = label;
      return element;
    };
    const t = (label) => lang() === "en" ? messages[label] || label : label;
    const labelPage = (label, page) => t(label).replace("{n}", page);
    const button = (label, onClick, className = "excerpt-control") => {
      const element = node("button", className, t(label));
      element.type = "button";
      element.onclick = onClick;
      return element;
    };
    const field = (label, control) => {
      const element = node("label", "excerpt-field");
      element.append(node("span", "", t(label)), control);
      return element;
    };
    const anchor = (label, href, external = false) => {
      const element = node("a", "", label);
      element.href = href;
      if (external) { element.target = "_blank"; element.rel = "noopener noreferrer"; }
      else element.onclick = closeForNavigation;
      return element;
    };
    const dialog = node("dialog", "excerpt-dialog");
    dialog.id = "excerpt-dialog";
    dialog.setAttribute("aria-labelledby", "excerpt-dialog-title");
    const status = node("p", "sr-only");
    status.setAttribute("role", "status");
    const toolbarButton = entryButton();
    toolbar.prepend(toolbarButton);
    document.body.append(dialog, status);
    const activeSources = new WeakMap();
    let opener;
    let pendingCopy = 0;
    dialog.addEventListener("close", () => { if (opener?.isConnected) opener.focus({preventScroll: true}); });

    function updateToolbar() {
      const label = t("对照栏");
      toolbarButton.textContent = label + (store.records.length ? ` ${store.records.length}` : "");
    }
    function entryButton() {
      const open = button("对照栏", (event) => openBoard(event.currentTarget));
      open.setAttribute("aria-haspopup", "dialog");
      open.setAttribute("aria-controls", "excerpt-dialog");
      open.classList.add("excerpt-entry");
      return open;
    }
    updateToolbar();

    function model(paper, kind, key) {
      if (kind === "detail") {
        const section = Object.hasOwn(paper.sections || {}, key) && paper.sections[key];
        if (!section) return null;
        const ids = new Set(section.evidence || []);
        return {body: () => renderRichText(section.text), pages: (paper.evidence || []).filter((item) => ids.has(item.id)).map((item) => item.page)};
      }
      if (kind === "brief" && key === "brief") return {body: () => node("p", "", paper.context), pages: paper.source_pages || []};
      if (!["short", "personal"].includes(kind)) return null;
      const part = key.match(/^(section|claim)-([1-9]\d*)$/);
      if (!part) return null;
      const section = part[1] === "section";
      const item = paper.card?.[section ? "sections" : "claims"]?.[Number(part[2]) - 1];
      if (!item) return null;
      return {pages: [item.page], body: () => {
        if (item.heading) return renderRichText(item.text);
        const body = node("dl");
        for (const name of ["test", "result", "limit"]) body.append(node("dd", "", item[name] || ""));
        return body;
      }};
    }

    function liveEntry(item) {
      const dataKey = [item.id, item.locale, item.kind, item.section].join("/");
      if (!cache.has(dataKey)) {
        const shelf = localized(item.locale);
        const entry = (item.kind === "brief" ? shelf.briefs || [] : shelf.papers).find((paper) => paper.id === item.id);
        const paper = entry && item.kind === "brief" && item.locale === "en" ? {...entry, context: entry.context_en} : entry;
        const details = paper && model(paper, item.kind, item.section);
        if (!details || (item.kind === "personal") !== personal) return null;
        if (cache.size >= LIMIT) cache.clear();
        cache.set(dataKey, {paper, values: blocksIn(details.body()).map(contentText), options: sources(paper, details.pages, location.href, personal)});
      }
      const {paper, values, options} = cache.get(dataKey);
      if (!current(item, paper, values, options)) return null;
      const original = options.pages.find((source) => source.page === item.page)?.href || "";
      const paired = original && paper.edition?.pages.includes(item.page) ? `#paper/${item.id}/bilingual/${item.page}` : "";
      return {...item, source: options.source, original, paired, context: returnURL(item, location.href)};
    }

    function closeForNavigation() {
      opener = null;
      dialog.close();
    }

    function contextLink(entry) {
      const element = anchor(t("回到片段"), entry.context);
      element.onclick = (event) => {
        if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
        event.preventDefault();
        closeForNavigation();
        navigate(new URL(entry.context).hash, entry.locale);
      };
      return element;
    }

    function contents(titleText) {
      pendingCopy++;
      const title = node("h2", "", t(titleText));
      title.id = "excerpt-dialog-title";
      title.tabIndex = -1;
      const head = node("header", "excerpt-dialog-head");
      const close = button("关闭", () => dialog.close());
      head.append(title, close);
      const body = node("div", "excerpt-dialog-body");
      dialog.replaceChildren(head, body);
      return {title, body};
    }

    function storageMessage() {
      if (store.state === "session") return t("存储不可用或已被其他窗口修改；本次改动只保留在此页面。");
      if (store.state === "damaged") return t("存储记录损坏或版本不受支持，未覆盖原记录。");
      return "";
    }

    function attach(paper, kind, key, section, content) {
      if (!matches(paper.excerpt_revision, revision) || !matches(paper.id, token) || !matches(key, token)) return;
      const detail = model(paper, kind, key);
      const blocks = blocksIn(content);
      if (!detail || !blocks.length) return;
      section.dataset.excerptSection = key;
      section.dataset.excerptKind = kind;
      activeSources.set(section, blocks);
      const options = sources(paper, detail.pages, location.href, personal);
      let pointerSelection = null;
      const add = button("摘录", (event) => {
        const selection = event.detail && pointerSelection ? pointerSelection : selectedSpan(blocks);
        pointerSelection = null;
        openCapture(add, {id: paper.id, revision: paper.excerpt_revision, title: paper.title, locale: lang(), kind, section: key},
          blocks, selection, options);
      }, "excerpt-control excerpt-add");
      add.addEventListener("pointerdown", () => { pointerSelection = selectedSpan(blocks); });
      add.addEventListener("pointercancel", () => { pointerSelection = null; });
      const heading = section.querySelector("h3");
      if (heading) add.setAttribute("aria-label", `${t("摘录")} · ${heading.textContent}`);
      section.append(add);
    }

    function openCapture(trigger, seed, blocks, selection, options) {
      opener = trigger;
      const {title, body} = contents("摘录到对照栏");
      const picker = node("select");
      picker.append(node("option", "", t("请选择")));
      picker.options[0].value = "";
      for (const [at, block] of blocks.entries()) {
        const excerpt = Array.from(contentText(block).trim().replace(/\s+/g, " "));
        const option = node("option", "", `${t("片段")} ${at + 1} · ${excerpt.slice(0, 36).join("")}${excerpt.length > 36 ? "…" : ""}`);
        option.value = String(at);
        picker.append(option);
      }
      const preview = node("blockquote", "excerpt-quote");
      const hint = node("p", "excerpt-status");
      hint.setAttribute("role", "status");
      const pageControl = node("select");
      const noPage = node("option", "", t("只定位片段"));
      noPage.value = "";
      pageControl.append(noPage);
      for (const {page} of options.pages) {
        const option = node("option", "", labelPage("原文第 {n} 页", page));
        option.value = String(page);
        pageControl.append(option);
      }
      if (options.pages.length === 1) pageControl.selectedIndex = 1;
      let candidate = selection.quote ? selection : null;
      const save = button("存入对照", () => {
        const item = {...seed, ...candidate, page: pageControl.value ? Number(pageControl.value) : null, note: ""};
        if (!candidate || !liveEntry(item)) { hint.textContent = t("版本、语言或位置已变，未定位旧摘录。"); return; }
        const outcome = store.add(item);
        if (outcome === "added") {
          updateToolbar();
          dialog.close();
          status.textContent = [t("已存入对照栏。"), storageMessage()].filter(Boolean).join(" ");
        } else hint.textContent = t(outcome === "duplicate" ? "这个片段已收录。" : "最多保留 40 条摘录，请先移除一条。");
      }, "excerpt-control excerpt-primary");
      function showPreview() {
        preview.textContent = candidate?.quote || "";
        preview.hidden = !candidate;
        save.disabled = !candidate;
      }
      picker.onchange = () => {
        candidate = null;
        hint.textContent = "";
        if (picker.value !== "") {
          const block = Number(picker.value);
          const value = contentText(blocks[block]);
          const quote = value.trim();
          const start = value.length - value.trimStart().length;
          if (quote.length > QUOTE_LIMIT) hint.textContent = t("片段太长，请回到卡片选取其中一部分。");
          else if (quote) candidate = {block, start, end: start + quote.length, quote};
        }
        showPreview();
      };
      body.append(node("p", "excerpt-muted", t("卡片摘录 · 非论文原文")));
      if (!selection.quote) {
        body.append(field("选段", picker));
        if (blocks.length === 1 && !selection.invalid) { picker.value = "0"; picker.onchange(); }
        if (selection.invalid) hint.textContent = t(selection.long ? "片段太长，请回到卡片选取其中一部分。" : "请选择单段内的文字，或在下方选段。");
      }
      body.append(preview);
      if (options.pages.length) body.append(field("核查页", pageControl));
      body.append(hint, save);
      showPreview();
      dialog.showModal();
      title.focus();
    }

    function openBoard(trigger) {
      opener = trigger;
      drawBoard();
    }

    function drawBoard(targetIndex, actionName) {
      const {title, body} = contents("对照栏");
      const warning = node("p", "excerpt-status", storageMessage());
      warning.setAttribute("role", "status");
      const copyStatus = node("p", "excerpt-status");
      copyStatus.setAttribute("role", "status");
      const fallback = node("textarea");
      fallback.readOnly = true;
      const copyBox = field("待复制文字", fallback);
      copyBox.hidden = true;
      const updateWarning = () => { warning.textContent = storageMessage(); };
      async function copy(value) {
        const ticket = ++pendingCopy;
        copyBox.hidden = true;
        copyStatus.textContent = "";
        try {
          await navigator.clipboard.writeText(value);
          if (dialog.open && ticket === pendingCopy) copyStatus.textContent = t("已复制。");
        } catch {
          if (!dialog.open || ticket !== pendingCopy) return;
          copyBox.hidden = false;
          fallback.value = value;
          copyStatus.textContent = t("剪贴板不可用，请手动复制下方文字。");
          fallback.focus();
          fallback.select();
        }
      }
      const list = node("ol", "excerpt-list");
      const valid = [];
      let nextFocus;
      for (const [at, item] of store.records.entries()) {
        const row = node("li", "excerpt-item");
        const entry = liveEntry(item);
        const excerpt = node("blockquote", "excerpt-quote", item.quote);
        excerpt.lang = item.locale === "zh" ? "zh-CN" : "en";
        row.append(node("h3", "", item.title), excerpt);
        const bar = node("div", "excerpt-actions");
        if (entry) {
          valid.push(entry);
          bar.append(contextLink(entry));
          if (entry.original) bar.append(anchor(labelPage("原文第 {n} 页", entry.page), entry.original, true));
          if (entry.paired) bar.append(anchor(labelPage("双语第 {n} 页", entry.page), entry.paired));
          bar.append(button("复制引用", () => copy([entry.title, t("卡片摘录 · 非论文原文"),
            `${t("回到片段")}: ${entry.context}`, entry.original ? `${labelPage("原文第 {n} 页", entry.page)}: ${entry.original}` :
              entry.source ? `${t("来源")}: ${entry.source}` : ""].filter(Boolean).join("\n"))));
          row.append(bar);
        } else row.append(node("p", "excerpt-status", t("已失效：卡片、来源版本或片段位置已变。请重选或删除。")));
        const note = node("textarea");
        note.maxLength = NOTE_LIMIT;
        note.rows = 2;
        note.value = item.note;
        note.oninput = () => { store.note(at, note.value); updateWarning(); };
        row.append(field("短注", note));
        const edit = node("div", "excerpt-actions");
        const up = button("上移", () => { if (store.move(at, -1)) drawBoard(at - 1, "up"); });
        const down = button("下移", () => { if (store.move(at, 1)) drawBoard(at + 1, "down"); });
        const remove = button("移除", () => {
          store.remove(at); updateToolbar(); drawBoard(Math.min(at, store.records.length - 1), "remove");
        });
        up.disabled = at === 0;
        down.disabled = at === store.records.length - 1;
        if (at === targetIndex) nextFocus = actionName === "up" && !up.disabled ? up :
          actionName === "down" && !down.disabled ? down : actionName === "remove" ? remove : actionName === "up" ? down : up;
        edit.append(up, down, remove);
        row.append(edit);
        list.append(row);
      }
      body.append(warning);
      if (store.state === "damaged") body.append(button("重置损坏记录", () => { store.resetDamage(); drawBoard(); }));
      if (store.records.length) {
        body.append(node("p", "excerpt-muted", t("卡片摘录 · 非论文原文")), list);
        if (valid.length !== store.records.length) body.append(node("p", "excerpt-muted", t("仅导出有效摘录。")));
        const copyAll = button("复制 Markdown", () => copy(exportMarkdown(valid, {
          heading: t("按卡片摘录对读"), cardOnly: t("卡片摘录 · 非论文原文"), context: t("回到片段"),
          sources: t("来源"), note: t("短注"), page: (page) => labelPage("原文第 {n} 页", page),
        })), "excerpt-control excerpt-primary");
        copyAll.disabled = !valid.length;
        body.append(copyAll, copyStatus, copyBox);
      } else body.append(node("p", "excerpt-muted", t("还没有摘录。在卡片中选择一段，再点「摘录」。")));
      if (!dialog.open) dialog.showModal();
      (nextFocus || title).focus();
    }

    function restore(reader, paper, parsed) {
      if (!parsed) return false;
      const {anchor: item, hash} = parsed;
      if (item && paper?.excerpt_revision === item.revision && lang() === item.locale &&
          index(item.block) && index(item.start) && positive(item.end) && item.end - item.start <= QUOTE_LIMIT && item.end > item.start) {
        const section = [...reader.querySelectorAll("[data-excerpt-section]")].find((candidate) =>
          sectionHash({id: paper.id, kind: candidate.dataset.excerptKind, section: candidate.dataset.excerptSection}) === hash);
        const block = section && activeSources.get(section)?.[item.block];
        const range = block && spanFor(block, item.start, item.end);
        if (range) {
          block.classList.add("excerpt-target");
          focus(block);
          requestAnimationFrame(() => {
            if (!block.isConnected) return;
            const selection = window.getSelection();
            selection?.removeAllRanges();
            selection?.addRange(range);
          });
          return true;
        }
      }
      const notice = node("p", "feedback excerpt-status", t("版本、语言或位置已变，未定位旧摘录。"));
      notice.setAttribute("role", "status");
      reader.prepend(notice);
      focus(notice);
      return true;
    }

    return {attach, route, restore, entryButton, updateToolbar, get open() { return dialog.open; }};
  }

  return {start, storageKey, recordKey, boardStore, sources, route, returnURL, current, exportMarkdown};
})();

if (typeof module !== "undefined" && module.exports) module.exports = ReReadExcerpts;
