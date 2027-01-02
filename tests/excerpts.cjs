"use strict";

const assert = require("node:assert/strict");
const {readFileSync} = require("node:fs");
const {resolve} = require("node:path");
const test = require("node:test");
const {storageKey, boardStore, sources, route, returnURL, current, exportMarkdown} = require("../web/excerpts.js");

const publicAddress = "https://reread.invalid/demo/index.html?q=unshared-search#paper/study/results";
const localAddress = "http://127.0.0.1:8000/?q=unshared-search";
const version = "a".repeat(64);
const changed = "b".repeat(64);
const scope = "c".repeat(64);
const quote = "3,303 次通过审核";
const seed = {id: "study", title: "Synthetic study", kind: "detail", section: "results", locale: "zh",
  revision: version, block: 1, start: 3, end: 3 + quote.length, quote, note: "", page: 6};
const labels = {heading: "对照", cardOnly: "非论文原文", context: "回到片段", sources: "来源", note: "短注", page: (page) => `第 ${page} 页`};

function memory() {
  const values = new Map();
  return {getItem: (key) => values.get(key) ?? null, setItem: (key, value) => values.set(key, String(value)),
    removeItem: (key) => values.delete(key)};
}

function storeWith(storage = memory(), key = "test") {
  return [boardStore(storage, key), storage, key];
}

function paper(id) {
  return JSON.parse(readFileSync(resolve(__dirname, `../demo/papers/${id}/review.json`), "utf8"));
}

function listedPages(entry, section) {
  return entry.sections[section].evidence.map((key) => entry.evidence.find((item) => item.id === key).page);
}

test("empty, multi-paper, duplicate range, distinct repeated occurrence, notes, reorder, reopen and delete", () => {
  const [board, storage, key] = storeWith();
  assert.deepEqual(board.records, []);
  assert.equal(storage.getItem(key), null);
  assert.equal(board.add({...seed}), "added");
  assert.equal(board.add({...seed, page: 7}), "duplicate");
  assert.equal(board.add({...seed, start: 8, end: 8 + quote.length}), "added");
  assert.equal(board.add({...seed, id: "second", title: "Second card"}), "added");
  board.note(2, "比较实验条件");
  assert.equal(board.move(2, -1), true);
  const reopened = boardStore(storage, key);
  assert.deepEqual(reopened.records.map(({id, note}) => [id, note]), [["study", ""], ["second", "比较实验条件"], ["study", ""]]);
  assert.equal(reopened.move(0, -1), false);
  assert.equal(reopened.move(1, 2), false);
  reopened.remove(1);
  reopened.remove(1);
  reopened.remove(0);
  reopened.remove(-1);
  assert.equal(storage.getItem(key), null);
});

test("damaged JSON and future versions are quarantined until explicit reset", () => {
  for (const raw of ["{", "null", '[1]', '{"version":2,"records":[]}',
    JSON.stringify({version: 1, records: [{...seed, page: "6"}]}),
    JSON.stringify({version: 1, records: [seed, seed]})]) {
    const storage = memory();
    storage.setItem("test", raw);
    const [board] = storeWith(storage);
    assert.equal(board.state, "damaged");
    assert.equal(board.add({...seed}), "added");
    assert.equal(storage.getItem("test"), raw);
    board.resetDamage();
    assert.equal(board.state, "saved");
    assert.deepEqual(boardStore(storage, "test").records, [seed]);
  }
});

test("blocked, denied and quota-exhausted storage keep a working session", () => {
  const deny = () => { throw new Error("storage denied"); };
  for (const storage of [null, {getItem: deny}, {...memory(), setItem: deny}]) {
    const [board] = storeWith(storage);
    assert.equal(board.add({...seed}), "added");
    board.note(0, "session only");
    assert.equal(board.state, "session");
    assert.equal(board.records[0].note, "session only");
  }
});

test("another tab's changes are not overwritten", () => {
  const [board, storage, key] = storeWith();
  const other = boardStore(storage, key);
  other.add({...seed, id: "other"});
  board.add({...seed});
  assert.equal(board.state, "session");
  assert.deepEqual(boardStore(storage, key).records.map((item) => item.id), ["other"]);
});

