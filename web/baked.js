// The finished tour: geometry and light come from Blender (scripts/bake.py and scripts/pack.py).
import * as T from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';

const DECODE = 'vec3 decodeLight(vec3 c){return (exp2(c*log2(2401.))-1.)/200.;}\n'; // same scale as pack.py
const bitmap = async url => {
  const r = await fetch(url);
  if (!r.ok) throw Error(`${url}: ${r.status}`);
  return createImageBitmap(await r.blob(), { colorSpaceConversion: 'none', premultiplyAlpha: 'none' });
};

export async function buildBaked({ plan, list, scene, renderer, base, progress }) {
  const loader = new GLTFLoader(), pmrem = new T.PMREMGenerator(renderer), sharp = Math.min(8, renderer.capabilities.getMaxAnisotropy());

  async function lightMap(file) {
    const t = new T.Texture(await bitmap(base + file));
    Object.assign(t, { flipY: false, channel: 1, colorSpace: T.NoColorSpace, generateMipmaps: false, minFilter: T.LinearFilter, needsUpdate: true });
    return t;
  }

  async function probe(file) {
    const b = await bitmap(base + file), c = new OffscreenCanvas(b.width, b.height).getContext('2d');
    c.drawImage(b, 0, 0);
    const p = c.getImageData(0, 0, b.width, b.height).data, f = new Float32Array(p.length), k = Math.log2(2401);
    for (let y = 0; y < b.height; y++) for (let x = 0; x < b.width; x++) {
      const i = (y * b.width + x) * 4, o = ((b.height - 1 - y) * b.width + x) * 4;
      for (let j = 0; j < 3; j++) f[o + j] = Math.min(8, (2 ** (p[i + j] / 255 * k) - 1) / 200);
      f[o + 3] = 1;
    }
    const t = new T.DataTexture(f, b.width, b.height, T.RGBAFormat, T.FloatType);
    Object.assign(t, { mapping: T.EquirectangularReflectionMapping, magFilter: T.LinearFilter, minFilter: T.LinearFilter, needsUpdate: true });
    const env = pmrem.fromEquirectangular(t).texture;
    t.dispose();
    return env;
  }

  // The light is already in the map. The probe only adds reflections, corrected for the box of the room.
  function light(material, room, perVertex) {
    const r = room.rect || [-50, -50, 50, 50], uniforms = {
      boxMin: { value: new T.Vector3(r[0], 0, r[1]) }, boxMax: { value: new T.Vector3(r[2], plan.height, r[3]) },
      probeAt: { value: new T.Vector3(...(room.probeAt || [0, 1.35, 0])) }, roomLight: { value: room.level || .1 } };
    material.onBeforeCompile = s => {
      Object.assign(s.uniforms, uniforms);
      s.vertexShader = 'varying vec3 vWorld;\n' + (perVertex ? 'attribute vec3 _light;varying vec3 vBaked;\n' : '') + s.vertexShader.replace('#include <fog_vertex>',
        `#include <fog_vertex>\nvWorld=(modelMatrix*vec4(transformed,1.)).xyz;${perVertex ? 'vBaked=_light;' : ''}`);
      s.fragmentShader = `varying vec3 vWorld;uniform vec3 boxMin,boxMax,probeAt;uniform float roomLight;${perVertex ? 'varying vec3 vBaked;' : ''}\n${DECODE}` + s.fragmentShader
        .replace('#include <envmap_physical_pars_fragment>', T.ShaderChunk.envmap_physical_pars_fragment.replace(
          'vec4 envMapColor = textureLod( envMap, envMapRotation * reflectVec, roughnessToMip( roughness ) );',
          `vec3 at=clamp(vWorld,boxMin+.01,boxMax-.01),a=(boxMin-at)/reflectVec,b=(boxMax-at)/reflectVec,m=max(a,b);
           reflectVec=normalize(at+reflectVec*min(min(m.x,m.y),m.z)-probeAt);
           vec4 envMapColor=textureLod(envMap,reflectVec,roughnessToMip(roughness));`))
        .replace('#include <lights_fragment_maps>', `
          vec3 baked=${perVertex ? 'decodeLight(vBaked)' : 'decodeLight(texture2D(lightMap,vLightMapUv).rgb)'};
          irradiance+=baked*PI*clamp(1.+.5*dot(normal-nonPerturbedNormal,normalize((viewMatrix*vec4(.3,.9,.2,0.)).xyz)),.5,1.6);
          #if defined(USE_ENVMAP)&&defined(RE_IndirectSpecular)
          radiance+=getIBLRadiance(geometryViewDir,geometryNormal,material.roughness)*clamp(dot(baked,vec3(.333))/roomLight,.12,1.);
          #endif`);
    };
    material.customProgramCacheKey = () => perVertex ? 'vertex' : 'map';
  }

  async function add(file, room, map, env) {
    const { scene: part } = await loader.loadAsync(base + file);
    part.traverse(o => {
      if (!o.isMesh) return;
      const m = o.material = o.material.clone();
      for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap']) if (m[k]) m[k].anisotropy = sharp;
      m.vertexColors = m.name.startsWith('planks'); // every board has its own shade
      if (map) m.lightMap = map;
      if (m.map && m.transparent) Object.assign(m, { transparent: false, depthWrite: true, alphaTest: .45, side: T.DoubleSide });
      m.envMap = env;
      light(m, room, !map);
    });
    scene.add(part);
  }

  async function sky(file) {
    const t = new T.Texture(await bitmap(base + file));
    Object.assign(t, { colorSpace: T.NoColorSpace, wrapS: T.RepeatWrapping, minFilter: T.LinearFilter, generateMipmaps: false, needsUpdate: true });
    const m = new T.ShaderMaterial({ side: T.BackSide, depthWrite: false, uniforms: { t: { value: t } },
      vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*vec4(mat3(viewMatrix)*position,1.);gl_Position.z=gl_Position.w*.99999;}',
      fragmentShader: `varying vec3 d;uniform sampler2D t;${DECODE}void main(){vec3 n=normalize(d);gl_FragColor=vec4(decodeLight(textureLod(t,vec2(atan(n.z,n.x)/6.2831853+.5,.5-asin(n.y)/3.14159265),0.).rgb),1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}` });
    const dome = new T.Mesh(new T.SphereGeometry(50, 48, 24), m);
    dome.frustumCulled = false; dome.renderOrder = -1;
    scene.add(dome);
  }

  let done = 0;
  const total = list.rooms.length + 1, step = () => progress(++done / total);
  await sky(list.sky); step();
  for (const r of list.rooms) {
    const room = { ...r, rect: plan.rooms.find(p => p.id === r.id)?.rect };
    const [map, env] = await Promise.all([lightMap(r.light), probe(r.probe || list.rooms[0].probe)]);
    await add(r.file, room, map, env);
    if (r.plants) await add(r.plants, room, null, env);
    if (r.id === list.rooms[0].id && list.glass) {
      const { scene: glass } = await loader.loadAsync(base + list.glass);
      glass.traverse(o => { if (o.isMesh) { o.renderOrder = 5; o.material = new T.MeshStandardMaterial({ roughness: .02, transparent: true, opacity: .06, envMap: env, envMapIntensity: .5 }); } });
      scene.add(glass);
    }
    step();
  }
}
