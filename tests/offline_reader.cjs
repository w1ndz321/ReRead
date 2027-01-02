const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const { pathToFileURL } = require("node:url");

function harness(filename, query = "") {
  const html = fs.readFileSync(filename, "utf8");
  const source = html.match(/<script>([\s\S]*?)<\/script>/)[1];
  const data = html.match(/<script type="application\/json" id="offline-data">([\s\S]*?)<\/script>/)[1];
  const location = new URL(pathToFileURL(filename).href + query);
  let network = 0;
  const rejectsNetwork = () => { network += 1; throw new Error("Network not allowed"); };
  const document = { addEventListener() {}, querySelectorAll: () => [] };
  class Element {
    constructor(tag) {
      this.tagName = tag.toUpperCase();
      this.ownerDocument = document;
      this.nodeType = 1;
      this.children = [];
      this.value = "";
      this.dataset = {};
      this.style = {};
      this.attrs = new Map();
      this.events = {};
      this.classList = new Set();
      this.classList.toggle = (key, enabled) => enabled ? this.classList.add(key) : this.classList.delete(key);
      this.classList.contains = key => this.classList.has(key);
      this.isConnected = true;
    }
    append(...children) { this.children.push(...children); }
    prepend(...children) { this.children.unshift(...children); }
    after() {}
    replaceChildren(...children) { this.children = children; }
    setAttribute(key, value) { this.attrs.set(key, value); }
    getAttribute(key) { return key === "href" ? this.href : this.attrs.get(key); }
    removeAttribute(key) { this.attrs.delete(key); }
    matches(selectors) {
      return selectors.split(",").map(selector => selector.trim()).some(selector => {
        if (selector.startsWith(".")) return this.className?.split(" ").includes(selector.slice(1));
        if (selector === "[data-excerpt-section]") return Object.hasOwn(this.dataset, "excerptSection");
        return this.tagName.toLowerCase() === selector;
      });
    }
    querySelectorAll(selector) { return flatten(this).slice(1).filter(el => el.matches?.(selector)); }
    querySelector(selector) { return this.querySelectorAll(selector)[0]; }
    addEventListener(name, fn) { this.events[name] = fn; }
    focus() { document.activeElement = this; }
    scrollIntoView() {}
    get childElementCount() { return this.children.length; }
    get textContent() { return this.children.map(el => el.textContent).join(""); }
    set textContent(value) { this.children = value ? [document.createTextNode(value)] : []; }
    get options() { return this.children; }
    showModal() { this.open = true; }
    close() { this.open = false; this.events.close?.(); }
    set innerHTML(_value) { throw new Error("Do not turn reading data into HTML"); }
  }
  const controls = Object.fromEntries(Array.from(html.split("<noscript>")[0].matchAll(/\bid="([\w-]+)"/g),
    ([, id]) => [id, new Element("div")]));
  for (const id of Array.from(html.slice(html.indexOf("</noscript>")).split('<script type="application/json"')[0]
    .matchAll(/\bid="([\w-]+)"/g), ([, id]) => id)) controls[id] = new Element("div");
  controls["offline-data"] = new Element("script");
  controls.reader.hidden = true;
  Object.assign(document, { body: new Element("body"), documentElement: new Element("html"),
    getElementById: id => controls[id], createElement: tag => new Element(tag),
    createElementNS: (_namespace, tag) => new Element(tag),
    createTextNode: value => ({ nodeType: 3, textContent: String(value), data: String(value) }),
    createTreeWalker(root) {
      const items = flatten(root).slice(1).values();
      return { nextNode() { this.currentNode = items.next().value; return this.currentNode; } };
    },
    createRange() {
      return {
        setStart(text, offset) { this.start = text; this.startOffset = offset; },
        setEnd(text, offset) { this.end = text; this.endOffset = offset; },
      };
    },
  });
  controls["offline-data"].textContent = data;
  const brand = new Element("a");
  const headerLinks = new Element("div");
  document.querySelector = selector => selector === ".brand" ? brand :
    selector === ".header-links" ? headerLinks : undefined;
  const selection = { removeAllRanges() { this.range = undefined; }, addRange(range) { this.range = range; } };
  const window = {
    getSelection: () => selection,
    scrollTo() {}, scrollY: 0, get localStorage() { throw new Error("Storage unavailable"); },
    matchMedia: () => ({ matches: false, addEventListener() {} }),
    addEventListener(name, fn) { this[name] = fn; },
  };
  const history = { pushState(_state, _title, href) { location.href = new URL(href, location.href); } };
  history.replaceState = history.pushState;
  let clipboard;
  const finished = vm.runInNewContext(source, {
    URL, URLSearchParams, document, window, history, location, requestAnimationFrame: callback => callback(),
    navigator: { clipboard: { async writeText(text) { clipboard = text; } } },
    fetch: rejectsNetwork, XMLHttpRequest: rejectsNetwork, Worker: rejectsNetwork,
  });
  const rows = () => controls.papers.children;
  const open = row => { row.events.click(); location.hash = row.href; window.popstate(); };
  const mode = value => { controls["search-mode"].value = value; controls["search-mode"].onchange(); };
  const input = value => { controls.search.value = value; controls.search.events.input({}); };
  const route = hash => { location.hash = hash; window.popstate(); };
  return { finished, controls, rows, open, mode, input, route, location, document, headerLinks, selection,
    clipboard: () => clipboard, network: () => network };
}

