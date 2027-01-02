// Optional browser-level check of the viewer, run in jsdom (no real browser).
// jsdom is not a repo dependency: install it in a scratch folder, then
//   python3 app/build_data.py
//   NODE_PATH=/path/to/scratch/node_modules node app/tests/dom_check.js
// Exits non-zero on the first failed check.
const { JSDOM } = require("jsdom");
const fs = require("fs");
const path = require("path");
const assert = require("assert");

const app = path.resolve(__dirname, "..");
const html = fs.readFileSync(path.join(app, "index.html"), "utf8");
const dom = new JSDOM(html, { runScripts: "outside-only", url: "http://localhost/index.html" });
const w = dom.window;
const errors = [];
w.addEventListener("error", (e) => errors.push(e.message));
w.eval(fs.readFileSync(path.join(app, "generated/kg.js"), "utf8"));
w.URL.createObjectURL = () => "blob:local-test";
w.URL.revokeObjectURL = () => {};
w.eval(fs.readFileSync(path.join(app, "app.js"), "utf8"));
const d = w.document;
const D = w.KG_DATA;
// The photo tab is the default screen.
assert.ok(d.getElementById("tab-photo").classList.contains("active"));

function go(hash) {
  w.location.hash = hash;
  w.dispatchEvent(new w.HashChangeEvent("hashchange"));
  return d.getElementById("detail").textContent.replace(/\s+/g, " ");
}

assert.match(d.querySelector(".disclaimer").textContent, /임상 의사결정 도구가 아닙니다/);
assert.strictEqual(d.querySelectorAll("svg .node").length, D.nodes.length);
assert.strictEqual(d.querySelectorAll("svg .edge").length, D.edges.length);
assert.strictEqual(d.querySelectorAll("svg .edge.unsupported").length,
  D.edges.filter((e) => e.flagged_unsupported).length);

const papule = go("node=PHENO_PAPULE");
assert.match(papule, /이 노드로 이어지는 기전 경로/);
assert.match(papule, /문헌 점검에서 근거 확인 안 된 간선 포함/);
assert.match(papule, /인과 판정이 아닙니다/);

const edge = go("edge=" + encodeURIComponent("MITE_COMPLEMENT_INHIBITOR|modulates|TH17"));
assert.match(edge, /근거 확인 안 됨/);
if (!D.edges.find((e) => e.key === "MITE_COMPLEMENT_INHIBITOR|modulates|TH17").has_source_ids) {
  assert.match(edge, /PMID·DOI가 붙어 있지 않습니다/);
}

assert.ok(d.querySelector('#detail a[href="https://pubmed.ncbi.nlm.nih.gov/24854034/"]'));

const assoc = go("edge=" + encodeURIComponent("local:scabies|associated_with|optimuskg:DIS:MONDO_0004389"));
assert.match(assoc, /기전\(인과\) 주장이 아닙니다/);

// Every PMID stored on an edge must show up as a PubMed link on that edge.
for (const e of D.edges.filter((x) => x.has_source_ids)) {
  go("edge=" + encodeURIComponent(e.key));
  for (const pmid of e.source_ids.pmid) {
    assert.ok(d.querySelector(`#detail a[href="https://pubmed.ncbi.nlm.nih.gov/${pmid}/"]`), `PMID ${pmid} not shown on ${e.key}`);
  }
}
// Node note: local:scabies shows manuscript §4.1 verbatim.
assert.match(go("node=" + encodeURIComponent("local:scabies")), /왜 OptimusKG 노드가 아니라 지역 노드인가.*4\.1/);
// A link to an anchored node opens even while the graph tab shows the CSV dataset.
const dsel = d.getElementById("dataset-select");
if (dsel && D.synthetic_csv) {
  dsel.value = "synthetic_csv"; dsel.dispatchEvent(new w.Event("change"));
  assert.doesNotMatch(go("node=PHENO_PAPULE"), /찾지 못했습니다/);
  assert.strictEqual(dsel.value, "anchored");
  dsel.value = "synthetic_csv"; dsel.dispatchEvent(new w.Event("change"));
  assert.doesNotMatch(go("edge=" + encodeURIComponent("TH17|causes|PHENO_PAPULE")), /찾지 못했습니다/);
  assert.strictEqual(dsel.value, "anchored");
}
assert.match(go("node=does-not-exist"), /찾지 못했습니다/);

