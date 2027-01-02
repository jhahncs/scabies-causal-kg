"""Entry point.

Run the synthetic sample:
    python3 main.py

Extract a scabies subgraph from OptimusKG (requires: pip install optimuskg):
    python3 main.py --optimuskg --keyword scabies

Check PanDerm checkpoint/license readiness (plain Python, no torch):
    python3 main.py --panderm-status [--variant base] [--checkpoint PATH]

Merge the synthetic episode with the local scabies node anchored to
OptimusKG (Day 6, plain Python):
    python3 main.py --anchored

Load hospital-metadata CSV tables (Day 7, synthetic example; observation
layer only, identifiers/absolute dates rejected):
    python3 main.py --csv-dir examples/synthetic_csv

Show the HPO/UBERON/MONDO ontology mapping table (Day 9; only verified
rows are applied to the anchored sample graph):
    python3 main.py --ontology-map

Rank metapath explanations for candidate causal pairs (Day 10; mechanism
edges only, score is a draft ranking, not a causal verdict):
    python3 main.py --metapath

Look up candidate ontology ids in EBI OLS (Day 11; network, stdlib only;
only exact label matches in the home ontology may be promoted):
    python3 main.py --ols-lookup

Re-check the Day 13 manually reviewed variant terms in EBI OLS (network;
each variant must still exact-match its ontology label):
    python3 main.py --ols-review

Soft edge-type node-type constraint check (Day 14; warnings only,
associated_with unconstrained):
    python3 main.py --validate-types

PanDerm Large inference (Day 12; GPU machine with torch, checkpoint and
upstream clone outside this repo; preflight names each missing piece):
    python3 main.py --panderm-preflight --checkpoint PATH --upstream-repo PATH
    python3 main.py --panderm-encode IMAGE --checkpoint PATH \
        --upstream-repo PATH --embedding-out output/embeddings/IMAGE.json
"""

import argparse
import json
from pathlib import Path

from scabies_kg import (
    build_anchored_sample_graph,
    build_sample_graph,
    inspect_keyword_subgraph,
)
from scabies_kg.anchors import SCABIES_NODE_ID, anchor_node_id
from scabies_kg.csv_input import CsvValidationError, load_csv_dir
from scabies_kg.metapath import (
    compare_paths_to,
    rank_candidate_paths,
    summarize_metapaths,
)
from scabies_kg.ols_lookup import (
    REVIEWED_VARIANTS,
    lookup_candidates,
    lookup_reviewed_variants,
    summarize_lookup,
)
from scabies_kg.schema import Edge, EdgeType, Node, NodeType
from scabies_kg.ontology_mapping import (
    OntologyMappingError,
    apply_mappings,
    load_ontology_mappings,
    summarize_mappings,
)
from scabies_kg.graph import KnowledgeGraph
from scabies_kg.panderm import (
    PanDermConfig,
    PanDermEncoder,
    checkpoint_status,
    inference_preflight,
)


def run_sample() -> None:
    kg = build_sample_graph()
    print(f"Sample graph: {kg.summary()}")

    warnings = kg.validate_causal_direction()
    if warnings:
        print("\nCausal-direction warnings:")
        for warning in warnings:
            print(f"  - {warning}")
    else:
        print("\nCausal-direction check: OK (no warnings)")

    print("\nPaths from mite protease to visual phenotype:")
    for path in kg.find_paths("MITE_PROTEASE", "PHENO_PAPULE"):
        print(f"  {kg.describe_path(path)}")

    print("\nMechanism-only paths (causal edges only) to visual phenotype:")
    for start in ("MITE_PROTEASE", "MITE_COMPLEMENT_INHIBITOR"):
        for path in kg.find_causal_paths(start, "PHENO_PAPULE"):
            print(f"  {kg.describe_path(path)}")

    print(
        "\nEvidence/observation paths from burrow track to clinical form / "
        "course stage (mixes indicates and consistent_with; not a causal chain):"
    )
    for goal in ("FORM_ORDINARY", "STAGE_ACTIVE"):
        for path in kg.find_paths("B001", goal):
            print(f"  {kg.describe_path(path)}")

    output = kg.to_json(Path(__file__).parent / "output" / "sample_graph.json")
    print(f"\nExported: {output}")


