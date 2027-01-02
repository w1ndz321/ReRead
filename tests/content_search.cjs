const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

async function reader(assets, library, initial = "") {
  const location = new URL("http://127.0.0.1/" + initial);
  const controls = Object.fromEntries(Array.from(fs.readFileSync(path.join(assets, "index.html"), "utf8")
    .matchAll(/\bid="([\w-]+)"/g), ([, id]) => [id, new Element("control")]));
  function Element(tag) {
    this.tagName = tag.toUpperCase();
    this.children = [];
    this.value = "";
    this.attrs = new Map();
    this.events = {};
    this.classList = new Set();
    this.classList.toggle = (key, enabled) => enabled ? this.classList.add(key) : this.classList.delete(key);
    this.isConnected = true;
  }
  Object.assign(Element.prototype, {
    append(...items) { this.children.push(...items); },
    prepend(...items) { this.children.unshift(...items); },
    after() {},
    replaceChildren(...items) { this.children = items; this.textContent = ""; },
    setAttribute(key, value) { this.attrs.set(key, value); },
    getAttribute(key) { return key === "href" ? this.href : this.attrs.get(key); },
    removeAttribute(key) { this.attrs.delete(key); },
    querySelector(tag) { return this.children.find(item => item.tagName?.toLowerCase() === tag); },
    addEventListener(name, fn) { this.events[name] = fn; },
    dispatchEvent(event) {
      this.events[event.type]?.(event);
      if (event.type === "input") this.oninput?.(event);
    },
    focus() { document.activeElement = this; },
    scrollIntoView() {},
  });
  Object.defineProperties(Element.prototype, {
    childElementCount: { get() { return this.children.length; } },
    textContent: {
      get() { return this.text || this.children.map(item => item.textContent ?? item).join(""); },
      set(value) { this.text = value; this.children = []; },
    },
    innerHTML: { set() { throw new Error("Search results must not render data as HTML"); } },
  });
  const document = {
    body: new Element("body"), documentElement: new Element("html"),
    getElementById: id => controls[id], createElement: tag => new Element(tag),
    createTextNode: text => ({ textContent: text }),
    querySelectorAll: () => [], addEventListener: () => {},
  };
  const window = {
    scrollTo: () => {}, scrollY: 0, localStorage: { getItem: () => null, setItem: () => {} },
    matchMedia: () => ({ matches: false, addEventListener: () => {} }),
    addEventListener(name, fn) { this[name] = fn; },
  };
  const writes = [];
  const history = { pushState(_state, _title, href) {
    writes.push(href);
    location.href = new URL(href, location);
  } };
  history.replaceState = history.pushState;
  controls.reader.hidden = true;
  const source = ["locale.js", "library-ui.js", "app.js"].map(name => fs.readFileSync(path.join(assets, name), "utf8")).join("\n")
    .replace(/\ninit\(\);\s*$/, "");
  await vm.runInNewContext(source + `
    setupSidebar = setupLibraryUI = renderTopics = () => {};
    chevronSvg = () => node("svg");
    renderRichText = text => node("p", "", text);
    init();`, {
    URL, URLSearchParams, document, window, history, location, requestAnimationFrame: fn => fn(),
    fetch: async url => {
      assert.equal(url, "data.json");
      return { ok: true, json: async () => library };
    },
    console: { error(error) { throw error; } },
  });
  const mode = value => { controls["search-mode"].value = value; controls["search-mode"].onchange(); };
  const input = (value, params) => { controls.search.value = value; controls.search.dispatchEvent({ type: "input", ...params }); };
  const rows = () => controls.papers.children;
  const open = row => { row.events.click(); location.hash = row.href; window.popstate(); };
  const back = () => { location.hash = ""; window.popstate(); };
  return { controls, mode, input, rows, open, back, document, location, writes };
}

function markedText(row) {
  const context = row.children[0].children.find(child => child.className === "search-match");
  return context?.querySelector("span")?.children.filter(child => child.tagName === "MARK")
    .map(child => child.textContent) ?? [];
}