function flatten(el) {
  return [el, ...(el.children || []).flatMap(flatten)];
}

async function pdfLinks(dist) {
  const paper = "offline-example";
  const paths = ["attachments", "editions", "translations"].map(folder => `${folder}/${paper}.pdf`);
  const safeLink = (el, fragment = "") => {
    assert.ok(el, "expected local PDF link");
    assert.equal(el.tagName, "A");
    const [relative] = el.href.split("#", 1);
    assert.ok(paths.includes(relative), `verified relative PDF path: ${el.href}`);
    assert.equal(el.href, relative + fragment);
    assert.equal(el.download, `${paper}.pdf`);
    assert.equal(el.target, "_blank");
    assert.equal(el.rel, "noopener noreferrer");
  };
  let routes = 0;
  for (const language of ["en", "zh"]) {
    const view = harness(path.join(dist, "offline.html"), `?lang=${language}`);
    await view.finished;
    assert.equal(view.controls["library-loading"].hidden, true);
    for (const suffix of ["/results", "/short/section-1", "/bilingual/2"]) {
      view.route(`#paper/${paper}${suffix}`);
      const reader = view.controls.reader;
      const elements = flatten(reader);
      const files = elements.filter(el => el.className === "offline-file");
      assert.deepEqual(files.map(file => file.children[1].textContent), paths);
      for (const [link, code] of files.map(file => file.children)) {
        safeLink(link);
        assert.equal(code.tagName, "CODE");
        assert.equal(code.textContent, link.href);
      }
      const original = suffix === "/results" ? elements.find(el => el.textContent === "已核验原文" && el.tagName === "A") : undefined;
      elements.filter(el => el.download || el.target === "_blank").forEach(el => safeLink(el, el === original ? "#page=2" : ""));
      if (suffix === "/results") {
        safeLink(original, "#page=2");
        assert.equal(original.href, `${paths[0]}#page=2`);
      }
      if (suffix.startsWith("/short")) safeLink(elements.find(el => el.className === "local-original" && el.href === paths[0]));
      assert.match(reader.textContent, language === "en" ? /open it in a new tab/ : /在新标签页打开/);
      assert.match(reader.textContent, language === "en" ? /copy the relative path/ : /复制链接下方的相对路径/);
      routes += 1;
    }
    view.route("#paper/offline-other");
    assert.match(view.controls.reader.textContent, language === "en" ? /no local original attachment/ : /没有本地原文附件/);
    assert.ok(flatten(view.controls.reader).every(el => !el.download && !el.target && !el.className?.startsWith("offline-file")));
    assert.equal(view.network(), 0);
    routes += 1;
  }
  console.log(`synthetic: ${routes} PDF link route/language checks, verified paths, isolated link targets, zero network calls`);
}

