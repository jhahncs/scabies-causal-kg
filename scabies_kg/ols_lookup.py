"""OLS (EBI Ontology Lookup Service) lookup for candidate mappings (Day 11).

Day 9 left 11 of 16 mapping rows as ``candidate`` because their ids had
not been checked against a source. This module queries the public OLS4
search API (https://www.ebi.ac.uk/ols4/api/search, no key, stdlib only)
for each candidate term and classifies what comes back:

- ``exact_label``: a term in the home ontology whose label equals the
  local term (case-insensitive). Only this class may be promoted to
  ``verified`` in the mapping table.
- ``exact_synonym``: label differs but a synonym equals the local term.
  Reported for a human decision; never auto-promoted, because a synonym
  match does not fix the mapping relation (exact/broad/narrow).
- ``no_exact_match``: search returned neighbours only, or nothing.
  The row stays ``candidate``; we do not invent an id.

OLS ``exact=true`` is exact *token* matching, not exact label matching,
so lexical equality is always re-checked locally here. Imported copies
of a term in other ontologies are ignored via ``is_defining_ontology``
and the CURIE prefix.

Lookup is bookkeeping about term meaning; it adds no causal edges and
does not turn an observation into an inference.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any, Callable

from .ontology_mapping import OntologyMapping

OLS_SEARCH_URL = "https://www.ebi.ac.uk/ols4/api/search"

# CURIE prefix -> OLS ontology id.
OLS_ONTOLOGY_IDS = {"HP": "hp", "UBERON": "uberon", "MONDO": "mondo"}

Fetcher = Callable[[str], dict[str, Any]]


def _fetch_json(url: str) -> dict[str, Any]:
    request = urllib.request.Request(
        url, headers={"Accept": "application/json",
                      "User-Agent": "scabies-causal-kg/0.1 (research)"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def search_url(local_term: str, ontology: str, rows: int = 20) -> str:
    params = {
        "q": local_term,
        "ontology": OLS_ONTOLOGY_IDS[ontology],
        "queryFields": "label,synonym",
        "exact": "true",
        "obsoletes": "false",
        "rows": str(rows),
        "fieldList": "iri,obo_id,label,synonym,ontology_name,"
                     "is_defining_ontology,type,short_form",
    }
    return OLS_SEARCH_URL + "?" + urllib.parse.urlencode(params)


@dataclass(frozen=True)
class LookupResult:
    local_term: str
    ontology: str
    classification: str  # exact_label | exact_synonym | no_exact_match
    ontology_id: str = ""
    ontology_label: str = ""
    matched_synonym: str = ""
    neighbours: tuple[str, ...] = field(default_factory=tuple)

    @property
    def promotable(self) -> bool:
        """Only an exact label match in the home ontology may verify."""
        return self.classification == "exact_label"


def classify_docs(mapping: OntologyMapping,
                  docs: list[dict[str, Any]]) -> LookupResult:
    """Classify OLS search docs for one mapping row (pure, testable)."""
    term = mapping.local_term.strip().lower()
    home = [d for d in docs
            if d.get("is_defining_ontology")
            and str(d.get("obo_id", "")).split(":")[0] == mapping.ontology]
    for doc in home:
        if str(doc.get("label", "")).strip().lower() == term:
            return LookupResult(
                local_term=mapping.local_term, ontology=mapping.ontology,
                classification="exact_label",
                ontology_id=str(doc["obo_id"]),
                ontology_label=str(doc["label"]),
            )
    for doc in home:
        for synonym in doc.get("synonym") or []:
            if str(synonym).strip().lower() == term:
                return LookupResult(
                    local_term=mapping.local_term, ontology=mapping.ontology,
                    classification="exact_synonym",
                    ontology_id=str(doc.get("obo_id", "")),
                    ontology_label=str(doc.get("label", "")),
                    matched_synonym=str(synonym),
                )
    neighbours = tuple(
        f"{d.get('obo_id', '?')} {d.get('label', '')}".strip()
        for d in docs[:5]
    )
    return LookupResult(
        local_term=mapping.local_term, ontology=mapping.ontology,
        classification="no_exact_match", neighbours=neighbours,
    )


def lookup_candidates(
    mappings: list[OntologyMapping], fetcher: Fetcher = _fetch_json
) -> list[LookupResult]:
    """Query OLS for every non-verified row; verified rows are skipped."""
    results: list[LookupResult] = []
    for mapping in mappings:
        if mapping.status == "verified":
            continue
        payload = fetcher(search_url(mapping.local_term, mapping.ontology))
        docs = payload.get("response", {}).get("docs", [])
        results.append(classify_docs(mapping, docs))
    return results


def summarize_lookup(results: list[LookupResult]) -> dict[str, Any]:
    by_class: dict[str, int] = {}
    for r in results:
        by_class[r.classification] = by_class.get(r.classification, 0) + 1
    return {
        "queried": len(results),
        "by_classification": by_class,
        "promotable": [f"{r.local_term} -> {r.ontology_id} {r.ontology_label}"
                       for r in results if r.promotable],
        "needs_human_decision": [
            f"{r.local_term} ~ synonym of {r.ontology_id} {r.ontology_label}"
            for r in results if r.classification == "exact_synonym"
        ],
        "still_unresolved": [r.local_term for r in results
                             if r.classification == "no_exact_match"],
    }


# --- Day 13: manual review of the remaining candidates -------------------
# Day 11 exact-token search on the local term found nothing for these rows,
# because the home ontology names the concept differently (HPO prefixes
# skin lesions with "Skin ...", MONDO calls crusted scabies "Norwegian
# scabies"). Each entry below is a human-reviewed variant term: the OLS
# label must match the variant exactly AND the term definition was read
# on 2026-12-23 before the row was promoted in the mapping table.
# Relation is local term -> ontology term (narrow = ontology term is the
# more specific one, broad = ontology term covers more).
REVIEWED_VARIANTS: dict[str, tuple[str, str, str]] = {
    "nodule": ("Skin nodule", "narrow",
               "HPO definition: palpable solid lesion deeper/larger than a papule"),
    "vesicle": ("Skin vesicle", "narrow",
                "HPO definition: fluid-containing epidermal elevation <10mm"),
    "crust": ("Crusted skin lesions", "broad",
              "HPO definition: lesions covered by hardened dried exudate/blood/serum; "
              "ontology term covers the lesion, not the crust alone"),
    "burrow track": ("Serpiginous burrow", "narrow",
                     "HPO definition: wavy burrow path, characteristic of scabies"),
    "crusted scabies": ("Norwegian scabies", "narrow",
                        "MONDO definition: severe scabies form with hyperkeratotic "
                        "crusted lesions; label differs, definition matches"),
}

# Reviewed and explicitly NOT promoted (Day 13):
# - ordinary scabies: MONDO has no ordinary/classical subclass of
#   MONDO:0004525; keep local form label on the scabies node.
# - excoriation: no HPO lesion term; nearest hit HP:0012166 Skin-picking
#   is a behaviour, not the lesion, so it must not be used.
# - back -> UBERON:0001137 dorsum: synonym-only, Ahn decision pending.


def lookup_reviewed_variants(
    mappings: list[OntologyMapping], fetcher: Fetcher = _fetch_json
) -> list[LookupResult]:
    """Re-check each reviewed variant term in OLS (exact label on variant).

    Returns one result per REVIEWED_VARIANTS entry present in the table,
    with ``local_term`` kept as the local term so results line up with
    mapping rows. A variant that no longer exact-matches comes back as
    ``no_exact_match`` and must not stay verified.
    """
    from dataclasses import replace

    by_term = {m.local_term: m for m in mappings}
    results: list[LookupResult] = []
    for local_term, (variant, _relation, _why) in REVIEWED_VARIANTS.items():
        mapping = by_term.get(local_term)
        if mapping is None:
            continue
        payload = fetcher(search_url(variant, mapping.ontology))
        docs = payload.get("response", {}).get("docs", [])
        result = classify_docs(replace(mapping, local_term=variant), docs)
        results.append(replace(result, local_term=local_term))
    return results
