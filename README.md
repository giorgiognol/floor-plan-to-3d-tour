**English** · [Italiano](README.it.md)

<p align="center"><img src="docs/images/tour.en.webp" width="100%" alt="Video: the floor plan of a dental clinic becomes a 3D tour of the waiting room, the corridor and a treatment room."></p>

# Floor Plan to 3D Tour

**Turn a floor plan into furnished 3D rooms that people can walk through in the browser.**

You write the measurements in one file. Blender builds the rooms and works out the light. You get a folder that works on any website, phone included.

**[Walk through a real example](https://giorgiognoli.com/dental-clinic-3d-tour/)**: a dental clinic with 13 rooms, built from its floor plan. There is also a [one-minute video](https://youtu.be/LQ9DUL8bzHM).

**Guide: [English](docs/guide.en.md) · [Italiano](docs/guide.it.md)**

> **Prefer that I set it up for you?** The code is free. I can install it on your computer and build the first tour with you, from your floor plan. This part is paid. [Write to me on LinkedIn](https://www.linkedin.com/in/giorgiognoli).

## Who it is for

- **Architects and engineers:** the client walks through the project before the works start.
- **Interior designers:** change a wall colour or move a sofa, then build it again.
- **Builders:** show the finished flat while the site is still open.
- **Estate agencies:** show an empty flat with furniture in it.

## See it in five minutes

This part needs Python 3.9 or later and Node 20 or later. Blender comes later.

```bash
git clone https://github.com/giorgiognol/floor-plan-to-3d-tour.git
cd floor-plan-to-3d-tour
npm install
python3 scripts/plan.py
python3 -m http.server 8000 -d web
```

Open http://localhost:8000. You walk through a grey-box flat with the right measurements:

<p align="center"><img src="docs/images/preview.jpg" width="49%" alt="Preview with simple boxes for the furniture."> <img src="docs/images/plan.jpg" width="49%" alt="The floor plan in the tour. A click on a room takes you there."></p>

## Build the real tour

Install [Blender 5.3](https://www.blender.org/download/), then:

```bash
pip install -r requirements.txt
./build.sh 16 512    # quick test, rough light
./build.sh           # final quality
```

The script downloads the materials from Poly Haven the first time. On Windows, run it from Git Bash or WSL.

This is the sample flat in the browser, straight out of `./build.sh`. The light took about 4 minutes on an NVIDIA A10 card:

<p align="center"><img src="docs/images/flat-living.jpg" width="49%" alt="Living room of the sample flat, with sunlight on the rug."> <img src="docs/images/flat-bedroom.jpg" width="49%" alt="Bedroom of the sample flat."></p>
<p align="center"><img src="docs/images/flat-kitchen.jpg" width="49%" alt="Kitchen of the sample flat."> <img src="docs/images/flat-bathroom.jpg" width="49%" alt="Bathroom of the sample flat."></p>

## Use your own floor plan

Everything is in [`plan.json`](plan.json): walls, doors, windows, rooms, furniture and views, in metres. `python3 scripts/plan.py` checks it and tells you in words what to fix, even a room that nobody can walk into:

```
plan.json needs a fix:
- furniture 1 (rug) at [1.0, 1.9] goes 35 cm outside 'living'
```

The [guide](docs/guide.en.md) explains every field.

## The clinic

<p align="center"><img src="docs/images/clinic-treatment-room.jpg" width="32%" alt="Treatment room."> <img src="docs/images/clinic-sterilisation.jpg" width="32%" alt="Sterilisation room."> <img src="docs/images/clinic-corridor.jpg" width="32%" alt="Corridor."></p>

The walls follow the real floor plan. The furniture is a proposal. The dental chairs and the machines were modelled for that project, so they are not in this repository.

## Limits

- You read the measurements from the drawing. The code does not read an image or a PDF by itself.
- Walls are straight and follow two directions. No slanted walls, one floor at a time.
- The furniture is generic. It is not the exact model of a shop.
- The final light needs a good graphics card. On a normal laptop it can take hours.

## License

Code: [MIT](LICENSE), free for commercial use too. Materials and models: [Poly Haven](https://polyhaven.com), CC0. Viewer: [three.js](https://threejs.org), MIT.

Made by [Giorgio Gnoli](https://github.com/giorgiognol). Credits: the idea started from a guide by [Kevin Vaghasiya](https://x.com/KevinVaghasiya5).
