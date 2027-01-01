# Guide: from the floor plan to the tour

[Leggila in italiano](guide.it.md)

You need the floor plan of a home or a studio with at least one measurement on it. At the end you have a folder to put on your website.

**Example:** [the dental clinic](https://giorgiognoli.com/dental-clinic-3d-tour/), 13 rooms, made this way.

![Waiting room of the clinic](images/clinic-waiting-room.jpg)

## 1. Install

- [Python](https://www.python.org/downloads/) 3.9 or later
- [Node](https://nodejs.org) 20 or later
- [Blender 5.3](https://www.blender.org/download/), only for the final light

```bash
git clone https://github.com/giorgiognol/floor-plan-to-3d-tour.git
cd floor-plan-to-3d-tour
npm install
pip install -r requirements.txt
```

If the terminal does not find Blender, tell it where it is. On a Mac:

```bash
export BLENDER=/Applications/Blender.app/Contents/MacOS/Blender
```

## 2. Try the sample flat

```bash
python3 scripts/plan.py
python3 -m http.server 8000 -d web
```

Open http://localhost:8000. Walk with W A S D, or click the floor. The furniture is made of boxes: this preview is for checking measurements.

![Preview](images/preview.jpg)

## 3. Take the measurements

1. Find a measurement written on the plan, for example a wall of 4.60 m.
2. Measure the same wall on the screen in pixels.
3. Divide the metres by the pixels. That number turns every other distance into metres.
4. The point 0, 0 is the outer corner at the top left. `x` goes right, `y` goes down.

Check with a second measurement on the plan. If the two differ by more than 5 cm, start again from step 2.

## 4. Write plan.json

Copy the sample and change it one block at a time. Run `python3 scripts/plan.py` after each block.

### Size

```json
"size": [8.4, 6.2],
"height": 2.7,
"sun": 250
```

`size` is width and depth, outer walls included. `sun` is where the sun stands, in degrees from north: 90 is east, 180 south, 250 late afternoon.

### Walls

```json
{"id": "north", "rect": [0, 0, 8.4, 0.2]}
```

`rect` is always `[left, top, right, bottom]`. This wall is 8.4 m long and 20 cm thick.

### Doors and windows

```json
{"id": "bedroom-door", "wall": "bedroom", "type": "door", "from": 5.1, "to": 5.9, "head": 2.1, "hinge": "from", "into": "bedroom"}
```

- `from` and `to` are read on the same axis as the plan. They are not measured from the start of the wall.
- `sill` and `head` are the heights of the bottom and the top. Doors don't need `sill`.
- `type` is `window`, `door`, `front` (entrance, closed) or `gap` (opening without a door).
- For a door, `into` is the room it opens into. `hinge` is `from` or `to`, the side with the hinges.

### Rooms

```json
{"id": "bath", "name": "Bathroom", "rect": [6.3, 3.7, 8.2, 6.0], "floor": "terrazzo", "wall": "#e4e6de"}
```

The rectangle goes from wall to wall, inside. `floor` is `wood`, `terrazzo` or `tiles`. `wall` is any colour. An L-shaped room is two rooms next to each other with no wall in between.

### Furniture

```json
{"type": "sofa", "room": "living", "at": [4.27, 1.9], "rot": 90, "size": [2.2, 0.95]}
```

- `at` is the centre of the piece.
- `size` is width and depth.
- `rot` turns the piece clockwise. With 0 its back is at the top of the plan. 90 is the right, 180 the bottom, 270 the left.
- `z` is the height from the floor, for pictures and things on a table.

| Where | Types |
|---|---|
| Living room | `sofa` `coffee_table` `side_table` `sideboard` `rug` `curtain` `picture` |
| Kitchen and dining | `kitchen` `table` `chair` `pendant` |
| Bedroom | `bed` `wardrobe` `table_lamp` `mirror` |
| Bathroom | `shower` `toilet` `basin` `mirror` |
| Everywhere | `floor_lamp` `ceiling_light` `block` `model` |

`block` is a plain box, for a desk, a counter or a column. `model` is a free 3D model from [Poly Haven](https://polyhaven.com/models): write its name in `model`. Some models look the wrong way: `"turn": 180` corrects them. `"scale": 0.9` makes them smaller.

### Views

```json
{"name": "Bedroom", "room": "bedroom", "at": [5.2, 2.6], "yaw": 55}
```

The arrows in the tour go from one view to the next. The visit starts from the first. `yaw` is where you look: 0 is the top of the plan, 90 the right. Add `"pitch": -10` to look down a little.

![The plan inside the tour](images/plan.jpg)

## 5. Build the light

First a quick test. It shows mistakes in the furniture:

```bash
./build.sh 16 512
```

Then the final version:

```bash
./build.sh
```

The two numbers are the samples (less noise) and the pixels of the light map (sharper shadows). A flat of a similar size took about 20 minutes on a Mac with the M6 chip, with 384 samples and 2048 pixels. The sample flat took about 4 minutes on an NVIDIA A10 card with the normal settings. Without a graphics card it takes much longer.

If the rooms are too dark or too bright, change the numbers in `exposure()` in `scripts/pack.py`. Then run only `python3 scripts/pack.py`.

## 6. Put it online

Upload the whole `web` folder to your site, for example as `yoursite.com/tour/`. It is made of plain files: no database and no server program. The page must be on `https`.

To put it inside another page:

```html
<iframe src="/tour/" style="width:100%;height:70vh;border:0" allow="fullscreen" title="3D tour"></iframe>
```

Before you share it, open it on a phone and walk into every room.

## If something goes wrong

| What you see | What to do |
|---|---|
| `No plan yet` in the browser | Run `python3 scripts/plan.py` |
| Grey boxes after the build | `web/data/baked.json` is missing: read the last lines of `./build.sh` |
| `blender: command not found` | Set `BLENDER`, see step 1 |
| `nobody can walk into room` | A door is missing or furniture blocks it. You need 40 cm of free space |
| `too many pieces for this light map` | Use more pixels: `./build.sh 256 4096` |
| White or black page on a phone | Open it on `https`, then reload |

## What this code doesn't do

It does not read the measurements from the picture. You can ask an AI assistant to write a first `plan.json` from the image. Then check it with `plan.py` and the preview.

The clinic also has furniture that you don't find here: dental chairs, sterilisers, glass walls. It was drawn for that project.

**Prefer that I do it with you?** I install everything and build the first tour with you, from your floor plan. This part is paid. [Write to me on LinkedIn](https://www.linkedin.com/in/giorgiognoli).
