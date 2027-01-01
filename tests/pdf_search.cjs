"use strict";

const assert = require("node:assert/strict");
const {test, after} = require("node:test");
const {pathToFileURL} = require("node:url");
const search = require("../web/pdf-search.js");

const base = "https://library.invalid/research/shelf/?lang=en";
const resolveOriginal = (paper) => paper.source.attachment || paper.source.url;
const example = (id, source, edition) => ({id, title: id, source, edition});
const fileFor = (paper, kind) => search.fileFor(paper, kind, base, resolveOriginal);
const key = (value) => search.normalize(value).key;
const cancel = () => new AbortController();
const originalFetch = globalThis.fetch;
globalThis.fetch = () => { throw new Error("Unexpected network access in offline test"); };
after(() => { globalThis.fetch = originalFetch; });

function pdfBytes(pages, unicode = {}) {
  const mapping = Object.entries(unicode).map(([from, to]) =>
    `<${Buffer.from(from).toString("hex")}> <${to.charCodeAt(0).toString(16).padStart(4, "0")}>`);
  const cmap = `/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n/CMapType 2 def\n1 begincodespacerange\n<00> <FF>\nendcodespacerange\n${mapping.length} beginbfchar\n${mapping.join("\n")}\nendbfchar\nendcmap\nCMapName currentdict /CMap defineresource pop\nend\nend`;
  const stream = (text) => `<< /Length ${Buffer.byteLength(text)} >>\nstream\n${text}\nendstream`;
  const objects = ["<< /Type /Catalog /Pages 2 0 R >>",
    `<< /Type /Pages /Count ${pages.length} /Kids [${pages.map((_, index) => `${5 + index * 2} 0 R`).join(" ")}] >>`,
    `<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding ${mapping.length ? "/ToUnicode 4 0 R" : ""} >>`, stream(cmap)];
  for (const [index, lines] of pages.entries()) {
    objects.push(`<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents ${6 + index * 2} 0 R >>`);
    const commands = lines.map((line) => `<${Buffer.from(line, "ascii").toString("hex")}> Tj T*`).join("\n");
    objects.push(stream(`BT /F1 16 Tf 24 TL 72 700 Td\n${commands}\nET`));
  }
  let content = "%PDF-1.4\n";
  const offsets = ["0000000000 65535 f \n"];
  for (const [index, object] of objects.entries()) {
    offsets.push(`${Buffer.byteLength(content).toString().padStart(10, "0")} 00000 n \n`);
    content += `${index + 1} 0 obj\n${object}\nendobj\n`;
  }
  const start = Buffer.byteLength(content);
  content += `xref\n0 ${offsets.length}\n${offsets.join("")}trailer\n<< /Size ${offsets.length} /Root 1 0 R >>\nstartxref\n${start}\n%%EOF\n`;
  return Buffer.from(content);
}

function stubPdf(pages, onPage = () => {}) {
  return {doc: {numPages: pages.length, async getPage(number) {
    onPage(number);
    if (pages[number - 1] instanceof Error) throw pages[number - 1];
    return {cleanup() {}, streamTextContent: () => new ReadableStream({start(stream) {
      stream.enqueue({items: [{str: pages[number - 1], hasEOL: false}]});
      stream.close();
    }})};
  }}, close: async () => {}};
}

function localOriginal(id, count) {
  return fileFor(example(id, {attachment: `attachments/${id}.pdf`, page_count: count}), "original");
}

let bundled;
function pdfJs() {
  globalThis.DOMMatrix ??= class DOMMatrix {};
  return bundled ??= import("../web/vendor/pdfjs/build/pdf.min.mjs").then((pdfjs) => {
    pdfjs.GlobalWorkerOptions.workerSrc = pathToFileURL(require.resolve("../web/vendor/pdfjs/build/pdf.worker.min.mjs")).href;
    return pdfjs;
  });
}

