"""Backport ManimCommunity/manim#5074 into the exact local worker only.

MIT upstream fix, merge 3e19ee016fe602cbd7dee43e9b44907c7220b5b4.
No dependency/version change. Refuse any other input; retain package notices.
"""
import hashlib
from importlib.metadata import distribution
from pathlib import Path

EXPECTED = "8b50facd8d08b8b9d6074d5ee1ba3ed1c675e95ed0d4fedea076fc7c676a4848"
BEFORE = b'''        full_image = Image.fromarray(
            np.zeros((self.pixel_height, self.pixel_width)),
            mode="RGBA",
        )'''
AFTER = b'''        full_image = Image.new(
            "RGBA",
            (self.pixel_width, self.pixel_height),
            (0, 0, 0, 0),
        )'''


def patch():
    package = distribution("manim")
    if package.version != "0.19.0":
        raise RuntimeError("Unexpected Manim version; re-review the compatibility patch")
    path = Path(package.locate_file("manim/camera/camera.py"))
    original = path.read_bytes()
    if hashlib.sha256(original).hexdigest() != EXPECTED or original.count(BEFORE) != 1:
        raise RuntimeError("Manim camera input differs from the reviewed immutable source")
    result = original.replace(BEFORE, AFTER, 1)
    path.write_bytes(result)
    print("Manim MIT Pillow-13 backport:",EXPECTED,"->",hashlib.sha256(result).hexdigest())


if __name__ == "__main__":
    patch()
