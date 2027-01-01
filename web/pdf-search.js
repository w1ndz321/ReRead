"use strict";

const ReReadPdfSearch = (() => {
  const limits = Object.freeze({bytes: 32 * 1024 * 1024, pages: 5000, chars: 200000,
    query: 160, perBatch: 40, filesPerBatch: 6, perView: 12, hits: 240, timeout: 15000});
  const fail = (code) => Object.assign(new Error(code), {code});
  const goodPage = (page) => Number.isSafeInteger(page) && page > 0;
  const turn = () => new Promise((resolve) => setTimeout(resolve, 0));

  async function abortable(signal, pending) {
    let abort;
    const stopped = new Promise((_, reject) => {
      abort = () => reject(signal.reason);
      if (signal.aborted) abort();
      else signal.addEventListener("abort", abort, {once: true});
    });
    try { return await Promise.race([stopped, pending]); }
    finally { signal.removeEventListener("abort", abort); }
  }

  function cleanup(action) {
    try { return Promise.resolve(action()).catch(() => {}); }
    catch { return Promise.resolve(); }
  }

  function allowedPdf(raw, base, id, kind) {
    if (!/^[a-z0-9-]+$/.test(id) || !raw) return "";
    try {
      const root = new URL(".", base), url = new URL(raw, root);
      const paths = kind === "original" ? [`attachments/${id}.pdf`, `papers/${id}/paper.pdf`]
        : [`editions/${id}.pdf`, `translations/${id}.pdf`, `papers/${id}/zh.pdf`];
      if (["http:", "https:"].includes(root.protocol) && url.origin === root.origin &&
          !url.username && !url.password && !url.hash && (!url.search || /^\?v=[a-f0-9]{12}$/.test(url.search)) &&
          paths.some((path) => url.pathname === root.pathname + path)) return url.href;
    } catch { return ""; }
    return "";
  }

  function fileFor(paper, kind, base, resolveOriginal) {
    const original = kind === "original";
    const raw = original ? resolveOriginal(paper) : paper.edition?.url || paper.translation_pdf;
    const url = allowedPdf(raw, base, paper.id, kind);
    const pages = !original && paper.edition?.url && paper.edition?.pages;
    const count = original ? paper.source?.page_count : pages?.length;
    const invalid = pages && (!Array.isArray(pages) || !pages.length ||
      pages.some((page, index) => !goodPage(page) || page > paper.source?.page_count || (index > 0 && page <= pages[index - 1])));
    return {paper, kind, url, pages: Array.isArray(pages) ? pages : null, total: goodPage(count) ? count : null,
      done: 0, blank: 0, skipped: 0, failed: 0, next: 1,
      status: !raw ? "missing" : !url ? "excluded" : invalid ? "version" : "pending"};
  }

  function targetFor(file, physical) {
    const mapped = file.kind === "original" ? physical : file.pages?.[physical - 1];
    return {physical, original: mapped,
      hash: `#paper/${encodeURIComponent(file.paper.id)}/bilingual/${mapped ?? physical}/pdf-${file.kind}`};
  }

  function physicalPage(file, anchor) {
    return file.pages ? file.pages.indexOf(anchor) + 1 : anchor;
  }

  function normalize(text, track = false) {
    const keys = [], starts = [], ends = [];
    const units = text.matchAll(/\P{M}\p{M}*|\p{M}+/gu);
    let next = units.next();
    while (!next.done) {
      const unit = next.value;
      let key = unit[0].normalize("NFKC");
      let end = unit.index + unit[0].length;
      next = units.next();
      while (key.length === 1 && !next.done) {
        const left = key.charCodeAt(0);
        const hangulLead = left >= 0x1100 && left <= 0x1112;
        const hangulLV = left >= 0xac00 && left <= 0xd7a3 && (left - 0xac00) % 28 === 0;
        if (!hangulLead && !hangulLV) break;
        const following = next.value[0].normalize("NFKC");
        const right = following.charCodeAt(0);
        if (hangulLead ? right < 0x1161 || right > 0x1175 : right < 0x11a8 || right > 0x11c2) break;
        key = (key + following).normalize("NFKC");
        end = next.value.index + next.value[0].length;
        next = units.next();
      }
      key = key.toLowerCase().replace(/ς/g, "σ").replace(/[\p{P}\p{Z}\p{C}\s]/gu, "");
      if (!key) continue;
      keys.push(key);
      if (track) for (let offset = 0; offset < key.length; offset++) {
        starts.push(unit.index);
        ends.push(end);
      }
    }
    return {key: keys.join(""), starts, ends};
  }

  function match(text, query) {
    if (!query) return null;
    const {key, starts, ends} = normalize(text, true);
    const index = key.indexOf(query);
    return index < 0 ? null : {start: starts[index], end: ends[index + query.length - 1]};
  }

  function codePointBoundary(text, index, direction) {
    const high = text.charCodeAt(index - 1), low = text.charCodeAt(index);
    return high >= 0xd800 && high <= 0xdbff && low >= 0xdc00 && low <= 0xdfff ? index + direction : index;
  }

  function excerpt(text, range) {
    const boundaries = /[。！？!?；;\n]|\.(?=\s|$)/gu;
    const before = text.slice(codePointBoundary(text, Math.max(0, range.start - 80), 1), range.start);
    const after = text.slice(range.end, codePointBoundary(text, range.end + 100, -1));
    const previous = [...before.matchAll(boundaries)].at(-1);
    const next = [...after.matchAll(boundaries)][0];
    const tidy = (part) => part.replace(/\s+/gu, " ");
    const hit = text.slice(range.start, range.end);
    return {before: (range.start > 80 && !previous ? "…" : "") + tidy(before.slice(previous ? previous.index + 1 : 0)).trimStart(),
      hit: tidy(hit.length > 320 ? hit.slice(0, codePointBoundary(hit, 160, -1)) + "…" +
        hit.slice(codePointBoundary(hit, hit.length - 160, 1)) : hit),
      after: tidy(after.slice(0, next ? next.index + 1 : after.length)).trimEnd() +
        (!next && range.end + after.length < text.length ? "…" : "")};
  }

  async function boundedBytes(url, signal, fetcher) {
    const response = await fetcher(url, {signal, mode: "same-origin", redirect: "error", credentials: "omit",
      referrerPolicy: "no-referrer", cache: "no-store"});
    if (!response.ok || !response.body) throw fail("unreachable");
    const reader = response.body.getReader();
    let closed = false;
    try {
      signal.throwIfAborted();
      const length = Number(response.headers.get("Content-Length"));
      if (length > limits.bytes) throw fail("large");
      const chunks = [];
      let size = 0;
      while (true) {
        signal.throwIfAborted();
        const {value, done} = await abortable(signal, reader.read());
        if (done) break;
        size += value.byteLength;
        if (size > limits.bytes) throw fail("large");
        chunks.push(value);
      }
      closed = true;
      const bytes = new Uint8Array(size);
      let offset = 0;
      for (const chunk of chunks) { bytes.set(chunk, offset); offset += chunk.byteLength; }
      return bytes;
    } finally {
      if (!closed) cleanup(() => reader.cancel());
      reader.releaseLock();
    }
  }

  async function openPdf(file, signal, loadPdfJs, fetcher = fetch, rendering = false) {
    signal.throwIfAborted();
    const pdfjs = await abortable(signal, loadPdfJs());
    signal.throwIfAborted();
    const bytes = await abortable(signal, boundedBytes(file.url, signal, fetcher));
    signal.throwIfAborted();
    const task = pdfjs.getDocument({data: bytes, isEvalSupported: false, enableXfa: false,
      useWorkerFetch: false, useWasm: false, verbosity: 0, useSystemFonts: rendering, disableFontFace: !rendering, stopAtErrors: !rendering});
    let closing;
    const destroy = () => closing ??= Promise.resolve().then(() => task.destroy()).catch(() => {});
    signal.addEventListener("abort", destroy, {once: true});
    const close = () => { signal.removeEventListener("abort", destroy); return destroy(); };
    try {
      const doc = await abortable(signal, task.promise);
      signal.throwIfAborted();
      if (doc.numPages !== file.total && file.total !== null) throw fail("version");
      if (!goodPage(doc.numPages) || doc.numPages > limits.pages) throw fail("large");
      return {pdfjs, doc, close};
    } catch (error) {
      const closed = close();
      if (!signal.aborted) await abortable(signal, closed).catch(() => {});
      throw error;
    }
  }

  async function pageText(page, signal) {
    signal.throwIfAborted();
    const reader = page.streamTextContent().getReader();
    // PDF.js marks a worker stream closed only when cancel receives an Error.
    // Otherwise queued text chunks can arrive after a jump to a search result.
    let cancelling;
    const cancel = () => cancelling ??= cleanup(() => reader.cancel(new Error("Text scan stopped")));
    signal.addEventListener("abort", cancel, {once: true});
    const parts = [];
    let length = 0;
    try {
      while (true) {
        signal.throwIfAborted();
        const {value, done} = await abortable(signal, reader.read());
        if (done) break;
        for (const item of value.items) if (typeof item.str === "string") {
          length += item.str.length + Number(Boolean(item.hasEOL));
          if (length > limits.chars || parts.length >= limits.chars) throw fail("pageLimit");
          if (item.str || item.hasEOL) parts.push(item.str + (item.hasEOL ? "\n" : ""));
        }
      }
      signal.throwIfAborted();
      return parts.join("");
    } catch (error) {
      // The document may already be destroying its worker. Waiting for its
      // cancel acknowledgement here can block all subsequent searches.
      cancel();
      throw error;
    } finally {
      signal.removeEventListener("abort", cancel);
      reader.releaseLock();
    }
  }

  function createScan(files, query) {
    return {files, query, hits: [], cursor: 0};
  }

  function scanEnded(scan) {
    return scan.cursor >= scan.files.length || scan.hits.length >= limits.hits;
  }

  async function scanBatch(scan, signal, load, update = () => {}) {
    let visited = 0, tried = 0, found = 0;
    while (!scanEnded(scan) && visited < limits.filesPerBatch && tried < limits.perBatch && found < limits.perView) {
      signal.throwIfAborted();
      const file = scan.files[scan.cursor];
      if (file.status !== "pending") { scan.cursor++; continue; }
      visited++;
      const controller = new AbortController();
      const abort = () => controller.abort(signal.reason);
      signal.addEventListener("abort", abort, {once: true});
      const timed = async (op) => {
        controller.signal.throwIfAborted();
        const timer = setTimeout(() => controller.abort(fail("unreachable")), limits.timeout);
        try { return await abortable(controller.signal, op()); } finally { clearTimeout(timer); }
      };
      let handle;
      const close = () => {
        const opened = handle;
        handle = null;
        if (opened) return cleanup(() => opened.close());
      };
      try {
        if (file.total > limits.pages) throw fail("large");
        await timed(async () => {
          handle = await load(file, controller.signal);
          if (controller.signal.aborted) close();
        });
        controller.signal.throwIfAborted();
        const {doc} = handle;
        file.total = doc.numPages;
        update();
        while (file.next <= file.total && tried < limits.perBatch && found < limits.perView && scan.hits.length < limits.hits) {
          try {
            const text = await timed(async () => {
              const page = await doc.getPage(file.next);
              try { return await pageText(page, controller.signal); }
              finally { page.cleanup(); }
            });
            signal.throwIfAborted();
            if (!/[^\s\p{C}]/u.test(text)) file.blank++;
            const range = match(text, scan.query);
            if (range) {
              scan.hits.push({file, ...targetFor(file, file.next), excerpt: excerpt(text, range), query: scan.query});
              found++;
            }
            file.done++;
          } catch (error) {
            signal.throwIfAborted();
            if (controller.signal.aborted) throw controller.signal.reason;
            if (error?.code === "pageLimit") file.skipped++;
            else file.failed++;
          }
          file.next++;
          tried++;
          update();
          await turn();
          signal.throwIfAborted();
        }
        if (file.next > file.total) file.status = "complete";
      } catch (error) {
        signal.throwIfAborted();
        const code = controller.signal.aborted ? controller.signal.reason?.code : error?.code;
        file.status = ["version", "large"].includes(code) ? code : "unreachable";
      } finally {
        const closed = close();
        if (closed && !controller.signal.aborted) await timed(() => closed).catch(() => {});
        signal.removeEventListener("abort", abort);
      }
      signal.throwIfAborted();
      if (file.status !== "pending") scan.cursor++;
      update();
    }
  }

  function rangeInLayer(layer, query) {
    const strings = layer.textContentItemsStr;
    if (!strings || strings.length > limits.chars) return [];
    let size = 0;
    for (const part of strings) {
      size += part.length;
      if (size > limits.chars) return [];
    }
    const found = match(strings.join(""), query);
    if (!found) return [];
    const ranges = [];
    let offset = 0;
    for (const [index, part] of strings.entries()) {
      const end = offset + part.length;
      const text = layer.textDivs[index]?.firstChild;
      if (end > found.start && offset < found.end && text?.nodeType === 3 && text.length === part.length) {
        const range = document.createRange();
        range.setStart(text, Math.max(0, found.start - offset));
        range.setEnd(text, Math.min(part.length, found.end - offset));
        ranges.push(range);
      }
      offset = end;
      if (offset >= found.end) break;
    }
    return ranges;
  }

  const labels = {
    title: ["搜 PDF 原文/译文", "Search PDF text"],
    hint: ["仅在此浏览器中逐批读取书架自带的 PDF。不会跟随外部链接，不做 OCR。", "Searches PDFs supplied with this library in batches, in this browser. No external links or OCR."],
    query: ["PDF 中的词或短句", "Word or phrase in the PDF"],
    scope: ["论文范围", "Papers"], current: ["当前论文", "Current paper"], all: ["全库", "Entire library"],
    edition: ["版别", "Edition"], both: ["原文和译文", "Original and translation"],
    original: ["原文 PDF", "Original PDF"], translation: ["译文 PDF", "Translation PDF"],
    full: ["全文中译", "Full translation"], body: ["正文中译", "Main-text translation"],
    annotated: ["逐页译注", "Page-by-page notes"], guide: ["中文解读", "Chinese reading guide"],
    start: ["开始检索", "Start search"], more: ["继续检索", "Continue search"],
    stop: ["取消检索", "Cancel search"], close: ["关闭", "Close"], coverage: ["文件检索情况", "File coverage"],
    results: ["PDF 搜索结果", "PDF search results"], previous: ["上一页", "Previous page"], next: ["下一页", "Next page"],
    ready: ["输入文字后点「开始检索」。", "Enter a word or phrase, then start the search."],
    invalid: ["请输入 160 字以内且不全是空格或标点的词句。", "Enter up to 160 characters, not just spaces or punctuation."],
    working: ["正在检索…", "Searching…"], paused: ["本批已暂停，可继续检索。", "Batch paused. Continue to search more pages."],
    cancelled: ["已取消；已找到的结果仍可查看或继续检索。", "Cancelled. You can view the results found so far or continue searching."],
    finished: ["本次检索结束。未覆盖内容请看文件检索情况。", "Search ended. Check file coverage for content not searched."],
    maxHits: ["已达 240 个命中页上限，剩余内容可能未查。请缩小范围。", "Stopped at the 240 matching-page limit. Narrow your search to check remaining content."],
    empty: ["已处理页中暂无命中。", "No matches in the processed pages."],
    progress: ["已处理 {done} 页 · {hits} 个命中页 · 完整读取 {full}/{files} 个文件", "{done} pages processed · {hits} matching pages · {full}/{files} files fully read"],
    page: ["第 {page} 页", "p. {page}"], mapped: [" · 对应原文第 {page} 页", " · original p. {page}"],
    pending: ["尚未开始或未读完", "Not started or unfinished"], complete: ["已读取全部页", "All pages read"],
    partial: ["部分页未能读取", "Some pages could not be read"],
    missing: ["无可检索 PDF", "No searchable PDF supplied"], excluded: ["不在书架内，未请求", "Outside the library; not requested"],
    version: ["版次或页数不符，未采用", "Edition mapping or page count did not match"],
    unreachable: ["无法读取或超时", "Unavailable or timed out"], large: ["超过文件大小或页数上限", "File size or page count limit exceeded"],
    counted: [" · 已处理 {done}/{total} 页", " · {done}/{total} pages processed"],
    blank: [" · {count} 页无可提取文字", " · {count} pages without extractable text"],
    skipped: [" · {count} 页太长，未查", " · {count} oversized pages not searched"],
    failed: [" · {count} 页无法读取", " · {count} unreadable pages"],
    position: ["第 {page}/{total} 页", "Page {page} of {total}"],
  };

  function start({entries, loadPdfJs, resolveOriginal, lang, openHit}) {
    const element = (tag, text, className) => {
      const el = document.createElement(tag);
      if (text !== undefined) el.textContent = text;
      if (className) el.className = className;
      return el;
    };
    const dialog = element("dialog", undefined, "pdf-search-dialog");
    dialog.id = "pdf-search-dialog";
    dialog.setAttribute("aria-labelledby", "pdf-search-title");
    dialog.innerHTML = `
      <header><h2 id="pdf-search-title" data-pdf-label="title"></h2>
        <div><button type="button" id="pdf-search-lang"></button>
        <button type="button" id="pdf-search-close" data-pdf-label="close"></button></div></header>
      <p data-pdf-label="hint"></p>
      <form role="search" aria-labelledby="pdf-search-title">
        <label for="pdf-search-query" data-pdf-label="query"></label>
        <input type="search" id="pdf-search-query" maxlength="160" autocomplete="off" autocapitalize="off" spellcheck="false" />
        <div class="pdf-search-options">
          <label><span data-pdf-label="scope"></span> <select id="pdf-search-scope">
            <option value="current" data-pdf-label="current"></option><option value="all" data-pdf-label="all"></option>
          </select></label>
          <label><span data-pdf-label="edition"></span> <select id="pdf-search-edition">
            <option value="both" data-pdf-label="both"></option><option value="original" data-pdf-label="original"></option>
            <option value="translation" data-pdf-label="translation"></option>
          </select></label>
        </div>
        <div class="pdf-search-actions">
          <button type="submit" data-pdf-label="start"></button>
          <button type="button" id="pdf-search-more" data-pdf-label="more" hidden></button>
          <button type="button" id="pdf-search-stop" data-pdf-label="stop" hidden></button>
        </div>
      </form>
      <p id="pdf-search-status" role="status"></p>
      <p id="pdf-search-progress"></p>
      <section id="pdf-search-results" aria-labelledby="pdf-search-result-title" hidden>
        <h3 id="pdf-search-result-title" data-pdf-label="results"></h3>
        <ol id="pdf-search-hits"></ol>
        <div class="pdf-search-actions" id="pdf-search-nav"></div>
      </section>
      <details id="pdf-search-files" hidden>
        <summary data-pdf-label="coverage"></summary>
        <ul id="pdf-search-coverage"></ul>
        <div class="pdf-search-actions" id="pdf-search-file-nav"></div>
      </details>`;
    document.body.append(dialog);
    const get = (key) => dialog.querySelector("#pdf-search-" + key);
    const input = get("query"), scope = get("scope"), edition = get("edition"), hits = get("hits"),
      results = get("results"), coverage = get("coverage"), details = get("files"), more = get("more"), stop = get("stop");
    let paperId, localeOverride, scan, active, latestJob = Promise.resolve(), phase = "ready";
    let view = 0, fileView = 0, focusIndex = -1, shownView = -1, shownCount = 0;
    const fileViewSize = 20;
    const locale = () => localeOverride || lang();
    const text = (key, values) => labels[key][locale() === "en" ? 1 : 0].replace(/\{(\w+)\}/g, (_, name) => values?.[name] ?? "");
    const title = (paper) => (locale() === "zh" && paper.title_zh) || paper.title;
    const editionLabel = (file) => {
      const key = file.paper.edition?.scope || file.paper.translation_scope;
      return text(file.kind) + (file.kind === "translation" && ["full", "body", "annotated", "guide"].includes(key)
        ? ` (${text(key)})` : "");
    };

    function localize() {
      dialog.lang = locale() === "en" ? "en" : "zh-CN";
      for (const el of dialog.querySelectorAll("[data-pdf-label]")) el.textContent = text(el.dataset.pdfLabel);
      const toggle = get("lang");
      toggle.textContent = locale() === "en" ? "中文" : "EN";
      toggle.lang = locale() === "en" ? "zh-CN" : "en";
      toggle.setAttribute("aria-label", locale() === "en" ? "切换为中文" : "Switch to English");
    }

    function pause() {
      if (!active) return;
      const {controller} = active;
      active = null;
      controller.abort();
      phase = "cancelled";
    }

    function reset() {
      pause();
      scan = null;
      phase = "ready";
      view = fileView = 0;
      focusIndex = -1;
      shownView = -1;
      details.open = false;
      render();
    }

    function pager(container, index, total, change) {
      if (!container.childElementCount) {
        const previous = element("button"), position = element("span"), next = element("button");
        previous.type = next.type = "button";
        container.append(previous, position, next);
      }
      const [previous, position, next] = container.children;
      previous.textContent = text("previous");
      next.textContent = text("next");
      position.textContent = text("position", {page: index + 1, total});
      container.hidden = total <= 1;
      for (const [button, delta] of [[previous, -1], [next, 1]]) {
        const target = index + delta;
        const unavailable = target < 0 || target >= total;
        button.setAttribute("aria-disabled", String(unavailable));
        button.onclick = () => { if (!unavailable) change(target); };
      }
    }

    function renderCoverage() {
      if (!details.open || !scan) return;
      const files = scan.files;
      const offset = fileViewSize * fileView;
      const rows = files.slice(offset, offset + fileViewSize).map((file) => {
        let state = file.status;
        if (state === "complete" && (file.failed || file.skipped)) state = "partial";
        let note = text(state) + text("counted", {done: file.done, total: file.total ?? "?"});
        for (const key of ["blank", "skipped", "failed"]) if (file[key]) note += text(key, {count: file[key]});
        return element("li", `${title(file.paper)} · ${editionLabel(file)} — ${note}`);
      });
      coverage.replaceChildren(...rows);
      pager(get("file-nav"), fileView, Math.ceil(files.length / fileViewSize), (index) => {
        fileView = index;
        renderCoverage();
      });
    }

    function showHit(hit, index) {
      const row = element("li"), anchor = element("a", undefined, "pdf-search-hit");
      anchor.href = hit.hash;
      anchor.dataset.index = index;
      const name = element("strong", title(hit.file.paper));
      let page = text("page", {page: hit.physical});
      if (hit.file.kind === "translation" && hit.original) page += text("mapped", {page: hit.original});
      const meta = element("span", `${editionLabel(hit.file)} · ${page}`, "pdf-search-meta");
      const snippet = element("span", undefined, "pdf-search-snippet");
      snippet.lang = hit.file.kind === "original" ? "en" : "zh-CN";
      snippet.append(hit.excerpt.before, element("mark", hit.excerpt.hit), hit.excerpt.after);
      anchor.append(name, meta, snippet);
      row.append(anchor);
      anchor.onclick = (event) => {
        if (event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey) return;
        event.preventDefault();
        focusIndex = index;
        hide();
        openHit(hit, latestJob);
      };
      return row;
    }

    function render() {
      const allHits = scan?.hits || [];
      const offset = view * limits.perView;
      const count = Math.max(0, Math.min(allHits.length - offset, limits.perView));
      if (shownView !== view) {
        shownView = view;
        shownCount = 0;
        hits.replaceChildren();
        hits.start = offset + 1;
      }
      for (; shownCount < count; shownCount++) hits.append(showHit(allHits[offset + shownCount], offset + shownCount));
      results.hidden = !count;
      details.hidden = !scan?.files.length;
      more.hidden = !scan || Boolean(active) || scanEnded(scan);
      stop.hidden = !active;
      const files = scan?.files;
      const progress = files ? text("progress", {hits: allHits.length, files: files.length,
        done: files.reduce((sum, file) => sum + file.done, 0),
        full: files.filter((file) => file.status === "complete" && !file.failed && !file.skipped && !file.blank).length}) : "";
      const status = text(phase) + (!active && files ? " " + progress : "") + (scan && !active && !allHits.length ? " " + text("empty") : "");
      if (get("status").textContent !== status) get("status").textContent = status;
      get("progress").textContent = active ? progress : "";
      pager(get("nav"), view, Math.ceil(allHits.length / limits.perView), (index) => {
        if (active) active.follow = false;
        view = index;
        render();
      });
      renderCoverage();
    }

    function run(continuing) {
      const raw = input.value.trim();
      const key = raw.length <= limits.query ? normalize(raw).key : "";
      if (!key || key.length > limits.query) {
        reset();
        phase = "invalid";
        render();
        input.focus();
        return;
      }
      pause();
      if (!continuing) {
        const kinds = edition.value === "both" ? ["original", "translation"] : [edition.value];
        const papers = entries().filter((paper) => scope.value === "all" || paper.id === paperId);
        scan = createScan(papers.flatMap((paper) => kinds.map((kind) => fileFor(paper, kind, location.href, resolveOriginal))), key);
        view = fileView = 0;
        shownView = -1;
        focusIndex = -1;
      }
      const position = scan;
      const job = {controller: new AbortController(), follow: view >= Math.ceil(position.hits.length / limits.perView) - 1};
      active = job;
      phase = "working";
      render();
      stop.focus();
      latestJob = latestJob.then(async () => {
        if (active !== job) return;
        try {
          await scanBatch(position, job.controller.signal, (file, signal) => openPdf(file, signal, loadPdfJs), () => {
            if (active !== job) return;
            if (job.follow && !hits.contains(document.activeElement)) view = Math.max(0, Math.ceil(position.hits.length / limits.perView) - 1);
            render();
          });
        } catch (error) {
          if (active === job) phase = "cancelled";
        } finally {
          if (active === job) {
            const focus = document.activeElement === stop;
            active = null;
            if (phase !== "cancelled") phase = position.hits.length >= limits.hits ? "maxHits" : scanEnded(position) ? "finished" : "paused";
            render();
            if (focus) (hits.querySelector("a") || (!more.hidden ? more : input)).focus();
          }
        }
      });
    }

    function hide() {
      pause();
      if (dialog.open) dialog.close();
      render();
    }

    function show(id, restore = false) {
      if (!restore && id !== paperId) {
        paperId = id;
        scope.options[0].disabled = !paperId;
        scope.value = paperId ? "current" : "all";
        reset();
      }
      if (!paperId) {
        scope.options[0].disabled = true;
        scope.value = "all";
      }
      localize();
      render();
      if (!dialog.open) dialog.showModal();
      const previous = restore && [...hits.querySelectorAll("a")].find((el) => Number(el.dataset.index) === focusIndex);
      (previous || input).focus();
    }

    dialog.querySelector("form").onsubmit = (event) => { event.preventDefault(); run(false); };
    dialog.addEventListener("cancel", (event) => { event.preventDefault(); hide(); });
    get("close").onclick = hide;
    get("lang").onclick = () => {
      localeOverride = locale() === "en" ? "zh" : "en";
      localize();
      shownView = -1;
      render();
    };
    input.oninput = scope.onchange = edition.onchange = reset;
    more.onclick = () => { if (!more.hidden) run(true); };
    stop.onclick = () => { pause(); render(); (more.hidden ? input : more).focus(); };
    details.ontoggle = renderCoverage;
    hits.addEventListener("focusin", (event) => {
      if (event.target.matches("a")) focusIndex = Number(event.target.dataset.index);
    });
    hits.addEventListener("keydown", (event) => {
      if (!["ArrowUp", "ArrowDown", "Home", "End"].includes(event.key)) return;
      const links = [...hits.querySelectorAll("a")], index = links.indexOf(event.target);
      if (index < 0) return;
      event.preventDefault();
      const target = event.key === "Home" ? 0 : event.key === "End" ? links.length - 1
        : index + (event.key === "ArrowDown" ? 1 : -1);
      links[target]?.focus();
    });
    return {show, hide, get open() { return dialog.open; }};
  }

  return {start, fileFor, targetFor, physicalPage, openPdf, createScan, scanEnded, scanBatch, normalize, match, excerpt, rangeInLayer, limits};
})();

if (typeof module !== "undefined" && module.exports) module.exports = ReReadPdfSearch;