def run_optimuskg(keywords: list[str]) -> None:
    kg, summary = inspect_keyword_subgraph(keywords)
    print(f"OptimusKG subgraph for {keywords}: {kg.summary()}")
    print("Seed nodes (name match):")
    for seed in summary["seed_nodes"]:
        print(f"  {seed['id']} ({seed['label']}) {seed['name']}")
    print("Property mentions that are not seeds:")
    for mention in summary["property_mentions_not_seed"]:
        print(f"  {mention['id']} ({mention['label']}) {mention['name']}")
    for edge in kg.edges[:50]:
        source = kg.nodes[edge.source]
        target = kg.nodes[edge.target]
        relation = edge.properties.get("optimuskg_relation", "")
        direction = (
            "undirected"
            if edge.properties.get("optimuskg_undirected")
            else "directed"
        )
        print(f"  {source.label} ({source.type.value}) -[{relation} {direction}]- {target.label} ({target.type.value})")
    extraction = summary["subgraph"].get("extraction", {})
    if extraction:
        print(
            "Extraction: "
            f"kept {extraction.get('kept_edges', 0)} "
            f"(directed {extraction.get('kept_directed', 0)}, "
            f"undirected {extraction.get('kept_undirected', 0)}), "
            f"deduped {extraction.get('deduped_rows', 0)}, "
            f"dropped unmapped-label "
            f"{extraction.get('dropped_unmapped_label', 0)} "
            f"{extraction.get('dropped_unmapped_by_label', {})}, "
            f"dropped missing-node "
            f"{extraction.get('dropped_missing_node', 0)}"
        )
    output_dir = Path(__file__).parent / "output"
    output = kg.to_json(output_dir / "optimuskg_subgraph.json")
    summary_path = output_dir / "optimuskg_summary.json"
    summary_path.write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nExported: {output}")
    print(f"Summary: {summary_path}")


def run_panderm_status(variant: str, checkpoint: str | None, upstream: str | None) -> None:
    status = checkpoint_status(
        PanDermConfig(
            variant=variant,
            checkpoint_path=checkpoint,
            upstream_repo_path=upstream,
        )
    )
    print(json.dumps(status, ensure_ascii=False, indent=2))


def run_panderm_preflight(variant, checkpoint, upstream, device) -> None:
    report = inference_preflight(PanDermConfig(
        variant=variant, checkpoint_path=checkpoint,
        upstream_repo_path=upstream, device=device))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if report["ready_for_inference"]:
        print("Ready: run --panderm-encode on a synthetic/public image first.")
    else:
        print("Not ready for inference; blockers:")
        for blocker in report["blockers"]:
            print(f"  - {blocker}")


def run_panderm_encode(image, variant, checkpoint, upstream, device, embedding_out) -> None:
    config = PanDermConfig(variant=variant, checkpoint_path=checkpoint,
                           upstream_repo_path=upstream, device=device)
    report = inference_preflight(config)
    if not report["ready_for_inference"]:
        print("PanDerm inference not ready; blockers:")
        for blocker in report["blockers"]:
            print(f"  - {blocker}")
        raise SystemExit(2)
    record, _vector = PanDermEncoder(config).encode_with_vector(
        image, embedding_out=embedding_out)
    print(json.dumps({
        "image_id": record.image_id, "model_name": record.model_name,
        "dimension": record.dimension, "l2_norm": record.l2_norm,
        "pooling": record.pooling, "storage_path": record.storage_path,
    }, ensure_ascii=False, indent=2))
    print("Raw vector stays outside the KG; attach only this metadata.")


def run_anchored() -> None:
    kg, summary = build_anchored_sample_graph()
    print(f"Anchored sample graph: {kg.summary()}")
    print(f"Local scabies node: {SCABIES_NODE_ID} "
          f"({kg.nodes[SCABIES_NODE_ID].type.value}, not in OptimusKG, Day 4; "
          "Disease vs ClinicalForm separated Day 17)")
    print("Anchor edges (associations / treated_by, not causal claims):")
    for edge in kg.edges:
        if edge.source == SCABIES_NODE_ID or edge.target == SCABIES_NODE_ID:
            relation = edge.properties.get("relation", edge.type.value)
            print(
                f"  {kg.nodes[edge.source].label} "
                f"({kg.nodes[edge.source].type.value}) -{relation}-> "
                f"{kg.nodes[edge.target].label} "
                f"({kg.nodes[edge.target].type.value})"
            )

    warnings = kg.validate_causal_direction()
    print(
        "\nCausal-direction check: "
        + ("OK (no warnings)" if not warnings else f"{len(warnings)} warnings")
    )
    for warning in warnings:
        print(f"  - {warning}")

    permethrin = anchor_node_id("DRG", "CHEMBL1525")
    print("\nAssociation path from burrow track to permethrin (not causal):")
    for path in kg.find_paths("B001", permethrin):
        print(f"  {kg.describe_path(path)}")
    print(
        "Mechanism-only paths from scabies node to permethrin: "
        f"{len(kg.find_causal_paths(SCABIES_NODE_ID, permethrin))} "
        "(anchor edges are excluded, as intended)"
    )

    output = kg.to_json(Path(__file__).parent / "output" / "anchored_graph.json")
    print(f"\nExported: {output}")
    print(f"Merge summary: {json.dumps(summary, ensure_ascii=False)}")