async function compatibility(dist) {
  const filename = path.join(dist, "offline.html");
  const paper = "offline-example";
  for (const language of ["zh", "en"]) {
    const root = `#paper/${paper}/bilingual`;
    const initial = `${root}/2/pdf-original`;
    const view = harness(filename, `?lang=${language}${initial}`);
    const reader = view.controls.reader;
    await view.finished;
    assert.equal(view.controls["library-loading"].hidden, true);
    const checkNotice = () => {
      const status = flatten(reader).find(el => el.getAttribute?.("role") === "status");
      assert.match(status?.textContent || "", language === "zh" ? /此 PDF 搜索结果无法在离线入口定位/ : /This PDF search result cannot be located offline/);
      assert.ok(!flatten(reader).some(el => el.tagName === "CANVAS" || el.classList?.has("pdf-search-hit-page")));
    };
    for (const hash of [initial, `${root}/2/pdf-translation`]) {
      if (hash !== initial) view.route(hash);
      checkNotice();
      assert.match(reader.textContent, /译文二/);
      assert.doesNotMatch(reader.textContent, /译文一/);
      assert.equal(view.location.hash, hash);
    }
    for (const hash of [`${root}/3/pdf-original`, `${root}/02/pdf-original`, `${root}/1/pdf-translation`,
      "#paper/offline-other/bilingual/2/pdf-original", "#paper/offline-bare/bilingual/2/pdf-translation"]) {
      view.route(hash);
      checkNotice();
      assert.ok(!flatten(reader).some(el => el.id === "offline-page"));
      assert.doesNotMatch(reader.textContent, /译文[一二]/);
    }
    view.route("#paper/offline-pdf-only/bilingual/2/pdf-original");
    checkNotice();
    assert.match(reader.textContent, language === "zh" ? /原文第 2 页对应译文 PDF 第 1 页/ : /Original page 2 corresponds to translation PDF page 1/);
    assert.ok(!flatten(reader).some(el => el.id === "offline-page"));
    assert.equal(view.network(), 0);
  }
  const view = harness(filename, "?lang=zh");
  await view.finished;
  const reader = view.controls.reader;
  const button = (parent, label) => {
    const control = flatten(parent).find(el => el.tagName === "BUTTON" && el.textContent === label);
    assert.ok(control, `Expected button: ${label}`);
    return control;
  };
  view.route(`#paper/${paper}/results`);
  const elements = flatten(reader);
  for (const label of ["空片段", "零页", "前导零", "超长数字", "附加命令", "转义片段", "双片段", "自定义片段", "未列附件"]) {
    assert.match(reader.textContent, new RegExp(label));
    assert.ok(!elements.some(el => el.tagName === "A" && el.textContent === label), label);
  }
  const dialog = flatten(view.document.body).find(el => el.tagName === "DIALOG");
  assert.ok(dialog);
  for (const [suffix, expected] of [["results", "离线证据计数 37。"], ["short/section-1", "短卡特有检索短语"]]) {
    view.route(`#paper/${paper}/${suffix}`);
    const add = button(reader, "摘录");
    assert.match(add.getAttribute("aria-label"), /^摘录 · /);
    add.onclick({ detail: 0 });
    assert.equal(dialog.open, true);
    const picker = flatten(dialog).find(el => el.tagName === "SELECT");
    picker.value = "0";
    picker.onchange();
    const save = button(dialog, "存入对照");
    assert.equal(save.disabled, false);
    save.onclick();
    assert.equal(dialog.open, false);
    const compare = flatten(view.headerLinks).find(el => el.classList?.has("excerpt-entry"));
    assert.ok(compare);
    compare.onclick({ currentTarget: compare });
    assert.equal(dialog.open, true);
    const row = flatten(dialog).find(el => el.tagName === "LI" && el.querySelector("blockquote")?.textContent === expected);
    assert.ok(row, `Expected saved quote: ${expected}`);
    await button(dialog, "复制 Markdown").onclick();
    assert.ok(view.clipboard().includes(`> ${expected}`));
    const back = row.querySelector("a");
    assert.equal(back.textContent, "回到片段");
    back.onclick({ preventDefault() {} });
    assert.equal(dialog.open, false);
    assert.ok(view.location.hash.startsWith(`#paper/${paper}/${suffix}/~clip/`));
    assert.ok(view.document.activeElement.classList.has("excerpt-target"));
    assert.equal(view.document.activeElement.textContent, expected);
    assert.equal(view.selection.range.endOffset, expected.length);
  }
  view.route("#paper/offline-other/results");
  assert.ok(!flatten(reader).some(el => el.tagName === "BUTTON" && el.textContent === "摘录"));
  assert.equal(view.network(), 0);
  console.log("synthetic: 9 rejected PDF targets, 16 legacy bookmark/language checks, 2 card excerpt save/copy/return flows, zero network calls");
}