test("normalization, offsets and bounded excerpts cover wrapped English, CJK and compatibility forms", () => {
  const wrapped = "Before! Micro-\n scope: ＲＥＳＵＬＴ. After.";
  const range = search.match(wrapped, key("microscope result"));
  assert.equal(wrapped.slice(range.start, range.end), "Micro-\n scope: ＲＥＳＵＬＴ");
  assert.deepEqual(search.excerpt(wrapped, range), {before: "", hit: "Micro- scope: ＲＥＳＵＬＴ", after: "."});
  const chinese = "前句。跨\n论文，检 索。后句！";
  const chineseRange = search.match(chinese, key("跨论文检索"));
  assert.equal(chinese.slice(chineseRange.start, chineseRange.end), "跨\n论文，检 索");
  assert.deepEqual(search.match("A oﬃce e\u0301", key("office É")), {start: 2, end: 9});
  assert.equal(search.match("alpha beta", key("alpha gamma")), null);
  assert.equal(key("。， ⚹ -").length, 1);
  assert.equal(key("。， \n-"), "");
  const stretched = `a${" ".repeat(1000)}b`;
  assert.ok(search.excerpt(stretched, search.match(stretched, key("ab"))).hit.length <= 321);
});

test("only expected same-origin shelf PDFs are eligible; ambiguous maps never pass", () => {
  const origin = new URL(base).origin;
  const valid = fileFor(example("synth", {attachment: "papers/synth/paper.pdf", page_count: 11},
    {url: "papers/synth/zh.pdf?v=012345abcdef", pages: [2, 7, 11]}), "translation");
  assert.equal(valid.status, "pending");
  assert.ok(valid.url.startsWith(origin));
  assert.equal(search.targetFor(valid, 2).hash, "#paper/synth/bilingual/7/pdf-translation");
  assert.equal(search.physicalPage(valid, 7), 2);
  assert.equal(search.physicalPage(valid, 8), 0);
  for (const raw of ["https://external.invalid/research/shelf/attachments/synth.pdf", "//external.invalid/synth.pdf",
    "http://library.invalid/research/shelf/attachments/synth.pdf", "/attachments/synth.pdf", "api/settings",
    "attachments/other.pdf", "attachments/synth.pdf?query=do-not-send", "attachments/synth.pdf#page=2",
    "https://name" + "@library.invalid/research/shelf/attachments/synth.pdf", "data:application/pdf,not-a-pdf"]) {
    assert.equal(fileFor(example("synth", {attachment: raw}), "original").status, "excluded");
  }
  const wrong = fileFor(example("synth", {page_count: 4}, {url: "editions/synth.pdf", pages: [3, 2]}), "translation");
  assert.equal(wrong.status, "version");
  const legacy = fileFor({...example("synth", {}), translation_pdf: "translations/synth.pdf"}, "translation");
  assert.equal(search.targetFor(legacy, 3).original, undefined);
  assert.equal(search.targetFor(legacy, 3).hash, "#paper/synth/bilingual/3/pdf-translation");
  assert.equal(fileFor(example("synth", {}), "translation").status, "missing");
});

test("bundled PDF.js reads multiple real synthesized originals and a mapped Chinese PDF without network", async () => {
  const files = [localOriginal("first", 3), localOriginal("second", 1), fileFor(example("first", {page_count: 3},
    {url: "editions/first.pdf?v=012345abcdef", pages: [2, 3]}), "translation"),
  fileFor(example("remote", {url: "https://external.invalid/original.pdf"}), "original")];
  const pdfs = new Map([
    [files[0].url, pdfBytes([["Irrelevant page."], ["The label is Micro-", "Scope: Results."], []])],
    [files[1].url, pdfBytes([["MICROSCOPE, RESULTS!"]])],
    [files[2].url, pdfBytes([["Irrelevant page."], ["ABC", "DE"]], {A: "跨", B: "论", C: "文", D: "检", E: "索"})],
  ]);
  const requests = [];
  const loader = (file, signal) => search.openPdf(file, signal, pdfJs, async (url, options) => {
    requests.push(url);
    assert.deepEqual(options, {signal, mode: "same-origin", redirect: "error", credentials: "omit", referrerPolicy: "no-referrer", cache: "no-store"});
    assert.ok(pdfs.has(url));
    return new Response(pdfs.get(url));
  });
  const english = search.createScan(files.slice(0, 2), key("microscope results"));
  assert.equal(requests.length, 0);
  await search.scanBatch(english, cancel().signal, loader);
  assert.deepEqual(english.hits.map((hit) => [hit.file.paper.id, hit.physical, hit.excerpt.hit]),
    [["first", 2, "Micro- Scope: Results"], ["second", 1, "MICROSCOPE, RESULTS"]]);
  assert.equal(files[0].blank, 1);
  assert.equal(files[0].done + files[1].done, 4);
  const mandarin = search.createScan(files.slice(2), key("跨论文，检索"));
  await search.scanBatch(mandarin, cancel().signal, loader);
  assert.deepEqual(mandarin.hits.map((hit) => [hit.physical, hit.original]), [[2, 3]]);
  assert.equal(files[2].done, 2);
  assert.equal(requests.length, 3);
  assert.ok(search.scanEnded(mandarin));
});

