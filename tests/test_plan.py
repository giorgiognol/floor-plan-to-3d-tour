"""python3 tests/test_plan.py"""
import copy
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import plan as P

GOOD = P.load()
assert P.check(GOOD) == [], P.check(GOOD)


def broken(change, words):
    p = copy.deepcopy(GOOD)
    change(p)
    found = P.check(p)
    assert any(words in f for f in found), (words, found)


door = next(i for i, o in enumerate(GOOD["openings"]) if o["id"] == "bedroom-door")
sofa = next(i for i, f in enumerate(GOOD["furniture"]) if f["type"] == "sofa")
broken(lambda p: p["openings"][door].update(to=9), "from/to must stay")
broken(lambda p: p["openings"][door].update(wall="attic"), "no wall 'attic'")
broken(lambda p: p["furniture"][sofa].update(at=[4.9, 1.9]), "outside 'living'")
broken(lambda p: p["furniture"][sofa].update(type="piano"), "unknown type")
broken(lambda p: p["views"][0].update(at=[1.7, 5.7]), "starts inside")
broken(lambda p: p["openings"].pop(door), "nobody can walk into room 'bedroom'")
broken(lambda p: p["rooms"][1].update(rect=[4.7, 0.2, 8.2, 3.6]), "overlaps")

# rot 90 puts the back of the piece to the east, so its front (south at rot 0) looks west
x, y = P.turn(0, 1, 90)
assert abs(x + 1) < 1e-9 and abs(y) < 1e-9
# an 88 degree door stands almost square to its wall, inside the room it opens into
(hx, hy), (dx, dy) = P.door_leaf(GOOD, GOOD["openings"][door])
assert hy == 3.6 and dy < -0.99
print("plan tests ok")