async function demo(assets, data) {
  const title = data.papers.find(paper => paper.id === "many-ai-analysts").title;
  const paper = data.papers.find(entry => entry.id === "many-ai-analysts");
  const shadow = { ...paper, id: "search-synthetic-entry", title: "Synthetic card entry", title_zh: "",
    sections: { results: { text: `Reference title: ${title}` },
      method: { text: "混合文本：DÉMO　Ｆｏｒｍ，另有 co\u0301de 和 ﬃ。" },
      trace: { text: `分界标记${"字".repeat(170)}结尾` } }, translations: undefined,
    added_at: "2099-01-01", year: 2099 };
  const sample = { ...data, papers: [...data.papers, shadow] };
  const { controls, mode, input, rows, open, back, document, location, writes } = await reader(assets, sample, "?status=bilingual&sort=year");
  assert.equal(controls["search-mode"].value, "title");
  input("3,303 次通过审核");
  assert.equal(rows().length, 0);
  mode("content");
  assert.equal(rows().length, 1);
  assert.equal(rows()[0].href, "#paper/many-ai-analysts/results");
  assert.match(rows()[0].textContent, /关键结果与实验条件.*3,303 次通过审核/);
  assert.deepEqual(markedText(rows()[0]), ["3,303 次通过审核"]);
  assert.equal(location.searchParams.get("search"), "content");
  const resultLink = rows()[0].href;
  open(rows()[0]);
  const section = document.activeElement;
  assert.equal(section.id, "results");
  assert.equal(section.tabIndex, -1);
  const sources = section.children.find(child => child.className === "source-locations");
  assert.equal(new URL(sources.children[0].href).hash, "#page=6");
  back();
  assert.equal(document.activeElement.href, resultLink);
  assert.equal(controls.search.value, "3,303 次通过审核");
  controls["read-status"].value = "reference";
  controls["read-status"].onchange();
  input("confirmation-seeking");
  assert.equal(rows().length, 0);
  assert.equal(controls["read-status"].value, "reference");
  controls["reset-filters"].onclick();
  assert.equal(rows().length, 1);
  assert.match(rows()[0].textContent, /Confirmation Seeking/i);
  assert.deepEqual(markedText(rows()[0]), ["Confirmation Seeking"]);
  assert.equal(rows()[0].href, "#paper/many-ai-analysts/method");
  input("CONFIRMATION\u00a0  SEEKING");
  assert.deepEqual(markedText(rows()[0]), ["Confirmation Seeking"]);
  input("3，303　 次通过审核");
  assert.deepEqual(markedText(rows()[0]), ["3,303 次通过审核"]);
  input("dÉmO　form");
  assert.deepEqual(markedText(rows()[0]), ["DÉMO Ｆｏｒｍ"]);
  input("códe 混合文本");
  assert.deepEqual(markedText(rows()[0]), ["混合文本", "co\u0301de"]);
  input("混合文本 fi");
  assert.deepEqual(markedText(rows()[0]), ["混合文本"]);
  assert.match(rows()[0].textContent, /ﬃ/);
  input(`分界标记${"字".repeat(170)}结尾`);
  assert.equal(rows()[0].href, "#paper/search-synthetic-entry/trace");
  assert.match(rows()[0].textContent, /分界标记字+…/);
  assert.deepEqual(markedText(rows()[0]), []);
  controls.sort.value = "year";
  controls.sort.onchange();
  input(title);
  assert.equal(rows()[0].href, "#paper/many-ai-analysts");
  assert.ok(rows().some(row => row.href === "#paper/search-synthetic-entry/results"));
  input("[] * ؟");
  assert.equal(rows().length, 0);
  input("<svg/onload=alert(1)>");
  assert.equal(rows().length, 0);
  input("zz-no-match-94731");
  assert.equal(rows().length, 0);
  controls["clear-search"].onclick();
  assert.equal(controls["read-status"].value, "bilingual");
  assert.equal(controls.sort.value, "year");
  assert.equal(controls["search-mode"].value, "content");
  assert.equal(location.searchParams.has("q"), false);
  assert.equal(document.activeElement, controls.search);
  const priorURL = location.href;
  const priorRows = rows();
  controls.search.dispatchEvent({ type: "compositionstart" });
  input("3,303 次", { isComposing: true });
  assert.equal(location.searchParams.has("q"), false);
  input("3,303 次通过审核", { isComposing: true });
  assert.equal(location.href, priorURL);
  assert.equal(rows(), priorRows);
  const beforeCommit = writes.length;
  controls.search.dispatchEvent({ type: "compositionend" });
  assert.equal(location.searchParams.get("q"), "3,303 次通过审核");
  assert.equal(rows().length, 1);
  assert.equal(writes.length - beforeCommit, 1);
  assert.equal(rows()[0].href, resultLink);
  const committedRow = rows()[0];
  input("3,303 次通过审核");
  assert.equal(rows()[0], committedRow);
  assert.equal(writes.length - beforeCommit, 1);
  open(committedRow);
  back();
  const restoredRow = rows()[0];
  const afterBack = writes.length;
  input("3,303 次通过审核");
  assert.equal(rows()[0], restoredRow);
  assert.equal(document.activeElement, restoredRow);
  assert.equal(controls.sort.value, "year");
  assert.equal(writes.length, afterBack);
  controls["clear-search"].onclick();
  assert.equal(controls["read-status"].value, "bilingual");
  const shared = await reader(assets, data, "?lang=en&search=content&q=" + encodeURIComponent("3,303 次通过审核") + resultLink);
  assert.equal(shared.document.activeElement.id, "results");
  assert.match(shared.document.activeElement.textContent, /Results and experimental setup/);
  const titleLink = await reader(assets, data, "?q=" + encodeURIComponent("ＡＩ Analysts，One Dataset"));
  assert.equal(titleLink.rows()[0].href, "#paper/many-ai-analysts/bilingual");
}

