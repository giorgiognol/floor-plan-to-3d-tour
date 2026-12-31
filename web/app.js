import * as T from 'three';
import { buildPreview } from './preview.js';
import { walker } from './walk.js';

const $ = id => document.getElementById(id), BASE = 'data/', EYES = 1.55, RAD = Math.PI / 180;
const calm = matchMedia('(prefers-reduced-motion:reduce)').matches, touch = matchMedia('(pointer:coarse)').matches;
const read = async f => { const r = await fetch(BASE + f); return r.ok ? r.json() : null; };

const plan = await read('plan.json');
if (!plan) { $('progress').textContent = 'No plan yet. Run: python3 scripts/plan.py'; throw Error('web/data/plan.json is missing'); }
const baked = await read('baked.json').catch(() => null);
const { isFree, slide, path, roomAt } = walker(plan);
document.title = `${plan.name} · 3D tour`;

const renderer = new T.WebGLRenderer({ canvas: $('scene'), antialias: true });
const scene = new T.Scene(), camera = new T.PerspectiveCamera(60, 1, .03, 120);
camera.rotation.order = 'YXZ';
const me = { x: 0, y: 0, yaw: 0, pitch: 0, toYaw: 0, toPitch: 0, route: [], light: 0, view: 0 };
const keys = new Set(), exposure = Object.fromEntries((baked?.rooms || []).map(r => [r.id, r.exposure]));

if (baked) renderer.toneMapping = T.AgXToneMapping;
else { scene.background = new T.Color('#dfe9f2'); scene.add(buildPreview(plan)); $('note').hidden = false; }

function go(n) {
  me.view = (n + plan.views.length) % plan.views.length;
  const v = plan.views[me.view];
  [me.x, me.y] = v.at;
  me.yaw = me.toYaw = -v.yaw * RAD;
  me.pitch = me.toPitch = (v.pitch || 0) * RAD;
  me.route = [];
  me.light = exposure[v.room] ?? 0;
}
const walkTo = (x, y) => { me.route = path(me.x, me.y, x, y).slice(1); moved(); };
const moved = () => setTimeout(() => $('hint').classList.add('off'), 1200);

/* ---- floor plan ---- */
function draw() {
  const [W, H] = plan.size, out = [];
  for (const w of plan.walls) {
    const [x0, y0, x1, y1] = w.rect, v = x1 - x0 < y1 - y0, end = v ? y1 : x1;
    let at = v ? y0 : x0;
    const part = (a, b) => b > a && out.push(v ? `<rect class="wall" x="${x0}" y="${a}" width="${x1 - x0}" height="${b - a}"/>` : `<rect class="wall" x="${a}" y="${y0}" width="${b - a}" height="${y1 - y0}"/>`);
    for (const o of plan.openings.filter(o => o.wall === w.id).sort((a, b) => a.from - b.from)) {
      part(at, o.from); at = o.to;
      const c = v ? (x0 + x1) / 2 : (y0 + y1) / 2;
      if (o.type === 'front') out.push(v ? `<path class="leaf" d="M${c} ${o.from}V${o.to}"/>` : `<path class="leaf" d="M${o.from} ${c}H${o.to}"/>`);
      if (o.type === 'window') out.push(v ? `<path class="glass" d="M${c} ${o.from}V${o.to}"/>` : `<path class="glass" d="M${o.from} ${c}H${o.to}"/>`);
      if (o.leaf) out.push(`<path class="leaf" d="M${o.leaf[0]} ${o.leaf[1]}l${o.leaf[2] * (o.to - o.from)} ${o.leaf[3] * (o.to - o.from)}"/>`);
    }
    part(at, end);
  }
  for (const p of plan.furniture) if (!['picture', 'mirror', 'curtain', 'pendant', 'ceiling_light'].includes(p.type))
    out.push(`<rect class="piece" x="${p.at[0] - p.size[0] / 2}" y="${p.at[1] - p.size[1] / 2}" width="${p.size[0]}" height="${p.size[1]}" transform="rotate(${p.rot} ${p.at})"/>`);
  $('drawing').innerHTML = `<svg viewBox="-.1 -.1 ${W + .2} ${H + .2}" role="img">${out.join('')}</svg>`;
  const svg = $('drawing').firstChild, add = (tag, set, text) => {
    const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
    for (const k in set) e.setAttribute(k, set[k]);
    if (text) e.textContent = text;   // names come from plan.json: written as text, never as HTML
    svg.append(e);
    return e;
  };
  for (const r of plan.rooms) {
    const [a, b, c, d] = r.rect;
    add('rect', { class: 'room', x: a, y: b, width: c - a, height: d - b });
    add('text', { x: (a + c) / 2, y: (b + d) / 2 }, r.name);
  }
  const dot = add('g', { id: 'me' });
  dot.innerHTML = '<path d="M0 0L-.4-.9A1 1 0 0 1 .4-.9Z"/><circle r=".14"/>';
  svg.onclick = e => {
    const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(svg.getScreenCTM().inverse());
    if (roomAt(p.x, p.y)) { walkTo(p.x, p.y); $('map').close(); }
  };
  return () => dot.setAttribute('transform', `translate(${me.x} ${me.y}) rotate(${-me.yaw / RAD})`);
}
const showMe = draw();
$('open-map').onclick = () => { showMe(); $('map').showModal(); };
$('close-map').onclick = () => $('map').close();
$('prev').onclick = () => go(me.view - 1);
$('next').onclick = () => go(me.view + 1);
if (document.fullscreenEnabled) $('full').onclick = () => document.fullscreenElement ? document.exitFullscreen() : document.documentElement.requestFullscreen();
else $('full').hidden = true;
$('hint').textContent = touch ? 'Drag to look around. Tap the floor to walk there.' : 'Drag to look around. Click the floor or use W A S D to walk.';

