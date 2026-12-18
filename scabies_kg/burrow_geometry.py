"""Burrow-track geometry from a centerline polyline (Day 8).

Observation layer only: these are measurements of what was annotated in
an image (arc length, chord, tortuosity, turning angles). They do not
infer mite activity, course stage, or any causal claim -- that stays in
the inference layer, per image-kg-design.md section 5.

Coordinates are image pixels as annotated. A millimetre length is only
computed when the caller supplies a scale (``mm_per_px`` from a scale
reference in the image); without one, lengths stay in pixels and the
caller keeps ``scale_unknown=true`` (Day 7 CSV rule).

Plain Python (math module), no external dependencies.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class BurrowGeometry:
    point_count: int          # after collapsing consecutive duplicates
    segment_count: int
    length_px: float          # arc length along the polyline
    chord_px: float           # straight-line distance, first to last point
    tortuosity: float | None  # length / chord (>= 1); None if chord is 0
    bbox_width_px: float
    bbox_height_px: float
    mean_turn_angle_deg: float | None  # None with fewer than 3 points
    max_turn_angle_deg: float | None
    length_mm: float | None   # only when mm_per_px was supplied

    def to_dict(self) -> dict:
        return asdict(self)


def _clean_points(points) -> list[Point]:
    cleaned: list[Point] = []
    for point in points:
        x, y = point
        x, y = float(x), float(y)
        if not (math.isfinite(x) and math.isfinite(y)):
            raise ValueError(f"polyline point must be finite, got {(x, y)!r}")
        if not cleaned or (x, y) != cleaned[-1]:
            cleaned.append((x, y))
    if len(cleaned) < 2:
        raise ValueError("polyline needs at least 2 distinct points")
    return cleaned


def polyline_length(points) -> float:
    """Arc length of a polyline in its coordinate units (pixels)."""
    pts = _clean_points(points)
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))


def _turn_angles_deg(pts: list[Point]) -> list[float]:
    """Absolute direction change at each interior point, 0..180 degrees
    (0 = straight on, 180 = full reversal)."""
    angles = []
    for a, b, c in zip(pts, pts[1:], pts[2:]):
        v1 = (b[0] - a[0], b[1] - a[1])
        v2 = (c[0] - b[0], c[1] - b[1])
        cos = (v1[0] * v2[0] + v1[1] * v2[1]) / (
            math.hypot(*v1) * math.hypot(*v2)
        )
        angles.append(math.degrees(math.acos(max(-1.0, min(1.0, cos)))))
    return angles


def burrow_geometry(points, mm_per_px: float | None = None) -> BurrowGeometry:
    """Measure one burrow centerline polyline.

    ``mm_per_px`` must come from a scale reference; pass None (default)
    when the scale is unknown so no millimetre value is invented.
    """
    if mm_per_px is not None and not (math.isfinite(mm_per_px) and mm_per_px > 0):
        raise ValueError(f"mm_per_px must be > 0, got {mm_per_px!r}")
    pts = _clean_points(points)
    length = sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
    chord = math.dist(pts[0], pts[-1])
    angles = _turn_angles_deg(pts)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return BurrowGeometry(
        point_count=len(pts),
        segment_count=len(pts) - 1,
        length_px=length,
        chord_px=chord,
        # A closed loop (chord 0) has no finite tortuosity; report None
        # instead of inf so JSON export and summaries stay honest.
        tortuosity=(length / chord) if chord > 0 else None,
        bbox_width_px=max(xs) - min(xs),
        bbox_height_px=max(ys) - min(ys),
        mean_turn_angle_deg=(sum(angles) / len(angles)) if angles else None,
        max_turn_angle_deg=max(angles) if angles else None,
        length_mm=(length * mm_per_px) if mm_per_px is not None else None,
    )


def compare_recorded_length(
    computed_length_px: float,
    recorded_length_px: float | None,
    tolerance: float = 0.10,
) -> dict:
    """Compare the polyline arc length with an annotator-recorded length.

    A mismatch is reported, not treated as an error: the polyline may be
    in resized-image coordinates while the recorded length is in original
    pixels, so the ratio itself is the useful signal.
    """
    if recorded_length_px is None:
        return {"recorded_length_px": None, "ratio": None,
                "within_tolerance": None}
    if not (math.isfinite(recorded_length_px) and recorded_length_px > 0):
        raise ValueError(
            f"recorded_length_px must be > 0, got {recorded_length_px!r}")
    ratio = computed_length_px / recorded_length_px
    return {
        "recorded_length_px": recorded_length_px,
        "ratio": ratio,
        "within_tolerance": abs(ratio - 1.0) <= tolerance,
    }