test("bounded records, ranges and note size", () => {
  const [board] = storeWith();
  assert.equal(board.add({...seed, id: "../card"}), "invalid");
  assert.equal(board.add({...seed, end: seed.end + 1}), "invalid");
  assert.equal(board.add({...seed, quote: "x".repeat(4001), start: 0, end: 4001}), "invalid");
  for (let number = 0; number < 40; number++) assert.equal(board.add({...seed, block: number}), "added");
  assert.equal(board.add({...seed, block: 40}), "full");
  board.note(0, "n".repeat(500));
  assert.equal(board.records[0].note.length, 300);
});

test("personal libraries, demo paths and invalid scopes never use the same storage key", () => {
  const storage = memory();
  const demoKey = storageKey({}, publicAddress);
  const privateKey = storageKey({personal: true, excerpt_scope: scope}, publicAddress);
  const separate = storageKey({personal: true, excerpt_scope: changed}, publicAddress);
  assert.equal(new Set([demoKey, privateKey, separate]).size, 3);
  assert.equal(demoKey, storageKey({}, "https://reread.invalid/demo/?lang=en"));
  assert.notEqual(demoKey, storageKey({}, "https://reread.invalid/another/"));
  assert.equal(storageKey({personal: true}, publicAddress), null);
  assert.equal(storageKey({}, "file:///demo/index.html"), null);
  boardStore(storage, privateKey).add({...seed, note: "合成个人短注"});
  assert.deepEqual(boardStore(storage, demoKey).records, []);
  assert.deepEqual(boardStore(storage, separate).records, []);
});

test("return URLs preserve old routes, omit search text, and pinpoint the exact range", () => {
  const paths = {detail: "#paper/study/results", short: "#paper/study/short/results",
    personal: "#paper/study/results", brief: "#paper/study"};
  for (const [kind, hash] of Object.entries(paths)) {
    const url = new URL(returnURL({...seed, kind, note: "unshared-note"}, publicAddress));
    assert.equal(url.search, kind === "personal" ? "" : "?lang=zh");
    assert.equal(url.href.includes("unshared"), false);
    assert.deepEqual(route(url.hash), {hash, anchor: {revision: version, locale: "zh", block: 1, start: 3, end: seed.end}});
    assert.equal(route(hash), null);
  }
  assert.deepEqual(route("#paper/study/results/~clip/invalid"), {hash: "#paper/study/results", anchor: null});
  assert.equal(route("#paper/study/bilingual/6"), null);
});

test("saved excerpts fail closed on upgrade, deletion, wrong location, title, or changed page options", () => {
  const entry = {title: seed.title, excerpt_revision: version};
  const blocks = [quote, `前缀·${quote}，后文`, `重复${quote}`];
  const options = {pages: [{page: 6}]};
  assert.equal(current(seed, entry, blocks, options), true);
  assert.equal(current({...seed, page: null}, entry, blocks, {pages: []}), true);
  assert.equal(current(seed, {...entry, excerpt_revision: changed}, blocks, options), false);
  assert.equal(current(seed, {...entry, title: "a new title"}, blocks, options), false);
  assert.equal(current(seed, null, blocks, options), false);
  assert.equal(current({...seed, block: 0}, entry, blocks, options), false);
  assert.equal(current({...seed, quote: "偽".repeat(seed.quote.length)}, entry, blocks, options), false);
  assert.equal(current(seed, entry, blocks, {pages: [{page: 5}]}), false);
});

test("three public cards: found result to pinned page 6, local attachment page 6, HTML context only", () => {
  const first = paper("many-ai-analysts");
  const second = paper("agentsuite");
  const third = paper("circuit-tracing");
  const query = first.sections.results.text.indexOf(quote);
  assert.ok(query >= 0);
  assert.equal(first.sections.results.text.slice(query, query + quote.length), quote);
  const firstOptions = sources(first, listedPages(first, "results"), publicAddress, false);
  assert.deepEqual(firstOptions.pages.map(({page}) => page), [6, 7, 21]);
  assert.deepEqual(firstOptions.pages[0], {page: 6, href: "https://arxiv.org/pdf/2602.18710v2#page=6"});
  const secondOptions = sources(second, listedPages(second, "results"), publicAddress, false);
  assert.deepEqual(secondOptions.pages.map(({page}) => page), [2, 5, 6, 7, 8]);
  assert.equal(secondOptions.pages.find(({page}) => page === 6).href, "https://reread.invalid/demo/attachments/agentsuite.pdf#page=6");
  assert.deepEqual(sources(third, listedPages(third, "results"), publicAddress, false), {source: third.source.url, pages: []});
  for (const entry of [first, second, third]) assert.ok(entry.title.length);
});

