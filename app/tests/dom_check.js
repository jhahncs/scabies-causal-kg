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
w.eval(fs.readFileSync(path.join(app, "app.js"), "utf8"));
const d = w.document;
const D = w.KG_DATA;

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
assert.match(go("node=does-not-exist"), /찾지 못했습니다/);

const search = d.getElementById("search");
search.value = "MONDO:0004525";
search.dispatchEvent(new w.Event("input"));
assert.match(d.getElementById("node-list").textContent, /Scabies/);

assert.strictEqual(d.querySelectorAll("#edge-table tbody tr").length, D.edges.length);
assert.strictEqual(d.querySelectorAll("#ontology-table tbody tr").length, D.ontology_mappings.length);
assert.deepStrictEqual(errors, []);
console.log("dom_check: all checks passed");
