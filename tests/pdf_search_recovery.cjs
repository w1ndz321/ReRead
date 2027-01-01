"use strict";

const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const test = require("node:test");
const vm = require("node:vm");
const search = require("../web/pdf-search.js");

const base = "https://synthetic.invalid/library/";
const source = readFileSync(require.resolve("../web/pdf-search.js"), "utf8");
const turn = () => new Promise(setImmediate);
const record = (id = "example", pages = 1) => ({id, source: {page_count: pages, attachment: `attachments/${id}.pdf`}});
const fileFor = (api, id, pages) => api.fileFor(record(id, pages), "original", base, (paper) => paper.source.attachment);
const textPage = (str) => ({cleanup() {}, streamTextContent: () => new ReadableStream({start(controller) {
  controller.enqueue({items: [{str}]});
  controller.close();
}})});
const documentHandle = (...pages) => ({doc: {numPages: pages.length, getPage: (number) => textPage(pages[number - 1])}, close() {}});

function withDeadlines() {
  const deadlines = new Set();
  const context = vm.createContext({AbortController, URL, module: {exports: {}}, setTimeout(callback, delay) {
    if (delay !== search.limits.timeout) return setTimeout(callback, delay);
    const handle = {callback};
    deadlines.add(handle);
    return handle;
  }, clearTimeout(handle) {
    if (!deadlines.delete(handle)) clearTimeout(handle);
  }});
  vm.runInContext(source, context, {filename: "web/pdf-search.js"});
  return {api: context.module.exports, expire() {
    assert.equal(deadlines.size, 1);
    [...deadlines][0].callback();
  }};
}

test("manual cancellation releases a stalled page and does not await closing the handle", {timeout: 1500}, async () => {
  const pendingPage = Promise.withResolvers(), started = Promise.withResolvers();
  const controller = new AbortController();
  const file = fileFor(search, "example", 1), scan = search.createScan([file], "needle");
  let closes = 0, cleanups = 0;
  const pending = search.scanBatch(scan, controller.signal, () => ({doc: {numPages: 1, getPage() {
    started.resolve();
    return pendingPage.promise;
  }}, close() {
    closes++;
    return new Promise(() => {});
  }}));
  await started.promise;
  controller.abort();
  await assert.rejects(pending, {name: "AbortError"});
  assert.deepEqual([file.status, file.next, file.done, scan.hits.length, closes], ["pending", 1, 0, 0, 1]);
  await search.scanBatch(scan, new AbortController().signal, () => documentHandle("needle"));
  pendingPage.resolve({cleanup() { cleanups++; }, streamTextContent() { assert.fail("Stale page was read"); }});
  await turn();
  assert.deepEqual([scan.hits.length, file.done, cleanups, closes], [1, 1, 1, 1]);
});

test("page deadline preserves prior hits and continues with the next file before late rejection", {timeout: 1500}, async () => {
  const {api, expire} = withDeadlines();
  const waiting = Promise.withResolvers(), started = Promise.withResolvers();
  const first = fileFor(api, "first", 2), second = fileFor(api, "second");
  const scan = api.createScan([first, second], "needle");
  let closes = 0;
  const pending = api.scanBatch(scan, new AbortController().signal, (file) => file === second
    ? documentHandle("needle") : {doc: {numPages: 2, getPage(number) {
      if (number === 1) return textPage("needle");
      started.resolve();
      return waiting.promise;
    }}, close() { closes++; }});
  await started.promise;
  expire();
  await pending;
  assert.deepEqual([first.status, first.next, first.done, second.status, second.done, scan.hits.length, closes],
    ["unreachable", 2, 1, "complete", 1, 2, 1]);
  waiting.reject(new Error("Late synthetic page rejection"));
  await turn();
});

test("abandoned loader closes a late handle once; a stalled close also has a deadline", {timeout: 1500}, async () => {
  const {api, expire} = withDeadlines();
  const opening = Promise.withResolvers(), controller = new AbortController();
  const file = fileFor(api, "example"), scan = api.createScan([file], "needle");
  let lateCloses = 0;
  const pending = api.scanBatch(scan, controller.signal, () => opening.promise);
  controller.abort();
  await assert.rejects(pending, {name: "AbortError"});
  const closing = Promise.withResolvers();
  const continued = api.scanBatch(scan, new AbortController().signal, () => ({...documentHandle("needle"), close() {
    closing.resolve();
    return new Promise(() => {});
  }}));
  await closing.promise;
  expire();
  await continued;
  opening.resolve({close() { lateCloses++; }});
  await turn();
  assert.deepEqual([scan.hits.length, file.status, file.done, lateCloses], [1, "complete", 1, 1]);
});