test("source pages require real positive physical numbers and a pinned PDF or canonical local attachment", () => {
  const attached = {id: "study", source: {format: "pdf", sha256: version, page_count: 8, attachment: "papers/study/paper.pdf"}};
  const result = sources(attached, [0, -1, 1.5, 1, "6", 6, 6, 9, undefined], localAddress, true);
  assert.deepEqual(result, {source: "http://127.0.0.1:8000/papers/study/paper.pdf",
    pages: [{page: 1, href: "http://127.0.0.1:8000/papers/study/paper.pdf#page=1"},
      {page: 6, href: "http://127.0.0.1:8000/papers/study/paper.pdf#page=6"}]});
  assert.deepEqual(sources(attached, [6], localAddress, false), {source: "", pages: []});
  for (const url of ["https://arxiv.org/abs/2602.18710", "https://example.invalid/a.pdf", "https://arxiv.org.evil.invalid/abs/2602.18710v2"]) {
    const remote = {...attached, source: {...attached.source, attachment: "", url}};
    assert.deepEqual(sources(remote, [6], publicAddress, false), {source: url, pages: []});
  }
});

test("malicious-looking source URLs are not links, even with valid-looking page metadata", () => {
  for (const url of ["javascript:alert(1)", "data:text/html,unsafe", "//untrusted.invalid/x", "https://u:p@localhost/x",
    "https://untrusted.invalid\\@reread.invalid/", "http://untrusted.invalid/a.pdf", "../attachments/study.pdf"]) {
    assert.deepEqual(sources({id: "study", source: {format: "pdf", sha256: version, url, page_count: 6}}, [1], publicAddress, false),
      {source: "", pages: []});
  }
  const traversal = {id: "../study", source: {format: "pdf", sha256: version, attachment: "attachments/../study.pdf", page_count: 1}};
  assert.deepEqual(sources(traversal, [1], publicAddress, false), {source: "", pages: []});
});

test("ordered Markdown deduplicates the bibliography and treats pasted markup as text", () => {
  const malicious = '<style>*{display:none}</style>\n![load](https://untrusted.invalid/one)\n[bad][x]\n[x]: javascript:alert(1)';
  const src = "https://arxiv.org/abs/2602.18710v2";
  const base = {...seed, source: src, context: returnURL(seed, publicAddress), original: "https://arxiv.org/pdf/2602.18710v2#page=6"};
  const markdown = exportMarkdown([{...base, title: "First **literal**", quote: malicious, note: malicious},
    {...base, title: "Second passage", page: null, original: ""}], labels);
  assert.equal(markdown.split(src).length - 1, 1);
  assert.equal(markdown.split("https://arxiv.org/pdf/2602.18710v2#page=6").length - 1, 1);
  assert.ok(markdown.indexOf("First") < markdown.indexOf("Second"));
  assert.match(markdown, /非论文原文/);
  assert.match(markdown, /&#60;style&#62;/);
  assert.match(markdown, /\n> \[?&#33;&#91;load/);
  assert.doesNotMatch(markdown, /<style>|<img|!\[load\]|https:\/\/untrusted|javascript:/);
});

test("return links strip user information and pages require verified numeric bounds", () => {
  const site = new URL(publicAddress);
  site.username = "unshared";
  site.password = "unshared";
  assert.equal(returnURL(seed, site.href), returnURL(seed, publicAddress));
  for (const limit of ["7", null, undefined, true, 7.5, -1]) {
    const source = {format: "pdf", sha256: version, page_count: limit, attachment: "attachments/study.pdf"};
    const result = sources({id: "study", source}, [1], publicAddress, false);
    assert.ok(result.source.endsWith("/attachments/study.pdf"));
    assert.deepEqual(result.pages, []);
  }
});
