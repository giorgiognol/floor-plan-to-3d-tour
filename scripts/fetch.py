"""Downloads models, textures and sky from Poly Haven (CC0, free for any use). Files you already have are skipped.

    python3 scripts/fetch.py
"""
import hashlib
import json
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ASSETS = os.path.join(ROOT, "assets")
TEXTURES = ["oak_veneer_01", "white_oak_veneer", "rough_linen", "painted_plaster_wall", "terrazzo_tiles", "long_white_tiles"]
SKY = "garden_nook"


def get(url):
    if not url.startswith("https://"):
        raise ValueError(f"not https: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "floor-plan-to-3d-tour/1.0"})
    with urllib.request.urlopen(request, timeout=120) as r:
        return r.read()


def files(asset):
    return json.loads(get("https://api.polyhaven.com/files/" + asset))


def download(job):
    path, info = job
    path = os.path.normpath(os.path.join(ASSETS, path))
    if not path.startswith(ASSETS + os.sep):
        raise ValueError(f"outside the assets folder: {path}")
    if os.path.exists(path) and os.path.getsize(path) == info["size"]:
        return 0
    data = get(info["url"])
    if hashlib.md5(data).hexdigest() != info["md5"]:
        raise ValueError(f"damaged download: {path}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return info["size"]


def main():
    with open(os.path.join(ROOT, "web", "data", "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    jobs = [(f"sky/{SKY}.hdr", files(SKY)["hdri"]["2k"]["hdr"])]
    for name in sorted({p["model"] for p in plan["furniture"] if p["type"] == "model"}):
        blend = files(name)["blend"]["1k"]["blend"]
        jobs.append((f"models/{name}/{name}.blend", blend))
        jobs += [(f"models/{name}/{path}", info) for path, info in blend.get("include", {}).items()]
    for name in TEXTURES:
        found = files(name)
        jobs += [(f"textures/{name}_{kind}.jpg", found[kind]["2k"]["jpg"]) for kind in ("Diffuse", "Rough", "nor_gl")]
    with ThreadPoolExecutor(8) as pool:
        new = sum(pool.map(download, jobs))
    print(f"{len(jobs)} files ready, {new / 1e6:.0f} MB downloaded")


if __name__ == "__main__":
    main()
