import io
from dataclasses import dataclass

from PIL import Image, ImageOps

ALLOWED_FORMATS = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}
MEDIA_TYPES = {".jpg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
THUMB_SIZE = 320
EXIF_ORIENTATION = 0x0112


class InvalidImageError(ValueError):
    pass


@dataclass
class ImageInfo:
    width: int  # size as displayed, i.e. after applying the EXIF orientation
    height: int
    ext: str


def inspect(data: bytes) -> ImageInfo:
    """Validate an upload and return its displayed size.

    Browsers (and our models) show photos rotated according to EXIF, so annotations
    live in that displayed frame; the stored bytes are never modified.
    """
    try:
        with Image.open(io.BytesIO(data)) as im:
            fmt = im.format
            if fmt not in ALLOWED_FORMATS:
                raise InvalidImageError(f"Unsupported format: {fmt}")
            width, height = im.size
            im.verify()  # must come directly after open()
        with Image.open(io.BytesIO(data)) as im:
            if im.getexif().get(EXIF_ORIENTATION) in (5, 6, 7, 8):
                width, height = height, width
    except InvalidImageError:
        raise
    except Exception as exc:  # corrupt files, decompression bombs, non-images
        raise InvalidImageError("File is not a valid image") from exc
    return ImageInfo(width=width, height=height, ext=ALLOWED_FORMATS[fmt])


def make_thumbnail(data: bytes) -> bytes:
    with Image.open(io.BytesIO(data)) as im:
        im = ImageOps.exif_transpose(im).convert("RGB")
        im.thumbnail((THUMB_SIZE, THUMB_SIZE))
        out = io.BytesIO()
        im.save(out, "JPEG", quality=82)
        return out.getvalue()


def make_export_copy(data: bytes, width: int, height: int, quality: int = 90) -> bytes:
    """JPEG copy in the displayed (EXIF-rotated) frame at exactly width x height.

    The target size is passed in so it matches what the COCO file says.
    """
    with Image.open(io.BytesIO(data)) as im:
        if im.format == "JPEG":
            # Let the decoder skip detail we are about to throw away (much faster).
            im.draft("RGB", (width, height))
        im = ImageOps.exif_transpose(im).convert("RGB")
        if im.size != (width, height):
            im = im.resize((width, height), Image.LANCZOS)
        out = io.BytesIO()
        im.save(out, "JPEG", quality=quality)
        return out.getvalue()
