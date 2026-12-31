// A visitor takes 200,000 random steps. Run `python3 scripts/plan.py` first.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { BODY, walker } from '../web/walk.js';

const plan = JSON.parse(readFileSync(new URL('../web/data/plan.json', import.meta.url)));
const { isFree, slide, path, roomAt } = walker(plan);

test('200,000 random steps never end in a wall, a door or a piece of furniture', () => {
  let seed = 7, [x, y] = plan.views[0].at, a = 0;
  const random = () => (seed = seed * 16807 % 2147483647) / 2147483647, seen = new Set();
  for (let i = 0; i < 200000; i++) {
    if (i % 40 === 0) a = random() * Math.PI * 2;
    if (i % 10000 === 0) [x, y] = plan.views[i / 10000 % plan.views.length].at;
    [x, y] = slide(x + Math.cos(a) * .06, y + Math.sin(a) * .06, x, y);
    assert.ok(isFree(x, y, BODY - .02), `step ${i}: ${x}, ${y}`);
    seen.add(roomAt(x, y)?.id);
  }
  for (const r of plan.rooms) assert.ok(seen.has(r.id), r.id);
});

test('there is a path between every two views', () => {
  for (const a of plan.views) for (const b of plan.views) if (a !== b) {
    const p = path(...a.at, ...b.at);
    assert.ok(p.length, `${a.name} > ${b.name}`);
    assert.ok(Math.hypot(p.at(-1)[0] - b.at[0], p.at(-1)[1] - b.at[1]) < .3, `${a.name} > ${b.name}`);
  }
});
