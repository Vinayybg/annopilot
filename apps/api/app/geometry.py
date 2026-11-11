import math

Point = tuple[float, float]


class GeometryError(ValueError):
    pass


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def clamp_box(x: float, y: float, w: float, h: float, width: int, height: int):
    """Clip a box to the image and reject boxes that end up smaller than 1 px."""
    if not all(math.isfinite(v) for v in (x, y, w, h)):
        raise GeometryError("Box values must be finite numbers")
    x1, y1 = _clamp(x, 0, width), _clamp(y, 0, height)
    x2, y2 = _clamp(x + w, 0, width), _clamp(y + h, 0, height)
    if x2 - x1 < 1 or y2 - y1 < 1:
        raise GeometryError("Box must be at least 1 px wide and high inside the image")
    return x1, y1, x2 - x1, y2 - y1


def clamp_polygon(rings: list[list[Point]], width: int, height: int) -> list[list[Point]]:
    if not rings:
        raise GeometryError("Polygon needs at least one ring")
    out = []
    for ring in rings:
        if len(ring) < 3:
            raise GeometryError("Each polygon ring needs at least 3 points")
        if not all(math.isfinite(px) and math.isfinite(py) for px, py in ring):
            raise GeometryError("Polygon points must be finite numbers")
        out.append([(_clamp(px, 0, width), _clamp(py, 0, height)) for px, py in ring])
    if polygon_area(out) < 1:
        raise GeometryError("Polygon area is too small")
    return out


def bbox_of_polygon(rings: list[list[Point]]):
    xs = [p[0] for ring in rings for p in ring]
    ys = [p[1] for ring in rings for p in ring]
    return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)


def ring_area(ring: list[Point]) -> float:
    s = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:] + ring[:1], strict=True):
        s += x1 * y2 - x2 * y1
    return abs(s) / 2


def polygon_area(rings: list[list[Point]]) -> float:
    """Outer ring minus holes (later rings), matching COCO's non-self-overlapping convention."""
    return max(ring_area(rings[0]) - sum(ring_area(r) for r in rings[1:]), 0.0)