const search = d.getElementById("search");
search.value = "MONDO:0004525";
search.dispatchEvent(new w.Event("input"));
assert.match(d.getElementById("node-list").textContent, /Scabies/);

assert.strictEqual(d.querySelectorAll("#edge-table tbody tr").length, D.edges.length);
assert.strictEqual(d.querySelectorAll("#ontology-table tbody tr").length, D.ontology_mappings.length);
// Photo marking: open a photo, place a marker, pick finding and site.
d.querySelector('.tabs button[data-tab="photo"]').click();
assert.ok(d.getElementById("tab-photo").classList.contains("active"));
const input = d.getElementById("photo-input");
const file = new w.File(["x"], "lesion.png", { type: "image/png" });
Object.defineProperty(input, "files", { value: [file], configurable: true });
input.dispatchEvent(new w.Event("change"));
assert.strictEqual(d.getElementById("photo-frame").hidden, false);
const draw = d.getElementById("photo-draw");
draw.getBoundingClientRect = () => ({ left: 0, top: 0, width: 200, height: 100 });
function ptr(type, x, y) { draw.dispatchEvent(new w.MouseEvent(type, { clientX: x, clientY: y, bubbles: true })); }
// Short press -> point marker at (25%, 25%).
ptr("pointerdown", 50, 25); ptr("pointerup", 50, 25);
assert.strictEqual(d.querySelectorAll("#photo-frame .marker").length, 1);
assert.match(d.getElementById("marker-editor").textContent, /점, 사진 안 위치 가로 25% · 세로 25%/);
// Drag around a lesion and come back near the start -> closed curve.
ptr("pointerdown", 100, 40);
[[120, 45], [130, 60], [120, 75], [100, 80], [85, 65], [90, 48]].forEach(([x, y]) => ptr("pointermove", x, y));
ptr("pointerup", 99, 41);
assert.strictEqual(d.querySelectorAll("#photo-frame .marker").length, 2);
assert.strictEqual(d.querySelectorAll("#photo-draw polygon.stroke.closed").length, 1);
assert.match(d.getElementById("marker-editor").textContent, /닫힌 곡선, 가로 4\d–65% · 세로 40–80%/);
// Open curve (a burrow line).
ptr("pointerdown", 20, 90); ptr("pointermove", 40, 88); ptr("pointermove", 60, 92); ptr("pointerup", 80, 90);
assert.strictEqual(d.querySelectorAll("#photo-draw polyline.stroke").length, 1);
assert.match(d.getElementById("marker-editor").textContent, /열린 곡선/);
// Select the closed curve again from the list and annotate it.
d.querySelector('#marker-list a[data-n="2"]').click();
const fsel = d.getElementById("m-finding");
fsel.value = "papule"; fsel.dispatchEvent(new w.Event("change"));
const ssel = d.getElementById("m-site");
ssel.value = "interdigital space"; ssel.dispatchEvent(new w.Event("change"));
const ev = d.getElementById("marker-evidence").textContent.replace(/\s+/g, " ");
assert.match(ev, /HP:0200034/);
assert.match(ev, /UBERON:0036252/);
assert.match(ev, /이 소견으로 이어지는 기전 경로/);
// Comparison table: appears with 2+ markers, grouped by finding.
const cmp = d.getElementById("marker-compare");
const cmpText = cmp.textContent.replace(/\s+/g, " ");
assert.match(cmpText, /표시 비교/);
assert.strictEqual(cmp.querySelectorAll("tbody tr").length, 2);
const cells = (tr) => [...tr.querySelectorAll("td")].map((td) => td.textContent.trim());
const cmpRows = [...cmp.querySelectorAll("tbody tr")].map(cells);
assert.deepStrictEqual(cmpRows[0].slice(0, 2), ["소견 미선택", "1, 3"]);
assert.deepStrictEqual(cmpRows[1].slice(0, 3), ["papule", "2", "interdigital space"]);
assert.match(cmpText, /인과 판정이 아닙니다/);
for (const e of D.edges.filter((x) => x.has_source_ids && x.target === "PHENO_PAPULE")) {
  for (const pmid of e.source_ids.pmid) assert.ok(cmp.querySelector(`a[href="https://pubmed.ncbi.nlm.nih.gov/${pmid}/"]`));
}

