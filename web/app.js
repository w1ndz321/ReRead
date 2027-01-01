/* Static reader: reviewed records, no remote runtime dependencies. */
"use strict";
const $ = (id) => document.getElementById(id);
const typeLabels = {
  discovery: "发现与实证",
  auto: "自动识别",
  benchmark: "评测基准",
  method: "方法",
  framework: "框架",
  dataset: "数据集",
  analysis: "分析研究",
  survey: "综述",
  position: "观点论文",
};
let data;
let originalData;
let excerptBoard;
let pdfFinder;
let pdfReading;
const params = new URLSearchParams(location.search);
let topic = "";
let subtopic = "";
let collection = "";
let guideOpen = false;
let savedScroll = 0;
let savedPaperLink = "";
let contentIndex;
let searchQuery = "";
let searchGraphemes;
const expandedAxes = new Set();
const expandedTopics = new Set();
const DESKTOP_MEDIA = "(min-width: 960px)";
const node = (tag, className, text) => {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
};
function link(text, href, className = "", external = false) {
  const el = node("a", className, text);
  const parsed = new URL(href, location.href);
  if (!["http:", "https:"].includes(parsed.protocol)) return el;
  el.href = href;
  if (external) {
    el.target = "_blank";
    el.rel = "noopener noreferrer";
    el.setAttribute("aria-label", text + " · " + t("在新标签页打开"));
    el.title = t("在新标签页打开");
  }
  return el;
}
function updateQuery(push = false, hash = location.hash) {
  const query = new URLSearchParams();
  if (language === "en") query.set("lang", "en");
  if (searchQuery) query.set("q", searchQuery);
  if ($("search-mode").value === "content") query.set("search", "content");
  if (topic) query.set("topic", topic);
  if (subtopic) query.set("subtopic", subtopic);
  if (collection) query.set("collection", collection);
  if (guideOpen) query.set("view", "guide");
  else if (topic && !collection) query.set("view", "works");
  if ($("type-filter").value) query.set("type", $("type-filter").value);
  if ($("read-status").value) query.set("status", $("read-status").value);
  else if (!topic && !collection) query.set("status", "all");
  if ($("sort").value !== "added") query.set("sort", $("sort").value);
  const href = location.pathname + (query.size ? "?" + query : "") + hash;
  if (push || href !== location.pathname + location.search + location.hash) {
    history[push ? "pushState" : "replaceState"](null, "", href);
  }
}
function readView(state) {
  const original = state.get("topic") || "";
  const requested = data.config.topic_aliases[original] || original;
  topic = Object.hasOwn(data.config.topics, requested) ? requested : "";
  collection =
    state.get("collection") ||
    (Object.hasOwn(data.config.collections, original) ? original : "");
  if (!Object.hasOwn(data.config.collections, collection)) collection = "";
  if (collection) topic = data.config.collections[collection].topic || "";
  const ids = state
    .getAll("subtopic")
    .map((id) =>
      Object.hasOwn(data.config.subtopic_aliases, id)
        ? data.config.subtopic_aliases[id]
        : id,
    )
    .filter((id) => Object.hasOwn(data.config.subtopics, id));
  if (ids.length && (!topic || original === "rsi-interpretability"))
    topic = data.config.subtopics[ids.at(-1)].topic;
  // Old shared URLs may contain multiple choices; retain only the last valid category.
  subtopic =
    ids.filter((id) => data.config.subtopics[id].topic === topic).at(-1) || "";
  const researchTopic =
    Object.values(data.config.axes).some((axis) => axis.topic === topic) ||
    Object.values(data.config.subtopics).some((sub) => sub.topic === topic);
  guideOpen =
    researchTopic &&
    !collection &&
    !subtopic &&
    !state.get("q") &&
    !state.get("type") &&
    !state.get("status") &&
    (state.get("view") === "guide" ||
      (!state.has("view") && !state.has("sort")));
  if (subtopic) {
    expandedTopics.add(topic);
    const axis = data.config.subtopics[subtopic].axis;
    if (axis) expandedAxes.add(axis);
  }
}
function chevronSvg() {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 20 20");
  svg.setAttribute("fill", "none");
  svg.setAttribute("aria-hidden", "true");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", "M7.5 5.5 12.5 10l-5 4.5");
  path.setAttribute("stroke", "currentColor");
  path.setAttribute("stroke-width", "1.7");
  path.setAttribute("stroke-linecap", "round");
  path.setAttribute("stroke-linejoin", "round");
  svg.append(path);
  return svg;
}
function isDesktop() {
  return window.matchMedia(DESKTOP_MEDIA).matches;
}
function isSidebarOpen() {
  return isDesktop()
    ? !document.body.classList.contains("sidebar-collapsed")
    : $("sidebar").classList.contains("is-open");
}
function setSidebarOpen(open) {
  const desktop = isDesktop();
  document.body.classList.toggle("sidebar-collapsed", desktop && !open);
  $("sidebar").classList.toggle("is-open", !desktop && open);
  $("sidebar-backdrop").hidden = desktop || !open;
  $("sidebar-content").inert = !open;
  $("sidebar-toggle").setAttribute("aria-expanded", String(open));
}
function closeSidebar() {
  setSidebarOpen(false);
}
function setupSidebar() {
  const desktop = window.matchMedia(DESKTOP_MEDIA);
  setSidebarOpen(false);
  $("sidebar-toggle").onclick = () => setSidebarOpen(!isSidebarOpen());
  $("sidebar-backdrop").onclick = closeSidebar;
  desktop.addEventListener("change", () => setSidebarOpen(false));
}
function refreshView(push = true) {
  updateQuery(push, "");
  renderTopics();
  renderList();
  showRoute();
}
function selectView(nextTopic = "", nextSubtopic = "", nextCollection = "", status = "") {
  topic = nextTopic;
  subtopic = nextSubtopic;
  collection = nextCollection;
  if (collection) topic = data.config.collections[collection].topic || "";
  guideOpen =
    !collection &&
    !nextSubtopic &&
    (Object.values(data.config.axes).some((axis) => axis.topic === topic) ||
      Object.values(data.config.subtopics).some((sub) => sub.topic === topic));
  $("filters").open = false;
  setSearchQuery("");
  $("type-filter").value = "";
  $("read-status").value = status;
  if (guideOpen) $("sort").value = "added";
  if (nextSubtopic) {
    const axis = data.config.subtopics[nextSubtopic].axis;
    if (axis) expandedAxes.add(axis);
  }
  if (nextTopic && !nextCollection) expandedTopics.add(nextTopic);
  if (!isDesktop()) closeSidebar();
  refreshView();
  window.scrollTo(0, 0);
}
function navButton(label, count, active, action, className = "topic") {
  const btn = node("button", className + (active ? " active" : ""));
  btn.type = "button";
  if (active) btn.setAttribute("aria-current", "page");
  btn.append(node("span", "nav-label", label));
  if (count !== null) btn.append(node("span", "nav-count", String(count)));
  btn.addEventListener("click", action);
  return btn;
}
function matchesCategory(paper, category = subtopic) {
  return !category || paper.subtopics.includes(category);
}
function addPendingCategories(entries, config, currentLanguage) {
  const label = currentLanguage === "en" ? "Awaiting classification" : "待核对分类";
  const axes = Object.entries(config.axes || {});
  if (axes.length) {
    for (const [axisId, axis] of axes) {
      const missing = entries.filter((paper) => paper.topics.includes(axis.topic) &&
        !paper.subtopics.some((id) => config.subtopics[id]?.axis === axisId));
      if (!missing.length) continue;
      const id = "pending-" + axisId;
      config.subtopics[id] = { topic: axis.topic, axis: axisId, pending: true, label };
      for (const paper of missing) paper.subtopics.push(id);
    }
    return;
  }
  const topicIds = new Set(Object.values(config.subtopics || {}).map((s) => s.topic));
  for (const topicId of topicIds) {
    const missing = entries.filter((paper) => paper.topics.includes(topicId) &&
      !paper.subtopics.some((id) => config.subtopics[id]?.topic === topicId));
    if (!missing.length) continue;
    const id = "pending-" + topicId;
    config.subtopics[id] = { topic: topicId, pending: true, label };
    for (const paper of missing) paper.subtopics.push(id);
  }
}
function renderTopics() {
  const nav = $("topics");
  nav.replaceChildren();
  const translated = data.entries.filter(hasTranslation).length;
  const bilingual = !topic && !collection && ["bilingual","translated","guide"].includes($("read-status").value);
  nav.append(
    navButton(t("全部论文"), data.entries.length, !topic && !collection && !bilingual, () =>
      selectView(),
    ),
  );
  if (translated) nav.append(navButton(t("有双语对照"), translated, bilingual, () =>
    selectView("", "", "", "bilingual")));
  nav.append(node("p", "nav-section-label", t("研究主题")));
  for (const [id, label] of Object.entries(data.config.topics)) {
    if (id === "interest-exploration") continue;
    const count = data.entries.filter((p) => p.topics.includes(id)).length;
    const branch = node("div", "topic-branch");
    branch.dataset.topic = id;
    const heading = node("div", "topic-heading");
    const disclosure = node("button", "topic-disclosure");
    disclosure.append(chevronSvg());
    disclosure.type = "button";
    disclosure.setAttribute("aria-label", (expandedTopics.has(id) ? t("收起分类") : t("展开分类")) + " · " + label);
    disclosure.setAttribute("aria-expanded", String(expandedTopics.has(id)));
    disclosure.setAttribute("aria-controls", "categories-" + id);
    disclosure.onclick = () => {
      if (expandedTopics.has(id)) expandedTopics.delete(id);
      else expandedTopics.add(id);
      renderTopics();
      $("topics").querySelector(`[aria-controls="categories-${id}"]`)?.focus();
    };
    heading.append(disclosure, navButton(label, count, topic === id && !collection, () => selectView(id)));
    branch.append(heading);
    const children = node("div", "topic-children");
    children.id = "categories-" + id;
    children.hidden = !expandedTopics.has(id);
    if (expandedTopics.has(id)) {
      const axes = Object.entries(data.config.axes || {}).filter(
        ([, axis]) => axis.topic === id,
      );
      if (axes.length) {
        for (const [axisId, axis] of axes) {
          const group = node("details", "facet-group");
          group.dataset.axis = axisId;
          group.open = expandedAxes.has(axisId);
          const summary = node("summary", "", axis.label);
          group.append(summary);
          group.addEventListener("toggle", () => {
            if (group.open) expandedAxes.add(axisId);
            else expandedAxes.delete(axisId);
          });
          for (const [sid, child] of Object.entries(data.config.subtopics).filter(
            ([, s]) => s.axis === axisId,
          )) {
            const count = data.entries.filter(
              (p) =>
                p.topics.includes(id) &&
                p.subtopics.includes(sid),
            ).length;
            if (!count) continue;
            group.append(
              navButton(
                child.label,
                count,
                subtopic === sid,
                () => selectView(id, sid),
                "subtopic",
              ),
            );
          }
          if (group.childElementCount > 1) children.append(group);
        }
      } else {
        for (const [sid, child] of Object.entries(data.config.subtopics).filter(
          ([, s]) => s.topic === id,
        )) {
          const count = data.entries.filter(
            (p) =>
              p.topics.includes(id) &&
              p.subtopics.includes(sid),
          ).length;
          if (!count) continue;
          children.append(
            navButton(
              child.label,
              count,
              subtopic === sid,
              () => selectView(id, sid),
              "subtopic",
            ),
          );
        }
      }
    }
    branch.append(children);
    nav.append(branch);
  }
  const collections = $("collections");
  collections.replaceChildren(node("p", "nav-section-label", t("专题")));
  for (const [id, entry] of Object.entries(data.config.collections)) {
    const count = data.entries.filter((p) => p.collections.includes(id)).length;
    if (!count) continue;
    collections.append(
      navButton(
        entry.label,
        count,
        collection === id,
        () => selectView(entry.topic || "", "", id),
        "collection",
      ),
    );
  }
  const interest = "interest-exploration";
  const interestCount = data.entries.filter((p) => p.topics.includes(interest)).length;
  if (interestCount) collections.append(
    navButton(
      data.config.topics[interest],
      interestCount,
      topic === interest,
      () => selectView(interest),
    ),
  );
  renderGuide();
  const crumbs = $("breadcrumb");
  crumbs.replaceChildren();
  const home = node("button", "", t("全部论文"));
  home.onclick = () => selectView();
  crumbs.append(home);
  if (topic)
    crumbs.append(
      node("span", "", "›"),
      node("span", "", data.config.topics[topic]),
    );
  if (collection)
    crumbs.append(
      node("span", "", "›"),
      node("span", "", data.config.collections[collection].label),
    );
  if (subtopic)
    crumbs.append(
      node("span", "", "›"),
      node("span", "", data.config.subtopics[subtopic].label),
    );
}
function renderGuide() {
  const panel = $("topic-guide");
  panel.replaceChildren();
  panel.hidden = !guideOpen && !collection;
  const guide = collection
    ? data.config.collections[collection]
    : data.config.topic_guides[topic];
  if (!guide || panel.hidden) return;
  const details = node("details", "guide-details");
  details.append(node("summary", "", t(collection ? "专题介绍" : "主题说明与阅读建议")));
  details.append(node("p", "guide-summary", guide.summary));
  const points = node("ul", "guide-points");
  for (const point of guide.points) points.append(node("li", "", point));
  details.append(points);
  if (guide.reading_order.length) {
    const reading = node("div", "guide-reading");
    reading.append(node("span", "", t("建议阅读")));
    for (const item of guide.reading_order)
      reading.append(link(item.label, "#paper/" + item.id));
    details.append(reading);
  }
  panel.append(details);
}

