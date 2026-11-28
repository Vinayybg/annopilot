from app.detector import post_process

RES = {"boxes": [[1, 2, 3, 4]], "scores": [0.5], "labels": [0]}


class Old:
    def post_process_object_detection(self, outputs, threshold, target_sizes):
        return [RES]


class New:
    """transformers releases that only offer the grounded variant."""

    def post_process_grounded_object_detection(self, outputs, threshold, target_sizes, text_labels):
        assert text_labels == [["a", "b"]]
        return [RES]


class ViaImageProcessor:
    image_processor = Old()


def test_all_known_method_names_are_handled():
    for proc in (Old(), New(), ViaImageProcessor()):
        assert post_process(proc, None, 0.1, None, ["a", "b"]) is RES


def test_unknown_processor_gives_a_clear_error():
    try:
        post_process(object(), None, 0.1, None, ["a"])
    except RuntimeError as exc:
        assert "post-processing" in str(exc)
    else:
        raise AssertionError("expected RuntimeError")
