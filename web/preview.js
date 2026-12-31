// Grey-box version of the plan: shows up at once, before Blender has worked out the light.
import * as T from 'three';

const HEIGHT = { sofa: .75, bed: .55, kitchen: .9, table: .75, coffee_table: .4, side_table: .5, chair: .8, wardrobe: 2.2, sideboard: .75,
  floor_lamp: 1.55, shower: 2, toilet: .42, basin: .85, block: .8, model: .35, rug: .02, curtain: 2.4, table_lamp: .4 };
const FLOOR = { wood: '#c3a17a', terrazzo: '#cfcac0', tiles: '#dcdcd6' };
const SOFT = ['sofa', 'bed', 'chair', 'rug', 'curtain'];

export function buildPreview(plan) {
  const g = new T.Group(), H = plan.height;
  const box = (x0, y0, x1, y1, z0, z1, color, extra = {}) => {
    const m = new T.Mesh(new T.BoxGeometry(x1 - x0, z1 - z0, y1 - y0), new T.MeshLambertMaterial({ color, ...extra }));
    m.position.set((x0 + x1) / 2, (z0 + z1) / 2, (y0 + y1) / 2);
    g.add(m);
    return m;
  };
  for (const w of plan.walls) {
    const [x0, y0, x1, y1] = w.rect, vertical = x1 - x0 < y1 - y0, end = vertical ? y1 : x1;
    const part = (a, b, z0, z1, ...more) => b - a > .001 && z1 - z0 > .001 && (vertical ? box(x0, a, x1, b, z0, z1, ...more) : box(a, y0, b, y1, z0, z1, ...more));
    let at = vertical ? y0 : x0;
    for (const o of plan.openings.filter(o => o.wall === w.id).sort((a, b) => a.from - b.from)) {
      part(at, o.from, 0, H, '#ece8df');
      part(o.from, o.to, 0, o.sill, '#ece8df');
      part(o.from, o.to, o.head, H, '#ece8df');
      if (o.type === 'front') part(o.from, o.to, 0, o.head, '#7a5a41');
      at = o.to;
    }
    part(at, end, 0, H, '#ece8df');
  }
  for (const o of plan.openings) if (o.leaf) {
    const [hx, hy, dx, dy] = o.leaf, w = o.to - o.from - .02;
    const leaf = box(-w / 2, -.02, w / 2, .02, .01, o.head, '#f3f0e9');
    leaf.position.set(hx + dx * w / 2, o.head / 2, hy + dy * w / 2);
    leaf.rotation.y = -Math.atan2(dy, dx);
  }
  for (const r of plan.rooms) {
    box(r.rect[0], r.rect[1], r.rect[2], r.rect[3], -.05, 0, FLOOR[r.floor] || FLOOR.wood);
    box(r.rect[0], r.rect[1], r.rect[2], r.rect[3], H, H + .05, '#ffffff');
  }
  for (const p of plan.furniture) if (p.size) {
    const high = p.height || HEIGHT[p.type];
    if (!high || p.type === 'pendant' || p.type === 'ceiling_light') continue;
    const [w, d] = p.size, glass = p.type === 'shower' ? { transparent: true, opacity: .35 } : {};
    const m = box(-w / 2, -d / 2, w / 2, d / 2, p.z, p.z + high, SOFT.includes(p.type) ? '#cbbfa9' : p.type === 'picture' ? '#8d9a7c' : '#a98b69', glass);
    m.position.x = p.at[0]; m.position.z = p.at[1];
    m.rotation.y = -p.rot * Math.PI / 180;
  }
  const sun = new T.DirectionalLight('#fff4e2', 1.4);
  sun.position.set(-4, 6, 3);
  g.add(new T.HemisphereLight('#ffffff', '#b9ab98', 2.4), sun);
  return g;
}