def run_csv(csv_dir: str) -> None:
    try:
        kg, summary = load_csv_dir(csv_dir)
    except CsvValidationError as exc:
        print(f"CSV validation failed ({len(exc.errors)} problems):")
        for error in exc.errors:
            print(f"  - {error}")
        raise SystemExit(1) from exc
    print(f"CSV graph from {csv_dir}: {kg.summary()}")
    print(f"Rows: {json.dumps(summary['rows'], ensure_ascii=False)}")
    print("Observation layer only: no causal/indicates edges inferred.")
    print("Burrow geometry (Day 8, measured from polyline_xy; "
          "recorded length kept separate):")
    for entry in summary["burrow_geometry"]:
        tort = entry["tortuosity"]
        ratio = entry["ratio"]
        print(
            f"  {entry['burrow_id']}: length={entry['length_px']:.1f}px "
            f"chord={entry['chord_px']:.1f}px "
            f"tortuosity={tort:.3f}" if tort is not None else
            f"  {entry['burrow_id']}: length={entry['length_px']:.1f}px "
            f"chord={entry['chord_px']:.1f}px tortuosity=n/a (closed)",
            end="",
        )
        if ratio is not None:
            flag = "ok" if entry["within_tolerance"] else "MISMATCH >10%"
            print(f" recorded={entry['recorded_length_px']:.1f}px "
                  f"ratio={ratio:.3f} ({flag})")
        else:
            print(" recorded=n/a")
    warnings = kg.validate_causal_direction()
    print(
        "Causal-direction check: "
        + ("OK (no warnings)" if not warnings else f"{len(warnings)} warnings")
    )
    output = kg.to_json(Path(__file__).parent / "output" / "csv_graph.json")
    print(f"Exported: {output}")

def run_ontology_map(path: str | None) -> None:
    try:
        mappings = load_ontology_mappings(path) if path else load_ontology_mappings()
    except OntologyMappingError as exc:
        print(f"Ontology mapping validation failed ({len(exc.errors)} problems):")
        for error in exc.errors:
            print(f"  - {error}")
        raise SystemExit(1) from exc
    summary = summarize_mappings(mappings)
    print(f"Ontology mappings: {json.dumps(summary, ensure_ascii=False)}")
    for m in mappings:
        oid = m.ontology_id or "(no id yet)"
        print(f"  [{m.status}] {m.local_term} ({m.node_type}) "
              f"-{m.mapping_relation}-> {oid} {m.ontology_label}".rstrip())
    kg, _ = build_anchored_sample_graph()
    result = apply_mappings(kg, mappings)
    print(f"Applied to anchored sample graph (verified only): {result['applied']}")
    print("Candidate/unmapped rows are listed for lookup, never applied.")


def run_metapath() -> None:
    kg = build_sample_graph()
    print("Metapath ranking on the synthetic graph (Day 10).")
    print("Score = mean edge evidence x direction consistency; "
          "a ranking draft, not a causal verdict.")
    pairs = [
        ("MITE_PROTEASE", "PHENO_PAPULE"),
        ("MITE_COMPLEMENT_INHIBITOR", "PHENO_PAPULE"),
        ("MITE_ARGININE_KINASE", "PHENO_PAPULE"),
        ("IL17A", "PHENO_PAPULE"),
        ("B001", "PHENO_PAPULE"),
    ]
    for source, target in pairs:
        ranked = rank_candidate_paths(kg, source, target)
        print(f"\n{source} -> {target}: {len(ranked)} mechanism path(s)")
        for entry in ranked:
            labels = " -> ".join(kg.nodes[n].label for n in entry.node_ids)
            print(f"  score={entry.score:.3f} "
                  f"(evidence={entry.mean_evidence:.2f}, "
                  f"direction={entry.direction_consistency:.2f}, "
                  f"missing_evidence={entry.missing_evidence_edges}) {labels}")
            print(f"    metapath: {entry.metapath.describe()}")
        for row in summarize_metapaths(ranked):
            print(f"  summary: {row}")
    print("\nB001 has no mechanism path: indicates/consistent_with are "
          "evidence, not causal steps.")