async function personal(assets, data) {
  const { rows, mode, input, open, back, document, controls, location, writes } = await reader(assets, data);
  input("均为十次");
  assert.equal(rows().length, 0);
  mode("content");
  assert.equal(rows().length, 1);
  assert.equal(rows()[0].href, "#paper/example/claim-1");
  assert.match(rows()[0].textContent, /观察结果.*均为十次/);
  assert.deepEqual(markedText(rows()[0]), ["均为十次"]);
  open(rows()[0]);
  assert.match(document.activeElement.children.at(-1).href, /papers\/example\/paper\.pdf#page=2$/);
  back();
  controls["read-status"].value = "short";
  controls["read-status"].onchange();
  const previous = location.href;
  controls.search.dispatchEvent({ type: "compositionstart" });
  input("试验标记", { isComposing: false });
  assert.equal(location.href, previous);
  controls.sort.onchange();
  assert.equal(location.href, previous);
  assert.equal(rows()[0].href, "#paper/example/claim-1");
  controls.search.dispatchEvent({ type: "compositionend" });
  assert.equal(location.searchParams.get("q"), "试验标记");
  assert.equal(controls["read-status"].value, "short");
  assert.match(rows()[0].textContent, /<em data-probe="literal">试验标记<\/em>/);
  assert.deepEqual(markedText(rows()[0]), ["试验标记"]);
  const committed = rows()[0];
  const afterCommit = writes.length;
  input("试验标记");
  assert.equal(rows()[0], committed);
  assert.equal(writes.length, afterCommit);
  input("intervention uses ten trials");
  assert.equal(rows().length, 0);
  input("example");
  assert.equal(rows()[0].href, "#paper/example");
  controls["reset-filters"].onclick();
  input("awaiting card");
  assert.equal(rows()[0].href, "#paper/pending");
}

if (require.main === module) {
  const [kind, assets, inputPath] = process.argv.slice(2);
  const data = JSON.parse(fs.readFileSync(inputPath || 0, "utf8"));
  (kind === "personal" ? personal : demo)(assets, data).catch(error => {
    console.error(error);
    process.exitCode = 1;
  });
}
module.exports = { reader };
