"""CSV input format for hospital metadata (Day 7).

The hospital metadata specification is not confirmed yet, so this defines
the table shape we will ask for, aligned with image-kg-design.md:

- one row per de-identified episode / image / burrow track / lesion /
  treatment, linked by IDs (foreign keys are validated)
- time is a relative day offset only (``*_day_offset``, day 0 = first
  recorded visit). Absolute dates and direct identifiers are rejected:
  a column named like ``patient_name`` or ``captured_date`` fails the
  whole load, so identifiable data cannot slip in by accident.
- loading builds the OBSERVATION layer only (Episode, ClinicalImage,
  BurrowTrack, Lesion, BodySite, plus recorded clinical form / course
  stage / treatment labels). No causal or ``indicates`` edges are
  inferred from CSV rows; inference stays a separate step.

Plain Python (csv module), no external dependencies. Until
de-identification/IRB is confirmed, only synthetic CSVs may be loaded
into the public repo; see examples/synthetic_csv/.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

from .burrow_geometry import burrow_geometry, compare_recorded_length
from .graph import KnowledgeGraph
from .schema import Edge, EdgeType, Node, NodeType

# Columns that must never appear: direct identifiers or absolute dates.
# Time enters the graph only as relative day offsets.
FORBIDDEN_COLUMNS = {
    "patient_name", "name", "patient_id", "hospital_id", "mrn",
    "birth_date", "date_of_birth", "dob", "resident_registration_number",
    "phone", "address", "captured_date", "visit_date", "date",
    "datetime", "timestamp",
}

# table -> {column: (kind, required, allowed values or None)}
# kind: str | int | float | bool | enum | polyline
TABLE_SCHEMAS: dict[str, dict[str, tuple[str, bool, tuple[str, ...] | None]]] = {
    "episodes": {
        "episode_id": ("str", True, None),
        "age_group": ("enum", False, ("infant", "child", "adolescent", "adult", "older_adult")),
        "sex": ("enum", False, ("female", "male", "unknown")),
        "immune_status": ("enum", False, ("competent", "suppressed", "unknown")),
        "clinical_form": ("enum", False, ("ordinary", "crusted", "unknown")),
        "course_stage": ("enum", False, ("early", "active", "crusted", "post_treatment", "unknown")),
    },
    "images": {
        "image_id": ("str", True, None),
        "episode_id": ("str", True, None),
        "file_name": ("str", True, None),  # basename only, file stays outside repo
        "modality": ("enum", True, ("clinical_photo", "dermoscopy")),
        "body_site": ("str", True, None),
        "captured_day_offset": ("int", True, None),
        "quality_score": ("float", False, None),  # 0..1
    },
    "burrow_tracks": {
        "burrow_id": ("str", True, None),
        "image_id": ("str", True, None),
        "length_mm": ("float", False, None),  # only when a scale reference exists
        "length_px": ("float", False, None),
        "scale_unknown": ("bool", True, None),
        "shape": ("enum", False, ("serpiginous", "linear", "curved", "unknown")),
        "endpoint_visible": ("bool", False, None),
        "confidence": ("float", False, None),  # 0..1, annotator/model confidence
        "polyline_xy": ("polyline", False, None),  # "x,y;x,y;..." image coordinates
        "annotator": ("enum", False, ("expert", "model", "expert_corrected_model")),
    },
    "lesions": {
        "lesion_id": ("str", True, None),
        "image_id": ("str", True, None),
        "lesion_type": ("enum", True, ("papule", "nodule", "crust", "excoriation", "vesicle")),
        "size_mm": ("float", False, None),
        "count": ("int", False, None),
    },
    "treatments": {
        "treatment_id": ("str", True, None),
        "episode_id": ("str", True, None),
        "drug": ("str", True, None),
        "applied_day_offset": ("int", True, None),
        "itch_score": ("float", False, None),  # 0..10 at follow-up, if recorded
        "new_burrow": ("bool", False, None),
        "secondary_infection": ("bool", False, None),
    },
}

PRIMARY_KEYS = {
    "episodes": "episode_id",
    "images": "image_id",
    "burrow_tracks": "burrow_id",
    "lesions": "lesion_id",
    "treatments": "treatment_id",
}

# (table, column) -> referenced table
FOREIGN_KEYS = {
    ("images", "episode_id"): "episodes",
    ("burrow_tracks", "image_id"): "images",
    ("lesions", "image_id"): "images",
    ("treatments", "episode_id"): "episodes",
}

_UNIT_INTERVAL = {"quality_score", "confidence"}


class CsvValidationError(ValueError):
    """All validation problems found in one load, reported together."""

    def __init__(self, errors: list[str]) -> None:
        self.errors = errors
        super().__init__("\n".join(errors))


def parse_polyline(text: str) -> list[tuple[float, float]]:
    """Parse "x,y;x,y;..." into points. Day 8 geometry builds on this."""
    points = []
    for chunk in text.split(";"):
        x, y = chunk.split(",")
        points.append((float(x), float(y)))
    if len(points) < 2:
        raise ValueError("polyline needs at least 2 points")
    return points


def _convert(table: str, column: str, raw: str, errors: list[str], where: str):
    kind, required, allowed = TABLE_SCHEMAS[table][column]
    text = raw.strip()
    if text == "":
        if required:
            errors.append(f"{where}: {column} is required but empty")
        return None
    try:
        if kind == "str":
            return text
        if kind == "int":
            value = int(text)
            if column.endswith("_day_offset") and value < 0:
                errors.append(f"{where}: {column} must be >= 0, got {value}")
            if column == "count" and value < 1:
                errors.append(f"{where}: count must be >= 1, got {value}")
            return value
        if kind == "float":
            value = float(text)
            if not math.isfinite(value):
                errors.append(f"{where}: {column} must be a finite number, got {text!r}")
                return None
            if column in _UNIT_INTERVAL and not 0.0 <= value <= 1.0:
                errors.append(f"{where}: {column} must be in [0, 1], got {value}")
            if column == "itch_score" and not 0.0 <= value <= 10.0:
                errors.append(f"{where}: itch_score must be in [0, 10], got {value}")
            if column in ("length_mm", "length_px", "size_mm") and value <= 0:
                errors.append(f"{where}: {column} must be > 0, got {value}")
            return value
        if kind == "bool":
            lowered = text.lower()
            if lowered in ("true", "1", "yes"):
                return True
            if lowered in ("false", "0", "no"):
                return False
            raise ValueError(f"not a boolean: {text!r}")
        if kind == "enum":
            if text not in (allowed or ()):
                errors.append(
                    f"{where}: {column}={text!r} not in {sorted(allowed or ())}"
                )
                return None
            return text
        if kind == "polyline":
            return parse_polyline(text)
    except ValueError as exc:
        errors.append(f"{where}: {column}={text!r} invalid ({exc})")
        return None
    raise AssertionError(kind)


def read_tables(csv_dir: str | Path) -> dict[str, list[dict]]:
    """Read and validate every table in csv_dir. Raises CsvValidationError
    listing all problems (missing file/column, forbidden or unknown
    column, bad type/enum/range, duplicate primary key, broken foreign
    key) instead of failing on the first one."""
    base = Path(csv_dir)
    errors: list[str] = []
    tables: dict[str, list[dict]] = {}

    for table, schema in TABLE_SCHEMAS.items():
        path = base / f"{table}.csv"
        if not path.is_file():
            errors.append(f"{table}.csv: file not found in {base}")
            tables[table] = []
            continue
        with path.open(newline="", encoding="utf-8-sig") as handle:
            reader = csv.DictReader(handle)
            columns = [c.strip() for c in (reader.fieldnames or [])]
            for column in columns:
                if column in FORBIDDEN_COLUMNS:
                    errors.append(
                        f"{table}.csv: forbidden column {column!r} "
                        "(identifiers/absolute dates are not accepted; "
                        "use de-identified IDs and *_day_offset)"
                    )
                elif column not in schema:
                    errors.append(f"{table}.csv: unknown column {column!r}")
            for column, (_, required, _) in schema.items():
                if required and column not in columns:
                    errors.append(f"{table}.csv: required column {column!r} missing")
            rows = []
            seen_ids: set[str] = set()
            for line_no, raw_row in enumerate(reader, start=2):
                where = f"{table}.csv line {line_no}"
                # DictReader keys keep the header's original spacing, so
                # strip them the same way as `columns`; otherwise a header
                # like " episode_id" makes every row look empty.
                extras = raw_row.pop(None, None)
                raw_row = {
                    (key.strip() if isinstance(key, str) else key): value
                    for key, value in raw_row.items()
                }
                if extras:
                    errors.append(
                        f"{where}: {len(extras)} extra field(s) beyond the header "
                        f"({', '.join(repr(str(e)) for e in extras[:3])})"
                    )
                missing = [c for c in columns if raw_row.get(c) is None]
                if missing:
                    errors.append(
                        f"{where}: row is shorter than the header, missing "
                        f"{', '.join(repr(c) for c in missing)}"
                    )
                row = {
                    column: _convert(table, column, raw_row.get(column) or "", errors, where)
                    for column in schema
                    if column in columns
                }
                pk = row.get(PRIMARY_KEYS[table])
                if pk is not None:
                    if pk in seen_ids:
                        errors.append(f"{where}: duplicate {PRIMARY_KEYS[table]} {pk!r}")
                    seen_ids.add(pk)
                if table == "images" and row.get("file_name"):
                    name = row["file_name"]
                    if "/" in name or "\\" in name or name in (".", ".."):
                        errors.append(
                            f"{where}: file_name must be a basename, got {name!r}"
                        )
                if table == "burrow_tracks":
                    if row.get("scale_unknown") is False and row.get("length_mm") is None:
                        errors.append(
                            f"{where}: scale_unknown=false requires length_mm"
                        )
                    if row.get("scale_unknown") is True and row.get("length_mm") is not None:
                        errors.append(
                            f"{where}: length_mm given but scale_unknown=true"
                        )
                rows.append(row)
            tables[table] = rows

    # IDs become graph node ids directly, so they must be unique across
    # tables too: an image_id equal to an episode_id used to reach
    # build_graph_from_tables and fail there with a bare "Duplicate node
    # id" instead of a validation error naming both rows.
    owner_of_id: dict[str, str] = {}
    for table in TABLE_SCHEMAS:
        key = PRIMARY_KEYS[table]
        for row in tables[table]:
            value = row.get(key)
            if value is None:
                continue
            previous = owner_of_id.get(value)
            if previous is not None:
                errors.append(
                    f"{table}.csv: {key} {value!r} is already used as "
                    f"{PRIMARY_KEYS[previous]} in {previous}.csv; IDs must be "
                    "unique across tables"
                )
            else:
                owner_of_id[value] = table

    for (table, column), ref_table in FOREIGN_KEYS.items():
        ref_ids = {r.get(PRIMARY_KEYS[ref_table]) for r in tables[ref_table]}
        for row in tables[table]:
            value = row.get(column)
            if value is not None and value not in ref_ids:
                errors.append(
                    f"{table}.csv: {column} {value!r} has no matching "
                    f"{ref_table} row"
                )

    if errors:
        raise CsvValidationError(errors)
    return tables


def build_graph_from_tables(tables: dict[str, list[dict]]) -> KnowledgeGraph:
    """Observation layer only: recorded facts, no inferred causal edges.
    Clinical form / course stage are attached as recorded labels
    (consistent_with, evidence_type=recorded_label), not predictions."""
    kg = KnowledgeGraph()

    for row in tables["episodes"]:
        props = {k: row[k] for k in ("age_group", "sex", "immune_status")
                 if row.get(k) is not None}
        kg.add_node(Node(row["episode_id"], NodeType.EPISODE,
                         f"Episode {row['episode_id']}", props))
        for column, node_type, prefix in (
            ("clinical_form", NodeType.CLINICAL_FORM, "FORM"),
            ("course_stage", NodeType.DISEASE_COURSE_STAGE, "STAGE"),
        ):
            value = row.get(column)
            if value and value != "unknown":
                node_id = f"{prefix}_{value.upper()}"
                if node_id not in kg.nodes:
                    kg.add_node(Node(node_id, node_type, value.replace("_", " ")))
                kg.add_edge(Edge(row["episode_id"], node_id,
                                 EdgeType.CONSISTENT_WITH,
                                 {"evidence_type": "recorded_label"}))

    for row in tables["images"]:
        props = {k: row[k] for k in
                 ("file_name", "modality", "captured_day_offset", "quality_score")
                 if row.get(k) is not None}
        kg.add_node(Node(row["image_id"], NodeType.CLINICAL_IMAGE,
                         f"Image {row['image_id']} ({row['modality']})", props))
        kg.add_edge(Edge(row["episode_id"], row["image_id"], EdgeType.HAS_IMAGE))
        site_id = "SITE_" + "_".join(row["body_site"].strip().upper().split())
        if site_id not in kg.nodes:
            kg.add_node(Node(site_id, NodeType.BODY_SITE, row["body_site"],
                             {"ontology": "UBERON (to map, Day 9)"}))
        kg.add_edge(Edge(row["image_id"], site_id, EdgeType.LOCATED_IN))

    for row in tables["burrow_tracks"]:
        props = {k: row[k] for k in
                 ("length_mm", "length_px", "scale_unknown", "shape",
                  "endpoint_visible", "confidence", "annotator")
                 if row.get(k) is not None}
        if row.get("polyline_xy"):
            props["polyline_xy"] = [list(p) for p in row["polyline_xy"]]
            # Day 8: measured geometry, kept separate from the recorded
            # length fields so a mismatch stays visible (see summary).
            geom = burrow_geometry(row["polyline_xy"])
            props.update({
                "computed_length_px": geom.length_px,
                "chord_px": geom.chord_px,
                "tortuosity": geom.tortuosity,
                "bbox_width_px": geom.bbox_width_px,
                "bbox_height_px": geom.bbox_height_px,
                "mean_turn_angle_deg": geom.mean_turn_angle_deg,
                "max_turn_angle_deg": geom.max_turn_angle_deg,
            })
        kg.add_node(Node(row["burrow_id"], NodeType.BURROW_TRACK,
                         f"Burrow track {row['burrow_id']}", props))
        kg.add_edge(Edge(row["image_id"], row["burrow_id"], EdgeType.CONTAINS))

    for row in tables["lesions"]:
        props = {k: row[k] for k in ("lesion_type", "size_mm", "count")
                 if row.get(k) is not None}
        kg.add_node(Node(row["lesion_id"], NodeType.LESION,
                         f"Lesion {row['lesion_id']} ({row['lesion_type']})", props))
        kg.add_edge(Edge(row["image_id"], row["lesion_id"], EdgeType.CONTAINS))

    for row in tables["treatments"]:
        props = {k: row[k] for k in
                 ("drug", "applied_day_offset", "itch_score",
                  "new_burrow", "secondary_infection")
                 if row.get(k) is not None}
        kg.add_node(Node(row["treatment_id"], NodeType.TREATMENT,
                         f"Treatment {row['treatment_id']} ({row['drug']})", props))
        kg.add_edge(Edge(row["episode_id"], row["treatment_id"],
                         EdgeType.TREATED_BY,
                         {"evidence_type": "recorded_label"}))

    return kg


def load_csv_dir(csv_dir: str | Path) -> tuple[KnowledgeGraph, dict]:
    tables = read_tables(csv_dir)
    kg = build_graph_from_tables(tables)
    geometry = []
    for row in tables["burrow_tracks"]:
        if not row.get("polyline_xy"):
            continue
        geom = burrow_geometry(row["polyline_xy"])
        entry = {"burrow_id": row["burrow_id"], **geom.to_dict()}
        entry.update(compare_recorded_length(
            geom.length_px, row.get("length_px")))
        geometry.append(entry)
    summary = {
        "burrow_geometry": geometry,
        "rows": {table: len(rows) for table, rows in tables.items()},
        "nodes": len(kg.nodes),
        "edges": len(kg.edges),
        "causal_edges": 0,  # by construction: observation layer only
    }
    return kg, summary