test("unreachable, no-text, oversized pages and edition mismatch remain distinct", async () => {
  const files = [localOriginal("broken", 2), localOriginal("mixed", 4), localOriginal("wrong", 2)];
  const state = search.createScan(files, key("needle"));
  await search.scanBatch(state, cancel().signal, (file, signal) => {
    if (file === files[1]) return stubPdf([" ", "X".repeat(search.limits.chars + 1), new Error(), "the needle found"]);
    return search.openPdf(file, signal, pdfJs, async () => file === files[0]
      ? new Response(null, {status: 404}) : new Response(pdfBytes([["one page"]])));
  });
  assert.deepEqual(files.map((file) => file.status), ["unreachable", "complete", "version"]);
  assert.deepEqual([files[1].done, files[1].blank, files[1].skipped, files[1].failed], [2, 1, 1, 1]);
  assert.deepEqual(state.hits.map((hit) => hit.physical), [4]);
});

test("download header and stream bounds stop parsing, and reject failed transport", async () => {
  const source = localOriginal("large", 1);
  const worker = async () => ({getDocument: () => assert.fail("Must not parse bytes")});
  let cancelled = 0;
  const response = (headers, data) => new Response(new ReadableStream({start(stream) {
    if (data) stream.enqueue(data);
  }, cancel() { cancelled++; }}), {headers});
  await assert.rejects(search.openPdf(source, cancel().signal, worker, async () =>
    response({"Content-Length": String(search.limits.bytes + 1)})), {code: "large"});
  await assert.rejects(search.openPdf(source, cancel().signal, worker, async () =>
    response({}, new Uint8Array(search.limits.bytes + 1))), {code: "large"});
  await assert.rejects(search.openPdf(source, cancel().signal, worker, async () => { throw new TypeError("redirect"); }), TypeError);
  assert.equal(cancelled, 2);
});

test("bounded batches reuse the page cursor, never prefetch the next file, and retain one active handle", async () => {
  const files = [localOriginal("first", 44), localOriginal("second", 2)];
  const visited = [];
  let handles = 0, peak = 0;
  const load = (file) => {
    peak = Math.max(peak, ++handles);
    const pages = Array.from({length: file.total}, (_, index) => file === files[1] || index === 42 ? "needle" : "other");
    return {...stubPdf(pages, (page) => visited.push([file.paper.id, page])), close: async () => { handles--; }};
  };
  const state = search.createScan(files, key("needle"));
  await search.scanBatch(state, cancel().signal, load);
  assert.equal(visited.length, 40);
  assert.ok(visited.every(([id]) => id === "first"));
  assert.equal(search.scanEnded(state), false);
  await search.scanBatch(state, cancel().signal, load);
  assert.deepEqual(state.hits.map((hit) => [hit.file.paper.id, hit.physical]), [["first", 43], ["second", 1], ["second", 2]]);
  assert.equal(visited.length, 46);
  assert.equal(peak, 1);
  assert.equal(handles, 0);
});

test("hit and file batch limits do not misreport remaining pages as searched", async () => {
  const source = localOriginal("common", 260);
  const state = search.createScan([source], key("match"));
  const load = (file) => stubPdf(Array(file.total).fill("match"));
  while (!search.scanEnded(state)) await search.scanBatch(state, cancel().signal, load);
  assert.equal(state.hits.length, 240);
  assert.equal(source.status, "pending");
  assert.equal(source.next, 241);
  const files = Array.from({length: 8}, (_, index) => localOriginal(`blank-${index}`, 1));
  const blank = search.createScan(files, key("none"));
  await search.scanBatch(blank, cancel().signal, () => stubPdf([""]));
  assert.equal(blank.cursor, 6);
  assert.equal(files[6].done, 0);
});

