// Copies the parts of three.js the viewer needs into web/lib, so the site has no build step.
import { cpSync, mkdirSync } from 'node:fs';
const from = 'node_modules/three/', to = 'web/lib/';
mkdirSync(to + 'addons', { recursive: true });
for (const f of ['three.module.js', 'three.core.js']) cpSync(`${from}build/${f}`, to + f);
for (const f of ['loaders/GLTFLoader.js', 'utils/BufferGeometryUtils.js', 'utils/SkeletonUtils.js']) cpSync(`${from}examples/jsm/${f}`, `${to}addons/${f}`);
