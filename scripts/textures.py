"""Recolours the scanned textures: the grain stays, the colour changes. Also draws the prints on the walls.

    python3 scripts/textures.py
"""
import json
import os

import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SOURCE, OUT = os.path.join(ROOT, "assets", "textures"), os.path.join(ROOT, "assets", "made")
# name: source, colour, strength of the grain, how much of the original colour stays, roughness, roughness contrast, pixels
MADE = {
    "planks": ("oak_veneer_01", "#bfa483", 0.75, 0.1, 0.42, 1.2, 2048),
    "oak": ("oak_veneer_01", "#b3936a", 0.8, 0.15, 0.45, 1.0, 1024),
    "walnut": ("white_oak_veneer", "#6b4a33", 1.0, 0.2, 0.42, 1.0, 1024),
    "linen": ("rough_linen", "#d9cfbd", 1.4, 0.0, 0.9, 0.5, 1024),
    "curtain": ("rough_linen", "#e6dfd1", 1.0, 0.0, 0.9, 0.5, 512),
    "rust": ("rough_linen", "#a9694c", 1.4, 0.0, 0.9, 0.5, 512),
    "olive": ("rough_linen", "#76774f", 1.4, 0.0, 0.9, 0.5, 512),
    "sheets": ("rough_linen", "#e4dfd5", 1.2, 0.0, 0.9, 0.5, 1024),
    "rug": ("rough_linen", "#cdbfa6", 2.6, 0.0, 0.95, 0.5, 1024),
    "terrazzo": ("terrazzo_tiles", "#c9c2b6", 0.75, 0.15, 0.35, 0.8, 1024),
    "tiles": ("long_white_tiles", "#dcd8cc", 1.0, 0.5, 0.22, 1.0, 1024),
}


def linear(colour):
    return np.array([int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]) ** 2.2


def read(name, kind, size):
    image = Image.open(os.path.join(SOURCE, f"{name}_{kind}.jpg")).convert("RGB")
    return image.resize((size, size), Image.LANCZOS)


def save(name, array):
    Image.fromarray((np.clip(array, 0, 1) * 255 + 0.5).astype(np.uint8)).save(os.path.join(OUT, name + ".jpg"), quality=93)


def make(name, source, colour, grain, keep, rough, rough_contrast, size):
    a = (np.asarray(read(source, "Diffuse", size), np.float32) / 255) ** 2.2
    grey = a @ np.array([0.2126, 0.7152, 0.0722])
    one = np.power(np.maximum(grey / grey.mean(), 1e-3), grain)[..., None] * linear(colour)
    own = np.power(np.maximum(a / a.mean((0, 1)), 1e-3), grain) * linear(colour)
    save(name + "_colour", np.minimum(one * (1 - keep) + own * keep, 0.82) ** (1 / 2.2))
    r = np.asarray(read(source, "Rough", size), np.float32)[..., 0] / 255
    save(name + "_rough", np.repeat(np.clip(rough + (r - r.mean()) * rough_contrast, 0.08, 1)[..., None], 3, 2))
    read(source, "nor_gl", size).save(os.path.join(OUT, name + "_normal.jpg"), quality=93)


def print_art(number):
    """Three soft shapes on paper, different for every number."""
    rnd = np.random.default_rng(number)
    image = Image.new("RGB", (1400, 2000), "#ece4d3")
    draw = ImageDraw.Draw(image)
    for colour in rnd.permutation(["#a9694c", "#76774f", "#c79a4b", "#2f3f4a"])[:3]:
        x, y, r = rnd.uniform(300, 1100), rnd.uniform(400, 1600), rnd.uniform(220, 460)
        if rnd.random() < 0.6:
            draw.ellipse([x - r, y - r, x + r, y + r], fill=str(colour))
        else:
            draw.rounded_rectangle([x - r * 0.6, y - r, x + r * 0.6, y + r], r * 0.6, fill=str(colour))
    image.resize((700, 1000), Image.LANCZOS).save(os.path.join(OUT, f"print{number}.jpg"), quality=92)


def main():
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(ROOT, "web", "data", "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    made = dict(MADE)
    for colour in {r["wall"].lower() for r in plan["rooms"]}:
        made["wall_" + colour[1:]] = ("painted_plaster_wall", colour, 0.12, 0.0, 0.85, 0.5, 1024)
    for name, recipe in made.items():
        make(name, *recipe)
    prints = {int(p.get("print", 1)) for p in plan["furniture"] if p["type"] == "picture"}
    for number in prints:
        print_art(number)
    print(f"{len(made)} materials, {len(prints)} prints")


if __name__ == "__main__":
    main()
