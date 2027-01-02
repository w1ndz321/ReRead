"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs/promises");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const search = require("../web/pdf-search.js");

async function verify(directory) {
  const root = path.resolve(directory);
  const base = "https://demo.invalid/reader/";
  const loadIndex = () => fs.readFile(path.join(root, "data.json"), "utf8").then(JSON.parse);
  const {papers, briefs} = await loadIndex();
  globalThis.DOMMatrix ??= class DOMMatrix {};
  globalThis.fetch = () => { throw new Error("Network access is not part of the corpus check"); };
  const pdfjs = await import("../web/vendor/pdfjs/build/pdf.min.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = pathToFileURL(require.resolve("../web/vendor/pdfjs/build/pdf.worker.min.mjs")).href;
  for (const [kind, query] of [["original", "abstract"], ["translation", "方法"]]) {
    const files = [...papers, ...briefs].map((paper) => search.fileFor(paper, kind, base, (entry) => entry.source.attachment))
      .filter((file) => file.status === "pending").slice(0, 4);
    const state = search.createScan(files, search.normalize(query).key);
    const signal = new AbortController().signal;
    let reads = 0;
    const load = (file, activeSignal) => search.openPdf(file, activeSignal, async () => pdfjs, async (url, options) => {
      assert.equal(options.redirect, "error");
      assert.equal(options.mode, "same-origin");
      const pathname = new URL(url).pathname;
      assert.ok(pathname.startsWith("/reader/"));
      const local = path.join(root, pathname.slice("/reader/".length));
      assert.ok(local.startsWith(root + path.sep));
      reads++;
      return new Response(await fs.readFile(local));
    });
    const matchingPapers = () => new Set(state.hits.map((hit) => hit.file.paper.id)).size;
    for (let step = 0; step < 8 && !search.scanEnded(state) && matchingPapers() < 2; step++) {
      await search.scanBatch(state, signal, load);
    }
    assert.ok(matchingPapers() >= 2, `${kind}: fewer than two matching papers`);
    assert.ok(state.hits.every((hit) => search.physicalPage(hit.file, hit.original ?? hit.physical) === hit.physical));
    const processed = files.reduce((sum, file) => sum + file.done, 0);
    console.log(`Public demo PDF.js ${kind}: ${matchingPapers()} papers with hits, ${state.hits.length} matching pages, ${processed} pages processed, ${reads} file reads`);
  }
}

verify(process.argv[2]).catch((error) => { console.error(error.message); process.exitCode = 1; });