// Printable summary: built only on the button, photo only when ticked.
let printed = 0;
w.print = () => { printed += 1; };
const pbtn = d.getElementById("print-summary-btn");
assert.strictEqual(pbtn.disabled, false);
assert.strictEqual(d.getElementById("print-summary").innerHTML, "");
pbtn.click();
assert.strictEqual(printed, 1);
const ps = d.getElementById("print-summary");
const pst = ps.textContent.replace(/\s+/g, " ");
assert.match(pst, /임상 의사결정 도구가 아닙니다/);
assert.match(pst, /자동 판독은 하지 않았습니다/);
assert.match(pst, /HP:0200034/);
assert.match(pst, /UBERON:0036252/);
assert.match(pst, /사진은 이 요약에 넣지 않았습니다/);
assert.strictEqual(ps.querySelectorAll("img").length, 0);
for (const e of D.edges.filter((x) => x.has_source_ids && x.target === "PHENO_PAPULE")) {
  for (const pmid of e.source_ids.pmid) assert.match(pst, new RegExp("PMID " + pmid));
}
if (D.edges.some((e) => e.flagged_unsupported)) assert.match(pst, /근거 확인 안 된 간선 포함/);
d.getElementById("print-include-photo").checked = true;
pbtn.click();
assert.strictEqual(ps.querySelectorAll("img").length, 1);
assert.strictEqual(ps.querySelector("img").getAttribute("src"), "blob:local-test");
assert.ok(ps.querySelectorAll(".print-num").length >= 1);
w.dispatchEvent(new w.Event("afterprint"));
assert.strictEqual(ps.innerHTML, "");
d.getElementById("print-include-photo").checked = false;

const fsel2 = d.getElementById("m-finding");
fsel2.value = "nodule"; fsel2.dispatchEvent(new w.Event("change"));
assert.match(d.getElementById("marker-evidence").textContent, /이 소견 노드가 없어/);
assert.ok([...d.querySelectorAll("#marker-compare tbody tr")].some((tr) => /^nodule/.test(tr.textContent.trim()) && /그래프에 노드 없음/.test(tr.textContent)));
d.getElementById("m-delete").click();
assert.strictEqual(d.querySelectorAll("#photo-frame .marker").length, 2);
assert.strictEqual(d.querySelectorAll("#photo-draw polygon").length, 0);
d.getElementById("photo-clear").click();
assert.strictEqual(d.querySelectorAll("#photo-frame .marker").length, 0);

// Detail print: the node detail prints with the disclaimer, without buttons.
go("node=PHENO_PAPULE");
const dp = d.querySelector("#detail .detail-print");
assert.ok(dp, "detail print button");
const before = printed;
dp.click();
assert.strictEqual(printed, before + 1);
const dps = d.getElementById("print-summary");
assert.match(dps.textContent, /임상 의사결정 도구가 아닙니다/);
assert.match(dps.textContent, /Papule/);
assert.strictEqual(dps.querySelectorAll("button").length, 0);
w.dispatchEvent(new w.Event("afterprint"));
assert.strictEqual(dps.innerHTML, "");
go("edge=" + encodeURIComponent("TH17|causes|PHENO_PAPULE"));
assert.ok(d.querySelector("#detail .detail-print"), "edge detail print button");

assert.deepStrictEqual(errors, []);
console.log("dom_check: all checks passed");
