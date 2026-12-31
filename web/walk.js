// Walking rules, without any 3D: walls and furniture stop you, a path goes around them.
export const BODY = 0.2; // radius of the visitor, in metres
const CELL = 0.1;

export function walker(plan) {
  const [W, H] = plan.size;
  const blocks = plan.obstacles;

  const isFree = (x, y, r = BODY) => {
    for (const [x0, y0, x1, y1] of blocks) {
      const dx = x - Math.max(x0, Math.min(x1, x)), dy = y - Math.max(y0, Math.min(y1, y));
      if (dx * dx + dy * dy < r * r) return false;
    }
    return x > 0 && y > 0 && x < W && y < H;
  };

  // Moves a point out of every obstacle, along the shortest way. If it can't, you stay where you were.
  function slide(x, y, fromX = x, fromY = y) {
    for (let turn = 0; turn < 8; turn++) {
      let touched = false;
      for (const [x0, y0, x1, y1] of blocks) {
        const qx = Math.max(x0, Math.min(x1, x)), qy = Math.max(y0, Math.min(y1, y));
        const dx = x - qx, dy = y - qy, d = Math.hypot(dx, dy);
        if (d >= BODY - 1e-9) continue;
        if (d < 1e-6) {
          const [gap, sx, sy] = [[x - x0, -1, 0], [x1 - x, 1, 0], [y - y0, 0, -1], [y1 - y, 0, 1]].sort((a, b) => a[0] - b[0])[0];
          x += sx * (gap + BODY); y += sy * (gap + BODY);
        } else { x = qx + dx / d * BODY; y = qy + dy / d * BODY; }
        touched = true;
      }
      if (!touched) return [x, y];
    }
    return isFree(x, y, BODY - 0.01) ? [x, y] : [fromX, fromY];
  }

  const nx = Math.ceil(W / CELL), ny = Math.ceil(H / CELL), open = new Uint8Array(nx * ny);
  for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) open[j * nx + i] = isFree((i + .5) * CELL, (j + .5) * CELL, BODY + .01);
  const centre = n => [(n % nx + .5) * CELL, (Math.floor(n / nx) + .5) * CELL];

  function nearest(x, y) {
    let best = null, least = 1.5 ** 2;
    for (let n = 0; n < open.length; n++) if (open[n]) {
      const [a, b] = centre(n), d = (a - x) ** 2 + (b - y) ** 2;
      if (d < least) { least = d; best = n; }
    }
    return best;
  }

  const sees = (a, b) => {
    const d = Math.hypot(b[0] - a[0], b[1] - a[1]);
    for (let t = 0; t <= d; t += .04) if (!isFree(a[0] + (b[0] - a[0]) * t / d, a[1] + (b[1] - a[1]) * t / d)) return false;
    return true;
  };

  // A* on a 10 cm grid, then straight lines where nothing is in the way. [] when there is no way.
  function path(x0, y0, x1, y1) {
    const start = nearest(x0, y0), end = nearest(x1, y1);
    if (start === null || end === null) return [];
    const cost = new Float32Array(nx * ny).fill(Infinity), from = new Int32Array(nx * ny).fill(-1), todo = [[0, start]];
    const [ex, ey] = centre(end);
    cost[start] = 0;
    while (todo.length) {
      let k = 0;
      for (let i = 1; i < todo.length; i++) if (todo[i][0] < todo[k][0]) k = i;
      const [, n] = todo.splice(k, 1)[0];
      if (n === end) break;
      const i = n % nx, j = Math.floor(n / nx);
      for (const [u, v] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
        const a = i + u, b = j + v, m = b * nx + a;
        if (a < 0 || b < 0 || a >= nx || b >= ny || !open[m] || (u && v && (!open[j * nx + a] || !open[b * nx + i]))) continue;
        const c = cost[n] + Math.hypot(u, v);
        if (c < cost[m] - 1e-4) {
          cost[m] = c; from[m] = n;
          const [px, py] = centre(m);
          todo.push([c + Math.hypot(px - ex, py - ey) / CELL, m]);
        }
      }
    }
    if (cost[end] === Infinity) return [];
    const steps = [];
    for (let n = end; n !== -1; n = from[n]) steps.unshift(centre(n));
    const out = [steps[0]];
    for (let i = 0; i < steps.length - 1;) {
      let j = steps.length - 1;
      while (j > i + 1 && !sees(steps[i], steps[j])) j--;
      out.push(steps[j]); i = j;
    }
    return out;
  }

  const roomAt = (x, y) => plan.rooms.find(({ rect: [a, b, c, d] }) => x >= a - .05 && x <= c + .05 && y >= b - .05 && y <= d + .05) || null;
  return { isFree, slide, path, roomAt };
}
