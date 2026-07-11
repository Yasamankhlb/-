"""Small helpers to accept flexible image inputs across backends."""

from __future__ import annotations

from typing import Any


def load_pil(image: Any):
    """Return a PIL.Image in RGB mode from a path, PIL image, or numpy array."""
    from PIL import Image  # local import so the package imports without Pillow

    if isinstance(image, str):
        img = Image.open(image)
    elif hasattr(image, "save") and hasattr(image, "mode"):  # already a PIL image
        img = image
    else:  # assume numpy array
        img = Image.fromarray(image)

    if img.mode != "RGB":
        img = img.convert("RGB")
    return img