function titleSearchTerms(value) {
  return value.normalize("NFKC").toLocaleLowerCase()
    .replace(/[\p{P}\p{S}]+/gu, " ").trim().split(/\s+/).filter(Boolean);
}
function titleSearchText(paper) {
  return titleSearchTerms([paper.title, paper.title_zh, paper.id, ...(paper.aliases || []),
    ...(paper.authors || []), ...(paper.tags || [])].join(" ")).join(" ");
}
function matchesTitle(paper, terms) {
  const text = titleSearchText(paper);
  return terms.every((term) => text.includes(term));
}
function buildContentIndex(library) {
  const index = new Map();
  const add = (paper, kind) => {
    if (index.has(paper.id)) return;
    const fields = [];
    const field = (value, label, path = "", locale = "zh") => {
      if (typeof value !== "string" || !value.trim()) return;
      const text = value.replace(/\s+/g, " ").trim();
      const normalized = titleSearchTerms(text).join(" ");
      if (normalized) fields.push({ text, normalized, label, path, locale });
    };
    const english = paper.translations?.en;
    const translated = paper.source?.sha256 && english?.source_sha256 === paper.source.sha256 ? english : null;
    if (kind === "paper") {
      for (const key of Object.keys(library.sections || {})) {
        if (key === "relevance") continue;
        field(paper.sections?.[key]?.text, key, "/" + key);
        field(translated?.sections?.[key], key, "/" + key, "en");
      }
    }
    const short = paper.card;
    const shortPath = library.config.personal ? "" : "/short";
    short?.sections?.forEach((section, position) => {
      field([section.heading, section.text].filter(Boolean).join(" — "), "短卡章节", `${shortPath}/section-${position + 1}`, "");
    });
    short?.claims?.forEach((claim, position) => {
      const path = `${shortPath}/claim-${position + 1}`;
      for (const [key, label] of [["result", "观察结果"], ["claim", "主张"], ["test", "实验与对照"], ["limit", "证据边界"]])
        field(claim[key], label, path, "");
    });
    field(short?.summary, "短卡摘要", shortPath, "");
    const caption = kind === "reference" ? "文献索引简介" : "论文简介";
    field(paper.one_liner, caption);
    field(kind === "paper" ? translated?.one_liner : paper.one_liner_en, caption, "", "en");
    if (kind !== "paper") {
      const label = kind === "brief" ? "正文要点" : "文献索引简介";
      field(paper.context, label);
      field(paper.context_en, label, "", "en");
    }
    const titles = [paper.title, paper.title_zh].filter(Boolean).map(title => titleSearchTerms(title).join(" "));
    index.set(paper.id, { titles, metadata: titleSearchText(paper), fields });
  };
  for (const paper of library.papers) add(paper, "paper");
  for (const paper of library.briefs || []) add(paper, "brief");
  for (const paper of library.reading_lists?.references || []) add(paper, "reference");
  return index;
}
function contentSearchHit(entry, terms, phrase, locale) {
  if (!entry || !terms.length) return null;
  if (entry.titles.includes(phrase)) return { rank: 0 };
  if (terms.every(term => entry.metadata.includes(term))) return { rank: 1 };
  const field = entry.fields.find(item => item.locale === locale && item.normalized.includes(phrase)) ||
    entry.fields.find(item => item.normalized.includes(phrase)) ||
    entry.fields.find(item => item.locale === locale && terms.every(term => item.normalized.includes(term))) ||
    entry.fields.find(item => terms.every(term => item.normalized.includes(term)));
  return field ? { rank: 2, field } : null;
}
function searchSegments(text) {
  if (typeof Intl.Segmenter !== "function") return null;
  return (searchGraphemes ??= new Intl.Segmenter(undefined, { granularity: "grapheme" })).segment(text);
}
function contentSnippet(field, terms, phrase) {
  const { text, normalized } = field;
  if (text.length <= 135) return text;
  const at = normalized.includes(phrase) ? normalized.indexOf(phrase) :
    terms.reduce((first, term) => Math.min(first, normalized.indexOf(term)), normalized.length);
  let low = 0, high = text.length;
  while (low < high) {
    const middle = Math.floor((low + high) / 2);
    if (titleSearchTerms(text.slice(0, middle)).join(" ").length > at) high = middle;
    else low = middle + 1;
  }
  let start = Math.max(0, low - 32);
  let end = start + 135;
  const segments = searchSegments(text);
  const first = segments?.containing(start);
  if (first && first.index < start) start = first.index + first.segment.length;
  end = segments?.containing(end)?.index ?? end;
  return (start ? "…" : "") + text.slice(start, end).trim() + (end < text.length ? "…" : "");
}
function searchMatchRanges(text, needles) {
  const searchable = titleSearchTerms(text).join(" ");
  const visible = [...new Set(needles)].filter(needle => needle && searchable.includes(needle));
  if (!visible.length) return [];
  const segments = searchSegments(text);
  if (!segments) return [];
  const starts = [], ends = [];
  let normalized = "";
  for (const { segment, index } of segments) {
    const part = segment.normalize("NFKC").toLocaleLowerCase().replace(/[\p{P}\p{S}\s]+/gu, " ");
    if (part === " ") {
      if (normalized && !normalized.endsWith(" ")) normalized += " ";
      continue;
    }
    if (part.startsWith(" ") || part.endsWith(" ")) return [];
    starts[normalized.length] = index;
    normalized += part;
    ends[normalized.length] = index + segment.length;
  }
  if (normalized.trimEnd() !== searchable) return [];
  const ranges = [];
  for (const needle of visible) {
    for (let offset = normalized.indexOf(needle); offset >= 0; offset = normalized.indexOf(needle, offset + 1)) {
      const start = starts[offset], end = ends[offset + needle.length];
      if (start === undefined || end === undefined) continue;
      if ((start === 1 && text.startsWith("…")) || (end === text.length - 1 && text.endsWith("…"))) continue;
      ranges.push([start, end]);
    }
  }
  ranges.sort((first, second) => first[0] - second[0]);
  const merged = [];
  for (const range of ranges) {
    const previous = merged.at(-1);
    if (previous && range[0] < previous[1]) previous[1] = Math.max(previous[1], range[1]);
    else merged.push(range);
  }
  return merged;
}
function appendSearchExcerpt(element, text, needles) {
  let cursor = 0;
  element.append(document.createTextNode(" · "));
  for (const [start, end] of searchMatchRanges(text, needles)) {
    if (start > cursor) element.append(document.createTextNode(text.slice(cursor, start)));
    element.append(node("mark", "", text.slice(start, end)));
    cursor = end;
  }
  if (cursor < text.length) element.append(document.createTextNode(text.slice(cursor)));
}
function translationLabel(paper) {
  return t({ body: "正文中译", annotated: "逐页译注", guide: "中文解读" }[paper.edition?.scope || paper.translation_scope] || "全文中译");
}
function hasTranslation(paper) {
  return Boolean(paper.edition || paper.translation_scope || paper.has_fulltext_zh);
}
function matchesStatus(paper, status) {
  if (status === "short" || (status === "card" && paper.personal)) return Boolean(paper.card);
  if (status === "pending") return paper.personal && !paper.card && !paper.edition;
  if (status === "bilingual") return hasTranslation(paper);
  if (status === "guide") return paper.edition?.scope === "guide";
  if (status === "translated") return hasTranslation(paper) && paper.edition?.scope !== "guide";
  return !status || status === "all" || paper.entry_kind === status;
}
function initialStatus(state) {
  if (state.has("status")) return state.get("status") === "all" ? "" : state.get("status");
  if (data?.config.personal) return "";
  return ["topic", "subtopic", "collection", "q", "type"].some((key) => state.has(key)) ? "" : "bilingual";
}
function translationNote(paper) {
  return (language === "en" ? paper.note_en : paper.note) || "";
}
function searchPapers() {
  topic = "";
  subtopic = "";
  collection = "";
  guideOpen = false;
  $("type-filter").value = "";
  $("read-status").value = "";
  refreshView(false);
}
function renderList() {
  const query = searchQuery;
  const contentMode = $("search-mode").value === "content";
  const searchContent = contentMode && Boolean(query.trim());
  const terms = titleSearchTerms(query);
  const phrase = terms.join(" ");
  const hits = new Map();
  if (searchContent && terms.length) contentIndex ??= buildContentIndex(originalData);
  $("content-search-hint").hidden = !contentMode;
  if (contentMode) $("search").setAttribute("aria-describedby", "content-search-hint");
  else $("search").removeAttribute("aria-describedby");
  $("search").placeholder = t(contentMode ? "搜索结果、方法或卡片线索…" : "搜索论文、作者或标签…");
  $("search").setAttribute("aria-label", t(contentMode ? "搜索卡片内容" : "搜索论文、作者或标签"));
  const type = $("type-filter").value;
  const status = $("read-status").value;
  const scope = data.entries.filter(
    (p) => (!topic || collection || p.topics.includes(topic)) &&
      matchesCategory(p) && (!collection || p.collections.includes(collection)),
  );
  const matches = scope.filter((p) => {
    if (!searchContent) return !terms.length || matchesTitle(p, terms);
    const hit = contentSearchHit(contentIndex?.get(p.id), terms, phrase, language);
    if (hit) hits.set(p.id, hit);
    return Boolean(hit);
  });
  const filtered = matches.filter((p) => (!type || p.paper_type === type) && matchesStatus(p, status));
  const mode = $("sort").value;
  filtered.sort((a, b) => {
    if (searchContent) {
      const rankA = hits.get(a.id).rank, rankB = hits.get(b.id).rank;
      const priority = mode === "added" ? rankA - rankB : Number(rankB === 0) - Number(rankA === 0);
      if (priority) return priority;
    }
    return mode === "year"
      ? b.year - a.year || a.title.localeCompare(b.title)
      : mode === "title"
        ? a.title.localeCompare(b.title)
        : (data.config.personal ? 0 : Number(hasTranslation(b)) - Number(hasTranslation(a))) ||
          b.added_at.localeCompare(a.added_at) || a.id.localeCompare(b.id);
  });
  $("papers").replaceChildren();
  $("total").textContent = filtered.length + " " + t("篇");
  $("clear-search").hidden = !query;
  const paired = ["bilingual", "guide", "translated"].includes(status);
  const quick = status === "short" || (status === "card" && data.config.personal);
  $("filters").classList.toggle("filtered", Boolean(type || (status && status !== "bilingual" && !quick) || mode !== "added"));
  $("breadcrumb").hidden = !topic && !collection;
  for (const [key, label, count, selected] of [
    ["paired", language === "en" ? "Bilingual" : "对照阅读", matches.filter(hasTranslation).length, paired],
    ["quick", "短卡", matches.filter(p => p.card).length, quick],
    ["all", "全部论文", matches.length, !paired && !quick],
  ]) {
    const tab = $(key);
    tab.replaceChildren(t(label), node("span", "", String(selected ? filtered.length : count)));
    tab.setAttribute("aria-pressed", String(selected));
    tab.onclick = () => {
      $("filters").open = false;
      $("read-status").value = key === "paired" ? "bilingual" : key === "quick" ? "short" : "";
      $("type-filter").value = "";
      refreshView();
    };
  }
  $("feedback").textContent = filtered.length ? "" : t(searchContent
    ? "卡片中没有匹配。试试更短的关键词、调整筛选或清空搜索。" : "没有匹配的论文");
  if (data.config.personal && !data.entries.length && !searchContent) showEmptyLibrary();
  for (const p of filtered) {
    const hit = hits.get(p.id);
    const direct = !hit && hasTranslation(p) && !quick;
    const path = !hit && direct ? "/bilingual" : !hit && quick && !p.personal ? "/short" : hit?.field?.path || "";
    const row = link("", "#paper/" + encodeURIComponent(p.id) + path, "paper-row");
    const titles = node("div", "paper-titles");
    const zh = language === "zh" && p.title_zh;
    titles.append(node("h3", "", zh || p.title));
    if (quick && !hit) titles.append(node("p", "card-preview", p.card.summary));
    else if (zh || p.title_zh) titles.append(node("p", "", zh ? p.title : p.title_zh));
    if (hit) {
      const context = node("p", "search-match");
      const { field } = hit;
      context.append(node("strong", "", field ? data.sections[field.label] || t(field.label)
        : t(hit.rank === 0 ? "标题完全匹配" : "书目信息匹配")));
      if (field) {
        const excerpt = node("span");
        if (field.locale) excerpt.lang = field.locale === "en" ? "en" : "zh-CN";
        appendSearchExcerpt(excerpt, contentSnippet(field, terms, phrase), field.normalized.includes(phrase) ? [phrase] : terms);
        context.append(excerpt);
      }
      titles.append(context);
    }
    const kind = quick && !hit ? t(typeLabels[p.card.type || p.paper_type]) :
      direct ? translationLabel(p) : hit?.field?.path.startsWith("/short") ? t("短卡") : p.personal ? t(p.card ? "阅读卡片" : "待阅读")
      : t(p.entry_kind === "reference" ? "文献索引 · 待精读" : p.entry_kind === "brief" && hit ? "译文短卡" : "精读卡片");
    const meta = node("div", "row-info");
    meta.append(node("span", "", p.year ? String(p.year) : ""), node("span", direct ? "ready" : "", kind));
    row.append(titles, meta, chevronSvg());
    row.addEventListener("click", () => {
      savedScroll = window.scrollY;
      savedPaperLink = row.getAttribute("href");
    });
    $("papers").append(row);
  }
  updateQuery();
}
const mathSymbols = {
  alpha: "α", beta: "β", gamma: "γ", delta: "δ", epsilon: "ϵ", varepsilon: "ε",
  zeta: "ζ", eta: "η", theta: "θ", vartheta: "ϑ", iota: "ι", kappa: "κ",
  lambda: "λ", mu: "μ", nu: "ν", xi: "ξ", pi: "π", rho: "ρ", varrho: "ϱ",
  sigma: "σ", tau: "τ", upsilon: "υ", phi: "ϕ", varphi: "φ", chi: "χ",
  psi: "ψ", omega: "ω", Gamma: "Γ", Delta: "Δ", Theta: "Θ", Lambda: "Λ",
  Xi: "Ξ", Pi: "Π", Sigma: "Σ", Phi: "Φ", Psi: "Ψ", Omega: "Ω",
  sum: "∑", prod: "∏", int: "∫", oint: "∮", cdot: "·", cdots: "⋯",
  ldots: "…", dots: "…", times: "×", div: "÷", pm: "±", mp: "∓",
  le: "≤", leq: "≤", ge: "≥", geq: "≥", ne: "≠", neq: "≠",
  approx: "≈", equiv: "≡", sim: "∼", simeq: "≃", propto: "∝",
  in: "∈", notin: "∉", subset: "⊂", subseteq: "⊆", supset: "⊃", supseteq: "⊇",
  cup: "∪", cap: "∩", emptyset: "∅", varnothing: "∅", forall: "∀", exists: "∃",
  neg: "¬", land: "∧", lor: "∨", to: "→", rightarrow: "→", leftarrow: "←",
  leftrightarrow: "↔", Rightarrow: "⇒", Leftarrow: "⇐", Leftrightarrow: "⇔",
  mapsto: "↦", infty: "∞", partial: "∂", nabla: "∇", circ: "∘",
  oplus: "⊕", otimes: "⊗", langle: "⟨", rangle: "⟩", lceil: "⌈", rceil: "⌉",
  lfloor: "⌊", rfloor: "⌋", mid: "∣", parallel: "∥", ell: "ℓ", hbar: "ℏ",
  prime: "′", star: "⋆", dagger: "†",
};
const mathOperators = new Set([
  "arg", "max", "min", "sup", "inf", "lim", "log", "ln", "exp",
  "sin", "cos", "tan", "Pr", "det", "dim", "rank", "tr",
  "softmax", "argmax", "argmin", "var", "cov",
]);
const mathBlackboard = {
  R: "ℝ", E: "𝔼", N: "ℕ", Z: "ℤ", P: "ℙ", Q: "ℚ", C: "ℂ", 1: "𝟙",
};
function renderMath(tex, display = false) {
  const wrap = node(display ? "div" : "span", display ? "math-block" : "math-inline");
  const cur = { s: tex.trim(), i: 0 };
  const skip = () => {
    while (cur.i < cur.s.length && /\s/.test(cur.s[cur.i])) cur.i += 1;
  };
  const readCommand = () => {
    cur.i += 1;
    if (cur.i >= cur.s.length) return "";
    const ch = cur.s[cur.i];
    if (!/[A-Za-z]/.test(ch)) {
      cur.i += 1;
      return ch;
    }
    const start = cur.i;
    while (cur.i < cur.s.length && /[A-Za-z]/.test(cur.s[cur.i])) cur.i += 1;
    return cur.s.slice(start, cur.i);
  };
  const readRawGroup = () => {
    skip();
    if (cur.s[cur.i] !== "{") return cur.s[cur.i++] || "";
    cur.i += 1;
    let depth = 1;
    const start = cur.i;
    while (cur.i < cur.s.length && depth > 0) {
      if (cur.s[cur.i] === "\\") cur.i += 2;
      else if (cur.s[cur.i] === "{") { depth += 1; cur.i += 1; }
      else if (cur.s[cur.i] === "}") { depth -= 1; cur.i += 1; }
      else cur.i += 1;
    }
    return cur.s.slice(start, cur.i - (depth === 0 ? 1 : 0));
  };
  const readGroup = () => {
    skip();
    if (cur.s[cur.i] === "{") {
      cur.i += 1;
      return parseSeq(true);
    }
    return readAtom();
  };
  const readAtom = () => {
    skip();
    if (cur.i >= cur.s.length) return document.createTextNode("");
    const ch = cur.s[cur.i];
    if (ch === "{") {
      cur.i += 1;
      return parseSeq(true);
    }
    if (ch === "\\") {
      const cmd = readCommand();
      if (cmd === "frac" || cmd === "dfrac" || cmd === "tfrac") {
        const box = node("span", "m-frac");
        const num = node("span", "m-num");
        const den = node("span", "m-den");
        num.append(readGroup());
        den.append(readGroup());
        box.append(num, den);
        return box;
      }
      if (cmd === "sqrt") {
        skip();
        if (cur.s[cur.i] === "[") {
          while (cur.i < cur.s.length && cur.s[cur.i] !== "]") cur.i += 1;
          if (cur.s[cur.i] === "]") cur.i += 1;
        }
        const box = node("span", "m-sqrt");
        box.append(node("span", "m-rad", "√"));
        const inner = node("span", "m-radicand");
        inner.append(readGroup());
        box.append(inner);
        return box;
      }
      if (cmd === "text" || cmd === "mathrm" || cmd === "operatorname") {
        const span = node("span", "m-text");
        span.textContent = readRawGroup();
        return span;
      }
      if (cmd === "mathbf" || cmd === "boldsymbol") {
        const span = node("span", "m-bold");
        span.append(readGroup());
        return span;
      }
      if (cmd === "mathcal") {
        const span = node("span", "m-cal");
        span.append(readGroup());
        return span;
      }
      if (cmd === "mathbb") {
        const raw = readRawGroup().trim();
        return node("span", "m-bb", [...raw].map((c) => mathBlackboard[c] || c).join(""));
      }
      if (cmd === "hat" || cmd === "bar" || cmd === "overline" || cmd === "tilde" || cmd === "vec") {
        const span = node("span", "m-accent m-accent-" + cmd);
        span.append(readGroup());
        return span;
      }
      if (cmd === "left" || cmd === "right") {
        skip();
        if (cur.s[cur.i] === "\\") {
          const next = readCommand();
          if (next === ".") return document.createTextNode("");
          return node("span", "m-delim", mathSymbols[next] || (next === "|" ? "‖" : next));
        }
        const d = cur.s[cur.i++] || "";
        return document.createTextNode(d === "." ? "" : d);
      }
      if (mathOperators.has(cmd)) return node("span", "m-op", cmd);
      if (Object.hasOwn(mathSymbols, cmd)) return document.createTextNode(mathSymbols[cmd]);
      if ([",", ";", ":", " "].includes(cmd) || cmd === "quad" || cmd === "qquad")
        return document.createTextNode(cmd.startsWith("q") ? "  " : "\u2009");
      if (["{", "}", "%", "_", "$", "|", "&", "#"].includes(cmd))
        return document.createTextNode(cmd === "|" ? "‖" : cmd);
      return node("span", "m-op", cmd);
    }
    if (/[0-9]/.test(ch)) {
      const start = cur.i;
      while (cur.i < cur.s.length && /[0-9.]/.test(cur.s[cur.i])) cur.i += 1;
      return node("span", "m-lit", cur.s.slice(start, cur.i));
    }
    if (/[A-Za-z]/.test(ch)) {
      cur.i += 1;
      return node("var", "m-var", ch);
    }
    cur.i += 1;
    if ("+-=<>*/".includes(ch)) return node("span", "m-bin", ch === "-" ? "−" : ch);
    return document.createTextNode(ch);
  };
  const readScriptable = () => {
    const base = readAtom();
    let sub = null;
    let sup = null;
    while (true) {
      skip();
      const ch = cur.s[cur.i];
      if (ch === "_" && !sub) {
        cur.i += 1;
        sub = readGroup();
      } else if (ch === "^" && !sup) {
        cur.i += 1;
        sup = readGroup();
      } else break;
    }
    if (!sub && !sup) return base;
    const holder = node("span", "m-scripted");
    holder.append(base);
    if (sub && sup) {
      const stack = node("span", "m-scripts");
      const supEl = node("sup", "m-sup");
      const subEl = node("sub", "m-sub");
      supEl.append(sup);
      subEl.append(sub);
      stack.append(supEl, subEl);
      holder.append(stack);
    } else if (sup) {
      const supEl = node("sup", "m-sup");
      supEl.append(sup);
      holder.append(supEl);
    } else {
      const subEl = node("sub", "m-sub");
      subEl.append(sub);
      holder.append(subEl);
    }
    return holder;
  };
  function parseSeq(stopOnBrace) {
    const frag = document.createDocumentFragment();
    while (cur.i < cur.s.length) {
      skip();
      if (cur.i >= cur.s.length) break;
      if (stopOnBrace && cur.s[cur.i] === "}") {
        cur.i += 1;
        break;
      }
      frag.append(readScriptable());
    }
    return frag;
  }
  wrap.append(parseSeq(false));
  return wrap;
}
function findInlineMath(text, from) {
  for (let i = from; i < text.length; i += 1) {
    if (text[i] !== "$" || (i > 0 && text[i - 1] === "\\")) continue;
    if (text[i + 1] === "$" || i + 1 >= text.length || /\s/.test(text[i + 1])) continue;
    for (let j = i + 1; j < text.length; j += 1) {
      if (text[j] === "\n") break;
      if (text[j] === "$" && text[j - 1] !== "\\") {
        if (/\s/.test(text[j - 1]) || (j + 1 < text.length && /\d/.test(text[j + 1]))) continue;
        return { index: i, end: j + 1, inner: text.slice(i + 1, j) };
      }
    }
  }
  return null;
}
function appendInlineRich(parent, text) {
  let pos = 0;
  while (pos < text.length) {
    const rest = text.slice(pos);
    const jumpMatch = rest.match(/\[\[p:(\d+)(?:@(0?\.\d+|1(?:\.0+)?))?\|([^\]]+)\]\]/);
    const codeMatch = rest.match(/`([^`\n]+)`/);
    const boldMatch = rest.match(/\*\*([^*\n]+?)\*\*/);
    const mathMatch = findInlineMath(text, pos);
    const candidates = [];
    if (jumpMatch) candidates.push({ kind: "jump", index: pos + jumpMatch.index, end: pos + jumpMatch.index + jumpMatch[0].length, page: Number(jumpMatch[1]), progress: jumpMatch[2] ? Number(jumpMatch[2]) : 0, inner: jumpMatch[3] });
    if (codeMatch) candidates.push({ kind: "code", index: pos + codeMatch.index, end: pos + codeMatch.index + codeMatch[0].length, inner: codeMatch[1] });
    if (boldMatch) candidates.push({ kind: "bold", index: pos + boldMatch.index, end: pos + boldMatch.index + boldMatch[0].length, inner: boldMatch[1] });
    if (mathMatch) candidates.push({ kind: "math", ...mathMatch });
    if (!candidates.length) {
      parent.append(document.createTextNode(text.slice(pos).replaceAll("\\$", "$")));
      break;
    }
    candidates.sort((a, b) => a.index - b.index);
    const next = candidates[0];
    if (next.index > pos)
      parent.append(document.createTextNode(text.slice(pos, next.index).replaceAll("\\$", "$")));
    if (next.kind === "jump") {
      const btn = node("button", "page-jump-chip", next.inner);
      btn.type = "button";
      btn.dataset.jumpPage = String(next.page);
      if (next.progress > 0) btn.dataset.jumpProgress = String(next.progress);
      parent.append(btn);
    } else if (next.kind === "code") parent.append(node("code", "inline-code", next.inner));
    else if (next.kind === "bold") {
      const strong = node("strong");
      appendInlineRich(strong, next.inner);
      parent.append(strong);
    } else parent.append(renderMath(next.inner, false));
    pos = next.end;
  }
}
function splitTableCells(line) {
  const trimmed = line.trim().replace(/^\|/, "").replace(/\|$/, "");
  return trimmed.split("|").map((cell) => cell.trim());
}
function isTableSeparator(line) {
  const cells = splitTableCells(line);
  return cells.length >= 2 && cells.every((c) => /^:?-{2,}:?$/.test(c));
}
function renderRichText(text) {
  const container = node("div", "reader-rich");
  const lines = String(text || "").split(/\r?\n/);
  let i = 0;
  const isUl = (line) => /^\s*[-*•]\s+(.+)$/.test(line);
  const isOl = (line) => /^\s*\d+[.)]\s+(.+)$/.test(line);
  const isHeading = (line) => /^\s{0,3}(#{1,4})\s+(.+)$/.test(line);
  const isQuote = (line) => /^\s*>\s?(.*)$/.test(line);
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i += 1; continue; }
    const fenceMatch = line.match(/^\s*:::(figure|table|excerpt|prompt|refs|note)(?:\s+(.*))?\s*$/);
    if (fenceMatch) {
      const modKind = fenceMatch[1];
      const headerRaw = (fenceMatch[2] || "").trim();
      const innerLines = [];
      i += 1;
      while (i < lines.length && !/^\s*:::\s*$/.test(lines[i])) {
        innerLines.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) i += 1;
      const defaultTag = {
        figure: "图例",
        table: "表格",
        excerpt: "摘录",
        prompt: "提示词框",
        refs: "参考文献",
        note: "说明",
      }[modKind] || modKind;
      const mod = node("div", `tr-module is-${modKind}`);
      (mod.dataset ??= {}).module = modKind;
      if (headerRaw) {
        const head = node("div", "tr-module-head");
        const pipeIdx = headerRaw.indexOf("｜");
        const tagText = pipeIdx > 0 ? headerRaw.slice(0, pipeIdx).trim() : defaultTag;
        const titleText = pipeIdx > 0 ? headerRaw.slice(pipeIdx + 1).trim() : headerRaw;
        head.append(node("span", "tr-module-badge", tagText));
        if (titleText) {
          const titleSpan = node("span", "tr-module-title");
          appendInlineRich(titleSpan, titleText);
          head.append(titleSpan);
        }
        mod.append(head);
      }
      if (innerLines.some((l) => l.trim())) {
        const body = renderRichText(innerLines.join("\n"));
        body.className = "tr-module-body";
        mod.append(body);
      }
      container.append(mod);
      continue;
    }
    const headingMatch = line.match(/^\s{0,3}(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      const level = Math.min(6, headingMatch[1].length + 2);
      const h = node("h" + level, "rich-heading");
      appendInlineRich(h, headingMatch[2].trim());
      container.append(h);
      i += 1;
      continue;
    }
    if (isQuote(line)) {
      const qLines = [];
      while (i < lines.length && isQuote(lines[i])) {
        qLines.push(lines[i].replace(/^\s*>\s?/, ""));
        i += 1;
      }
      const bq = node("blockquote", "rich-quote");
      qLines.forEach((part, idx) => {
        if (idx > 0) bq.append(document.createElement("br"));
        appendInlineRich(bq, part);
      });
      container.append(bq);
      continue;
    }
    if (line.trim().startsWith("$$")) {
      const single = line.trim().match(/^\$\$(.+)\$\$$/);
      if (single) {
        container.append(renderMath(single[1], true));
        i += 1;
        continue;
      }
      const buf = [line.trim().slice(2)];
      i += 1;
      while (i < lines.length && !lines[i].trim().endsWith("$$")) {
        buf.push(lines[i]);
        i += 1;
      }
      if (i < lines.length) {
        buf.push(lines[i].trim().slice(0, -2));
        i += 1;
      }
      container.append(renderMath(buf.join("\n"), true));
      continue;
    }
    if (i + 1 < lines.length && line.includes("|") && isTableSeparator(lines[i + 1])) {
      const headers = splitTableCells(line);
      const aligns = splitTableCells(lines[i + 1]).map((c) =>
        c.startsWith(":") && c.endsWith(":") ? "center" : c.endsWith(":") ? "right" : "left",
      );
      const wrap = node("div", "table-wrap");
      const table = node("table", "rich-table");
      const thead = node("thead");
      const hrow = node("tr");
      headers.forEach((h, idx) => {
        const th = node("th");
        if (aligns[idx] && aligns[idx] !== "left") th.style.textAlign = aligns[idx];
        appendInlineRich(th, h);
        hrow.append(th);
      });
      thead.append(hrow);
      table.append(thead);
      const tbody = node("tbody");
      i += 2;
      while (i < lines.length && lines[i].trim() && lines[i].includes("|")) {
        const row = node("tr");
        const cells = splitTableCells(lines[i]);
        headers.forEach((_, idx) => {
          const td = node("td");
          if (aligns[idx] && aligns[idx] !== "left") td.style.textAlign = aligns[idx];
          appendInlineRich(td, cells[idx] || "");
          row.append(td);
        });
        tbody.append(row);
        i += 1;
      }
      table.append(tbody);
      wrap.append(table);
      container.append(wrap);
      continue;
    }
    if (isUl(line) || isOl(line)) {
      const ordered = isOl(line);
      const list = node(ordered ? "ol" : "ul", "rich-list");
      const matcher = ordered ? /^\s*\d+[.)]\s+(.+)$/ : /^\s*[-*•]\s+(.+)$/;
      while (i < lines.length) {
        const m = lines[i].match(matcher);
        if (!m) break;
        const li = node("li");
        appendInlineRich(li, m[1]);
        list.append(li);
        i += 1;
      }
      container.append(list);
      continue;
    }
    const p = node("p");
    const paraLines = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith("$$") &&
      !isHeading(lines[i]) &&
      !isQuote(lines[i]) &&
      !isUl(lines[i]) &&
      !isOl(lines[i]) &&
      !(i + 1 < lines.length && lines[i].includes("|") && isTableSeparator(lines[i + 1]))
    ) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    paraLines.forEach((part, idx) => {
      if (idx > 0) p.append(document.createElement("br"));
      appendInlineRich(p, part);
    });
    container.append(p);
  }
  return container;
}
function sourceLocation(paper, evidence) {
  const url = new URL(
    hasTranslation(paper) && paper.source.attachment ? paper.source.attachment :
      paper.source.url || data.config.repository_url + "/raw/refs/heads/main/" + paper.source.attachment,
    location.href,
  );
  if (paper.source.format === "pdf") {
    if (url.hostname === "arxiv.org")
      url.pathname = url.pathname.replace(/^\/abs\//, "/pdf/");
    url.hash = "page=" + evidence.page;
    return {label: language === "en" ? `Original, p. ${evidence.page} · ${evidence.locator}` : `原文第 ${evidence.page} 页 · ${evidence.locator}`, href: url.href};
  }
  url.hash = ":~:text=" + encodeURIComponent(evidence.quote);
  return {label: (language === "en" ? "Original · " : "原文 · ") + evidence.locator, href: url.href};
}
let bilingualCleanup = null;
let pdfjsLoaderPromise = null;
function loadPdfJs() {
  if (pdfjsLoaderPromise) return pdfjsLoaderPromise;
  pdfjsLoaderPromise = import("./vendor/pdfjs/build/pdf.min.mjs").then((pdfjs) => {
    pdfjs.GlobalWorkerOptions.workerSrc = new URL("vendor/pdfjs/build/pdf.worker.min.mjs", document.baseURI).href;
    return pdfjs;
  }).catch((error) => {
    pdfjsLoaderPromise = null;
    throw error;
  });
  return pdfjsLoaderPromise;
}
function resolvePdfUrl(paper) {
  if (paper.source?.attachment)
    return paper.source.attachment;
  const raw = paper.source?.url || "";
  const arxiv = raw.match(/https?:\/\/arxiv\.org\/(?:abs|pdf)\/(\d{4}\.\d{4,5}(?:v\d+)?)/i);
  if (arxiv) return "https://arxiv.org/pdf/" + arxiv[1];
  if (paper.source?.format === "pdf" && raw) return raw;
  return "";
}
function pdfSearchButton(paper) {
  const button = node("button", "pdf-search-entry", t("搜 PDF 原文/译文"));
  button.type = "button";
  button.setAttribute("aria-haspopup", "dialog");
  button.setAttribute("aria-controls", "pdf-search-dialog");
  button.onclick = () => pdfFinder.show(paper.id);
  return button;
}
function fulltextKindLabel(kind) {
  const map = {
    prose: t("正文"),
    figure: t("图表页"),
    references: t("参考文献"),
    summary: t("附录提要"),
    appendix_prompt: t("附录提示词"),
    math: t("公式推导"),
  };
  return map[kind] || t("正文");
}
function pageTopInPane(pane, page) {
  return page.getBoundingClientRect().top - pane.getBoundingClientRect().top + pane.scrollTop;
}
function getPageProgress(pane, selector) {
  const items = pane.querySelectorAll(selector);
  if (!items.length) return { page: 1, progress: 0 };
  const anchor = pane.scrollTop + 28;
  let current = items[0];
  for (const el of items) {
    if (pageTopInPane(pane, el) <= anchor + 1) current = el;
    else break;
  }
  const height = Math.max(1, current.offsetHeight);
  const progress = Math.min(1, Math.max(0, (anchor - pageTopInPane(pane, current)) / height));
  return { page: Number(current.dataset.page) || 1, progress };
}
function scrollPaneToPage(pane, selector, page, progress = 0, smooth = false) {
  const target = pane.querySelector(`${selector}[data-page="${page}"]`) ||
    Array.from(pane.querySelectorAll(selector + "[data-page-end]"))
      .find((el) => Number(el.dataset.page) <= page && Number(el.dataset.pageEnd) >= page);
  if (!target) return;
  const top = Math.max(0, pageTopInPane(pane, target) + progress * target.offsetHeight - 28);
  // Long native scroll animations finish at different times in the two panes.
  if (smooth && Math.abs(top - pane.scrollTop) < pane.clientHeight * 0.75 &&
      !window.matchMedia("(prefers-reduced-motion: reduce)").matches)
    pane.scrollTo({ top, behavior: "smooth" });
  else pane.scrollTop = top;
}
// Each spread has a single vertical position. Its two PDF pages share that
// position even if one file arrives late, or the original page numbers skip.
function renderBilingualReader(paper, reader, pdfView = null) {
  const searchFile = pdfView?.file;
  const viewAbort = searchFile ? new AbortController() : null;
  const pdfLabel = searchFile?.kind === "translation" ? "译文 PDF" : "原文 PDF";
  const viewLabel = searchFile ? t(pdfLabel) : translationLabel(paper);
  document.body.classList.add("bilingual-mode");
  document.title = paper.title + " · " + viewLabel + " · ReRead";
  const shell = node("section", "spread-reader");
  const bar = node("header", "spread-bar");
  const pane = node("div", "spread-pane");
  const book = node("div", "spreads");
  pane.tabIndex = 0;
  pane.append(book);
  shell.append(bar, pane);
  reader.append(shell);
  const mobile = window.matchMedia("(max-width: 760px)");
  const control = (text, label, action) => {
    const button = node("button", "", text);
    button.type = "button";
    button.title = t(label);
    button.setAttribute("aria-label", t(label));
    button.onclick = action;
    return button;
  };
  const heading = node("div", "spread-heading");
  const title = node("span", "spread-title", paper.title);
  title.title = paper.title;
  const back = control("←", pdfView?.hit ? "返回搜索结果" : "列表", () => {
    if (pdfView?.hit) { history.back(); return; }
    history.pushState(null, "", location.pathname + location.search);
    showRoute();
    window.scrollTo(0, savedScroll);
  });
  const scope = node("span", "spread-scope", viewLabel);
  heading.append(back, title, scope);
  let returnResults;
  if (pdfView?.hit) {
    returnResults = control(t("搜索结果"), "返回搜索结果", () => history.back());
    returnResults.className = "pdf-search-return";
    heading.append(returnResults);
  }

  const nav = node("div", "spread-nav");
  const prev = control("‹", "上一页", () => jump(current - 1));
  const next = control("›", "下一页", () => jump(current + 1));
  const picker = node("select", "spread-picker");
  picker.setAttribute("aria-label", t("原文页码"));
  picker.onchange = () => jump(picker.selectedIndex);
  const number = node("input", "spread-number");
  number.setAttribute("aria-label", t("当前页码"));
  number.type = "text";
  number.inputMode = "numeric";
  number.onfocus = () => number.select();
  number.onchange = () => {
    const n = Number(number.value);
    if (Number.isInteger(n) && n > 0 && n <= spreads.length) jump(n - 1);
    else syncNav();
  };
  number.onkeydown = (e) => {
    if (e.key === "Enter") { number.blur(); pane.focus({preventScroll:true}); }
  };
  const count = node("span", "spread-count");
  nav.append(prev, number, count, picker, next);
  const tools = node("div", "spread-tools");
  const reduce = control("−", "缩小", () => changeZoom(zoom - 0.15));
  const fit = control("100%", "适应宽度", () => changeZoom(1));
  fit.className = "spread-fit";
  const enlarge = control("+", "放大", () => changeZoom(zoom + 0.15));
  const layout = node("select", "spread-layout");
  layout.setAttribute("aria-label", t("页面布局"));
  for (const [key, label] of [["both","双栏"], ["en","原文"], ["zh","中文"]]) {
    const option = node("option", "", t(label));
    option.value = key;
    layout.append(option);
  }
  const extra = node("details", "spread-links");
  const more = node("summary", "", "•••");
  more.setAttribute("aria-label", t("更多操作"));
  const menu = node("div", "spread-menu");
  const english = resolvePdfUrl(paper);
  const chinese = paper.edition?.url || paper.translation_pdf;
  const download = link(t(pdfLabel) + " ↗", searchFile ? searchFile.url + "#page=" + pdfView.physical : english, "", true);
  if (!paper.personal && paper.card)
    menu.append(link(t("阅读短卡"), "#paper/" + paper.id + "/short"));
  menu.append(link(paper.personal && !paper.card ? "论文详情" : t("查看卡片"), "#paper/" + paper.id), download);
  if (excerptBoard) menu.append(excerptBoard.entryButton());
  if (pdfFinder && !pdfView?.hit) menu.append(pdfSearchButton(paper));
  if (!searchFile && chinese) menu.append(link(t("阅读版 PDF") + " ↗", chinese, "", true));
  if (!searchFile && paper.translation_pdf && paper.edition)
    menu.append(link(t("原译本 PDF") + " ↗", paper.translation_pdf, "", true));
  extra.append(more,menu);
  tools.append(reduce,fit,enlarge,layout,extra);
  bar.append(heading,nav,tools);
  shell.onclick = (event) => {
    if (!extra.contains(event.target)) extra.open = false;
  };

  let current = 0, zoom = 1, disposed = false, timer, frame;
  let spreads = [], pairedPages = [], lastHeight = 0, searchPosition, hitScroll;
  const pending = new Map(), documents = new Map(), visible = new Set();
  const pageKey = "reread-page-" + paper.id;
  const originalCount = paper.source.page_count;
  let saved = 0;
  if (!searchFile) try { saved = Number(localStorage.getItem(pageKey)); } catch { /* optional */ }
  function syncNav() {
    if (!spreads.length) return;
    prev.disabled = current === 0;
    next.disabled = current === spreads.length - 1;
    if (document.activeElement !== number) number.value = String(current + 1);
    picker.selectedIndex = current;
    const p = spreads[current].page;
    download.href = searchFile ? searchFile.url + "#page=" + (current + 1) : english + "#page=" + p;
    scope.textContent = searchFile ? viewLabel : layout.value === "en" ? t("原文")
      : p > paper.body_end ? t("附录提要") : translationLabel(paper);
  }
  function trackSearchPosition() {
    if (!searchFile || !spreads.length) return;
    const row = book.children[current];
    searchPosition = {index: current, top: pane.scrollTop, rowTop: row.offsetTop, height: row.offsetHeight};
  }
  function followsHit() {
    return hitScroll !== undefined && pane.scrollTop === hitScroll;
  }
  function locateHit(range) {
    if (!range || !followsHit() || !pane.clientHeight) return;
    const top = range.getBoundingClientRect().top - pane.getBoundingClientRect().top;
    if (top < 0 || top > pane.clientHeight * 0.65) pane.scrollTop += top - pane.clientHeight * 0.3;
    hitScroll = pane.scrollTop;
    trackSearchPosition();
  }
  function jump(index, fraction = 0) {
    if (index < 0 || index >= spreads.length) return;
    const row = book.children[index];
    current = index;
    pane.scrollTop = row.offsetTop + fraction * row.offsetHeight;
    hitScroll = pdfView?.hit && index === pdfView.physical - 1 && fraction === 0 ? pane.scrollTop : undefined;
    trackSearchPosition();
    syncNav();
    remember();
  }
  function remember() {
    if (searchFile || !spreads.length) return;
    try { localStorage.setItem(pageKey, String(spreads[current].page)); } catch { /* optional */ }
  }
  function updatePosition() {
    frame = null;
    if (!spreads.length) return;
    let index = 0;
    const y = pane.scrollTop + Math.min(pane.clientHeight * 0.36, book.firstElementChild.offsetHeight * 0.5);
    for (const row of book.children) {
      if (row.offsetTop > y) break;
      index = Number(row.dataset.index);
    }
    if (index !== current) {
      current = index;
      syncNav();
      remember();
    }
    if (!followsHit()) hitScroll = undefined;
    trackSearchPosition();
  }
  pane.onscroll = () => { if (!frame) frame = requestAnimationFrame(updatePosition); };

  function keydown(event) {
    if (excerptBoard?.open || pdfFinder?.open || event.isComposing) return;
    if (event.key === "Escape") { extra.open = false; return; }
    if (event.altKey || event.metaKey || event.ctrlKey ||
        ["INPUT", "SELECT", "TEXTAREA"].includes(event.target.tagName)) return;
    if (!["ArrowLeft", "ArrowRight"].includes(event.key)) return;
    event.preventDefault();
    jump(current + (event.key === "ArrowLeft" ? -1 : 1));
  }
  document.addEventListener("keydown", keydown);
  function load(url, expected) {
    if (documents.has(url)) return documents.get(url).promise;
    const entry = {};
    if (searchFile) {
      entry.promise = Promise.resolve(pdfView.ready).then(async () => {
        const timeout = setTimeout(() => viewAbort.abort(), ReReadPdfSearch.limits.timeout);
        try {
          return await ReReadPdfSearch.openPdf(searchFile, viewAbort.signal, loadPdfJs, undefined, true);
        } finally { clearTimeout(timeout); }
      });
      documents.set(url, entry);
      return entry.promise;
    }
    entry.promise = loadPdfJs().then(async (pdfjs) => {
      if (disposed) return;
      entry.task = pdfjs.getDocument({ url, isEvalSupported: false, useSystemFonts: true });
      const doc = await entry.task.promise;
      if (doc.numPages !== expected) throw new Error(t("版本不符"));
      return { pdfjs, doc };
    }).catch((error) => {
      if (documents.get(url) === entry) documents.delete(url);
      entry.task?.destroy().catch(() => {});
      throw error;
    });
    documents.set(url, entry);
    return entry.promise;
  }
  function release(side) {
    const job = pending.get(side);
    if (job) {
      pending.delete(side);
      job.task?.cancel();
      job.text?.cancel();
      if (job.highlighted) globalThis.CSS?.highlights?.delete("reread-pdf-hit");
      job.page?.cleanup();
    }
    const canvas = side.querySelector("canvas");
    if (canvas) canvas.width = canvas.height = 0;
    side.replaceChildren();
    side.removeAttribute("aria-busy");
  }
  async function paint(side) {
    const width = side.clientWidth;
    if (disposed || !width) return;
    const existing = pending.get(side);
    if (existing?.width === width) {
      locateHit(existing.hitRange);
      return;
    }
    release(side);
    const job = { width };
    pending.set(side,job);
    const stale = () => disposed || pending.get(side) !== job;
    const original = side.lang === "en", n = Number(side.dataset.page);
    const url = searchFile?.url || (original ? english : chinese);
    if (!url && !original) {
      const pair = spreads[n-1];
      side.append(renderRichText(pair.markdown));
      return;
    }
    side.setAttribute("aria-busy", "true");
    try {
      const file = await load(url, original ? originalCount : spreads.length);
      if (stale()) return;
      const page = await file.doc.getPage(n);
      if (stale()) { page.cleanup(); return; }
      job.page = page;
      const scale = width / page.getViewport({scale:1}).width;
      const viewport = page.getViewport({scale});
      const density = Math.min(Math.max(1.75, window.devicePixelRatio), 2.5,
        Math.sqrt(6500000 / (width * viewport.height)));
      const canvas = node("canvas");
      canvas.width = Math.round(width * density);
      canvas.height = Math.round(viewport.height * density);
      canvas.setAttribute("aria-hidden", "true");
      job.task = page.render({
        canvasContext: canvas.getContext("2d", { alpha:false }),
        viewport, transform: [density,0,0,density,0,0],
      });
      await job.task.promise;
      if (stale()) return;
      side.replaceChildren(canvas);
      side.removeAttribute("aria-busy");
      const layer = node("div","selectable");
      layer.style.setProperty("--scale-factor", scale);
      side.append(layer);
      job.text = new file.pdfjs.TextLayer({
        textContentSource: page.streamTextContent(), container: layer, viewport,
      });
      await job.text.render();
      if (!stale() && pdfView?.hit && n === pdfView.physical) {
        const ranges = ReReadPdfSearch.rangeInLayer(job.text, pdfView.hit.query);
        if (ranges.length && globalThis.Highlight && globalThis.CSS?.highlights) {
          CSS.highlights.set("reread-pdf-hit", new Highlight(...ranges));
          job.highlighted = true;
        }
        job.hitRange = ranges[0];
        locateHit(job.hitRange);
      }
    } catch (error) {
      if (stale() || side.querySelector("canvas")) return;
      side.removeAttribute("aria-busy");
      const message = node("div", "page-error");
      message.append(node("span","",t("无法加载此页")),
        control("↻ " + t("重试"),"重试",() => { release(side); paint(side); }),
        link(t(searchFile ? pdfLabel : original ? "原文 PDF" : "阅读版 PDF") + " ↗", url + "#page=" + n,"",true));
      side.replaceChildren(message);
    }
  }
  function renderVisible() {
    if (disposed) return;
    for (const row of visible)
      for (const side of row.children)
        if (side.clientWidth) paint(side);
        else release(side);
  }
  const watching = new IntersectionObserver((observations) => {
    for (const entry of observations) {
      if (entry.isIntersecting) visible.add(entry.target);
      else {
        visible.delete(entry.target);
        for (const side of entry.target.children) release(side);
      }
    }
    renderVisible();
  }, {root:pane, rootMargin:"500px 0px"});
  function pageHeight() {
    const height = book.firstElementChild?.offsetHeight || 0;
    book.style.paddingBottom = Math.max(0, pane.clientHeight - height - 12) + "px";
    return height;
  }
  function resize() {
    const old = lastHeight;
    lastHeight = pageHeight();
    if (!lastHeight) return;
    if (searchFile) {
      const position = searchPosition;
      const row = position && book.children[position.index];
      if (row && position.height && (row.offsetTop !== position.rowTop || row.offsetHeight !== position.height)) {
        if (pane.scrollTop === position.top || followsHit()) {
          const following = followsHit();
          pane.scrollTop = row.offsetTop + (position.top - position.rowTop) * row.offsetHeight / position.height;
          if (following) hitScroll = pane.scrollTop;
        }
        trackSearchPosition();
      }
    } else if (old === lastHeight) return;
    else if (old && spreads.length) {
      const gap = parseFloat(getComputedStyle(book).getPropertyValue("--gap"));
      const distance = pane.scrollTop - current * (old + gap);
      pane.scrollTop = book.children[current].offsetTop + distance * lastHeight / old;
    }
    clearTimeout(timer);
    timer = setTimeout(renderVisible, 100);
  }
  const sizing = new ResizeObserver(resize);
  sizing.observe(book);
  sizing.observe(pane);
  function changeZoom(nextZoom, keepPosition = true) {
    const row = book.children[current];
    const fraction = row && keepPosition ? (pane.scrollTop - row.offsetTop) / row.offsetHeight : 0;
    const following = keepPosition && followsHit();
    zoom = Math.max(0.7,Math.min(2.5,Math.round(nextZoom*100)/100));
    reduce.disabled = zoom <= 0.7;
    enlarge.disabled = zoom >= 2.5;
    fit.textContent = Math.round(zoom * 100) + "%";
    book.style.width = fit.textContent;
    lastHeight = pageHeight();
    pane.scrollLeft = 0;
    jump(current,fraction);
    hitScroll = following ? pane.scrollTop : undefined;
    renderVisible();
  }
  function changeLayout() {
    const anchor = spreads[current]?.page;
    book.dataset.layout = layout.value;
    if (!searchFile && pairedPages.length) {
      const fullOriginal = layout.value === "en" && pairedPages.length !== originalCount;
      const rows = fullOriginal
        ? Array.from({length: originalCount}, (_, i) => ({page:i + 1}))
        : pairedPages;
      if (rows !== spreads) {
        watching.disconnect();
        visible.clear();
        for (const side of pending.keys()) release(side);
        book.replaceChildren();
        picker.replaceChildren();
        buildSpreads(rows, anchor);
      }
    }
    changeZoom(1, false);
  }
  layout.onchange = changeLayout;
  function setDefaultLayout() {
    if (searchFile && book.dataset.layout) {
      resize();
      renderVisible();
      return;
    }
    layout.value = searchFile ? (searchFile.kind === "original" ? "en" : "zh") : mobile.matches ? "zh" : "both";
    layout.hidden = Boolean(searchFile);
    changeLayout();
  }
  setDefaultLayout();
  mobile.addEventListener("change", setDefaultLayout);
  function showPairs(pairs, dims) {
    if (disposed) return;
    pairedPages = pairs;
    book.style.setProperty("--paper-size", dims.width + " / " + dims.height);
    buildSpreads(pairs, Number(location.hash.split("/")[3]) || saved);
  }
  function buildSpreads(pairs, wanted) {
    spreads = pairs;
    const sequential = pairs.every((s,i) => s.page === i + 1);
    picker.hidden = sequential;
    number.hidden = count.hidden = !sequential;
    count.textContent = "/ " + pairs.length;
    for (const [index, pair] of pairs.entries()) {
      const row = node("div", "spread");
      const size = searchFile?.kind === "original" ? null : paper.edition?.sizes?.[pair.page-1];
      if (size) row.style.setProperty("--paper-size", size.join(" / "));
      row.dataset.index = index;
      row.dataset.page = pair.page;
      const pageLabel = searchFile?.kind === "translation" && !searchFile.pages ? "译文页" : "原文页";
      const option = node("option","",t(pageLabel) + " " + pair.page);
      picker.append(option);
      const sides = searchFile ? [[searchFile.kind === "original" ? "en" : "zh-CN", index + 1]] : [["en",pair.page], ["zh-CN",index+1]];
      for (const [lang, n] of sides) {
        const side = node("section","sheet");
        side.lang = lang;
        side.dataset.page = n;
        side.setAttribute("aria-label", t(lang === "en" ? "原文" : "中文") + " · " + pair.page);
        if (pdfView?.hit && n === pdfView.physical) side.classList.add("pdf-search-hit-page");
        row.append(side);
      }
      book.append(row);
    }
    lastHeight = pageHeight();
    // On returning from an unpaired appendix, open the nearest available page.
    const closest = pairs.reduce((best, entry, i) =>
      Math.abs(entry.page - wanted) < Math.abs(pairs[best].page - wanted) ? i : best, 0);
    const position = pdfView?.reading?.position;
    if (position && position.index < spreads.length) {
      jump(position.index, position.fraction);
      hitScroll = position.following ? pane.scrollTop : undefined;
    } else jump(closest);
    for (const row of book.children) watching.observe(row);
  }
  if (searchFile) {
    load(searchFile.url).then(({doc}) => {
      if (disposed) return;
      if (pdfView.physical > doc.numPages) throw new Error();
      const dims = paper.edition || {width: 612, height: 792};
      const position = pdfView.reading?.position;
      if (position && position.zoom !== zoom) changeZoom(position.zoom);
      showPairs(Array.from({length: doc.numPages}, (_, index) => ({page: searchFile.pages?.[index] ?? index + 1})), dims);
    }).catch(() => {
      if (!disposed) book.append(node("p", "page-error", t("无法加载此页")), download.cloneNode(true));
    });
    returnResults?.focus({preventScroll: true});
  } else if (paper.edition) {
    showPairs(paper.edition.pages.map(page => ({page})), paper.edition);
  } else {
    // Earlier and newly ingested records can still be read before typesetting.
    fetch("translations/" + paper.id + ".json").then(r => r.json()).then(doc => {
      showPairs(doc.pages,{width:612,height:792});
    }).catch(() => { book.textContent = t("译文加载失败，请刷新重试。"); });
  }
  bilingualCleanup = () => {
    disposed = true;
    clearTimeout(timer);
    cancelAnimationFrame(frame);
    if (pdfView?.reading && spreads.length) {
      updatePosition();
      const {index, top, rowTop, height} = searchPosition;
      pdfView.reading.position = {index, fraction: height ? (top - rowTop) / height : 0, zoom, following: followsHit()};
    }
    watching.disconnect();
    sizing.disconnect();
    for (const side of pending.keys()) release(side);
    viewAbort?.abort();
    for (const entry of documents.values()) entry.task?.destroy().catch(() => {});
    document.removeEventListener("keydown", keydown);
    mobile.removeEventListener("change", setDefaultLayout);
    document.body.classList.remove("bilingual-mode");
    shell.remove();
  };
}

function focusReaderPart(target) {
  if (!target) {
    window.scrollTo(0, 0);
    return;
  }
  target.classList.add("is-highlighted");
  target.tabIndex = -1;
  requestAnimationFrame(() => {
    if (!target.isConnected) return;
    target.focus({ preventScroll: true });
    target.scrollIntoView({ block: "start" });
  });
}
function restorePaperLink() {
  if (savedPaperLink) {
    const row = [...$("papers").children].find(item => item.getAttribute("href") === savedPaperLink);
    row?.focus({ preventScroll: true });
  }
  window.scrollTo(0, savedScroll);
}
function showRoute() {
  const reading = history.state?.pdfResult && pdfReading?.hit.hash === location.hash ? pdfReading : null;
  pdfReading = reading;
  if (bilingualCleanup) {
    bilingualCleanup();
    bilingualCleanup = null;
  }
  document.body.classList.toggle(
    "reading",
    location.hash.startsWith("#paper/"),
  );
  if (!location.hash.startsWith("#paper/")) {
    $("reader").hidden = true;
    $("library").hidden = false;
    const label = data.config.topics[topic] || (data.config.personal && data.config.research_topic);
    document.title = label ? "ReRead · " + label : "ReRead";
    return;
  }
  const excerptRoute = excerptBoard?.route(location.hash);
  let id, routeSub = "", routePart = "", routePdf = "";
  try {
    const parts = (excerptRoute?.hash || location.hash).slice(7).split("/");
    id = decodeURIComponent(parts[0]);
    routeSub = parts[1] || "";
    routePart = parts[2] || "";
    routePdf = parts[3] || "";
  } catch {
    id = "";
  }
  const paper = data.entries.find((p) => p.id === id);
  $("library").hidden = true;
  const reader = $("reader");
  reader.hidden = false;
  reader.replaceChildren();
  if (!excerptRoute && paper && routeSub === "bilingual" && /^pdf-(original|translation)$/.test(routePdf) && pdfFinder) {
    const file = ReReadPdfSearch.fileFor(paper, routePdf.slice(4), location.href, resolvePdfUrl);
    const physical = ReReadPdfSearch.physicalPage(file, Number(routePart));
    if (file.status === "pending" && /^[1-9][0-9]*$/.test(routePart) && physical > 0 &&
        physical <= (file.total ?? ReReadPdfSearch.limits.pages)) {
      renderBilingualReader(paper, reader, {file, physical, hit: reading?.hit ?? null, ready: reading?.ready, reading});
      return;
    }
  }
  if (!excerptRoute && paper && hasTranslation(paper) && routeSub === "bilingual" && !routePdf) {
    renderBilingualReader(paper, reader);
    return;
  }
  const back = node("button", "back", t("← 返回论文列表"));
  back.type = "button";
  back.onclick = () => {
    history.pushState(null, "", location.pathname + location.search);
    showRoute();
    restorePaperLink();
  };
  reader.append(back);
  if (!paper) {
    reader.append(
      node("h2", "", t("没有找到这篇论文")),
      node("p", "", t("链接可能已变更，请返回列表查找。")),
    );
    excerptBoard?.restore(reader, paper, excerptRoute);
    return;
  }
  document.title = paper.title + " · ReRead";
  if (paper.personal || (paper.card && routeSub === "short")) {
    showPersonalCard(paper, reader, paper.personal ? routeSub : routePart, excerptRoute);
    return;
  }
  const head = node("header", "reader-header");
  head.append(
    node("p", "eyebrow", t(typeLabels[paper.paper_type]) + " / " + paper.year),
    node("h2", "", paper.title),
    node("p", "lead", paper.one_liner),
    node("p", "author", paper.authors.join(" · ")),
  );
  if (language === "zh" && paper.title_zh)
    head.querySelector("h2").after(node("p", "translated-title", paper.title_zh));
  if (paper.entry_kind === "card" && language === "en" && !paper.translations?.en)
    head.append(node("p", "example-label", t("英文翻译待补充")));
  if (paper.origin === "example")
    head.append(node("p", "example-label", t("示例论文")));
  const actions = node("div", "reader-actions");
  if (pdfFinder) actions.append(pdfSearchButton(paper));
  if (paper.card) actions.append(link(t("阅读短卡"), "#paper/" + paper.id + "/short", "action-secondary"));
  if (hasTranslation(paper))
    actions.append(link(t(paper.has_fulltext_zh ? "双语对照全文 →" : "对照阅读 →"), "#paper/" + paper.id + "/bilingual", "action-bilingual"));
  if (paper.translation_pdf)
    actions.append(link(t("中文译稿 PDF ↗"), paper.translation_pdf, "action-secondary", true));
  const source = paper.source.url || paper.source.attachment;
  actions.append(link(t("阅读原文 ↗"), source, hasTranslation(paper) ? "action-secondary" : "", true));
  head.append(actions);
  if (translationNote(paper)) head.append(node("p", "translation-note", translationNote(paper)));
  reader.append(head);
  if (paper.entry_kind === "brief") {
    const note = node("section", "reference-note");
    const context = node("p", "", paper.context);
    note.append(node("h3", "", t("正文要点")), context);
    const pages = node("p", "brief-pages", t("原文页码"));
    for (const page of paper.source_pages) {
      pages.append(link(language === "en" ? `p. ${page}` : `第 ${page} 页`,
        paper.source.attachment + "#page=" + page, "", true));
    }
    note.append(pages);
    excerptBoard?.attach(paper, "brief", "brief", note, context);
    reader.append(note);
    if (!excerptBoard?.restore(reader, paper, excerptRoute)) window.scrollTo(0, 0);
    return;
  }
  if (paper.entry_kind === "reference") {
    head.prepend(node("p", "reading-status is-reference", t("文献索引 · 待精读")));
    const note = node("section", "reference-note");
    note.append(node("h3", "", t("为什么放在这里")), node("p", "", paper.context));
    note.append(node("p", "reference-boundary", t("这是根据官方论文页整理的阅读线索，尚未完成全文精读。方法细节、实验结果与适用边界请以原文为准。")));
    note.append(node("p", "author", t("来源核对") + " · " + paper.verified_at));
    reader.append(note);
    if (!excerptBoard?.restore(reader, paper, excerptRoute)) window.scrollTo(0, 0);
    return;
  }
  const visibleSections = Object.entries(data.sections).filter(
    ([key]) => key !== "relevance" && paper.sections?.[key],
  );
  const layout = node("div", "reader-layout");
  const body = node("div", "reader-body");
  const toc = node("details", "toc");
  toc.open = window.matchMedia("(min-width: 1100px)").matches;
  toc.append(node("summary", "", t("文章大纲")));
  const outline = node("nav", "toc-links");
  outline.setAttribute("aria-label", t("文章大纲"));
  for (const [key, title] of visibleSections) {
    const a = node("a", "", title);
    a.href = "#paper/" + id + "/" + key;
    if ((routePart || routeSub) === key) a.setAttribute("aria-current", "location");
    outline.append(a);
  }
  toc.append(outline);
  layout.append(toc, body);
  reader.append(layout);
  const requestedSection = routePart || routeSub;
  let target;
  for (const [key, title] of visibleSections) {
    const section = node("section", "reader-section");
    section.id = key;
    const heading = node("h3", "", title);
    const content = renderRichText(paper.sections[key].text);
    section.append(heading, content);
    const locations = node("div", "source-locations");
    const seen = new Set();
    for (const evidenceId of paper.sections[key].evidence || []) {
      const evidence = paper.evidence?.find((item) => item.id === evidenceId);
      if (!evidence) continue;
      const locationKey = evidence.page + "/" + evidence.locator;
      if (seen.has(locationKey)) continue;
      seen.add(locationKey);
      const location = sourceLocation(paper, evidence);
      locations.append(link(location.label + " ↗", location.href, "", true));
    }
    if (locations.childElementCount) section.append(locations);
    excerptBoard?.attach(paper, "detail", key, section, content);
    body.append(section);
    if (key === requestedSection) target = section;
  }
  const related = node("section", "reader-section");
  related.append(node("h3", "", t("相关论文")));
  const relations = [...paper.related];
  for (const p of data.papers)
    for (const r of p.related)
      if (r.id === id && !relations.some((x) => x.id === p.id))
        relations.push({ id: p.id, reason: r.reason });
  for (const r of relations) {
    const other = data.papers.find((p) => p.id === r.id);
    const a = link(other.title + " →", "#paper/" + other.id, "related-link");
    a.append(node("small", "", r.reason));
    related.append(a);
  }
  if (!relations.length)
    related.append(node("p", "", t("暂无明确关联的已收录论文。")));
  body.append(
    related,
    node(
      "p",
      "reader-end",
      t("收录") + " " + paper.added_at + " · " + t("更新") + " " + paper.updated_at,
    ),
  );
  if (!excerptBoard?.restore(reader, paper, excerptRoute)) focusReaderPart(target);
}
function applyLocale(nextLanguage) {
  language = nextLanguage;
  excerptBoard?.updateToolbar();
  data = localizeData(originalData, language);
  document.documentElement.lang = language === "en" ? "en" : "zh-CN";
  for (const el of document.querySelectorAll("[data-i18n]"))
    el.textContent = t(el.dataset.i18n);
  for (const [attribute, datasetKey] of [["aria-label", "i18nAria"], ["placeholder", "i18nPlaceholder"]])
    for (const el of document.querySelectorAll(attribute === "aria-label" ? "[data-i18n-aria]" : "[data-i18n-placeholder]"))
      el.setAttribute(attribute, t(el.dataset[datasetKey]));
  const toggle = $("language-toggle");
  toggle.textContent = language === "zh" ? "EN" : "中文";
  toggle.lang = language === "zh" ? "en" : "zh-CN";
  toggle.setAttribute("aria-label", language === "zh" ? "Switch to English" : "切换为中文");
  const selectedType = $("type-filter").value;
  const allTypes = node("option", "", t("全部类型"));
  allTypes.value = "";
  $("type-filter").replaceChildren(allTypes);
  for (const [type, label] of Object.entries(typeLabels)) {
    if (data.config.personal && !["benchmark","method","discovery","auto"].includes(type)) continue;
    if (!data.config.personal && ["discovery","auto"].includes(type)) continue;
    const option = node("option", "", t(label));
    option.value = type;
    $("type-filter").append(option);
  }
  $("type-filter").value = selectedType;
  for (const paper of data.papers) {
    paper.entry_kind = "card";
    paper.personal = Boolean(data.config.personal);
  }
  const manifest = data.reading_lists || { lists: {}, references: [] };
  const reviewedIds = new Set(data.papers.map((p) => p.id));
  const references = manifest.references.filter((p) => !reviewedIds.has(p.id)).map((ref) => {
    const memberships = Object.entries(manifest.lists).filter(([, ids]) => ids.includes(ref.id)).map(([id]) => id);
    const topics = memberships.filter((id) => Object.hasOwn(data.config.topics, id));
    const collections = memberships.filter((id) => Object.hasOwn(data.config.collections, id));
    return {
      ...ref, entry_kind: "reference", topics, collections, subtopics: [], tags: [],
      source: { url: ref.source_url }, added_at: ref.verified_at,
      one_liner: language === "en" ? ref.one_liner_en : ref.one_liner,
      context: language === "en" ? ref.context_en : ref.context,
    };
  });
  const briefs = (data.briefs || []).map((b) => ({
    ...b, entry_kind: "brief",
    one_liner: language === "en" ? b.one_liner_en : b.one_liner,
    context: language === "en" ? b.context_en : b.context,
  }));
  data.entries = [...data.papers, ...briefs, ...references];
  addPendingCategories(data.entries, data.config, language);
  try { window.localStorage.setItem("paper-atlas-language", language); } catch { /* Language switching also works without storage. */ }
}
function changeLanguage(nextLanguage) {
  const scroll = window.scrollY;
  const outlineOpen = $("reader").querySelector(".toc")?.open;
  applyLocale(nextLanguage);
  renderTopics();
  renderList();
  showRoute();
  const outline = $("reader").querySelector(".toc");
  if (outline && outlineOpen !== undefined) outline.open = outlineOpen;
  requestAnimationFrame(() => window.scrollTo(0, scroll));
}
function setSearchQuery(value) {
  searchQuery = value;
  $("search").value = value;
}
function readSearchControls(state) {
  setSearchQuery(state.get("q") || "");
  $("search-mode").value = state.get("search") === "content" ? "content" : "title";
  $("type-filter").value = state.get("type") || "";
  $("read-status").value = initialStatus(state);
  $("sort").value = ["added", "year", "title"].includes(state.get("sort")) ? state.get("sort") : "added";
}
async function init() {
  const loading = $("library-loading");
  loading.hidden = false;
  try {
    setupSidebar();
    const response = await fetch("data.json", { cache: "no-cache" });
    if (!response.ok) throw new Error("HTTP " + response.status);
    originalData = await response.json();
    let storage;
    try { storage = window.localStorage; } catch { /* Storage can be unavailable in private sessions. */ }
    applyLocale(originalData.config.personal ? "zh" : preferredLanguage(location.search, storage));
    setupLibraryUI();
    if (typeof ReReadPdfSearch !== "undefined") {
      const readings = new Map();
      const readingSession = Math.random().toString(36).slice(2);
      let nextReading = 0;
      pdfFinder = ReReadPdfSearch.start({entries: () => data.entries, lang: () => language, loadPdfJs,
        resolveOriginal: resolvePdfUrl, openHit: (hit, ready) => {
          const id = `${readingSession}-${++nextReading}`;
          pdfReading = {hit: {hash: hit.hash, query: hit.query}, ready, from: {
            url: location.href, key: window.navigation?.currentEntry?.key, result: history.state?.pdfResult,
          }};
          readings.set(id, pdfReading);
          if (readings.size > 32) readings.delete(readings.keys().next().value);
          history.pushState({pdfResult: id}, "", hit.hash);
          showRoute();
        }});
      pdfFinder.readingFor = (id) => readings.get(id);
      $("pdf-search-entry").onclick = () => pdfFinder.show();
    }
    if (typeof ReReadExcerpts !== "undefined") {
      const shelves = {zh: originalData};
      excerptBoard = ReReadExcerpts.start({data: originalData, lang: () => language,
        localized: (locale) => shelves[locale] ??= localizeData(originalData, locale),
        renderRichText, focus: focusReaderPart, navigate: (hash, locale) => {
          const url = new URL(location.href);
          url.hash = hash;
          if (!data.config.personal) url.searchParams.set("lang", locale);
          history.pushState(null, "", url);
          restoreView();
        }});
    }
    readView(params);
    readSearchControls(params);
    $("language-toggle").onclick = () => changeLanguage(language === "zh" ? "en" : "zh");
    $("repo-link").href = data.config.repository_url;

    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !event.isComposing && !excerptBoard?.open && !pdfFinder?.open && !isDesktop() && isSidebarOpen()) {
        closeSidebar();
        $("sidebar-toggle").focus();
      }
    });
    window.matchMedia("(min-width: 1100px)").addEventListener("change", (event) => {
      const toc = $("reader").querySelector(".toc");
      if (toc) toc.open = event.matches;
    });
    let beforeSearch = null;
    let composing = false;
    const search = $("search");
    const clearSearch = () => {
      setSearchQuery("");
      if (beforeSearch) {
        ({ topic, subtopic, collection, guideOpen } = beforeSearch);
        $("type-filter").value = beforeSearch.type;
        $("read-status").value = beforeSearch.status;
        $("sort").value = beforeSearch.sort;
      }
      beforeSearch = null;
      refreshView(false);
      search.focus();
    };
    const submitSearch = (event) => {
      if (composing || event?.isComposing) return;
      const previous = searchQuery;
      const value = search.value;
      if (value === previous) return;
      if (!value) return clearSearch();
      searchQuery = value;
      if (!previous) {
        beforeSearch = { topic, subtopic, collection, guideOpen,
          type: $("type-filter").value, status: $("read-status").value, sort: $("sort").value };
      }
      if (previous && $("search-mode").value === "content") refreshView(false);
      else searchPapers();
    };
    $("search-form").onsubmit = (event) => {
      event.preventDefault();
      submitSearch(event);
    };
    search.addEventListener("compositionstart", () => { composing = true; });
    search.addEventListener("compositionend", () => { composing = false; submitSearch(); });
    search.addEventListener("input", submitSearch);
    $("search-mode").onchange = renderList;
    $("clear-search").onclick = clearSearch;
    $("reset-filters").onclick = () => {
      if ($("search-mode").value !== "content") {
        beforeSearch = null;
        setSearchQuery("");
      }
      $("type-filter").value = "";
      $("read-status").value = "";
      $("sort").value = "added";
      $("filters").open = false;
      subtopic = "";
      renderTopics();
      renderList();
      $("search").focus();
    };
    $("type-filter").onchange = renderList;
    $("read-status").onchange = () => { renderTopics(); renderList(); };
    $("sort").onchange = renderList;
    document.addEventListener("click", (event) => {
      if (!$("filters").contains(event.target)) $("filters").open = false;
    });
    document.addEventListener("keydown", (event) => {
      if (event.key === "Escape" && !event.isComposing) $("filters").open = false;
    });
    document.addEventListener("keydown", (event) => {
      if (
        event.key === "/" && !event.isComposing && !event.ctrlKey && !event.metaKey && !event.altKey && !$("library-dialog").open && !excerptBoard?.open && !pdfFinder?.open &&
        !["INPUT", "TEXTAREA", "SELECT"].includes(
          document.activeElement.tagName,
        )
      ) {
        event.preventDefault();
        if (location.hash) {
          history.pushState(null, "", location.pathname + location.search);
          showRoute();
        }
        $("search").focus();
      }
    });
    // Fragment navigation also sends popstate. Render each route exactly once.
    const restoreView = () => {
      const from = pdfReading?.from;
      const returning = from?.url === location.href && (from.key
        ? from.key === window.navigation?.currentEntry?.key : from.result === history.state?.pdfResult);
      pdfReading = pdfFinder?.readingFor(history.state?.pdfResult);
      if (pdfFinder?.open) pdfFinder.hide();
      const state = new URLSearchParams(location.search);
      const nextLanguage = state.get("lang") === "en" ? "en" : "zh";
      if (!originalData.config.personal && nextLanguage !== language) applyLocale(nextLanguage);
      if ((state.get("q") || "") !== searchQuery) beforeSearch = null;
      const fromReader = !$("reader").hidden;
      readView(state);
      readSearchControls(state);
      renderTopics();
      renderList();
      showRoute();
      if (returning) pdfFinder.show(undefined, true);
      else if (fromReader && !location.hash) restorePaperLink();
    };
    window.addEventListener("popstate", restoreView);
    renderTopics();
    renderList();
    showRoute();
    loading.hidden = true;
  } catch (error) {
    loading.textContent =
      t("知识库暂时无法加载。请刷新重试，或在 GitHub 查看卡片。");
    console.error(error);
  }
}
init();
