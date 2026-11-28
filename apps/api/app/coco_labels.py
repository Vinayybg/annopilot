"""Match user-chosen label words to the 80 COCO object names.

The model service and the API each carry an identical copy of this file (they are separate
packages): the API uses it to decide whether the COCO generalist can serve a project, the model
service uses it to turn the project's labels into COCO classes. Keep the two copies equal.
"""

from __future__ import annotations

COCO_NAMES = [
    "person",
    "bicycle",
    "car",
    "motorcycle",
    "airplane",
    "bus",
    "train",
    "truck",
    "boat",
    "traffic light",
    "fire hydrant",
    "stop sign",
    "parking meter",
    "bench",
    "bird",
    "cat",
    "dog",
    "horse",
    "sheep",
    "cow",
    "elephant",
    "bear",
    "zebra",
    "giraffe",
    "backpack",
    "umbrella",
    "handbag",
    "tie",
    "suitcase",
    "frisbee",
    "skis",
    "snowboard",
    "sports ball",
    "kite",
    "baseball bat",
    "baseball glove",
    "skateboard",
    "surfboard",
    "tennis racket",
    "bottle",
    "wine glass",
    "cup",
    "fork",
    "knife",
    "spoon",
    "bowl",
    "banana",
    "apple",
    "sandwich",
    "orange",
    "broccoli",
    "carrot",
    "hot dog",
    "pizza",
    "donut",
    "cake",
    "chair",
    "couch",
    "potted plant",
    "bed",
    "dining table",
    "toilet",
    "tv",
    "laptop",
    "mouse",
    "remote",
    "keyboard",
    "cell phone",
    "microwave",
    "oven",
    "toaster",
    "sink",
    "refrigerator",
    "book",
    "clock",
    "vase",
    "scissors",
    "teddy bear",
    "hair drier",
    "toothbrush",
]

SYNONYMS = {
    "people": "person",
    "man": "person",
    "woman": "person",
    "pedestrian": "person",
    "child": "person",
    "bike": "bicycle",
    "motorbike": "motorcycle",
    "plane": "airplane",
    "aeroplane": "airplane",
    "lorry": "truck",
    "ship": "boat",
    "sofa": "couch",
    "television": "tv",
    "phone": "cell phone",
    "mobile phone": "cell phone",
    "smartphone": "cell phone",
    "mug": "cup",
    "plant": "potted plant",
    "table": "dining table",
    "fridge": "refrigerator",
    "ball": "sports ball",
    "teddy": "teddy bear",
    "traffic lights": "traffic light",
    "stoplight": "traffic light",
}

_NAMES = set(COCO_NAMES)


def _clean(label: str) -> str:
    return " ".join(label.lower().replace("_", " ").replace("-", " ").split())


def to_coco(label: str) -> str | None:
    """The COCO class a label stands for, or None when COCO has no such class."""
    text = _clean(label)
    candidates = [text]
    if text.endswith("ies"):
        candidates.append(text[:-3] + "y")
    if text.endswith("es"):
        candidates.append(text[:-2])
    if text.endswith("s"):
        candidates.append(text[:-1])
    for c in candidates:
        if c in _NAMES:
            return c
        if c in SYNONYMS:
            return SYNONYMS[c]
    return None


def covers(labels: list[str]) -> bool:
    """True when every label maps to a COCO class."""
    return bool(labels) and all(to_coco(label) is not None for label in labels)
