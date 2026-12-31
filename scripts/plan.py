"""Reads plan.json, checks it and writes web/data/plan.json for the viewer.

    python3 scripts/plan.py [plan.json]

Units are metres. The origin is the outer north-west corner: x goes east, y goes south.
`rot` turns a piece clockwise as you look at the plan. With rot 0 its back is to the north.
No dependencies. The other scripts read the checked copy in web/data/plan.json.
"""
import json
import math
import os
import re
import sys

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
OPENINGS = ("window", "door", "front", "gap")
FLOORS = ("wood", "terrazzo", "tiles")
BODY = 0.2  # radius of the person who walks
# type: does it stop you when you walk?
FURNITURE = {
    "sofa": True, "bed": True, "kitchen": True, "table": True, "coffee_table": True, "side_table": True,
    "chair": True, "wardrobe": True, "sideboard": True, "floor_lamp": True, "shower": True, "toilet": True,
    "basin": True, "block": True, "model": True,
    "rug": False, "curtain": False, "picture": False, "mirror": False, "table_lamp": False, "pendant": False,
    "ceiling_light": False,
}


class PlanError(Exception):
    pass


def load(path=None):
    with open(path or os.path.join(ROOT, "plan.json"), encoding="utf-8") as f:
        plan = json.load(f)
    for o in plan["openings"]:
        o.setdefault("sill", 0)
        if o["type"] == "door":
            o.setdefault("hinge", "from")
            o.setdefault("angle", 88)
    for p in plan["furniture"]:
        p.setdefault("rot", 0)
        p.setdefault("z", 0)
    return plan


def is_vertical(rect):
    """True for a wall that runs north-south."""
    return rect[2] - rect[0] < rect[3] - rect[1]


def turn(x, y, degrees):
    a = math.radians(degrees)
    return x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a)


def footprint(piece):
    """Rectangle that holds the turned piece."""
    w, d = piece["size"]
    corners = [turn(sx * w / 2, sy * d / 2, piece["rot"]) for sx in (-1, 1) for sy in (-1, 1)]
    xs, ys = [c[0] for c in corners], [c[1] for c in corners]
    x, y = piece["at"]
    return [x + min(xs), y + min(ys), x + max(xs), y + max(ys)]


def stops_you(piece):
    return piece.get("solid", FURNITURE[piece["type"]] and piece["z"] < 0.3)


def overlap(a, b, slack=0.0):
    return min(a[2], b[2]) - max(a[0], b[0]) > slack and min(a[3], b[3]) - max(a[1], b[1]) > slack


def by_id(items, key):
    return next((i for i in items if i["id"] == key), None)


def outside(plan, opening):
    """-1 or +1: the side of the wall (along the plan axis that crosses it) with no room behind a window."""
    x0, y0, x1, y1 = by_id(plan["walls"], opening["wall"])["rect"]
    middle = (opening["from"] + opening["to"]) / 2
    for side in (-1, 1):
        x, y = (x0 - 0.05 if side < 0 else x1 + 0.05, middle) if is_vertical([x0, y0, x1, y1]) else (middle, y0 - 0.05 if side < 0 else y1 + 0.05)
        if not any(r["rect"][0] < x < r["rect"][2] and r["rect"][1] < y < r["rect"][3] for r in plan["rooms"]):
            return side
    return 0


def door_leaf(plan, opening):
    """Hinge point and direction (unit vector, plan axes) of an open door."""
    x0, y0, x1, y1 = by_id(plan["walls"], opening["wall"])["rect"]
    rx0, ry0, rx1, ry1 = by_id(plan["rooms"], opening["into"])["rect"]
    from_start = opening["hinge"] == "from"
    edge = opening["from"] + 0.02 if from_start else opening["to"] - 0.02
    along = 1 if from_start else -1
    a = math.radians(opening["angle"])
    if is_vertical([x0, y0, x1, y1]):
        side = 1 if (rx0 + rx1) / 2 > (x0 + x1) / 2 else -1
        return (x1 if side > 0 else x0, edge), (side * math.sin(a), along * math.cos(a))
    side = 1 if (ry0 + ry1) / 2 > (y0 + y1) / 2 else -1
    return (edge, y1 if side > 0 else y0), (along * math.cos(a), side * math.sin(a))


def passages(plan, wall):
    """Openings of a wall that you can walk through."""
    return sorted((o for o in plan["openings"] if o["wall"] == wall["id"] and o["type"] in ("door", "gap")),
                  key=lambda o: o["from"])


