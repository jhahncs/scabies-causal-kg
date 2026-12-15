"""Entry point.

Run the synthetic sample:
    python3 main.py

Extract a scabies subgraph from OptimusKG (requires: pip install optimuskg):
    python3 main.py --optimuskg --keyword scabies

Check PanDerm checkpoint/license readiness (plain Python, no torch):
    python3 main.py --panderm-status [--variant base] [--checkpoint PATH]
"""

import argparse
import json
from pathlib import Path

from scabies_kg import build_sample_graph, inspect_keyword_subgraph
from scabies_kg.panderm import PanDermConfig, checkpoint_status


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
        print(f"  {source.label} ({source.type.value}) -[{relation}]- {target.label} ({target.type.value})")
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


def main() -> None:
    parser = argparse.ArgumentParser()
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
    args = parser.parse_args()

    if args.panderm_status:
        run_panderm_status(args.variant, args.checkpoint, args.upstream_repo)
    elif args.optimuskg:
        run_optimuskg(args.keyword or ["scabies"])
    else:
        run_sample()


if __name__ == "__main__":
    main()