/* ---- mouse, finger, keyboard ---- */
const ray = new T.Raycaster(), canvas = $('scene');
let press = null;
function floorAt(e) {
  const b = canvas.getBoundingClientRect();
  ray.setFromCamera(new T.Vector2((e.clientX - b.left) / b.width * 2 - 1, 1 - (e.clientY - b.top) / b.height * 2), camera);
  const hit = ray.intersectObjects(scene.children, true).find(h => !h.object.material.transparent && h.object.material.depthWrite);
  return hit && hit.point.y < .06 && hit.distance < 9 ? hit.point : null;
}
canvas.addEventListener('pointerdown', e => {
  if (press) return;
  canvas.setPointerCapture(e.pointerId);
  press = { id: e.pointerId, x: e.clientX, y: e.clientY, far: 0, at: performance.now() };
});
canvas.addEventListener('pointermove', e => {
  if (press?.id !== e.pointerId) return;
  const k = touch ? .0042 : .0025, dx = e.clientX - press.x, dy = e.clientY - press.y;
  me.toYaw += dx * k;
  me.toPitch = Math.max(-1.2, Math.min(1.2, me.toPitch + dy * k));
  press.x = e.clientX; press.y = e.clientY; press.far += Math.hypot(dx, dy);
});
canvas.addEventListener('pointerup', e => {
  if (press?.id !== e.pointerId) return;
  const p = press.far < 8 && performance.now() - press.at < 450 && floorAt(e);
  press = null;
  if (p) walkTo(p.x, p.z);
});
canvas.addEventListener('pointercancel', () => { press = null; });
const KEY = { KeyW: 'go', ArrowUp: 'go', KeyS: 'back', ArrowDown: 'back', KeyA: 'left', KeyD: 'right', ArrowLeft: 'turnLeft', ArrowRight: 'turnRight', ShiftLeft: 'run', ShiftRight: 'run' };
addEventListener('keydown', e => {
  const k = KEY[e.code];
  if (!k || e.metaKey || e.ctrlKey || e.altKey || $('map').open) return;
  keys.add(k); me.route = []; moved();
  if (e.code.startsWith('Arrow')) e.preventDefault();
});
addEventListener('keyup', e => keys.delete(KEY[e.code]));
addEventListener('blur', () => keys.clear());

/* ---- every frame ---- */
function resize() {
  renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
  renderer.setSize(innerWidth, innerHeight, false);
  camera.aspect = innerWidth / innerHeight;
  camera.fov = camera.aspect < .8 ? 76 : 62;
  camera.updateProjectionMatrix();
}
addEventListener('resize', resize);
let last = performance.now(), room = null;
function frame(now) {
  requestAnimationFrame(frame);
  const dt = Math.min(.05, (now - last) / 1000), on = k => keys.has(k) ? 1 : 0;
  last = now;
  me.toYaw += (on('turnLeft') - on('turnRight')) * 1.7 * dt;
  const f = on('go') - on('back'), s = on('right') - on('left'), size = Math.max(1, Math.hypot(f, s)), speed = (on('run') ? 3 : 1.6) / size;
  let vx = (-Math.sin(me.yaw) * f + Math.cos(me.yaw) * s) * speed, vy = (-Math.cos(me.yaw) * f - Math.sin(me.yaw) * s) * speed;
  if (me.route.length) {
    const [a, b] = me.route[0], dx = a - me.x, dy = b - me.y, d = Math.hypot(dx, dy);
    if (d < .06) me.route.shift();
    else {
      const v = Math.min(1.9, d / Math.max(dt, .001));
      vx = dx / d * v; vy = dy / d * v;
      if (!press && d > .3) { const w = Math.atan2(-dx, -dy) - me.toYaw; me.toYaw += Math.atan2(Math.sin(w), Math.cos(w)) * Math.min(1, dt * 2.6); }
    }
  }
  if (vx || vy) [me.x, me.y] = slide(me.x + vx * dt, me.y + vy * dt, me.x, me.y);
  const k = calm ? 1 : 1 - Math.exp(-dt * 16);
  me.yaw += (me.toYaw - me.yaw) * k;
  me.pitch += (me.toPitch - me.pitch) * k;
  const here = roomAt(me.x, me.y);
  if (here && here !== room) { room = here; $('where').textContent = here.name; }
  if (baked) { me.light += ((exposure[room?.id] ?? me.light) - me.light) * (1 - Math.exp(-dt * 2.2)); renderer.toneMappingExposure = 2 ** me.light; }
  camera.position.set(me.x, EYES, me.y);
  camera.rotation.set(me.pitch, me.yaw, 0);
  renderer.render(scene, camera);
}

try {
  go(0); resize();
  if (baked) {
    const { buildBaked } = await import('./baked.js');
    await buildBaked({ plan, list: baked, scene, renderer, base: BASE, progress: q => { $('progress').textContent = `Opening the tour… ${Math.round(q * 100)}%`; } });
  }
  requestAnimationFrame(frame);
  $('loading').classList.add('off');
} catch (e) {
  console.error(e);
  $('progress').textContent = 'The tour did not open. Reload the page.';
}
window.TOUR = { me, plan, go, walkTo, isFree, scene, renderer };