def obstacles(plan):
    """Every rectangle that stops you: walls without the passages, open doors, furniture."""
    out = []
    for wall in plan["walls"]:
        x0, y0, x1, y1 = wall["rect"]
        vertical = is_vertical(wall["rect"])
        start, end = (y0, y1) if vertical else (x0, x1)
        cuts = [(o["from"], o["to"]) for o in passages(plan, wall)] + [(end, end)]
        for a, b in cuts:
            if a > start:
                out.append([x0, start, x1, a] if vertical else [start, y0, a, y1])
            start = b
    for o in plan["openings"]:
        if o["type"] == "door":
            (hx, hy), (dx, dy) = door_leaf(plan, o)
            for i in range(10):
                d = (o["to"] - o["from"]) * (i + 0.5) / 10
                out.append([hx + dx * d - 0.04, hy + dy * d - 0.04, hx + dx * d + 0.04, hy + dy * d + 0.04])
    out += [footprint(p) for p in plan["furniture"] if stops_you(p)]
    return [[round(v, 3) for v in r] for r in out]


def reflection_point(room, rects):
    """Free spot nearest the middle of the room: the reflections of the room are taken from there."""
    x0, y0, x1, y1 = room["rect"]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    spots = [(x0 + (x1 - x0) * i / 20, y0 + (y1 - y0) * j / 20) for i in range(1, 20) for j in range(1, 20)]
    free = [s for s in spots if is_free(*s, rects)] or [(cx, cy)]
    x, y = min(free, key=lambda s: (s[0] - cx) ** 2 + (s[1] - cy) ** 2)
    return [round(x, 3), 1.35, round(y, 3)]


def is_free(x, y, rects, radius=BODY):
    for x0, y0, x1, y1 in rects:
        dx, dy = x - max(x0, min(x1, x)), y - max(y0, min(y1, y))
        if dx * dx + dy * dy < radius * radius:
            return False
    return True


def reachable_rooms(plan, rects, step=0.05):
    """Rooms you can walk to from the first view."""
    w, h = plan["size"]
    nx, ny = int(w / step), int(h / step)
    free = [[is_free((i + 0.5) * step, (j + 0.5) * step, rects) for i in range(nx)] for j in range(ny)]
    x, y = plan["views"][0]["at"]
    start = (int(x / step), int(y / step))
    seen, todo = {start}, [start]
    while todo:
        i, j = todo.pop()
        for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if 0 <= a < nx and 0 <= b < ny and free[b][a] and (a, b) not in seen:
                seen.add((a, b))
                todo.append((a, b))
    points = [((i + 0.5) * step, (j + 0.5) * step) for i, j in seen]
    return {r["id"] for r in plan["rooms"]
            if any(r["rect"][0] < x < r["rect"][2] and r["rect"][1] < y < r["rect"][3] for x, y in points)}


