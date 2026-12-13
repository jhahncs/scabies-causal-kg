"""Day 1 entry point: build the synthetic graph, validate it, print paths.

Run:
    python3 main.py
"""

from pathlib import Path

from scabies_kg import build_sample_graph


def main() -> None:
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


if __name__ == "__main__":
    main()
