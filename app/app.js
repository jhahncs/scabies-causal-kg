/* Clinician viewer for the scabies causal knowledge graph.
 * Research prototype, not a clinical decision tool.
 * Reads window.KG_DATA written by app/build_data.py from the repo's own
 * KG code. Plain browser JavaScript, no external libraries, no network. */
(function () {
  "use strict";

  const D = window.KG_DATA;
  if (!D) {
    document.getElementById("meta").textContent =
      "데이터 파일이 없습니다. 저장소 루트에서 `python3 app/build_data.py`를 먼저 실행하세요.";
    return;
  }

  // Anchored graph maps stay fixed: photo marking and print summary use them.
  const nodesById = new Map(D.nodes.map((n) => [n.id, n]));
  const edgesByKey = new Map(D.edges.map((e) => [e.key, e]));
  // Graph tab can switch datasets (Day 22). synthetic_csv is observation-only:
  // no causal edges, no mechanism paths, burrow geometry rides on nodes.
  const DATASETS = {
    anchored: { nodes: D.nodes, edges: D.edges, mechanism_paths: D.mechanism_paths,
      note: "앵커 병합 그래프(합성 예시 + OptimusKG 앵커)입니다." },
    synthetic_csv: D.synthetic_csv ? {
      nodes: D.synthetic_csv.nodes, edges: D.synthetic_csv.edges,
      mechanism_paths: D.synthetic_csv.mechanism_paths,
      note: "합성 CSV 관측 그래프입니다. 전부 관측·기록 간선이고 인과 간선은 0개라 기전 경로는 없습니다. 병원 데이터가 아닙니다.",
    } : null,
  };
  let curName = "anchored";
  let cur = DATASETS.anchored;
  let curNodesById = new Map(cur.nodes.map((n) => [n.id, n]));
  let curEdgesByKey = new Map(cur.edges.map((e) => [e.key, e]));
  const SVG_NS = "http://www.w3.org/2000/svg";

  const PROVENANCE_KO = {
    synthetic_example: "합성 예시",
    synthetic_csv: "합성 CSV 관측",
    optimuskg_anchor: "OptimusKG 앵커",
    local_node: "지역 노드",
    other: "기타",
  };
  const COLUMN_TITLES = {
    "-1": "구조·관측",
    0: "치료",
    1: "진드기 요인·노출",
    2: "장벽·유전자",
    3: "경로·면역",
    4: "소견",
    5: "질병·임상형·경과",
    6: "결과",
  };

  // ------------------------------------------------------------ helpers
  function esc(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function label(id) {
    const n = curNodesById.get(id) || nodesById.get(id);
    return n ? n.label : id;
  }
  function nodeLink(id) {
    return `<a href="#node=${encodeURIComponent(id)}">${esc(label(id))}</a>`;
  }
  function edgeLink(e, text) {
    return `<a href="#edge=${encodeURIComponent(e.key)}">${esc(text)}</a>`;
  }
  function relationText(e) {
    return e.relation && e.relation !== e.type ? `${e.type}:${e.relation}` : e.type;
  }
  function pubmedUrl(pmid) { return `https://pubmed.ncbi.nlm.nih.gov/${encodeURIComponent(pmid)}/`; }
  function doiUrl(doi) { return `https://doi.org/${doi.split("/").map(encodeURIComponent).join("/")}`; }
  function olsUrl(curie) { return `https://www.ebi.ac.uk/ols4/search?q=${encodeURIComponent(curie)}`; }

  // Light markdown for manuscript excerpts: escape first, then **bold**,
  // *italic*, `code` and [n] reference links.
  function renderManuscript(text) {
    return text.split(/\n\s*\n/).map((block) => {
      const lines = block.split("\n");
      const isList = lines.every((l) => /^\s*-\s+/.test(l));
      const fmt = (s) => esc(s)
        .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
        .replace(/\*(.+?)\*/g, "<em>$1</em>")
        .replace(/`(.+?)`/g, "<code>$1</code>")
        .replace(/\[(\d+)\]/g, (m, n) => D.references[n]
          ? `<a href="#ref-${n}" class="ref">[${n}]</a>` : m);
      if (isList) {
        return "<ul>" + lines.map((l) => `<li>${fmt(l.replace(/^\s*-\s+/, ""))}</li>`).join("") + "</ul>";
      }
      return `<p>${fmt(block)}</p>`;
    }).join("");
  }

  function referenceItem(n) {
    const r = D.references[String(n)];
    if (!r) return "";
    const links = [];
    if (r.pmid) links.push(`<a href="${pubmedUrl(r.pmid)}" target="_blank" rel="noopener">PubMed ${esc(r.pmid)}</a>`);
    if (r.doi) links.push(`<a href="${doiUrl(r.doi)}" target="_blank" rel="noopener">doi:${esc(r.doi)}</a>`);
    const text = esc(r.text).replace(/\*(.+?)\*/g, "<em>$1</em>");
    return `<li id="ref-${n}" value="${n}">${text}<div class="ref-links">${links.join(" · ")}</div></li>`;
  }

  // ------------------------------------------------------------ header/tabs
  const m = D.meta;
  document.getElementById("meta").innerHTML =
    `그래프: 노드 ${m.counts.nodes} · 간선 ${m.counts.edges} (합성 예시) · ` +
    `저장소 커밋 <code>${esc(m.repo_commit || "알 수 없음")}</code> · ` +
    `데이터 생성 ${esc(m.built_at)} · 인과 방향 경고 ${m.causal_direction_warnings.length}건 · ` +
    `타입 경고 ${m.edge_type_warnings.length}건`;

  function showTab(name) {
    document.querySelectorAll(".tabs button").forEach((b) =>
      b.classList.toggle("active", b.dataset.tab === name));
    document.querySelectorAll(".tab-panel").forEach((p) =>
      p.classList.toggle("active", p.id === `tab-${name}`));
  }
  document.querySelectorAll(".tabs button").forEach((b) =>
    b.addEventListener("click", () => showTab(b.dataset.tab)));

  // ------------------------------------------------------------ node list
  const listEl = document.getElementById("node-list");
  const searchEl = document.getElementById("search");

  function searchText(n) {
    const p = n.properties || {};
    return [n.id, n.label, n.type, n.type_ko, p.ontology_id, p.ontology_label,
      p.local_term, PROVENANCE_KO[n.provenance]].filter(Boolean).join(" ").toLowerCase();
  }

  function renderList() {
    const q = searchEl.value.trim().toLowerCase();
    const groups = new Map();
    cur.nodes.filter((n) => !q || searchText(n).includes(q)).forEach((n) => {
      if (!groups.has(n.type_ko)) groups.set(n.type_ko, []);
      groups.get(n.type_ko).push(n);
    });
    if (!groups.size) {
      listEl.innerHTML = `<p class="empty">"${esc(searchEl.value)}"와 맞는 노드가 없습니다.</p>`;
      return;
    }
    listEl.innerHTML = [...groups.entries()].map(([type, ns]) =>
      `<h3>${esc(type)}</h3><ul>` + ns.map((n) =>
        `<li><a href="#node=${encodeURIComponent(n.id)}" data-id="${esc(n.id)}">${esc(n.label)}</a>` +
        (n.properties && n.properties.ontology_id ? ` <span class="oid">${esc(n.properties.ontology_id)}</span>` : "") +
        `</li>`).join("") + "</ul>").join("");
  }
  searchEl.addEventListener("input", renderList);

  // ------------------------------------------------------------ graph svg
  const svg = document.getElementById("graph");
  const NODE_W = 160, NODE_H = 40, COL_GAP = 70, ROW_GAP = 22, TOP = 40, LEFT = 10;
  const positions = new Map();

  function layout() {
    const tiers = [...new Set(cur.nodes.map((n) => n.tier))].sort((a, b) => a - b);
    let maxRows = 0;
    tiers.forEach((tier, col) => {
      const ns = cur.nodes.filter((n) => n.tier === tier)
        .sort((a, b) => a.type.localeCompare(b.type) || a.label.localeCompare(b.label));
      maxRows = Math.max(maxRows, ns.length);
      ns.forEach((n, row) => positions.set(n.id, {
        x: LEFT + col * (NODE_W + COL_GAP),
        y: TOP + row * (NODE_H + ROW_GAP),
      }));
    });
    const width = LEFT * 2 + tiers.length * NODE_W + (tiers.length - 1) * COL_GAP;
    const height = TOP + maxRows * (NODE_H + ROW_GAP) + 10;
    svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
    svg.setAttribute("width", width);
    svg.setAttribute("height", height);
    return tiers;
  }

  function el(name, attrs, parent) {
    const node = document.createElementNS(SVG_NS, name);
    Object.entries(attrs || {}).forEach(([k, v]) => node.setAttribute(k, v));
    if (parent) parent.appendChild(node);
    return node;
  }

  function truncate(s, n) { return s.length > n ? s.slice(0, n - 1) + "…" : s; }

  function drawGraph() {
    svg.innerHTML = ""; // redraw on dataset switch
    positions.clear();
    const tiers = layout();
    const defs = el("defs", {}, svg);
    ["mechanism", "evidence", "observation", "association", "unsupported"].forEach((c) => {
      const marker = el("marker", {
        id: `arrow-${c}`, viewBox: "0 0 10 10", refX: 10, refY: 5,
        markerWidth: 7, markerHeight: 7, orient: "auto-start-reverse",
      }, defs);
      el("path", { d: "M0,0 L10,5 L0,10 z", class: `arrowhead ${c}` }, marker);
    });
    tiers.forEach((tier, col) => {
      const t = el("text", {
        x: LEFT + col * (NODE_W + COL_GAP) + NODE_W / 2, y: 18, class: "col-title",
      }, svg);
      t.textContent = COLUMN_TITLES[tier] || `tier ${tier}`;
    });
    const edgeLayer = el("g", { class: "edges" }, svg);
    const nodeLayer = el("g", { class: "nodes" }, svg);

    cur.edges.forEach((e) => {
      const a = positions.get(e.source), b = positions.get(e.target);
      if (!a || !b) return;
      const unsupported = e.flagged_unsupported;
      const cls = unsupported ? "unsupported" : e.category;
      let x1, y1, x2, y2;
      if (a.x === b.x) { // same column: loop out to the right
        x1 = a.x + NODE_W; y1 = a.y + NODE_H / 2; x2 = b.x + NODE_W; y2 = b.y + NODE_H / 2;
      } else if (a.x < b.x) {
        x1 = a.x + NODE_W; y1 = a.y + NODE_H / 2; x2 = b.x; y2 = b.y + NODE_H / 2;
      } else {
        x1 = a.x; y1 = a.y + NODE_H / 2; x2 = b.x + NODE_W; y2 = b.y + NODE_H / 2;
      }
      const dx = a.x === b.x ? 50 : (x2 - x1) / 2;
      const d = a.x === b.x
        ? `M${x1},${y1} C${x1 + dx},${y1} ${x2 + dx},${y2} ${x2},${y2}`
        : `M${x1},${y1} C${x1 + dx},${y1} ${x2 - dx},${y2} ${x2},${y2}`;
      const g = el("g", { class: `edge ${cls}`, "data-key": e.key, tabindex: 0 }, edgeLayer);
      el("path", { d, class: "hit" }, g);
      el("path", { d, class: "line", "marker-end": `url(#arrow-${cls})` }, g);
      const title = el("title", {}, g);
      title.textContent = `${label(e.source)} -${relationText(e)}-> ${label(e.target)} (${e.category_ko})`;
      g.addEventListener("click", () => { location.hash = `edge=${encodeURIComponent(e.key)}`; });
      g.addEventListener("keydown", (ev) => { if (ev.key === "Enter") location.hash = `edge=${encodeURIComponent(e.key)}`; });
    });

    cur.nodes.forEach((n) => {
      const p = positions.get(n.id);
      const g = el("g", {
        class: `node prov-${n.provenance}`, "data-id": n.id, tabindex: 0,
        transform: `translate(${p.x},${p.y})`,
      }, nodeLayer);
      el("rect", { width: NODE_W, height: NODE_H, rx: 6 }, g);
      const t1 = el("text", { x: 8, y: 16, class: "n-label" }, g);
      t1.textContent = truncate(n.label, 22);
      const t2 = el("text", { x: 8, y: 32, class: "n-type" }, g);
      t2.textContent = n.type_ko + (n.properties && n.properties.ontology_id ? ` · ${n.properties.ontology_id}` : "");
      const title = el("title", {}, g);
      title.textContent = `${n.label} (${n.type_ko})`;
      g.addEventListener("click", () => { location.hash = `node=${encodeURIComponent(n.id)}`; });
      g.addEventListener("keydown", (ev) => { if (ev.key === "Enter") location.hash = `node=${encodeURIComponent(n.id)}`; });
    });
  }

  function highlight(nodeIds, edgeKeys) {
    const active = nodeIds && nodeIds.size;
    svg.classList.toggle("focused", !!active);
    svg.querySelectorAll(".node").forEach((g) =>
      g.classList.toggle("on", !!active && nodeIds.has(g.dataset.id)));
    svg.querySelectorAll(".edge").forEach((g) =>
      g.classList.toggle("on", !!active && edgeKeys.has(g.dataset.key)));
    listEl.querySelectorAll("a[data-id]").forEach((a) =>
      a.classList.toggle("current", !!active && nodeIds.size && a.dataset.id === [...nodeIds][0]));
  }

  // ------------------------------------------------------------ details
  const detailEl = document.getElementById("detail");
  // 2027-01-02: print the current node/edge detail on one page, and on a
  // narrow screen bring the detail into view once something is picked.
  const DETAIL_PRINT_BTN = `<p class="detail-actions"><button type="button" class="detail-print">이 화면 인쇄</button></p>`;
  const NARROW = "(max-width: 700px)";
  function revealDetail() {
    if (window.matchMedia && window.matchMedia(NARROW).matches && detailEl.scrollIntoView)
      detailEl.scrollIntoView({ block: "start" });
  }

  function pathItem(p) {
    const chain = p.node_ids.map(nodeLink).join(" <span class=\"arrow\">→</span> ");
    const warn = [];
    if (p.contains_unsupported_edge) warn.push(`<span class="badge bad">문헌 점검에서 근거 확인 안 된 간선 포함</span>`);
    if (p.missing_evidence_edges) warn.push(`<span class="badge warn">근거 라벨 없는 간선 ${p.missing_evidence_edges}개</span>`);
    return `<li><div class="chain">${chain}</div>` +
      `<div class="path-meta">점수 ${p.score.toFixed(3)} (근거 라벨 평균 ${p.mean_evidence.toFixed(2)} × 방향 일관성 ${p.direction_consistency.toFixed(2)}) ${warn.join(" ")}</div>` +
      `<div class="path-meta mono">${esc(p.metapath)}</div></li>`;
  }

  function edgeRow(e, otherEnd) {
    const badges = [`<span class="badge cat-${e.category}">${esc(e.category_ko)}</span>`];
    if (e.evidence_type) badges.push(`<span class="badge">${esc(e.evidence_type_ko || e.evidence_type)}</span>`);
    if (e.flagged_unsupported) badges.push(`<span class="badge bad">근거 확인 안 됨</span>`);
    if (e.has_source_ids) badges.push(`<span class="badge good">PMID·DOI 있음</span>`);
    return `<li>${edgeLink(e, relationText(e))} ${otherEnd} ${badges.join(" ")}</li>`;
  }

  function propsTable(props, skip) {
    const rows = Object.entries(props || {}).filter(([k, v]) =>
      !skip.includes(k) && v !== null && v !== undefined && v !== "");
    if (!rows.length) return "";
    return `<table class="props">` + rows.map(([k, v]) =>
      `<tr><th>${esc(k)}</th><td>${esc(typeof v === "object" ? JSON.stringify(v) : v)}</td></tr>`).join("") + `</table>`;
  }

  function showNode(id) {
    if (!curNodesById.has(id) && curName !== "anchored" && nodesById.has(id)) switchToAnchored();
    const n = curNodesById.get(id);
    if (!n) return showNotFound(id);
    showTab("graph");
    const p = n.properties || {};
    const incoming = cur.edges.filter((e) => e.target === id);
    const outgoing = cur.edges.filter((e) => e.source === id);
    const upstream = cur.mechanism_paths.filter((x) => x.target === id && x.node_ids.length > 2);
    const downstream = cur.mechanism_paths.filter((x) => x.source === id && x.node_ids.length > 2);

    let html = `<h2>${esc(n.label)}</h2>` +
      `<p><span class="badge">${esc(n.type_ko)} (${esc(n.type)})</span> ` +
      `<span class="badge prov">${esc(PROVENANCE_KO[n.provenance] || n.provenance)}</span></p>`;
    if (n.provenance === "synthetic_example") {
      html += `<p class="note">이 노드는 설계 검증용 합성 예시입니다.</p>`;
    }
    if (p.ontology_id) {
      html += `<h3>온톨로지</h3><p><a href="${olsUrl(p.ontology_id)}" target="_blank" rel="noopener">${esc(p.ontology_id)}</a> ${esc(p.ontology_label || "")}` +
        ` <span class="badge">${esc(p.mapping_relation || "")}</span></p>` +
        (p.mapping_source ? `<p class="small">확인: ${esc(p.mapping_source)}</p>` : "");
    }

    const note = curName === "anchored" && D.node_notes ? D.node_notes[id] : null;
    if (note) {
      html += `<h3>${esc(note.title_ko || "논문 초안의 설명")}</h3>` +
        `<p class="small">출처: 논문 초안 <code>paper/manuscript.md</code> — ${esc(note.manuscript_heading)} (본문을 그대로 옮김)</p>` +
        `<div class="excerpt">${renderManuscript(note.manuscript_text)}</div>` +
        (note.references.length ? `<ol class="refs">${note.references.map(referenceItem).join("")}</ol>` : "");
    }
    html += `<h3>이 노드로 이어지는 기전 경로</h3>`;
    html += upstream.length ? `<ol class="paths">${upstream.map(pathItem).join("")}</ol>`
      : `<p class="small">두 단계 이상의 기전 경로가 없습니다.</p>`;
    if (downstream.length) {
      html += `<h3>이 노드에서 시작하는 기전 경로</h3><ol class="paths">${downstream.map(pathItem).join("")}</ol>`;
    }
    if (upstream.length || downstream.length) {
      html += `<p class="small">점수는 저장소의 메타패스 순위화를 그대로 계산한 값으로, 검증 우선순위 초안일 뿐 인과 판정이 아닙니다. 점수 함수는 근거 라벨이 맞는지 검증하지 않습니다.</p>`;
    }

    const geo = (D.synthetic_csv && D.synthetic_csv.burrow_geometry || [])
      .find((g) => g.burrow_id === id);
    if (geo) {
      const f3 = (v) => (v === null || v === undefined ? "—" : Number(v).toFixed(3));
      html += `<h3>굴 자국 기하 (관측 측정)</h3><table class="props">` +
        `<tr><th>계산 길이</th><td>${f3(geo.length_px)} px (기록 ${esc(geo.recorded_length_px)} px, 비율 ${f3(geo.ratio)}, 10% 이내 ${geo.within_tolerance ? "예" : "아니오"})</td></tr>` +
        `<tr><th>굴곡도</th><td>${f3(geo.tortuosity)} (직선이면 1)</td></tr>` +
        `<tr><th>현 길이</th><td>${f3(geo.chord_px)} px</td></tr>` +
        `<tr><th>경계상자</th><td>${f3(geo.bbox_width_px)} × ${f3(geo.bbox_height_px)} px</td></tr>` +
        `<tr><th>방향 전환 각도</th><td>평균 ${f3(geo.mean_turn_angle_deg)}°, 최대 ${f3(geo.max_turn_angle_deg)}°</td></tr>` +
        `</table><p class="small">중심선 폴리라인에서 계산한 관측값입니다. 배율 기준자가 없어 mm로 환산하지 않으며, 진드기 활동이나 경과 단계를 추론하지 않습니다.</p>`;
    }

    html += `<h3>들어오는 간선 (${incoming.length})</h3>` +
      (incoming.length ? `<ul class="edges">${incoming.map((e) => edgeRow(e, "← " + nodeLink(e.source))).join("")}</ul>` : `<p class="small">없음</p>`);
    html += `<h3>나가는 간선 (${outgoing.length})</h3>` +
      (outgoing.length ? `<ul class="edges">${outgoing.map((e) => edgeRow(e, "→ " + nodeLink(e.target))).join("")}</ul>` : `<p class="small">없음</p>`);
    const extra = propsTable(p, ["ontology_id", "ontology_label", "mapping_relation", "mapping_source", "ontology"]);
    if (extra) html += `<h3>속성</h3>${extra}`;
    html += `<p class="small mono">id: ${esc(n.id)}</p>`;
    detailEl.innerHTML = DETAIL_PRINT_BTN + html;
    revealDetail();

    const nodeIds = new Set([id]);
    const edgeKeys = new Set();
    incoming.concat(outgoing).forEach((e) => { edgeKeys.add(e.key); nodeIds.add(e.source); nodeIds.add(e.target); });
    upstream.concat(downstream).forEach((x) => { x.node_ids.forEach((i) => nodeIds.add(i)); x.edge_keys.forEach((k) => edgeKeys.add(k)); });
    highlight(nodeIds, edgeKeys);
  }

  function showEdge(key) {
    if (!curEdgesByKey.has(key) && curName !== "anchored" && edgesByKey.has(key)) switchToAnchored();
    const e = curEdgesByKey.get(key);
    if (!e) return showNotFound(key);
    showTab("graph");
    let html = `<h2>${nodeLink(e.source)} <span class="arrow">→</span> ${nodeLink(e.target)}</h2>` +
      `<p><span class="badge mono">${esc(relationText(e))}</span> <span class="badge cat-${e.category}">${esc(e.category_ko)}</span></p>`;

    html += `<h3>근거</h3><table class="props">` +
      `<tr><th>근거 라벨</th><td>${e.evidence_type ? esc(e.evidence_type_ko || e.evidence_type) + ` <span class="mono">(${esc(e.evidence_type)})</span>` : "없음"}</td></tr>` +
      `<tr><th>근거 상태</th><td>${e.evidence_status ? `<span class="badge ${e.flagged_unsupported ? "bad" : ""}">${esc(e.evidence_status_ko || e.evidence_status)}</span> <span class="mono">(${esc(e.evidence_status)})</span>` : "기록 없음"}</td></tr>` +
      `<tr><th>출처 식별자</th><td>`;
    if (e.has_source_ids) {
      const ids = [];
      [].concat(e.source_ids.pmid || []).forEach((x) => ids.push(`<a href="${pubmedUrl(x)}" target="_blank" rel="noopener">PMID ${esc(x)}</a>`));
      [].concat(e.source_ids.doi || []).forEach((x) => ids.push(`<a href="${doiUrl(x)}" target="_blank" rel="noopener">doi:${esc(x)}</a>`));
      html += ids.join(", ");
    } else {
      html += `이 간선에는 아직 PMID·DOI가 붙어 있지 않습니다.`;
    }
    html += `</td></tr></table>`;
    if (e.category === "mechanism" && e.evidence_type === "literature" && !e.has_source_ids) {
      html += `<p class="note">"문헌 라벨"은 연구자가 붙인 분류이며, 출처가 함께 기록되지 않은 한 근거가 확인된 것은 아닙니다.</p>`;
    }
    if (e.category !== "mechanism") {
      html += `<p class="note">이 간선은 ${esc(e.category_ko)}이며 기전(인과) 주장이 아닙니다.</p>`;
    }

    if (e.review) {
      const r = e.review;
      html += `<h3>문헌 점검 <span class="badge ${r.status === "unsupported" ? "bad" : ""}">${r.status === "unsupported" ? "근거 확인 안 됨" : esc(r.status)}</span></h3>` +
        `<p class="small">출처: 논문 초안 <code>paper/manuscript.md</code> — ${esc(r.manuscript_heading)} (본문을 그대로 옮김)</p>` +
        `<div class="excerpt">${renderManuscript(r.manuscript_text)}</div>` +
        `<h3>인용 문헌</h3><ol class="refs">${r.references.map(referenceItem).join("")}</ol>`;
    }

    const extra = propsTable(e.properties, ["evidence_type", "relation"]);
    if (extra) html += `<h3>기타 속성</h3>${extra}`;
    detailEl.innerHTML = DETAIL_PRINT_BTN + html;
    revealDetail();
    highlight(new Set([e.source, e.target]), new Set([e.key]));
  }

  function showNotFound(id) {
    detailEl.innerHTML = `<p class="empty">"${esc(id)}"를 이 그래프에서 찾지 못했습니다.</p>`;
    highlight(new Set(), new Set());
  }

  function route() {
    const h = decodeURIComponent(location.hash.replace(/^#/, ""));
    if (h.startsWith("node=")) showNode(h.slice(5));
    else if (h.startsWith("edge=")) showEdge(h.slice(5));
  }
  window.addEventListener("hashchange", route);

  // ------------------------------------------------------------ edge table
  const filtersEl = document.getElementById("edge-filters");
  const edgeTable = document.getElementById("edge-table");
  const activeCats = new Set(Object.keys(D.labels.category_ko));
  filtersEl.innerHTML = "보기: " + Object.entries(D.labels.category_ko).map(([k, v]) =>
    `<label><input type="checkbox" value="${esc(k)}" checked> ${esc(v)}</label>`).join(" ");
  filtersEl.addEventListener("change", (ev) => {
    if (ev.target.checked) activeCats.add(ev.target.value); else activeCats.delete(ev.target.value);
    renderEdgeTable();
  });
  function renderEdgeTable() {
    const rows = cur.edges.filter((e) => activeCats.has(e.category));
    edgeTable.innerHTML = `<thead><tr><th>출발</th><th>관계</th><th>도착</th><th>분류</th><th>근거 라벨</th><th>PMID·DOI</th><th>근거 상태·문헌 점검</th></tr></thead><tbody>` +
      rows.map((e) => `<tr class="${e.flagged_unsupported ? "row-bad" : ""}">` +
        `<td>${nodeLink(e.source)}</td><td>${edgeLink(e, relationText(e))}</td><td>${nodeLink(e.target)}</td>` +
        `<td>${esc(e.category_ko)}</td><td>${esc(e.evidence_type_ko || e.evidence_type || "—")}</td>` +
        `<td>${e.has_source_ids ? [].concat(e.source_ids.pmid.map((x) => "PMID " + esc(x)), e.source_ids.doi.map((x) => "doi:" + esc(x))).join("<br>") : "없음"}</td>` +
        `<td>${[e.evidence_status ? esc(e.evidence_status_ko || e.evidence_status) : "", e.review ? "원고 " + esc(e.review.manuscript_heading.split(" ")[0]) + (e.review.status === "unsupported" ? ": 근거 확인 안 됨" : "") : ""].filter(Boolean).join("<br>") || "—"}</td></tr>`).join("") +
      `</tbody>`;
  }

  // ------------------------------------------------------------ ontology
  const os = m.ontology_summary;
  document.getElementById("ontology-summary").innerHTML =
    `용어 ${os.total}개 중 verified ${os.by_status.verified || 0}개 (커버리지 ${os.verified_coverage}). ` +
    `verified 행만 그래프 노드에 붙입니다. candidate 행은 ID를 지어내지 않고 비워 둡니다.`;
  document.getElementById("ontology-table").innerHTML =
    `<thead><tr><th>로컬 용어</th><th>노드 타입</th><th>온톨로지 ID</th><th>온톨로지 라벨</th><th>관계</th><th>상태</th><th>확인 출처·메모</th></tr></thead><tbody>` +
    D.ontology_mappings.map((r) => `<tr>` +
      `<td>${esc(r.local_term)}</td><td>${esc(r.node_type)}</td>` +
      `<td>${r.ontology_id ? `<a href="${olsUrl(r.ontology_id)}" target="_blank" rel="noopener">${esc(r.ontology_id)}</a>` : "—"}</td>` +
      `<td>${esc(r.ontology_label || "—")}</td><td>${esc(r.mapping_relation)}</td>` +
      `<td><span class="badge ${r.status === "verified" ? "good" : "warn"}">${esc(r.status)}</span></td>` +
      `<td class="small">${esc(r.source)}${r.note ? "<br>" + esc(r.note) : ""}</td></tr>`).join("") +
    `</tbody>`;


  // ------------------------------------------------------------ photo marking
  // The photo stays in this browser: it is shown from a local object URL,
  // never read into the data, sent, or stored. Markers live in memory only.
  // A marker is either a point (short press) or a freehand curve drawn by
  // dragging; coordinates are percentages of the displayed photo.
  const P = D.photo || { findings: [], body_sites: [] };
  const photoInput = document.getElementById("photo-input");
  const photoImg = document.getElementById("photo-img");
  const photoFrame = document.getElementById("photo-frame");
  const photoDraw = document.getElementById("photo-draw");
  const photoStage = document.getElementById("photo-stage");
  const photoEmpty = document.getElementById("photo-empty");
  const photoClear = document.getElementById("photo-clear");
  const markerListEl = document.getElementById("marker-list");
  const markerEditorEl = document.getElementById("marker-editor");
  const markerEvidenceEl = document.getElementById("marker-evidence");
  const markerCompareEl = document.getElementById("marker-compare");
  const printBtn = document.getElementById("print-summary-btn");
  const printPhoto = document.getElementById("print-include-photo");
  const printEl = document.getElementById("print-summary");
  let photoUrl = null;
  let markers = []; // {n, points: [[x,y],...], closed, finding, site}
  let selected = null;
  let nextN = 1;
  let drawing = null; // points of the stroke being drawn
  const MIN_STROKE = 1.5; // % of photo; shorter drags count as a point
  const CLOSE_GAP = 4;    // % of photo; end this near the start closes the curve

  function loadPhoto(file) {
    if (!file || !/^image\//.test(file.type)) return;
    if (photoUrl) URL.revokeObjectURL(photoUrl);
    photoUrl = URL.createObjectURL(file);
    photoImg.src = photoUrl;
    photoFrame.hidden = false;
    photoEmpty.hidden = true;
    markers = []; selected = null; nextN = 1; drawing = null;
    renderMarkers();
  }
  photoInput.addEventListener("change", () => loadPhoto(photoInput.files[0]));
  photoStage.addEventListener("dragover", (ev) => { ev.preventDefault(); photoStage.classList.add("drag"); });
  photoStage.addEventListener("dragleave", () => photoStage.classList.remove("drag"));
  photoStage.addEventListener("drop", (ev) => {
    ev.preventDefault(); photoStage.classList.remove("drag");
    if (ev.dataTransfer && ev.dataTransfer.files[0]) loadPhoto(ev.dataTransfer.files[0]);
  });

  function toPct(ev) {
    const r = photoDraw.getBoundingClientRect();
    if (!r.width || !r.height) return null;
    return [
      Math.min(100, Math.max(0, ((ev.clientX - r.left) / r.width) * 100)),
      Math.min(100, Math.max(0, ((ev.clientY - r.top) / r.height) * 100)),
    ];
  }
  function dist(a, b) { return Math.hypot(a[0] - b[0], a[1] - b[1]); }
  function strokeLength(pts) { let t = 0; for (let i = 1; i < pts.length; i++) t += dist(pts[i - 1], pts[i]); return t; }
  function pointsAttr(pts) { return pts.map((p) => p[0].toFixed(2) + "," + p[1].toFixed(2)).join(" "); }

  photoDraw.addEventListener("pointerdown", (ev) => {
    const p = toPct(ev); if (!p) return;
    ev.preventDefault();
    drawing = [p];
    if (photoDraw.setPointerCapture && ev.pointerId !== undefined) {
      try { photoDraw.setPointerCapture(ev.pointerId); } catch (e) { /* not capturable */ }
    }
    renderDrawing();
  });
  photoDraw.addEventListener("pointermove", (ev) => {
    if (!drawing) return;
    const p = toPct(ev); if (!p) return;
    if (dist(p, drawing[drawing.length - 1]) >= 0.3) { drawing.push(p); renderDrawing(); }
  });
  function finishStroke(ev) {
    if (!drawing) return;
    const p = ev ? toPct(ev) : null;
    if (p && dist(p, drawing[drawing.length - 1]) >= 0.3) drawing.push(p);
    const pts = drawing; drawing = null;
    const m = { n: nextN++, finding: "", site: "", closed: false, points: [pts[0]] };
    if (strokeLength(pts) >= MIN_STROKE) {
      m.points = pts;
      m.closed = pts.length > 2 && dist(pts[0], pts[pts.length - 1]) <= CLOSE_GAP;
    }
    markers.push(m); selected = m.n;
    renderMarkers();
  }
  photoDraw.addEventListener("pointerup", finishStroke);
  photoDraw.addEventListener("pointercancel", () => { drawing = null; renderMarkers(); });
  photoClear.addEventListener("click", () => { markers = []; selected = null; nextN = 1; renderMarkers(); });

  function svgEl(name, attrs) {
    const node = document.createElementNS(SVG_NS, name);
    Object.entries(attrs).forEach(([k, v]) => node.setAttribute(k, v));
    return node;
  }
  function renderDrawing() {
    photoDraw.querySelectorAll(".stroke-live").forEach((el) => el.remove());
    if (drawing && drawing.length > 1) {
      photoDraw.appendChild(svgEl("polyline", { points: pointsAttr(drawing), class: "stroke stroke-live" }));
    }
  }
  function markerAnchor(m) {
    if (m.points.length === 1) return m.points[0];
    // top-most point of the curve, so the number sits on the outline
    return m.points.reduce((a, b) => (b[1] < a[1] ? b : a));
  }
  function shapeText(m) {
    if (m.points.length === 1) {
      return `점, 사진 안 위치 가로 ${m.points[0][0].toFixed(0)}% · 세로 ${m.points[0][1].toFixed(0)}%`;
    }
    const xs = m.points.map((p) => p[0]), ys = m.points.map((p) => p[1]);
    return `${m.closed ? "닫힌 곡선" : "열린 곡선"}, 가로 ${Math.min(...xs).toFixed(0)}–${Math.max(...xs).toFixed(0)}% · ` +
      `세로 ${Math.min(...ys).toFixed(0)}–${Math.max(...ys).toFixed(0)}%`;
  }

  function findingRow(term) { return P.findings.find((f) => f.local_term === term); }
  function siteRow(term) { return P.body_sites.find((f) => f.local_term === term); }
  function choiceLabel(r) { return r.local_term + (r.ontology_id ? ` (${r.ontology_id})` : ""); }

  function renderMarkers() {
    photoClear.disabled = !markers.length;
    if (printBtn) printBtn.disabled = !markers.length;
    photoFrame.querySelectorAll(".marker").forEach((el) => el.remove());
    photoDraw.innerHTML = "";
    markers.forEach((m) => {
      if (m.points.length > 1) {
        const shape = svgEl(m.closed ? "polygon" : "polyline", {
          points: pointsAttr(m.points),
          class: "stroke" + (m.closed ? " closed" : "") + (m.n === selected ? " sel" : ""),
          "data-n": m.n,
        });
        photoDraw.appendChild(shape);
      }
      const at = markerAnchor(m);
      const dot = document.createElement("button");
      dot.type = "button";
      dot.className = "marker" + (m.n === selected ? " sel" : "");
      dot.style.left = at[0] + "%"; dot.style.top = at[1] + "%";
      dot.textContent = m.n;
      dot.setAttribute("aria-label", `병변 표시 ${m.n}`);
      dot.addEventListener("click", (ev) => { ev.stopPropagation(); selected = m.n; renderMarkers(); });
      photoFrame.appendChild(dot);
    });
    markerListEl.innerHTML = markers.length ? markers.map((m) => {
      const f = findingRow(m.finding), st = siteRow(m.site);
      return `<li class="${m.n === selected ? "sel" : ""}"><a href="#" data-n="${m.n}">${m.n}. ` +
        `${esc(f ? f.local_term : "소견 미선택")} · ${esc(st ? st.local_term : "부위 미선택")}` +
        ` <span class="small">${m.points.length > 1 ? (m.closed ? "닫힌 곡선" : "곡선") : "점"}</span></a></li>`;
    }).join("") : `<li class="small">아직 표시가 없습니다.</li>`;
    markerListEl.querySelectorAll("a[data-n]").forEach((a) => a.addEventListener("click", (ev) => {
      ev.preventDefault(); selected = Number(a.dataset.n); renderMarkers();
    }));
    renderCompare();
    renderEditor();
  }

  // Side-by-side comparison of all markers, grouped by finding: which
  // markers, which body sites, whether the graph has a node for it, and
  // what its best mechanism path and sources look like. Only what the
  // data holds; a finding without a node says so.
  function renderCompare() {
    if (!markerCompareEl) return;
    if (markers.length < 2) { markerCompareEl.innerHTML = ""; return; }
    const groups = new Map();
    markers.forEach((m) => {
      const key = m.finding || "";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(m);
    });
    const rows = [...groups.entries()].map(([term, ms]) => {
      const f = findingRow(term);
      const nums = ms.map((m) => m.n).join(", ");
      const sites = [...new Set(ms.map((m) => (siteRow(m.site) || {}).local_term).filter(Boolean))].join(", ") || "—";
      if (!f) {
        return `<tr><td>소견 미선택</td><td>${esc(nums)}</td><td>${esc(sites)}</td><td colspan="3" class="small">소견을 고르면 비교에 나옵니다.</td></tr>`;
      }
      if (!f.matched_node_ids.length) {
        return `<tr><td>${esc(f.local_term)}</td><td>${esc(nums)}</td><td>${esc(sites)}</td><td colspan="3" class="small">그래프에 노드 없음</td></tr>`;
      }
      const paths = D.mechanism_paths.filter((p) => f.matched_node_ids.includes(p.target));
      const best = paths.reduce((a, p) => (!a || p.score > a.score ? p : a), null);
      const pmids = new Set();
      paths.forEach((p) => p.edge_keys.forEach((k) => {
        const e = edgesByKey.get(k);
        if (e && e.has_source_ids) e.source_ids.pmid.forEach((x) => pmids.add(x));
      }));
      const flagged = paths.filter((p) => p.contains_unsupported_edge).length;
      return `<tr><td>${esc(f.local_term)}</td><td>${esc(nums)}</td><td>${esc(sites)}</td>` +
        `<td>${paths.length}</td>` +
        `<td>${best ? best.score.toFixed(3) + `<div class="small">${best.node_ids.map((n) => esc(label(n))).join(" → ")}</div>` : "—"}</td>` +
        `<td>${pmids.size ? [...pmids].map((x) => `<a href="${pubmedUrl(x)}" target="_blank" rel="noopener">${esc(x)}</a>`).join(", ") : "없음"}` +
        (flagged ? `<div class="badge bad">근거 확인 안 된 경로 ${flagged}개</div>` : "") + `</td></tr>`;
    });
    markerCompareEl.innerHTML = `<h3>표시 비교</h3>` +
      `<table class="compare"><thead><tr><th>소견</th><th>표시</th><th>부위</th><th>경로 수</th><th>최고 점수 경로</th><th>PMID</th></tr></thead>` +
      `<tbody>${rows.join("")}</tbody></table>` +
      `<p class="small">점수는 검증 우선순위 초안이며 인과 판정이 아닙니다.</p>`;
  }

  function renderEditor() {
    const m = markers.find((x) => x.n === selected);
    if (!m) { markerEditorEl.innerHTML = ""; markerEvidenceEl.innerHTML = ""; return; }
    const opt = (rows, cur) => `<option value="">고르세요</option>` + rows.map((r) =>
      `<option value="${esc(r.local_term)}"${r.local_term === cur ? " selected" : ""}>${esc(choiceLabel(r))}</option>`).join("");
    markerEditorEl.innerHTML =
      `<h3>표시 ${m.n} <span class="small">(${esc(shapeText(m))})</span></h3>` +
      `<label class="field">소견<select id="m-finding">${opt(P.findings, m.finding)}</select></label>` +
      `<label class="field">신체 부위<select id="m-site">${opt(P.body_sites, m.site)}</select></label>` +
      `<button type="button" id="m-delete" class="link-btn">이 표시 지우기</button>`;
    document.getElementById("m-finding").addEventListener("change", (ev) => { m.finding = ev.target.value; renderMarkers(); });
    document.getElementById("m-site").addEventListener("change", (ev) => { m.site = ev.target.value; renderMarkers(); });
    document.getElementById("m-delete").addEventListener("click", () => {
      markers = markers.filter((x) => x.n !== m.n); selected = null; renderMarkers();
    });
    renderEvidence(m);
  }

  function ontologyLine(r) {
    if (!r.ontology_id) return `<span class="badge warn">표준 온톨로지 용어 없음 (${esc(r.status)})</span>`;
    return `<a href="${olsUrl(r.ontology_id)}" target="_blank" rel="noopener">${esc(r.ontology_id)}</a> ${esc(r.ontology_label || "")} ` +
      `<span class="badge">${esc(r.mapping_relation)}</span> <span class="badge ${r.status === "verified" ? "good" : "warn"}">${esc(r.status)}</span>`;
  }

  function nodeEvidence(id) {
    const n = nodesById.get(id);
    const upstream = D.mechanism_paths.filter((x) => x.target === id);
    const evidenceOut = D.edges.filter((e) => e.source === id && e.category === "evidence");
    const consistent = D.edges.filter((e) => e.source === id && e.type === "consistent_with");
    const pmids = new Map();
    upstream.forEach((p) => p.edge_keys.forEach((k) => {
      const e = edgesByKey.get(k);
      if (e && e.has_source_ids) e.source_ids.pmid.forEach((x) => pmids.set(x, e));
    }));
    let html = `<div class="ev-node"><h4>${nodeLink(id)} <span class="badge">${esc(n.type_ko)}</span> ` +
      `<span class="badge prov">${esc(PROVENANCE_KO[n.provenance] || n.provenance)}</span></h4>`;
    if (upstream.length) {
      html += `<p class="small">이 소견으로 이어지는 기전 경로 (점수는 검증 우선순위 초안, 인과 판정 아님)</p><ol class="paths">${upstream.map(pathItem).join("")}</ol>`;
    } else {
      html += `<p class="small">이 노드로 이어지는 기전 경로가 없습니다.</p>`;
    }
    if (evidenceOut.length) {
      html += `<p class="small">이 관측이 가리키는 원인 (증거 간선, 인과 주장 아님)</p><ul class="edges">` +
        evidenceOut.map((e) => edgeRow(e, "→ " + nodeLink(e.target))).join("") + `</ul>`;
    }
    if (consistent.length) {
      html += `<p class="small">그래프에 기록된 일치 관계</p><ul class="edges">` +
        consistent.map((e) => edgeRow(e, "→ " + nodeLink(e.target))).join("") + `</ul>`;
    }
    if (pmids.size) {
      html += `<p class="small">경로 간선에 붙은 출처</p><ul class="edges">` + [...pmids.entries()].map(([pmid, e]) =>
        `<li><a href="${pubmedUrl(pmid)}" target="_blank" rel="noopener">PMID ${esc(pmid)}</a> — ${edgeLink(e, label(e.source) + " → " + label(e.target))}` +
        (e.evidence_status ? ` <span class="badge">${esc(e.evidence_status_ko || e.evidence_status)}</span>` : "") + `</li>`).join("") + `</ul>`;
    } else if (upstream.length) {
      html += `<p class="small">경로 간선에 PMID·DOI가 붙어 있지 않습니다.</p>`;
    }
    return html + `</div>`;
  }

  function renderEvidence(m) {
    const f = findingRow(m.finding), st = siteRow(m.site);
    let html = `<h3>근거</h3>`;
    if (!f && !st) {
      markerEvidenceEl.innerHTML = html + `<p class="small">소견과 부위를 고르면 지식그래프와 문헌이 말하는 내용이 여기에 나옵니다.</p>`;
      return;
    }
    if (st) {
      html += `<div class="ev-block"><h4>부위: ${esc(st.local_term)}</h4><p>${ontologyLine(st)}</p>` +
        (st.matched_node_ids.length ? `<p class="small">그래프 노드: ${st.matched_node_ids.map(nodeLink).join(", ")}</p>`
          : `<p class="small">현재 지식그래프에 이 부위 노드는 없습니다.</p>`) + `</div>`;
    }
    if (f) {
      html += `<div class="ev-block"><h4>소견: ${esc(f.local_term)}</h4><p>${ontologyLine(f)}</p>`;
      if (f.matched_node_ids.length) {
        html += `<p class="small">이름이 일치하는 그래프 노드 ${f.matched_node_ids.length}개 (현재 그래프는 합성 예시)</p>` +
          f.matched_node_ids.map(nodeEvidence).join("");
      } else {
        html += `<p class="note">현재 지식그래프에는 이 소견 노드가 없어 보여줄 경로나 근거가 없습니다.</p>`;
      }
      html += `</div>`;
    }
    markerEvidenceEl.innerHTML = html;
  }


  // ------------------------------------------------------------ printable summary
  // One page with the marked lesions and what the graph and its cited
  // literature say about each. Built only when the user presses the button;
  // the photo goes in only if the user ticked the box. Printing (or saving
  // as PDF) happens in the user's own browser; nothing is sent or stored.
  function summaryPaths(nodeId) {
    return D.mechanism_paths.filter((x) => x.target === nodeId);
  }
  function summaryPmids(paths) {
    const out = new Map();
    paths.forEach((p) => p.edge_keys.forEach((k) => {
      const e = edgesByKey.get(k);
      if (e && e.has_source_ids) e.source_ids.pmid.forEach((x) => out.set(x, e));
    }));
    return out;
  }
  function summaryHtml(includePhoto) {
    const when = new Date();
    const stamp = `${when.getFullYear()}-${String(when.getMonth() + 1).padStart(2, "0")}-${String(when.getDate()).padStart(2, "0")} ` +
      `${String(when.getHours()).padStart(2, "0")}:${String(when.getMinutes()).padStart(2, "0")}`;
    let html = `<h1>옴 인과 지식그래프 열람기: 병변 표시 요약</h1>` +
      `<p class="print-disclaimer"><strong>연구용 시제품입니다. 임상 의사결정 도구가 아닙니다.</strong> ` +
      `병변 위치와 소견은 사용자가 직접 표시했고, 자동 판독은 하지 않았습니다. 아래 경로와 근거는 지식그래프와 인용 문헌이 말하는 내용이며 진단이나 치료 권고가 아닙니다. ` +
      `현재 그래프는 합성 예시 데이터입니다.</p>` +
      `<p class="small">만든 시각 ${esc(stamp)} · 저장소 커밋 ${esc(D.meta.repo_commit || "알 수 없음")} · 데이터 생성 ${esc(D.meta.built_at)}</p>`;
    if (includePhoto && photoUrl) {
      html += `<div class="print-photo"><div class="print-frame"><img src="${esc(photoUrl)}" alt="표시한 사진">` +
        `<svg viewBox="0 0 100 100" preserveAspectRatio="none">` +
        markers.filter((m) => m.points.length > 1).map((m) =>
          `<${m.closed ? "polygon" : "polyline"} points="${pointsAttr(m.points)}" class="stroke${m.closed ? " closed" : ""}"/>`).join("") +
        `</svg>` +
        markers.map((m) => { const at = markerAnchor(m); return `<span class="print-num" style="left:${at[0]}%;top:${at[1]}%">${m.n}</span>`; }).join("") +
        `</div></div>`;
    } else {
      html += `<p class="small">사진은 이 요약에 넣지 않았습니다.</p>`;
    }
    const refs = new Map();
    html += `<table class="print-table"><thead><tr><th>번호</th><th>표시</th><th>소견</th><th>부위</th><th>지식그래프 경로와 근거</th></tr></thead><tbody>`;
    markers.forEach((m) => {
      const f = findingRow(m.finding), st = siteRow(m.site);
      let ev = "";
      if (!f) {
        ev = "소견을 고르지 않았습니다.";
      } else if (!f.matched_node_ids.length) {
        ev = "현재 지식그래프에 이 소견 노드가 없어 보여줄 근거가 없습니다.";
      } else {
        ev = f.matched_node_ids.map((id) => {
          const paths = summaryPaths(id);
          const pm = summaryPmids(paths);
          pm.forEach((e, x) => refs.set(x, e));
          let t = `<div><strong>${esc(label(id))}</strong> (${esc(PROVENANCE_KO[nodesById.get(id).provenance] || "")})</div>`;
          t += paths.length ? `<ul>` + paths.map((p) =>
            `<li>${p.node_ids.map((n) => esc(label(n))).join(" → ")} · 점수 ${p.score.toFixed(3)}` +
            (p.contains_unsupported_edge ? " · <strong>근거 확인 안 된 간선 포함</strong>" : "") +
            (p.missing_evidence_edges ? ` · 근거 라벨 없는 간선 ${p.missing_evidence_edges}개` : "") + `</li>`).join("") + `</ul>`
            : `<div>이 노드로 이어지는 기전 경로가 없습니다.</div>`;
          t += pm.size ? `<div>출처: ${[...pm.keys()].map((x) => "PMID " + esc(x)).join(", ")}</div>`
            : (paths.length ? `<div>경로 간선에 PMID·DOI가 없습니다.</div>` : "");
          return t;
        }).join("");
      }
      html += `<tr><td>${m.n}</td><td>${esc(shapeText(m))}</td>` +
        `<td>${f ? esc(f.local_term) + (f.ontology_id ? `<br><span class="small">${esc(f.ontology_id)} ${esc(f.ontology_label || "")}</span>` : `<br><span class="small">표준 용어 없음</span>`) : "—"}</td>` +
        `<td>${st ? esc(st.local_term) + (st.ontology_id ? `<br><span class="small">${esc(st.ontology_id)} ${esc(st.ontology_label || "")}</span>` : "") : "—"}</td>` +
        `<td>${ev}</td></tr>`;
    });
    html += `</tbody></table>`;
    if (refs.size) {
      html += `<h2>출처 목록</h2><ul class="print-refs">` + [...refs.entries()].map(([x, e]) =>
        `<li>PMID ${esc(x)} — ${esc(label(e.source))} → ${esc(label(e.target))}` +
        (e.evidence_status ? ` (${esc(e.evidence_status_ko || e.evidence_status)})` : "") +
        ` · https://pubmed.ncbi.nlm.nih.gov/${esc(x)}/</li>`).join("") + `</ul>`;
    }
    html += `<p class="small">점수는 저장소의 메타패스 순위화(근거 라벨 강도 평균 × 방향 일관성)로, 검증 우선순위 초안일 뿐 인과 판정이 아닙니다.</p>`;
    return html;
  }
  function detailPrintHtml() {
    const copy = detailEl.cloneNode(true);
    copy.querySelectorAll(".detail-actions, button").forEach((b) => b.remove());
    return `<h1>옴 인과 지식그래프 열람기: 상세 화면</h1>` +
      `<p class="print-disclaimer"><strong>연구용 시제품입니다. 임상 의사결정 도구가 아닙니다.</strong> ` +
      `아래 내용은 지식그래프와 인용 문헌이 말하는 것이며 진단이나 치료 권고가 아닙니다. 현재 그래프는 합성 예시 데이터입니다.</p>` +
      `<p class="small">데이터셋 ${esc(curName)} · 저장소 커밋 ${esc(D.meta.repo_commit || "알 수 없음")} · 데이터 생성 ${esc(D.meta.built_at)}</p>` +
      copy.innerHTML;
  }
  detailEl.addEventListener("click", (ev) => {
    if (!ev.target.closest || !ev.target.closest(".detail-print")) return;
    printEl.innerHTML = detailPrintHtml();
    window.print();
  });
  if (printBtn) {
    printBtn.addEventListener("click", () => {
      if (!markers.length) return;
      printEl.innerHTML = summaryHtml(printPhoto.checked);
      window.print();
    });
  }
  window.addEventListener("afterprint", () => { printEl.innerHTML = ""; });

  // ------------------------------------------------------------ dataset switch
  const datasetSel = document.getElementById("dataset-select");
  const datasetNote = document.getElementById("dataset-note");
  function applyDataset(name) {
    if (!DATASETS[name]) return;
    curName = name;
    cur = DATASETS[name];
    curNodesById = new Map(cur.nodes.map((n) => [n.id, n]));
    curEdgesByKey = new Map(cur.edges.map((e) => [e.key, e]));
    if (datasetNote) datasetNote.textContent =
      `${cur.note} 노드 ${cur.nodes.length} · 간선 ${cur.edges.length}. 사진 표시와 온톨로지 표는 앵커 그래프 기준 그대로입니다.`;
    detailEl.innerHTML = `<p class="placeholder">왼쪽 목록이나 그림에서 노드를 고르세요.</p>`;
    renderList();
    drawGraph();
    renderEdgeTable();
  }
  // A link from the photo panel or the print summary names an anchored-graph
  // node; if the graph tab is showing another dataset, switch back first so
  // the link opens instead of reporting "not found".
  function switchToAnchored() {
    if (datasetSel) datasetSel.value = "anchored";
    applyDataset("anchored");
  }
  if (datasetSel) {
    if (!DATASETS.synthetic_csv) datasetSel.querySelector('option[value="synthetic_csv"]').disabled = true;
    datasetSel.addEventListener("change", () => applyDataset(datasetSel.value));
    applyDataset("anchored");
  }

  // ------------------------------------------------------------ start
  renderMarkers();
  if (!datasetSel) { renderList(); drawGraph(); renderEdgeTable(); }
  route();
})();
