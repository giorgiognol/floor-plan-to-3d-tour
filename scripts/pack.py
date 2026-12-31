"""Turns build/bake into light files for the web: web/data.

    python3 scripts/pack.py
"""
import json
import os
import shutil
import subprocess
import sys

import numpy as np
from PIL import Image

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BAKE, WEB = os.path.join(ROOT, "build", "bake"), os.path.join(ROOT, "web", "data")
TOOL = os.path.join(ROOT, "node_modules", "@gltf-transform", "cli", "bin", "cli.js")


def picture(source, target, **how):
    """Light goes from 0 to 12 on a logarithmic scale, so 8 bits are enough. web/baked.js reads it back."""
    light = np.load(os.path.join(BAKE, source)).astype(np.float32)
    coded = np.clip(np.log2(1 + np.maximum(light, 0) * 200) / np.log2(2401), 0, 1)
    Image.fromarray((coded * 255 + 0.5).astype(np.uint8)).save(os.path.join(WEB, target), **how)
    return light


def exposure(light):
    """How far the eye opens in a room, and the usual brightness there.
    0.4 and 0.53 were fitted on rooms adjusted by eye. Change them if every room is too dark or too bright."""
    grey = light @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    grey = grey[grey > 1e-4]
    middle = float(np.median(grey)) if grey.size else 0.1
    return round(0.4 - 0.53 * float(np.log2(middle)), 2), round(middle, 4)


def geometry(name):
    source = os.path.join(BAKE, name + ".glb")
    step = os.path.join(BAKE, "step.glb")
    shutil.copy(source, step)
    for command in (["dedup"], ["join"], ["resize", "--width", "1024", "--height", "1024"], ["webp", "--quality", "82"],
                    ["quantize", "--quantize-texcoord", "16", "--quantize-position", "16", "--quantize-generic", "12", "--quantize-normal", "10"]):
        done = subprocess.run(["node", TOOL, command[0], step, step, *command[1:]], capture_output=True, text=True)
        if done.returncode:
            sys.exit(f"{name}, {command[0]}: {(done.stderr or done.stdout)[-800:]}")
    shutil.move(step, os.path.join(WEB, name + ".glb"))
    return name + ".glb"


def main():
    with open(os.path.join(WEB, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    picture("sky.npy", "sky.webp", quality=86)
    rooms = []
    first = plan["views"][0]["room"]
    for room in sorted(plan["rooms"], key=lambda r: r["id"] != first):  # the room where the visit starts loads first
        name = room["id"]
        light = picture(name + "-light.npy", name + "-light.webp", lossless=True, method=6)
        picture(name + "-probe.npy", name + "-probe.webp", lossless=True, method=6)
        opens, level = exposure(light)
        rooms.append({"id": name, "file": geometry(name), "light": name + "-light.webp", "probe": name + "-probe.webp",
                      "probeAt": room["probe"], "exposure": opens, "level": level})
        if os.path.exists(os.path.join(BAKE, name + "-plants.glb")):
            rooms[-1]["plants"] = geometry(name + "-plants")
        print(f"{name}: exposure {opens}")
    ready = {"sky": "sky.webp", "rooms": rooms}
    if os.path.exists(os.path.join(BAKE, "glass.glb")):
        ready["glass"] = geometry("glass")
    with open(os.path.join(WEB, "baked.json"), "w", encoding="utf-8") as f:
        json.dump(ready, f)
    size = sum(os.path.getsize(os.path.join(WEB, f)) for f in os.listdir(WEB))
    print(f"web/data ready: {size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