test("aborted download cancels a late body without opening PDF.js", {timeout: 1500}, async () => {
  const downloading = Promise.withResolvers(), started = Promise.withResolvers(), controller = new AbortController();
  const file = fileFor(search, "example");
  let cancels = 0, releases = 0;
  const open = search.openPdf(file, controller.signal, async () => ({getDocument() { assert.fail("Late PDF parsed"); }}),
    () => { started.resolve(); return downloading.promise; });
  await started.promise;
  controller.abort();
  await assert.rejects(open, {name: "AbortError"});
  downloading.resolve({ok: true, body: {getReader: () => ({
    read() { assert.fail("Late body read"); }, cancel() { cancels++; }, releaseLock() { releases++; },
  })}});
  await turn();
  assert.deepEqual([cancels, releases], [1, 1]);
});

test("PDF.js task waiting is abortable even if destroy never acknowledges", {timeout: 1500}, async () => {
  const loading = Promise.withResolvers(), started = Promise.withResolvers(), controller = new AbortController();
  const file = fileFor(search, "example");
  let destroys = 0;
  const open = search.openPdf(file, controller.signal, async () => ({getDocument() {
    started.resolve();
    return {promise: loading.promise, destroy() { destroys++; return new Promise(() => {}); }};
  }}), async () => new Response(Uint8Array.of(1)));
  await started.promise;
  controller.abort();
  await assert.rejects(open, {name: "AbortError"});
  loading.reject(new Error("Late synthetic worker rejection"));
  await turn();
  assert.equal(destroys, 1);
});

test("unresponsive text stream receives Error cancellation before worker destruction", {timeout: 1500}, async () => {
  const waiting = Promise.withResolvers(), started = Promise.withResolvers(), controller = new AbortController();
  const file = fileFor(search, "example"), scan = search.createScan([file], "needle");
  const events = [];
  let reason;
  const pdfjs = {getDocument() {
    return {promise: Promise.resolve({numPages: 1, getPage: () => ({cleanup() {}, streamTextContent: () => ({getReader: () => ({
      read() { started.resolve(); return waiting.promise; },
      cancel(error) { reason = error; events.push("cancel"); return new Promise(() => {}); },
      releaseLock() { events.push("release"); },
    })})})}), destroy() { events.push("destroy"); return new Promise(() => {}); }};
  }};
  const batch = search.scanBatch(scan, controller.signal, (active, signal) =>
    search.openPdf(active, signal, async () => pdfjs, async () => new Response(Uint8Array.of(1))));
  await started.promise;
  controller.abort();
  await assert.rejects(batch, {name: "AbortError"});
  await turn();
  assert.ok(reason instanceof Error);
  assert.deepEqual(events, ["cancel", "destroy", "release"]);
  waiting.reject(new Error("Late synthetic stream rejection"));
  await turn();
  assert.deepEqual([file.next, file.done, scan.hits.length], [1, 0, 0]);
});

test("folding and excerpts preserve original UTF-16 ranges and both sides of clipped pairs", () => {
  const text = "🙂각한각 ὈΣ\nＣＡＦＥ\u0301 micro-\nScope 𠮷";
  const hit = (phrase) => search.match(text, search.normalize(phrase).key);
  assert.deepEqual(hit("각"), {start: 2, end: 3});
  assert.deepEqual(hit("한각"), {start: 3, end: 8});
  assert.equal(search.normalize("Ὀς").key, search.normalize("ὈΣ").key);
  const wrapped = hit("ὀς café microscope 𠮷");
  assert.equal(text.slice(wrapped.start, wrapped.end), "ὈΣ\nＣＡＦＥ\u0301 micro-\nScope 𠮷");
  const phrase = "🙂" + " ".repeat(157) + "🙂" + " ".repeat(81) + "🙂" + " ".repeat(157) + "🙂";
  const before = "🙂" + "a".repeat(79), after = "b".repeat(99) + "🙂";
  const excerpt = search.excerpt(before + phrase + after, {start: before.length, end: before.length + phrase.length});
  assert.equal(excerpt.before, "…" + "a".repeat(79));
  assert.equal(excerpt.after, "b".repeat(99) + "…");
  assert.equal(excerpt.hit, "🙂 … 🙂");
  for (const part of Object.values(excerpt)) assert.ok(!/\p{Cs}/u.test(part));
});

