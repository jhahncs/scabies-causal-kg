"""Entry point.

Run the synthetic sample:
    python3 main.py

Extract a scabies subgraph from OptimusKG (requires: pip install optimuskg):
    python3 main.py --optimuskg --keyword scabies
"""

import argparse
from pathlib import Path

from scabies_kg import build_sample_graph, extract_keyword_subgraph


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

    print("\nPaths from burrow track to clinical form / course stage:")
    for goal in ("FORM_ORDINARY", "STAGE_ACTIVE"):
        for path in kg.find_paths("B001", goal):
            print(f"  {kg.describe_path(path)}")

    output = kg.to_json(Path(__file__).parent / "output" / "sample_graph.json")
    print(f"\nExported: {output}")


def run_optimuskg(keywords: list[str]) -> None:
    kg = extract_keyword_subgraph(keywords)
    print(f"OptimusKG subgraph for {keywords}: {kg.summary()}")
    for edge in kg.edges[:50]:
        source = kg.nodes[edge.source]
        target = kg.nodes[edge.target]
        relation = edge.properties.get("optimuskg_relation", "")
        print(f"  {source.label} ({source.type.value}) -[{relation}]- {target.label} ({target.type.value})")
    output = kg.to_json(Path(__file__).parent / "output" / "optimuskg_subgraph.json")
    print(f"\nExported: {output}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--optimuskg", action="store_true", help="Extract from OptimusKG")
    parser.add_argument("--keyword", action="append", default=["scabies"])
    args = parser.parse_args()

    if args.optimuskg:
        run_optimuskg(args.keyword)
    else:
        run_sample()


if __name__ == "__main__":
    main()