def run_compare_paths() -> None:
    kg = build_sample_graph()
    sources = [
        "MITE_PROTEASE",
        "MITE_COMPLEMENT_INHIBITOR",
        "MITE_ARGININE_KINASE",
        "IL17A",
        "B001",
    ]
    rows = compare_paths_to(kg, "PHENO_PAPULE", sources)
    print("Path comparison to PHENO_PAPULE (Day 23, app/PLAN.md item 3, "
          "data side).")
    print("Same finding, every mechanism path ranked together; evidence "
          "labels and source presence are shown per edge, absent stays absent.")
    for row in rows:
        labels = " -> ".join(kg.nodes[n].label for n in row["node_ids"])
        print(f"\n#{row['rank']} score={row['score']:.3f} "
              f"length={row['length']} "
              f"edges_with_source={row['edges_with_source']}/{row['length']} "
              f"unverified={row['unverified_edges']} "
              f"missing_evidence={row['missing_evidence_edges']}")
        print(f"  {labels}")
        for edge in row["edges"]:
            source = edge["source_pmid"] or edge["source_doi"] or "no source"
            print(f"    {edge['source']} -{edge['type']}-> {edge['target']}: "
                  f"evidence={edge['evidence_type'] or 'unrecorded'}"
                  f" status={edge['evidence_status'] or '-'} [{source}]")
    print("\nB001 contributes no row: observation edges are not mechanism "
          "steps. Scores rank what to test first, not causal verdicts.")


def run_ols_lookup() -> None:
    mappings = load_ontology_mappings()
    results = lookup_candidates(mappings)
    for r in results:
        detail = f"{r.ontology_id} {r.ontology_label}".strip()
        print(f"  [{r.classification}] {r.local_term} ({r.ontology})"
              + (f" -> {detail}" if detail else ""))
        for neighbour in r.neighbours:
            print(f"      neighbour: {neighbour}")
    print(json.dumps(summarize_lookup(results), ensure_ascii=False, indent=2))
    print("Exact-label matches may be promoted to verified in the CSV;")
    print("synonym matches and neighbours stay candidate pending review.")


def run_ols_review() -> None:
    mappings = load_ontology_mappings()
    by_term = {m.local_term: m for m in mappings}
    for r in lookup_reviewed_variants(mappings):
        variant, relation, why = REVIEWED_VARIANTS[r.local_term]
        row = by_term[r.local_term]
        agree = (r.classification == "exact_label"
                 and r.ontology_id == row.ontology_id)
        print(f"  [{'OK' if agree else 'MISMATCH'}] {r.local_term} "
              f"-{relation}-> {r.ontology_id} {r.ontology_label} "
              f"(variant {variant!r}, table status {row.status})")
        print(f"      {why}")
    print("Remaining candidates stay unpromoted: ordinary scabies (no MONDO "
          "subclass), excoriation (no HPO lesion term). back verified "
          "2026-12-23 by Ahn decision (exact synonym of dorsum).")


def run_validate_types() -> None:
    print("Edge-type node-type soft check (Day 14, Claude backlog #5).")
    print("Warnings only: add_edge never rejects. associated_with is")
    print("unconstrained (OptimusKG associations span all mapped types).")
    anchored, _ = build_anchored_sample_graph()
    csv_graph, _ = load_csv_dir(
        Path(__file__).parent / "examples" / "synthetic_csv")
    for name, kg in (("sample", build_sample_graph()),
                     ("anchored", anchored),
                     ("synthetic CSV", csv_graph)):
        warnings = kg.validate_edge_types()
        print(f"  {name}: {kg.summary()}, "
              f"{len(warnings)} type warning(s)")
        for warning in warnings:
            print(f"    - {warning}")
    bad = KnowledgeGraph()
    bad.add_node(Node("BARRIER", NodeType.SKIN_BARRIER, "Skin barrier"))
    bad.add_node(Node("MITE", NodeType.MITE_FACTOR, "Mite protease"))
    bad.add_edge(Edge("BARRIER", "MITE", EdgeType.DISRUPTS))
    print("Deliberately reversed disrupts edge (demonstration):")
    for warning in bad.validate_edge_types():
        print(f"  - {warning}")