async function compare(dist, synthetic) {
  const { reader: onlineReader } = require("./content_search.cjs");
  const filename = path.join(dist, "offline.html");
  const original = JSON.parse(fs.readFileSync(path.join(dist, "data.json"), "utf8"));
  const offline = harness(filename, "?status=all");
  const online = await onlineReader(dist, original, "?status=all");
  await offline.finished;
  assert.equal(offline.controls["library-loading"].hidden, true, "Generated script must initialize the real reader");
  if (synthetic) assert.equal(offline.document.documentElement.lang, "en");
  const compareRows = (mode, query) => {
    for (const view of [online, offline]) { view.mode(mode); view.input(query); }
    assert.deepEqual(offline.rows().map(row => row.href), online.rows().map(row => row.href), `${mode} result order`);
  };
  compareRows("title", synthetic ? "Offline Synthetic Example" : "Many AI Analysts");
  const query = synthetic ? "离线证据计数 37" : "3,303 次通过审核";
  compareRows("title", query);
  assert.equal(offline.rows().length, 0);
  compareRows("content", query);
  const first = offline.rows()[0];
  const paper = synthetic ? "offline-example" : "many-ai-analysts";
  assert.equal(first.href, `#paper/${paper}/results`);
  offline.open(first);
  assert.equal(offline.document.activeElement.id, "results");
  assert.ok(offline.document.activeElement.classList.has("is-highlighted"));
  assert.match(offline.location.search, /search=content/);
  assert.ok(flatten(offline.controls.reader).every(el => !String(el.href).startsWith("https:")));
  if (synthetic) {
    assert.match(offline.controls.reader.textContent, /<\/ScRiPt><img/);
    assert.ok(!flatten(offline.controls.reader).some(el => el.tagName === "IMG"));
  }
  offline.controls.reader.children[0].onclick();
  assert.equal(offline.location.hash, "");
  assert.equal(offline.controls.search.value, query);
  assert.equal(offline.document.activeElement.href, first.href);
  offline.controls["language-toggle"].onclick();
  const language = offline.location.searchParams.get("lang");
  assert.equal(offline.document.documentElement.lang, language === "en" ? "en" : "zh-CN");
  const fresh = harness(filename, offline.location.search);
  await fresh.finished;
  assert.equal(fresh.document.documentElement.lang, offline.document.documentElement.lang);
  if (synthetic) {
    compareRows("content", "短卡特有检索短语");
    offline.open(offline.rows()[0]);
    assert.match(offline.document.activeElement.textContent, /短卡结果/);
    offline.route(`#paper/${paper}/bilingual/2`);
    assert.match(offline.controls.reader.textContent, /译文二/);
    assert.ok(flatten(offline.controls.reader).some(el => el.download && el.href === `attachments/${paper}.pdf`));
    const previous = flatten(offline.controls.reader).find(el => el.tagName === "BUTTON" && /上一页|Previous page/.test(el.textContent));
    previous.onclick();
    assert.match(offline.controls.reader.textContent, /译文一/);
    assert.equal(offline.location.hash, `#paper/${paper}/bilingual/1`);
    const image = flatten(offline.controls.reader).find(el => el.tagName === "IMG");
    assert.equal(image.alt, "合成图");
    assert.match(image.src, /^data:image\/png;base64,/);
    offline.route("#paper/offline-other");
    assert.match(offline.controls.reader.textContent, /没有本地原文附件|has no local original attachment/);
  }
  assert.equal(offline.network(), 0);
  assert.equal(fresh.network(), 0);
  console.log(`${synthetic ? "synthetic" : "demo"}: search-order parity, card focus and return, disabled storage, zero network calls`);
  if (synthetic) await pdfLinks(dist);
}

if (require.main === module) {
  const dist = path.resolve(process.argv[2]);
  const mode = process.argv[3];
  const run = mode === "compatibility" ? compatibility(dist) : mode === "pdf-links" ? pdfLinks(dist) : compare(dist, mode === "synthetic");
  run.catch(error => {
    console.error(error);
    process.exitCode = 1;
  });
}