test("cancellation during extraction closes the stream, prevents stale hits, and can resume or replace the query", async () => {
  const state = search.createScan([localOriginal("first", 2)], key("old"));
  const controller = cancel();
  const started = Promise.withResolvers();
  let closed = 0, cancelled = 0;
  let cancelReason;
  const pending = search.scanBatch(state, controller.signal, () => ({doc: {numPages: 2, async getPage() {
    return {cleanup() {}, streamTextContent: () => new ReadableStream({start(stream) {
      stream.enqueue({items: [{str: "old"}]});
      started.resolve();
    }, cancel(reason) {
      // A worker being destroyed may never acknowledge cancellation.
      cancelReason = reason;
      cancelled++;
      return new Promise(() => {});
     }})};
  }}, close: async () => { closed++; }}));
  await started.promise;
  controller.abort();
  await assert.rejects(pending, {name: "AbortError"});
  assert.deepEqual([closed, cancelled, state.hits.length, state.files[0].next], [1, 1, 0, 1]);
  assert.ok(cancelReason instanceof Error, "PDF.js requires an Error to close the worker stream");
  const next = search.createScan([localOriginal("first", 2)], key("new"));
  await search.scanBatch(next, cancel().signal, () => stubPdf(["old", "new"]));
  assert.deepEqual(next.hits.map((hit) => hit.physical), [2]);
  await search.scanBatch(state, cancel().signal, () => stubPdf(["old", "new"]));
  assert.deepEqual(state.hits.map((hit) => hit.physical), [1]);
});

test("download cancellation prevents starting PDF.js and leaves later files unopened", async () => {
  const files = [localOriginal("first", 1), localOriginal("second", 1)];
  const controller = cancel();
  const started = Promise.withResolvers();
  const seen = [];
  const load = (file, signal) => search.openPdf(file, signal,
    async () => ({getDocument: () => assert.fail("Must not parse a cancelled download")}), (url, options) => {
      seen.push(url);
      started.resolve();
      return new Promise((resolve, reject) => {
        options.signal.addEventListener("abort", () => reject(options.signal.reason), {once: true});
      });
    });
  const state = search.createScan(files, key("unused"));
  const pending = search.scanBatch(state, controller.signal, load);
  await started.promise;
  controller.abort();
  await assert.rejects(pending, {name: "AbortError"});
  assert.deepEqual(seen, [files[0].url]);
  assert.deepEqual(files.map((file) => file.status), ["pending", "pending"]);
  assert.equal(state.hits.length, 0);
});

test("app routes mapped translation hits and original-only hits through the existing reader", () => {
  const {readFileSync} = require("node:fs");
  const vm = require("node:vm");
  const control = () => ({replaceChildren() {}});
  const shelf = {library: control(), reader: control()};
  const context = vm.createContext({URLSearchParams, ReReadPdfSearch: search, captures: [], location: new URL(base),
    document: {body: {classList: {toggle() {}}}, getElementById: (id) => shelf[id]}, history: {state: {pdfResult: true}}});
  const source = readFileSync(require.resolve("../web/app.js"), "utf8");
  vm.runInContext(source.replace(/\binit\(\);\s*$/, `
    renderBilingualReader = (paper, reader, options) => captures.push([paper.id, options.file.kind, options.physical, options.hit]);
    pdfFinder = {};
    data = {entries: [
      {id:"demo", source:{attachment:"attachments/demo.pdf", page_count:7}, edition:{url:"editions/demo.pdf", pages:[2,7]}},
      {id:"personal", source:{attachment:"papers/personal/paper.pdf", page_count:3}},
    ]};
    location.hash = "#paper/demo/bilingual/7/pdf-translation";
    pdfReading = {hit:{hash:location.hash, query:"synth"}};
    showRoute();
    location.hash = "#paper/personal/bilingual/3/pdf-original";
    history.state = null;
    showRoute();`), context);
  assert.deepEqual(JSON.parse(JSON.stringify(context.captures)), [
    ["demo", "translation", 2, {hash: "#paper/demo/bilingual/7/pdf-translation", query: "synth"}],
    ["personal", "original", 3, null],
  ]);
});