function historyFixture(initialState = {retained: true}, initialUrl = base) {
  const app = readFileSync(require.resolve("../web/app.js"), "utf8");
  const registration = app.match(/^    if \(typeof ReReadPdfSearch !== "undefined"\) \{[^]*?^    \}/m)[0];
  const restoration = app.match(/^    const restoreView = \(\) => \{[^]*?^    \};/m)[0];
  const location = new URL(initialUrl), pages = [{url: location.href, state: initialState, key: "start"}];
  const targets = {}, views = [];
  let index = 0, nextKey = 0, windowScrolls = 0, capturedOpen;
  const control = () => ({replaceChildren() {}});
  for (const id of ["reader", "library", "pdf-search-entry"]) targets[id] = control();
  targets.reader.hidden = true;
  const history = {get state() { return pages[index].state; }, pushState(state, _, hash) {
    location.href = new URL(hash, location).href;
    pages.splice(++index, pages.length, {url: location.href, state: structuredClone(state), key: `entry-${++nextKey}`});
  }, replaceState() { assert.fail("Search must not replace a history entry"); }};
  const ReReadPdfSearch = {...search, start({openHit}) {
    capturedOpen = openHit;
    return {open: false, hide() { this.open = false; }, show() { this.open = true; }};
  }};
  const noOp = () => {};
  const context = vm.createContext({URLSearchParams, location, history, ReReadPdfSearch, paper: record(), views, language: "zh", noOp,
    window: {scrollTo() { windowScrolls++; }, navigation: {get currentEntry() { return pages[index]; }}},
    requestAnimationFrame: (callback) => callback(),
    document: {body: {classList: {toggle() {}}}, getElementById: (id) => targets[id]},
  });
  vm.runInContext(app.replace(/\binit\(\);\s*$/, `
    data = originalData = {entries: [paper], config: {topics: {}}};
    restorePaperLink = () => window.scrollTo(0, 0);
    readView = readSearchControls = renderTopics = renderList = noOp;
    renderBilingualReader = (paper, reader, options) => views.push(options);
    ${registration}
    ${restoration}
    globalThis.restore = restoreView;
    globalThis.finder = pdfFinder;
    showRoute();
  `), context, {filename: "web/app.js (isolated routes)"});
  return {history, location, pages, views, finder: context.finder, get windowScrolls() { return windowScrolls; },
    openHit: (hit) => capturedOpen(hit, Promise.resolve()), go(target) {
      index = target;
      location.href = pages[index].url;
      context.restore();
    }};
}

test("same URL entries have isolated in-memory hits, return leaves source state and scroll alone", () => {
  const hash = "#paper/example/bilingual/1/pdf-original";
  const env = historyFixture();
  const first = {hash, query: "syntheticFirst", excerpt: {hit: "syntheticExcerpt"}};
  const second = {hash, query: "syntheticSecond"};
  env.openHit(first);
  env.openHit(second);
  assert.equal(env.pages[1].url, env.pages[2].url);
  assert.notEqual(env.pages[1].state.pdfResult, env.pages[2].state.pdfResult);
  for (const {state, url} of env.pages.slice(1)) {
    assert.deepEqual(Object.keys(state), ["pdfResult"]);
    assert.equal(typeof state.pdfResult, "string");
    assert.doesNotMatch(JSON.stringify({state, url}), /synthetic(First|Second|Excerpt)/);
  }
  env.go(1);
  assert.equal(env.views.at(-1).hit.query, first.query);
  assert.equal(env.views.at(-1).hit.excerpt, undefined);
  env.go(0);
  assert.equal(env.finder.open, true);
  assert.deepEqual(env.history.state, {retained: true});
  assert.equal(env.windowScrolls, 0);
  env.go(1);
  assert.equal(env.finder.open, false);
  assert.equal(env.views.at(-1).hit.query, first.query);
  env.go(2);
  assert.equal(env.views.at(-1).hit.query, second.query);
  assert.equal(historyFixture(env.history.state, env.location.href).views.at(-1).hit, null);
});

test("history cache evicts old hits and resolves stale IDs to plain PDF pages", () => {
  const hash = "#paper/example/bilingual/1/pdf-original";
  const env = historyFixture();
  for (let index = 0; index < 33; index++) env.openHit({hash, query: `result${index}`});
  env.go(2);
  assert.equal(env.views.at(-1).hit.query, "result1");
  env.go(1);
  assert.equal(env.views.at(-1).hit, null);
  assert.equal(env.views.at(-1).physical, 1);
});