def run_validate_time() -> None:
    print("Time-axis soft check (Day 18, Claude backlog #4).")
    print("Node phase = when a response occurs; edge time_phase = when")
    print("an effect acts. Early effect -> late response is a lag, not")
    print("an inconsistency (sample: complement inhibitor early -> Th17 late).")
    anchored, _ = build_anchored_sample_graph()
    csv_graph, _ = load_csv_dir(
        Path(__file__).parent / "examples" / "synthetic_csv")
    for name, kg in (("sample", build_sample_graph()),
                     ("anchored", anchored),
                     ("synthetic CSV", csv_graph)):
        warnings = kg.validate_time_phases()
        print(f"  {name}: {kg.summary()}, "
              f"{len(warnings)} time warning(s)")
        for warning in warnings:
            print(f"    - {warning}")
    bad = KnowledgeGraph()
    bad.add_node(Node("MITE", NodeType.MITE_FACTOR, "Mite factor",
                      {"phase": "late"}))
    bad.add_node(Node("INNATE", NodeType.IMMUNE_RESPONSE, "Innate response",
                      {"phase": "early"}))
    bad.add_edge(Edge("MITE", "INNATE", EdgeType.MODULATES,
                      {"time_phase": "late"}))
    bad.add_edge(Edge("MITE", "INNATE", EdgeType.ASSOCIATED_WITH,
                      {"time_phase": "early"}))
    print("Deliberately inconsistent timing (demonstration):")
    for warning in bad.validate_time_phases():
        print(f"  - {warning}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--anchored",
        action="store_true",
        help="Synthetic episode + local scabies node anchored to OptimusKG",
    )
    parser.add_argument("--optimuskg", action="store_true", help="Extract from OptimusKG")
    parser.add_argument("--keyword", action="append", default=None)
    parser.add_argument(
        "--panderm-status",
        action="store_true",
        help="Report PanDerm checkpoint/license readiness (no torch needed)",
    )
    parser.add_argument("--variant", default="large", choices=["large", "base"])
    parser.add_argument("--checkpoint", default=None, help="PanDerm checkpoint path")
    parser.add_argument("--upstream-repo", default=None, help="Local PanDerm clone path")
    parser.add_argument(
        "--csv-dir", default=None,
        help="Directory with episodes/images/burrow_tracks/lesions/treatments CSVs",
    )
    parser.add_argument(
        "--metapath", action="store_true",
        help="Rank metapath explanations for candidate causal pairs (Day 10)",
    )
    parser.add_argument(
        "--compare-paths", action="store_true",
        help="Compare all mechanism paths to one finding, per-edge "
             "evidence and source presence (Day 23)",
    )
    parser.add_argument("--panderm-preflight", action="store_true",
                        help="Check torch/CUDA/checkpoint/upstream readiness (Day 12)")
    parser.add_argument("--panderm-encode", default=None, metavar="IMAGE",
                        help="Encode one image with PanDerm Large (Day 12, GPU machine)")
    parser.add_argument("--device", default="cuda", help="cuda or cpu")
    parser.add_argument("--embedding-out", default=None,
                        help="Save raw embedding JSON here (outside repo/KG)")
    parser.add_argument(
        "--ols-lookup", action="store_true",
        help="Look up candidate ontology ids in EBI OLS (Day 11, network)",
    )
    parser.add_argument(
        "--ols-review", action="store_true",
        help="Re-check Day 13 reviewed variant terms in EBI OLS (network)",
    )
    parser.add_argument(
        "--validate-types", action="store_true",
        help="Soft edge-type node-type constraint check (Day 14)",
    )
    parser.add_argument(
        "--validate-time", action="store_true",
        help="Soft node phase vs edge time_phase check (Day 18)",
    )
    parser.add_argument(
        "--ontology-map", nargs="?", const="", default=None,
        help="Show HPO/UBERON/MONDO mapping table (optional CSV path)",
    )
    args = parser.parse_args()

    if args.panderm_encode:
        run_panderm_encode(args.panderm_encode, args.variant, args.checkpoint,
                           args.upstream_repo, args.device, args.embedding_out)
    elif args.panderm_preflight:
        run_panderm_preflight(args.variant, args.checkpoint,
                              args.upstream_repo, args.device)
    elif args.validate_types:
        run_validate_types()
    elif args.validate_time:
        run_validate_time()
    elif args.ols_lookup:
        run_ols_lookup()
    elif args.ols_review:
        run_ols_review()
    elif args.compare_paths:
        run_compare_paths()
    elif args.metapath:
        run_metapath()
    elif args.ontology_map is not None:
        run_ontology_map(args.ontology_map or None)
    elif args.csv_dir:
        run_csv(args.csv_dir)
    elif args.anchored:
        run_anchored()
    elif args.panderm_status:
        run_panderm_status(args.variant, args.checkpoint, args.upstream_repo)
    elif args.optimuskg:
        run_optimuskg(args.keyword or ["scabies"])
    else:
        run_sample()


if __name__ == "__main__":
    main()
