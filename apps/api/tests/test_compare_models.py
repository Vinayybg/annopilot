from types import SimpleNamespace

from app.compare_models import compare, to_images, to_markdown
from app.conformal import Item


def test_compare_two_models_end_to_end():
    rows = [(SimpleNamespace(sha256=f"h{i}"), [Item("a", 0, 0, 10, 10)]) for i in range(8)]
    good = {"images": {f"h{i}": [["a", 0.9, 0, 0, 10, 10]] for i in range(8)}}
    bad = {"images": {f"h{i}": [["a", 0.9, 80, 80, 10, 10]] for i in range(8)}}
    res = compare(to_images(rows, good), to_images(rows, bad), n_boot=20)
    assert res["a"]["map"] == 1.0 and res["b"]["map"] == 0.0
    assert res["paired"]["significant"]
    md = to_markdown(res, "good", "bad", "test")
    assert "| good | 1.000" in md and "+1.000" in md and "significant" in md