def check(plan):
    """List of problems, in words. An empty list means the plan is good."""
    bad = []
    w, h = plan["size"]
    for group in ("walls", "openings", "rooms"):
        ids = [i["id"] for i in plan[group]]
        bad += [f"{group}: the id '{i}' is used twice" for i in sorted(set(ids)) if ids.count(i) > 1]
    for group in ("walls", "rooms"):
        for i in plan[group]:
            x0, y0, x1, y1 = i["rect"]
            if x0 >= x1 or y0 >= y1:
                bad.append(f"{group} '{i['id']}': write the rect as [left, top, right, bottom]")
            elif x0 < -1e-6 or y0 < -1e-6 or x1 > w + 1e-6 or y1 > h + 1e-6:
                bad.append(f"{group} '{i['id']}' goes outside the size {w} x {h} m")
    if bad:
        return bad  # the checks below need sound walls and rooms

    for o in plan["openings"]:
        name = f"opening '{o['id']}'"
        wall = by_id(plan["walls"], o["wall"])
        if not wall:
            bad.append(f"{name}: there is no wall '{o['wall']}'")
            continue
        if o["type"] not in OPENINGS:
            bad.append(f"{name}: the type must be one of {', '.join(OPENINGS)}")
        r = wall["rect"]
        start, end = (r[1], r[3]) if is_vertical(r) else (r[0], r[2])
        if not start <= o["from"] < o["to"] <= end:
            bad.append(f"{name}: from/to must stay between {start} and {end}, the ends of wall '{wall['id']}'")
        if not 0 <= o["sill"] < o["head"] <= plan["height"]:
            bad.append(f"{name}: check sill and head, the ceiling is at {plan['height']} m")
        if o["type"] == "door" and not by_id(plan["rooms"], o.get("into")):
            bad.append(f"{name}: write in 'into' the room the door opens into")
        if o["type"] == "window" and not outside(plan, o):
            bad.append(f"{name}: a window needs the outside on one side, use a gap between two rooms")
        for p in plan["openings"]:
            if p["id"] < o["id"] and p["wall"] == o["wall"] and p["from"] < o["to"] and o["from"] < p["to"]:
                bad.append(f"{name} overlaps '{p['id']}'")

    for n, r in enumerate(plan["rooms"]):
        if not re.fullmatch(r"[a-z][a-z0-9_-]*", r["id"]):
            bad.append(f"room '{r['id']}': the id is also a file name, use small letters, numbers and -")
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", r.get("wall", "")):
            bad.append(f"room '{r['id']}': write the wall colour like #e9e4da")
        if r.get("floor", "wood") not in FLOORS:
            bad.append(f"room '{r['id']}': the floor must be one of {', '.join(FLOORS)}")
        bad += [f"room '{r['id']}' overlaps room '{q['id']}'" for q in plan["rooms"][:n] if overlap(r["rect"], q["rect"], 1e-6)]
        bad += [f"room '{r['id']}' overlaps wall '{q['id']}'" for q in plan["walls"] if overlap(r["rect"], q["rect"], 1e-6)]

    for n, p in enumerate(plan["furniture"]):
        name = f"furniture {n + 1} ({p['type']})"
        room = by_id(plan["rooms"], p.get("room"))
        if p["type"] not in FURNITURE:
            bad.append(f"{name}: unknown type, use one of {', '.join(sorted(FURNITURE))}")
        elif p["type"] == "model" and not p.get("model"):
            bad.append(f"{name}: write in 'model' the Poly Haven name")
        elif not room:
            bad.append(f"{name}: there is no room '{p.get('room')}'")
        else:
            f, q = footprint(p), room["rect"]
            out = max(q[0] - f[0], q[1] - f[1], f[2] - q[2], f[3] - q[3])
            if out > 0.02:
                bad.append(f"{name} at {p['at']} goes {out * 100:.0f} cm outside '{room['id']}'")

    if bad or not plan["views"]:
        return bad or ["add at least one view"]
    rects = obstacles(plan)
    for v in plan["views"]:
        room = by_id(plan["rooms"], v["room"])
        x, y = v["at"]
        if not room or not (room["rect"][0] < x < room["rect"][2] and room["rect"][1] < y < room["rect"][3]):
            bad.append(f"view '{v['name']}' is not inside room '{v['room']}'")
        elif not is_free(x, y, rects):
            bad.append(f"view '{v['name']}' starts inside a wall or a piece of furniture")
    if not bad:
        reached = reachable_rooms(plan, rects)
        bad += [f"nobody can walk into room '{r['id']}': check doors and furniture" for r in plan["rooms"] if r["id"] not in reached]
    return bad


def main():
    plan = load(sys.argv[1] if len(sys.argv) > 1 else None)
    problems = check(plan)
    if problems:
        raise PlanError("plan.json needs a fix:\n- " + "\n- ".join(problems))
    plan["obstacles"] = obstacles(plan)
    for r in plan["rooms"]:
        r["probe"] = reflection_point(r, plan["obstacles"])
    for p in plan["furniture"]:
        p["rect"] = [round(v, 3) for v in footprint(p)]
    for o in plan["openings"]:
        if o["type"] == "door":
            (hx, hy), (dx, dy) = door_leaf(plan, o)
            o["leaf"] = [round(v, 3) for v in (hx, hy, dx, dy)]
        if o["type"] == "window":
            o["outside"] = outside(plan, o)
    out = os.path.join(ROOT, "web", "data")
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(out, "plan.json"), "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False)
    print(f"plan ok: {len(plan['rooms'])} rooms, {len(plan['furniture'])} pieces of furniture, {len(plan['views'])} views")


if __name__ == "__main__":
    try:
        main()
    except (PlanError, KeyError, OSError, ValueError) as e:
        sys.exit(f"missing field {e}" if isinstance(e, KeyError) else str(e))
