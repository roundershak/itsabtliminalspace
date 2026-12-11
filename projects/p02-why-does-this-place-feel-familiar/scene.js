// PROJECT 2 — WHY DOES THIS PLACE FEEL FAMILIAR?
// Location: THE THRESHOLD HOUSE — a building made only of in-between rooms.
// One continuous take, driven by the narration beats:
//   A  school corridor at 4 pm (hook, threshold)  →  B  waiting room, the clock stopped at 4:40 (purpose)
//   →  C  mint stairwell climbing toward a tall window (pattern)  →  D  blush hotel corridor, sunset
//      pouring through the door at the far end (match)  →  E  that door opens onto the clouds; a lone
//      door stands there (sky)  →  through it: the school corridor again, frame-exact to frame 0 (return).
import * as THREE from 'three';
import { GLSL_COMMON, Post, surfaceFactory, makeCamera, canvasTexture, rng, wallWithHoles, mergeGeos, textTexture,
  pchip, splinePath, smoother, clamp } from '../../engine/lib/core.js';

const NW = 24, NB = 6;

const LIGHTING = /* glsl */`
#define NW ${NW}
#define NB ${NB}
uniform vec3 sunDirs[5]; uniform vec3 sunCols[5]; uniform vec3 skyAmbs[5]; uniform vec3 gndAmbs[5]; uniform vec3 fogCols[5];
uniform float fogDens[5]; uniform vec3 roomMin[5]; uniform vec3 roomMax[5];
uniform vec4 winP[NW]; uniform vec4 winR[NW]; uniform vec4 winM[NW];
uniform vec4 boxMin[NB]; uniform vec4 boxMax[NB];
uniform float uTime; uniform float uMirror;
vec3 gCam; int gZone;
int zoneOf(vec3 P){ if(P.z > -18.) return 0; if(P.z > -30.) return 1; if(P.z > -44.) return 2; if(P.z > -70.) return 3; return 4; }
float softLine(float x, float spacing, float w, float s){ float d = abs(mod(x + spacing*.5, spacing) - spacing*.5); return 1. - smoothstep(w*.5 - s, w*.5 + s, d); }
float boxHit(vec3 ro, vec3 rd, vec3 bmin, vec3 bmax){
  vec3 inv = 1./rd; vec3 t0 = (bmin - ro)*inv, t1 = (bmax - ro)*inv;
  vec3 tn = min(t0,t1), tf = max(t0,t1);
  float a = max(max(tn.x,tn.y),tn.z), b = min(min(tf.x,tf.y),tf.z);
  return (b > max(a, 0.)) ? 1. : 0.;
}
float sunMask(vec3 P, int z){
  if(z == 4) return 1.;
  vec3 L = sunDirs[z];
  float m = 0.;
  for(int i=0;i<NW;i++){
    vec4 wp = winP[i];
    if(int(wp.z + .5) != z) continue;
    float den = wp.x < .5 ? L.x : L.z;
    float t = (wp.y - (wp.x < .5 ? P.x : P.z)) / den;
    if(t <= 0. || abs(den) < 1e-4) continue;
    vec3 h = P + L*t;
    float u = wp.x < .5 ? h.z : h.x;
    vec4 r = winR[i];
    float pen = .01 + t*.012;
    float inside = smoothstep(r.x - pen, r.x + pen, u) * (1. - smoothstep(r.y - pen, r.y + pen, u))
                 * smoothstep(r.z - pen, r.z + pen, h.y) * (1. - smoothstep(r.w - pen, r.w + pen, h.y));
    vec4 mm = winM[i];
    float bars = 0.;
    if(mm.x > 0.) bars = max(softLine(u - r.x, mm.x, mm.z, pen), softLine(h.y - r.z, mm.y, mm.z, pen));
    m = max(m, inside * (1. - bars) * mm.w);
  }
  for(int i=0;i<NB;i++){ if(int(boxMin[i].w + .5) != z) continue; m *= 1. - boxHit(P, L, boxMin[i].xyz, boxMax[i].xyz); }
  return m;
}
float aoRoom(vec3 P, int z){
  if(z == 4) return 1.;
  vec3 a = P - roomMin[z], b = roomMax[z] - P;
  float dx = min(a.x, b.x), dz = min(a.z, b.z), df = a.y, dc = b.y;
  float f = .38;
  float c = exp(-dx/f)*exp(-df/f) + exp(-dz/f)*exp(-df/f) + exp(-dx/f)*exp(-dc/f)*.6 + exp(-dz/f)*exp(-dc/f)*.6 + exp(-dx/f)*exp(-dz/f)*.6;
  return 1. - .55*clamp(c, 0., 1.);
}
// warm wall sconces in the hotel corridor (zone D): both walls, every 4 m
vec3 sconces(vec3 P, vec3 N){
  vec3 acc = vec3(0.);
  float k0 = floor((-45. - P.z)/4. + .5);
  for(int j=-1;j<=1;j++){
    float k = k0 + float(j);
    if(k < 0. || k > 6.) continue;
    float z = -45. - k*4.;
    for(int s=0;s<2;s++){
      vec3 lp = vec3(s==0 ? 2.75 : 5.25, 7.0, z);
      vec3 d = lp - P; float r2 = dot(d,d);
      acc += vec3(1.,.62,.36) * 1.15 * max(dot(N, normalize(d)), 0.) / (r2 + .25);
    }
  }
  return acc;
}
vec3 shade(vec3 P, vec3 N, vec3 V, vec3 albedo, float rough, float spec){
  int z = zoneOf(P + N*.06); gZone = z;
  vec3 L = sunDirs[z];
  float m = sunMask(P + N*.03, z);
  float ndl = max(dot(N, L), 0.);
  vec3 H = normalize(L + V);
  float sp = pow(max(dot(N,H),0.), mix(700., 10., rough)) * mix(25., 1., rough) * spec;
  vec3 direct = sunCols[z] * m * ndl * (albedo/PI + sp);
  float ao = aoRoom(P, z);
  vec3 amb = albedo * mix(gndAmbs[z], skyAmbs[z], N.y*.5 + .5) * ao;
  if(z == 3) amb += albedo * sconces(P, N) * ao;
  return direct + amb;
}
vec3 applyFog(vec3 c, vec3 P){
  int z = gZone;
  float d = length(P - gCam);
  return mix(c, fogCols[z], 1. - exp(-d*fogDens[z]));
}
// pastel exterior sky used by windows (and the cloud world)
vec3 skyView(vec3 d, int z){
  vec3 L = sunDirs[z];
  float h = clamp(d.y, -.2, 1.);
  vec3 c = z >= 3 ? mix(vec3(1.0,.70,.58), vec3(.50,.52,.86), pow(max(h,0.), .55))
                  : mix(vec3(.96,.86,.80), vec3(.46,.64,.95), pow(max(h,0.), .6));
  if(z == 4) c = mix(vec3(1.0,.66,.52)*1.25, vec3(.36,.36,.72)*.95, pow(max(h,0.), .42));
  else c *= z == 3 ? 1.6 : 1.9;
  float sd = max(dot(d, L), 0.);
  c += sunCols[z] * (pow(sd, 900.)*4. + pow(sd, 12.)*.12 + pow(sd, 3.)*.04);
  return c;
}
`;

export default async function ({ renderer, width, height, format, timeline }) {
  const V3 = (x, y, z) => new THREE.Vector3(x, y, z);
  const golden = V3(-.82, .40, -.42).normalize();
  const stairSun = V3(.85, .45, -.27).normalize();
  const sunset = V3(-.06, .085, -1).normalize();
  const shared = {
    lighting: LIGHTING,
    uniforms: {
      sunDirs: { value: [golden, golden.clone(), stairSun, sunset, sunset.clone()] },
      sunCols: { value: [V3(1, .80, .58).multiplyScalar(6.5), V3(1, .78, .58).multiplyScalar(6), V3(1, .88, .72).multiplyScalar(5.5), V3(1, .58, .40).multiplyScalar(7), V3(1, .62, .45).multiplyScalar(6)] },
      skyAmbs: { value: [V3(.46, .50, .60), V3(.50, .46, .52), V3(.42, .55, .55), V3(.30, .24, .26), V3(1.0, .80, .85)] },
      gndAmbs: { value: [V3(.44, .40, .36), V3(.42, .30, .30), V3(.30, .36, .32), V3(.22, .15, .14), V3(.80, .62, .60)] },
      fogCols: { value: [V3(.72, .66, .62), V3(.72, .62, .64), V3(.62, .70, .68), V3(.60, .42, .40), V3(1.15, .80, .72)] },
      fogDens: { value: [.010, .012, .012, .016, .0012] },
      roomMin: { value: [V3(-1.6, 0, -18), V3(-6, 0, -30), V3(2.5, 0, -44), V3(2.6, 5, -70), V3(0, 0, 0)] },
      roomMax: { value: [V3(1.6, 3.2, 0.5), V3(6, 3.3, -18), V3(5.5, 9.5, -30), V3(5.4, 7.6, -44), V3(0, 0, 0)] },
      winP: { value: [] }, winR: { value: [] }, winM: { value: [] },
      boxMin: { value: [] }, boxMax: { value: [] },
      uTime: { value: 0 }, uMirror: { value: 0 },
    },
  };
  // ----- windows (axis 0: plane x = c, u = z ; axis 1: plane z = c, u = x)
  const W = (axis, c, zone, u0, u1, v0, v1, mu = 0, mv = 0, bw = .06, tr = .92) => {
    shared.uniforms.winP.value.push(new THREE.Vector4(axis, c, zone, mu));
    shared.uniforms.winR.value.push(new THREE.Vector4(Math.min(u0, u1), Math.max(u0, u1), v0, v1));
    shared.uniforms.winM.value.push(new THREE.Vector4(mu, mv, bw, tr));
  };
  const winsA = []; for (let i = 0; i < 6; i++) { const zc = -2.4 - i * 2.9; winsA.push([zc + 1.05, zc - 1.05]); W(0, -1.6, 0, zc - 1.05, zc + 1.05, .95, 2.65, .7, .85, .05); }
  const winsB = []; for (let i = 0; i < 4; i++) { const zc = -20 - i * 2.6; winsB.push([zc + 1.1, zc - 1.1]); W(0, -6, 1, zc - 1.1, zc + 1.1, .55, 2.95, 1.1, 1.2, .07); }
  W(0, 5.5, 2, -40.5, -33.5, 3.0, 8.6, 1.4, 1.4, .07);                  // stairwell tall window
  W(1, -70, 3, 3.4, 4.6, 5.0, 7.2, 0, 0, 0, 1.0);                       // open door at the end of the hotel corridor
  while (shared.uniforms.winP.value.length < NW) W(0, 0, 9, 0, 0, 0, 0);
  // ----- occluders: chair rows in the waiting room
  const rowsX = [-1.2, -2.9, -4.6];
  for (const x of rowsX) { shared.uniforms.boxMin.value.push(new THREE.Vector4(x - .28, .38, -27.2, 1)); shared.uniforms.boxMax.value.push(new THREE.Vector4(x + .32, .88, -20.8, 1)); }
  while (shared.uniforms.boxMin.value.length < NB) { shared.uniforms.boxMin.value.push(new THREE.Vector4(0, 0, 0, 9)); shared.uniforms.boxMax.value.push(new THREE.Vector4(0, 0, 0, 9)); }

  const base = surfaceFactory(shared);
  const surf = (body, extra = {}, opts = {}) => {
    const m = base(/* glsl */`
      vec3 P = vW; gCam = cameraPosition;
      if(uMirror > .5){ P.y = -P.y; N.y = -N.y; gCam.y = -gCam.y; V = normalize(gCam - P); if(P.y < -.01) discard; }
      gZone = zoneOf(P + N*.06);
      ${body}`, extra, opts);
    m.fragmentShader = m.fragmentShader.replace('vec3 col = shade(vW,', 'vec3 col = shade(P,').replace('applyFog(col, vW)', 'applyFog(col, P)');
    if (opts.customShade) m.fragmentShader = m.fragmentShader.replace(/vec3 col = shade\(P, N, V, albedo, rough, spec\) \+ emissive;/, 'vec3 col = emissive;');
    return m;
  };

  const scene = new THREE.Scene();
  const world = new THREE.Group(); scene.add(world);
  const add = (geo, mat, x = 0, y = 0, z = 0, ry = 0, parent = world) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.y = ry; parent.add(m); return m; };
  const box = (w, h, d, mat, x, y, z, ry = 0) => add(new THREE.BoxGeometry(w, h, d), mat, x, y, z, ry);
  const floor = (x0, x1, z0, z1, y, mat) => add(new THREE.PlaneGeometry(x1 - x0, z1 - z0).rotateX(-Math.PI / 2), mat, (x0 + x1) / 2, y, (z0 + z1) / 2);
  const ceil = (x0, x1, z0, z1, y, mat) => add(new THREE.PlaneGeometry(x1 - x0, z1 - z0).rotateX(Math.PI / 2), mat, (x0 + x1) / 2, y, (z0 + z1) / 2);
  // wall on plane z = c spanning x0..x1, facing +z (dir=1) or -z (dir=-1); holes in world x
  const wallZ = (x0, x1, c, y0, h, dir, mat, holes = []) => {
    const hl = holes.map(o => dir > 0 ? { ...o, u0: o.x0 - x0, u1: o.x1 - x0, v0: o.v0 - y0, v1: o.v1 - y0 } : { ...o, u0: x1 - o.x1, u1: x1 - o.x0, v0: o.v0 - y0, v1: o.v1 - y0 });
    return add(wallWithHoles(x1 - x0, h, hl), mat, dir > 0 ? x0 : x1, y0, c, dir > 0 ? 0 : Math.PI);
  };
  // wall on plane x = c spanning z0..z1 (z0 < z1), facing +x (dir=1) or -x (dir=-1); holes in world z
  const wallX = (z0, z1, c, y0, h, dir, mat, holes = []) => {
    const hl = holes.map(o => dir > 0 ? { ...o, u0: z1 - o.z1, u1: z1 - o.z0, v0: o.v0 - y0, v1: o.v1 - y0 } : { ...o, u0: o.z0 - z0, u1: o.z1 - z0, v0: o.v0 - y0, v1: o.v1 - y0 });
    return add(wallWithHoles(z1 - z0, h, hl), mat, c, y0, dir > 0 ? z1 : z0, dir > 0 ? Math.PI / 2 : -Math.PI / 2);
  };

  // ------------------------------------------------------------------ materials
  const reflScale = .5;
  const reflRT = new THREE.WebGLRenderTarget(Math.ceil(width * reflScale), Math.ceil(height * reflScale), { type: THREE.HalfFloatType });
  const res = { value: new THREE.Vector2(width, height) };
  const terrazzo = surf(/* glsl */`
    vec2 q = P.xz;
    float seams = max(line1(q.x/1.6 + .5, .012/1.6), line1(q.y/1.6, .012/1.6));
    float fl = step(.93, hash12(floor(q*55.))) ;
    float fl2 = step(.96, hash12(floor(q*31.) + 3.));
    albedo = vec3(.80,.76,.70) * (.95 + .05*fbm(q*.6));
    albedo = mix(albedo, vec3(.48,.56,.58), fl*.6); albedo = mix(albedo, vec3(.86,.62,.56), fl2*.5);
    albedo = mix(albedo, vec3(.55,.52,.48), seams);
    rough = .22; spec = .35;
    // planar reflection (rendered only while the camera is in the corridor)
    vec2 suv = gl_FragCoord.xy / res;
    float F = .04 + .96*pow(1. - max(dot(N, V), 0.), 5.);
    vec3 refl = texture2D(tRefl, suv + vec2(fbm(q*3.)-.5, 0.)*.004).rgb;
    emissive = refl * mix(.10, .55, F) * (1. - seams*.7) * uReflOn;
  `, { tRefl: { value: reflRT.texture }, res, uReflOn: { value: 1 } });
  const wallA = surf(/* glsl */`
    float lower = 1. - aaStep(1.15, P.y);
    albedo = mix(vec3(.90,.86,.78), vec3(.56,.78,.70), lower);
    float rail = 1. - smoothstep(.0, .025, abs(P.y - 1.17));
    albedo = mix(albedo, vec3(.92,.90,.86), rail);
    rough = mix(.8, .35, lower); spec = mix(.03, .2, lower);
    float base = 1. - aaStep(.12, P.y); albedo = mix(albedo, vec3(.30,.40,.38), base);
  `);
  const ceilTiles = surf(/* glsl */`
    vec2 q = P.xz / .6;
    float g = gridLine(q, vec2(.03));
    albedo = vec3(.86,.85,.82) * (.95 + .05*vnoise(P.xz*20.));
    // switched-off fluorescent panels every 2.4 m
    vec2 pq = vec2(fract(P.x/1.2 + .5), fract((P.z + .3)/2.4));
    float panel = step(.25, pq.x)*step(pq.x, .75)*step(.0, pq.y)*step(pq.y, .25);
    albedo = mix(albedo, vec3(.92,.94,.96), panel);
    albedo = mix(albedo, vec3(.6), g*.5);
    emissive = vec3(.85,.9,1.)*panel*.06;
  `);
  const lockerMat = surf(/* glsl */`
    // a bank of lockers: 0.38 m doors, vents, handles
    float u = P.z / .38;
    float seam = line1(u, .025);
    float v = P.y;
    vec2 cell = vec2(fract(u), v);
    float vent = 0.;
    for(int i=0;i<3;i++){ float y = 1.62 - float(i)*.05; vent += (1. - smoothstep(.006, .012, abs(v - y))) * step(.25, cell.x) * step(cell.x, .75); }
    float handle = (1. - smoothstep(.03, .04, abs(cell.x - .82))) * (1. - smoothstep(.06, .07, abs(v - 1.05)));
    albedo = vec3(.46,.63,.80) * (.94 + .06*hash11(floor(u)));
    albedo *= 1. - seam*.6 - vent*.55;
    albedo = mix(albedo, vec3(.75,.75,.72), handle);
    rough = .4; spec = .2;
    if(abs(N.x) < .5) { albedo = vec3(.40,.56,.72); }
  `);
  const windowExt = surf(/* glsl */`
    int z = zoneOf(P);
    vec3 dir = -V;
    vec3 c = skyView(normalize(vec3(dir.x, max(dir.y, .02), dir.z)), z);
    // soft, out-of-focus trees and a far rooftop
    float ty = 1.55 + fbm(vec2(P.z*.45 + P.x*.45, 1.)) * 1.3;
    float tree = smoothstep(ty + .25, ty - .25, P.y);
    c = mix(c, vec3(.62,.80,.62)*1.4*(.8 + .4*fbm(P.zy*1.7 + P.x)), tree*.75);
    emissive = c;
  `, {}, { customShade: true });
  const frameWhite = surf(`albedo = vec3(.90,.89,.86); rough = .5; spec = .1;`);
  const doorLeaf = surf(/* glsl */`
    albedo = vec3(.82,.78,.70); rough = .5; spec = .1;
    vec2 q = vUv; // panel moulding
    float pm = max(line1(vObj.x*3. + .5, .04), line1(vObj.y*2.2 + .5, .04));
    albedo *= 1. - pm*.12;
  `);
  const carpetB = surf(/* glsl */`
    vec2 q = P.xz / .3;
    float dot_ = 1. - smoothstep(.10, .16, length(fract(q) - .5));
    albedo = vec3(.62,.42,.44) * (.9 + .1*fbm(P.xz*8.)) ;
    albedo = mix(albedo, vec3(.70,.52,.52), dot_*.5);
    rough = .95; spec = 0.;
  `);
  const plasterB = surf(/* glsl */`
    albedo = vec3(.90,.86,.82) * (.97 + .03*fbm(P.zy*2.));
    float skirt = 1. - aaStep(.1, P.y); albedo = mix(albedo, vec3(.55,.40,.42), skirt);
  `);
  const chairSeat = surf(`albedo = vec3(.95,.62,.66); rough = .35; spec = .3;`);
  const chrome = surf(`albedo = vec3(.62,.62,.64); rough = .2; spec = 1.;`);
  const mintWall = surf(/* glsl */`
    albedo = mix(vec3(.80,.88,.84), vec3(.62,.80,.74), 1. - aaStep(1.1, P.y - stairY(P.z)));
    rough = .7; spec = .05;
  `, {}, { decl: `float stairY(float z){ return clamp((-31.5 - z)/10., 0., 1.)*5.; }` });
  const concrete = surf(/* glsl */`
    albedo = vec3(.74,.73,.70) * (.9 + .1*fbm(P.xz*3. + P.y));
    // dark anti-slip nosing on each step edge
    float nose = 0.;
    if(P.z < -31.4 && P.z > -41.6 && N.y > .5){ float f = fract((-31.5 - P.z)/ (10./29.)); nose = 1. - smoothstep(.10, .14, f); }
    albedo = mix(albedo, vec3(.25,.28,.30), nose);
    rough = .8; spec = .05;
  `);
  const wood = surf(`albedo = vec3(.55,.38,.26) * (.85 + .15*fbm(vec2(P.x*2., P.z*30.))); rough = .4; spec = .25;`);
  const carpetD = surf(/* glsl */`
    // hotel carpet: diamond lattice in teal / coral on cream, with a border
    float ax = abs(P.x - 4.);
    vec2 q = vec2((P.x - 4.)*1.6, P.z*1.6);
    vec2 r = vec2(q.x + q.y, q.x - q.y) * .7071;
    vec2 f = abs(fract(r) - .5);
    float dia = smoothstep(.36, .33, max(f.x, f.y));
    float inner = smoothstep(.20, .17, max(f.x, f.y));
    vec3 c = vec3(.86,.78,.66);
    c = mix(c, vec3(.28,.56,.56), dia);
    c = mix(c, vec3(.90,.52,.46), inner);
    float border = smoothstep(1.02, 1.0, ax) * smoothstep(.86, .88, ax);
    c = mix(c, vec3(.26,.42,.44), smoothstep(.98, 1.0, ax));
    c = mix(c, vec3(.92,.64,.54), border);
    albedo = c * (.9 + .1*fbm(P.xz*10.)); rough = .95; spec = 0.;
  `);
  const wallpaperD = surf(/* glsl */`
    float y = P.y - 5.;
    float u = abs(N.x) > .5 ? P.z : P.x;
    float stripe = line1(u/.18, .12);
    albedo = mix(vec3(.88,.72,.70), vec3(.93,.80,.76), stripe);
    float wains = 1. - aaStep(1.0, y);
    vec3 wc = vec3(.94,.92,.88) * (1. - .15*max(line1(u/.9, .03), line1((y - .15)/.7, .03))*step(.1, y));
    albedo = mix(albedo, wc, wains);
    float rail = 1. - smoothstep(.0, .03, abs(y - 1.02)); albedo = mix(albedo, vec3(.97), rail);
    float crown = aaStep(2.45, y); albedo = mix(albedo, vec3(.97,.95,.92), crown);
    rough = .75; spec = .04;
  `);
  const ceilD = surf(`albedo = vec3(.92,.88,.82); rough = .9; spec = 0.;`);
  const sconceMat = surf(`albedo = vec3(1.,.9,.8); emissive = vec3(1.,.70,.45)*2.4;`, {}, {});
  const brass = surf(`albedo = vec3(.78,.60,.30); rough = .25; spec = .8;`);
  const doorD = surf(/* glsl */`
    albedo = vec3(.60,.42,.36) * (.9 + .1*fbm(vec2(vUv.x*3., vUv.y*40.)));
    float pm = max(line1(vUv.x*3. + .5, .05), line1(vUv.y*4. + .5, .03));
    albedo *= 1. - pm*.2; rough = .45; spec = .2;
  `);
  // sky dome and cloud sea for E (and seen through the corridor door)
  const skyMat = surf(/* glsl */`
    vec3 d = normalize(vW - cameraPosition);
    vec3 c = skyView(d, 4);
    // high wisps
    float w = fbm(d.xz/(d.y + .15) * 1.2 + vec2(uTime*.01, 0.));
    c = mix(c, vec3(1.2,.95,.95)*1.4, smoothstep(.55, .85, w) * smoothstep(.05, .3, d.y) * .5);
    emissive = c;
  `, {}, { customShade: true, side: THREE.BackSide });
  const cloudMat = surf(/* glsl */`
    vec2 q = P.xz * .045 + vec2(uTime*.004, 0.);
    float h = fbm(q) + .5*fbm(q*2.7 + 3.1);
    vec2 e = vec2(.02, 0.);
    float hx = fbm(q + e.xy) + .5*fbm((q + e.xy)*2.7 + 3.1), hz = fbm(q + e.yx) + .5*fbm((q + e.yx)*2.7 + 3.1);
    vec3 n = normalize(vec3(-(hx - h)/e.x*.35, 1., -(hz - h)/e.x*.35));
    vec3 L = sunDirs[4];
    float lit = clamp(dot(n, normalize(L + vec3(0., .35, 0.))) * .8 + .35, 0., 1.4);
    vec3 c = mix(vec3(.52,.42,.62), vec3(1.25,.92,.80), lit) * (.85 + .3*smoothstep(.6, 1.1, h));
    float d = length(P.xz - gCam.xz);
    vec3 hz_ = skyView(normalize(vec3(P.x - gCam.x, 0.02, P.z - gCam.z)), 4);
    c = mix(c, hz_, smoothstep(60., 300., d));
    emissive = c;
  `, {}, { customShade: true });

  // ------------------------------------------------------------------ A: school corridor  (x -1.6..1.6, z 0.5..-18, h 3.2)
  const floorA = floor(-1.6, 1.6, -18, 0.5, 0, terrazzo);
  ceil(-1.6, 1.6, -18, 0.5, 3.2, ceilTiles);
  wallX(-18, 0.5, -1.6, 0, 3.2, 1, wallA, winsA.map(([z1, z0]) => ({ z0, z1, v0: .95, v1: 2.65 })));
  wallX(-18, 0.5, 1.6, 0, 3.2, -1, wallA);
  wallZ(-1.6, 1.6, 0.5, 0, 3.2, -1, wallA); // back wall (the portal arrives here)
  for (const [z1, z0] of winsA) {
    add(new THREE.PlaneGeometry(z1 - z0, 1.7), windowExt, -1.75, 1.8, (z0 + z1) / 2, Math.PI / 2);
    box(.22, .05, z1 - z0 + .1, frameWhite, -1.52, .94, (z0 + z1) / 2);
    // mullions
    for (const k of [1, 2]) box(.06, 1.7, .05, frameWhite, -1.6, 1.8, z0 + (z1 - z0) * k / 3);
    box(.06, .05, z1 - z0, frameWhite, -1.6, 1.8, (z0 + z1) / 2);
  }
  // lockers along the right wall
  box(.42, 1.85, 16.4, lockerMat, 1.39, .925 + .08, -9.2);
  box(.44, .08, 16.4, frameWhite, 1.38, .04, -9.2);
  // double doors at the end (open) into the waiting room
  wallZ(-1.6, 1.6, -18, 0, 3.2, 1, wallA, [{ x0: -.85, x1: .85, v0: 0, v1: 2.3 }]);
  const leafGeo = new THREE.BoxGeometry(.84, 2.28, .05).translate(.42, 1.14, 0);
  for (const s of [-1, 1]) { const l = add(leafGeo, doorLeaf, s * .85, 0, -18.02); l.rotation.y = s > 0 ? Math.PI + 1.2 : -1.2; }
  const signWR = textTexture('WAITING ROOM', { w: 512, h: 96, bg: '#2f5d62', fg: '#f3efe6', font: '600 54px "Inter Display", sans-serif' });
  add(new THREE.PlaneGeometry(1.4, .26), surf(`emissive = srgb2lin(texture2D(t, vUv).rgb)*.9;`, { t: { value: signWR } }, { customShade: true }), 0, 2.62, -17.97);

  // ------------------------------------------------------------------ B: waiting room  (x -6..6, z -18..-30, h 3.3)
  floor(-6, 6, -30, -18, 0, carpetB);
  ceil(-6, 6, -30, -18, 3.3, ceilTiles);
  wallZ(-6, 6, -18, 0, 3.3, -1, plasterB, [{ x0: -.85, x1: .85, v0: 0, v1: 2.3 }]);
  wallZ(-6, 6, -30, 0, 3.3, 1, plasterB, [{ x0: 3.4, x1: 4.6, v0: 0, v1: 2.2 }]);
  wallX(-30, -18, -6, 0, 3.3, 1, plasterB, winsB.map(([z1, z0]) => ({ z0, z1, v0: .55, v1: 2.95 })));
  wallX(-30, -18, 6, 0, 3.3, -1, plasterB);
  for (const [z1, z0] of winsB) {
    add(new THREE.PlaneGeometry(z1 - z0, 2.4), windowExt, -6.15, 1.75, (z0 + z1) / 2, Math.PI / 2);
    box(.1, 2.4, .07, frameWhite, -6, 1.75, (z0 + z1) / 2);
    box(.1, .07, z1 - z0, frameWhite, -6, 1.75, (z0 + z1) / 2);
    box(.3, .06, z1 - z0 + .1, frameWhite, -5.9, .53, (z0 + z1) / 2);
  }
  // chair rows facing the windows
  const chairParts = [];
  for (let i = 0; i < 9; i++) {
    const z = -21.1 - i * .7;
    const seat = new THREE.BoxGeometry(.5, .06, .58).translate(0, .45, z); chairParts.push(seat);
    const back = new THREE.BoxGeometry(.06, .45, .58).translate(.26, .72, z); back.rotateZ(0); chairParts.push(back);
  }
  const rowGeo = mergeGeos(chairParts);
  const legParts = [new THREE.BoxGeometry(.06, .42, .06).translate(0, .21, -21), new THREE.BoxGeometry(.06, .42, .06).translate(0, .21, -27), new THREE.BoxGeometry(.05, .05, 6.4).translate(0, .4, -24)];
  const legGeo = mergeGeos(legParts);
  for (const x of rowsX) { add(rowGeo, chairSeat, x, 0, 0); add(legGeo, chrome, x, 0, 0); }
  // the clock — stopped at 4:40
  const clockTex = canvasTexture(256, 256, (g, w) => {
    g.fillStyle = '#f6f1e7'; g.beginPath(); g.arc(128, 128, 124, 0, 7); g.fill();
    g.lineWidth = 8; g.strokeStyle = '#3a3a3a'; g.stroke();
    for (let i = 0; i < 12; i++) { const a = i / 12 * Math.PI * 2; g.lineWidth = i % 3 ? 3 : 6; g.beginPath(); g.moveTo(128 + Math.sin(a) * 100, 128 - Math.cos(a) * 100); g.lineTo(128 + Math.sin(a) * 114, 128 - Math.cos(a) * 114); g.stroke(); }
    const hand = (a, l, wd) => { g.lineWidth = wd; g.lineCap = 'round'; g.beginPath(); g.moveTo(128, 128); g.lineTo(128 + Math.sin(a) * l, 128 - Math.cos(a) * l); g.stroke(); };
    hand((4 + 40 / 60) / 12 * Math.PI * 2, 58, 7); hand(40 / 60 * Math.PI * 2, 92, 5);
    g.strokeStyle = '#c9524f'; hand(0.6, 96, 2);
  });
  add(new THREE.CircleGeometry(.32, 48), surf(`albedo = srgb2lin(texture2D(t, vUv).rgb); rough = .3; spec = .2;`, { t: { value: clockTex } }), 1.4, 2.35, -29.96, 0);
  // queue ticket display "07" and STAIRS sign above the exit
  const ticket = textTexture('07', { w: 256, h: 128, bg: '#1b0d0d', fg: '#ff5a4a', font: '700 96px "DejaVu Sans Mono", monospace' });
  add(new THREE.PlaneGeometry(.55, .28), surf(`emissive = srgb2lin(texture2D(t, vUv).rgb)*2.2;`, { t: { value: ticket } }, { customShade: true }), -1.6, 2.5, -29.97);
  const stairsTex = textTexture('STAIRS', { w: 512, h: 128, bg: '#e9e4da', fg: '#2c3a3a', font: '700 74px "Inter Display", sans-serif' });
  add(new THREE.PlaneGeometry(.9, .22), surf(`albedo = srgb2lin(texture2D(t, vUv).rgb);`, { t: { value: stairsTex } }), 4, 2.45, -29.97);
  // a fake plant in the corner
  const plant = new THREE.Group();
  add(new THREE.CylinderGeometry(.28, .22, .5, 20), frameWhite, 0, .25, 0, 0, plant);
  const leafMat = surf(`albedo = vec3(.30,.52,.32); rough = .6; spec = .1;`, {}, { side: THREE.DoubleSide });
  const R = rng(9);
  for (let i = 0; i < 26; i++) { const l = add(new THREE.SphereGeometry(.16, 8, 6).scale(1, .25, .55), leafMat, (R() - .5) * .5, .7 + R() * .9, (R() - .5) * .5, R() * 6, plant); l.rotation.z = (R() - .5) * 1.2; }
  plant.position.set(5.3, 0, -19); world.add(plant);

  // ------------------------------------------------------------------ C: stairwell  (x 2.5..5.5, z -30..-44)
  floor(2.5, 5.5, -31.5, -30, 0, concrete);
  const stepN = 29, run = 10 / stepN, rise = 5 / stepN;
  const steps = [];
  for (let i = 0; i < stepN; i++) steps.push(new THREE.BoxGeometry(3, rise * (i + 1), run).translate(4, rise * (i + 1) / 2, -31.5 - run * (i + .5)));
  add(mergeGeos(steps), concrete);
  floor(2.5, 5.5, -44, -41.5, 5, concrete);
  ceil(2.5, 5.5, -44, -30, 9.5, surf(`albedo = vec3(.85,.88,.86);`));
  wallX(-44, -30, 2.5, 0, 9.5, 1, mintWall);
  wallX(-44, -30, 5.5, 0, 9.5, -1, mintWall, [{ z0: -40.5, z1: -33.5, v0: 3.0, v1: 8.6 }]);
  add(new THREE.PlaneGeometry(7, 5.6), windowExt, 5.65, 5.8, -37, -Math.PI / 2);
  for (let k = 1; k < 5; k++) box(.07, 5.6, .06, frameWhite, 5.5, 5.8, -40.5 + k * 1.4);
  for (let k = 1; k < 4; k++) box(.07, .06, 7, frameWhite, 5.5, 3 + k * 1.4, -37);
  wallZ(2.5, 5.5, -30, 0, 9.5, -1, mintWall, [{ x0: 3.4, x1: 4.6, v0: 0, v1: 2.2 }]);
  wallZ(2.5, 5.5, -44, 0, 9.5, 1, mintWall, [{ x0: 3.4, x1: 4.6, v0: 5, v1: 7.2 }]);
  // handrail along the left wall following the stair pitch
  const railCurve = new THREE.LineCurve3(new THREE.Vector3(2.62, .95, -31.5), new THREE.Vector3(2.62, 5.95, -41.5));
  add(new THREE.TubeGeometry(railCurve, 2, .035, 8), wood);
  const floor4 = textTexture('4', { w: 128, h: 128, bg: '#2f5d62', fg: '#f3efe6', font: '700 96px "Inter Display", sans-serif' });
  add(new THREE.PlaneGeometry(.3, .3), surf(`albedo = srgb2lin(texture2D(t, vUv).rgb);`, { t: { value: floor4 } }), 4.9, 6.6, -43.97);

  // ------------------------------------------------------------------ D: hotel corridor  (x 2.6..5.4, y 5..7.6, z -44..-70)
  floor(2.6, 5.4, -70, -44, 5, carpetD);
  ceil(2.6, 5.4, -70, -44, 7.6, ceilD);
  const doorHolesL = [], doorHolesR = [];
  const doorZ = [-47, -51, -55, -59, -63, -67];
  for (const z of doorZ) { doorHolesL.push({ z0: z - .5, z1: z + .5, v0: 5, v1: 7.15 }); doorHolesR.push({ z0: z - 2.5, z1: z - 1.5, v0: 5, v1: 7.15 }); }
  wallX(-70, -44, 2.6, 5, 2.6, 1, wallpaperD, doorHolesL);
  wallX(-70, -44, 5.4, 5, 2.6, -1, wallpaperD, doorHolesR);
  wallZ(2.6, 5.4, -44, 5, 2.6, -1, wallpaperD, [{ x0: 3.4, x1: 4.6, v0: 5, v1: 7.2 }]);
  wallZ(2.6, 5.4, -70, 5, 2.6, 1, wallpaperD, [{ x0: 3.4, x1: 4.6, v0: 5, v1: 7.2 }]);
  let room = 401;
  const allDoors = [...doorZ.map(z => [2.6, z, 1]), ...doorZ.map(z => [5.4, z - 2, -1])].sort((a, b) => b[1] - a[1]);
  for (const [x, z, s] of allDoors) {
    add(new THREE.BoxGeometry(.04, 2.15, 1.0), doorD, x - s * .04, 6.075, z);
    box(.08, 2.25, .08, frameWhite, x, 6.12, z - .54); box(.08, 2.25, .08, frameWhite, x, 6.12, z + .54); box(.08, .08, 1.16, frameWhite, x, 7.2, z);
    const n = textTexture(String(room++), { w: 256, h: 128, bg: null, fg: '#d9b46a', font: '600 84px "DejaVu Serif", serif' });
    add(new THREE.PlaneGeometry(.22, .11), surf(`vec4 tx = texture2D(t, vUv); if(tx.a < .4) discard; albedo = srgb2lin(tx.rgb); rough = .25; spec = .9;`, { t: { value: n } }), x + s * .01, 6.75, z, s > 0 ? Math.PI / 2 : -Math.PI / 2);
    add(new THREE.SphereGeometry(.035, 10, 8), brass, x + s * .08, 6.0, z + .35);
  }
  // a "do not disturb" sign on one door
  const dnd = textTexture('PLEASE DO NOT DISTURB', { w: 256, h: 512, bg: '#f2e6c9', fg: '#7a4a3a', font: '600 30px "DejaVu Serif", serif', draw: (g) => { g.fillStyle = '#7a4a3a'; g.beginPath(); g.arc(128, 70, 40, 0, 7); g.fill(); g.fillStyle = '#f2e6c9'; g.beginPath(); g.arc(128, 70, 28, 0, 7); g.fill(); } });
  add(new THREE.PlaneGeometry(.11, .24), surf(`albedo = srgb2lin(texture2D(t, vUv).rgb);`, { t: { value: dnd } }), 2.67, 6.1, -59.33, Math.PI / 2);
  // sconces
  for (let k = 0; k < 7; k++) for (const [x, ry] of [[2.66, Math.PI / 2], [5.34, -Math.PI / 2]]) {
    add(new THREE.CylinderGeometry(.09, .13, .22, 16, 1, true, 0, Math.PI), sconceMat, x, 7.0, -45 - k * 4, ry);
  }

  // ------------------------------------------------------------------ E: the clouds
  add(new THREE.SphereGeometry(420, 48, 24), skyMat, 4, 5, -84);
  add(new THREE.PlaneGeometry(900, 900).rotateX(-Math.PI / 2), cloudMat, 4, 4.55, -200);
  // the lone door
  const lone = new THREE.Group();
  const jamb = new THREE.BoxGeometry(.12, 2.32, .18);
  add(jamb, frameWhite, -.66, 1.16, 0, 0, lone); add(jamb, frameWhite, .66, 1.16, 0, 0, lone);
  add(new THREE.BoxGeometry(1.44, .12, .18), frameWhite, 0, 2.26, 0, 0, lone);
  const leaf = add(new THREE.BoxGeometry(1.2, 2.2, .05).translate(.6, 1.1, 0), doorLeaf, -.6, 0, -.02, 0, lone);
  leaf.rotation.y = 1.9; // swung open, away from us
  add(new THREE.CylinderGeometry(1.4, 1.8, .5, 32), cloudMat, 0, -.1, 0, 0, lone);
  lone.position.set(4, 5.0, -84); world.add(lone);
  // portal surface in the door opening
  const portalRT = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType });
  const portalMat = new THREE.ShaderMaterial({
    uniforms: { t: { value: portalRT.texture }, res },
    vertexShader: `void main(){ gl_Position = projectionMatrix*modelViewMatrix*vec4(position,1.); }`,
    fragmentShader: `uniform sampler2D t; uniform vec2 res; void main(){ gl_FragColor = vec4(texture2D(t, gl_FragCoord.xy/res).rgb, 1.); }`,
  });
  const portal = add(new THREE.PlaneGeometry(1.2, 2.2), portalMat, 4, 6.1, -84.01);
  const PORTAL_OFFSET = new THREE.Vector3(-4, -5, 84.5); // E door  ->  A back door

  // ------------------------------------------------------------------ camera path & timing
  const pts = [
    [0, 1.6, 0], [0, 1.6, -4], [0.05, 1.6, -9], [-0.05, 1.6, -14], [0, 1.6, -17.2], [0.1, 1.6, -19.5],
    [1.6, 1.6, -23], [3.4, 1.6, -26.8], [4, 1.6, -29], [4, 1.6, -30.8],
    [4, 2.2, -32.6], [4, 4.0, -36.2], [4, 5.8, -39.8], [4, 6.6, -42.0], [4, 6.6, -43.6], [4, 6.6, -46],
    [4, 6.6, -55], [4, 6.6, -64], [4, 6.6, -69.2], [4, 6.62, -72], [4, 6.62, -76], [4, 6.6, -80], [4, 6.6, -84.5],
  ];
  const path = splinePath(pts);
  const S = path.length;
  const sAtZ = (z) => { for (let i = 0; i <= 4000; i++) { const u = i / 4000; if (path.curve.getPointAt(u).z <= z) return u * S; } return S; };
  const beat = Object.fromEntries((timeline?.beats || []).map(b => [b.id, b]));
  const T = timeline?.duration || 54.5;
  const tb = (id, fallback) => beat[id] ? beat[id].end : fallback;
  // anchors: (time, distance) — doors are crossed exactly on the beat changes
  const anchors = [
    [0, 0],
    [tb('threshold', 11.9), sAtZ(-18)],
    [tb('purpose', 20.3), sAtZ(-30)],
    [tb('pattern', 29.5), sAtZ(-44)],
    [tb('match', 44.2), sAtZ(-70)],
    [T, S],
  ];
  const dist = pchip(anchors.map(a => a[0]), anchors.map(a => a[1]));
  const sDoorE = sAtZ(-84);

  const camera = makeCamera(format, width, height, { vfovVertical: 70, vfovHorizontal: 46, near: .03, far: 900 });
  const portalCam = camera.clone();

  // ------------------------------------------------------------------ post
  const volumetric = LIGHTING + /* glsl */`
    vec3 inscatter(vec3 ro, vec3 rd, float tmax, float jit){
      float Tm = min(tmax, 40.); const int STEPS = 26; float dt = Tm/float(STEPS);
      vec3 acc = vec3(0.);
      for(int i=0;i<STEPS;i++){
        vec3 p = ro + rd*(float(i) + jit)*dt;
        int z = zoneOf(p);
        if(z == 4) break;
        float g = .45, mu = dot(rd, sunDirs[z]);
        float ph = (1.-g*g)/pow(1. + g*g - 2.*g*mu, 1.5) * .08;
        float dens = .05 * (.7 + .6*vnoise3(p*1.3 + vec3(0., uTime*.05, 0.)));
        acc += sunCols[z] * sunMask(p, z) * dens * ph * dt;
      }
      return acc;
    }`;
  const post = new Post(renderer, width, height, {
    volumetric, volUniforms: shared.uniforms, volScale: .5,
    bloom: { threshold: 1.1, strength: .42 },
    grade: { exposure: .95, lift: [.045, .025, .055], gamma: [1.02, 1.0, 1.0], gain: [1.03, .99, .97], saturation: .92,
      vignette: .28, grain: .04, ca: .0022, contrast: .96, halation: .12, warp: .02 },
  });

  const up = new THREE.Vector3(0, 1, 0);
  const tmpM = new THREE.Matrix4();
  function poseAt(s) {
    const p = path.at(clamp(s / S, 0, 1));
    const ahead = s + 3.2;
    let look;
    if (ahead <= S) look = path.at(ahead / S); else look = p.clone().add(new THREE.Vector3(0, 0, -(ahead - s)));
    // the first metres and the final approach look straight down -z so the loop is frame-exact
    return { p, look };
  }
  function render(t, frame) {
    shared.uniforms.uTime.value = t;
    const s = clamp(dist(t), 0, S);
    const { p, look } = poseAt(s);
    // gentle drift that vanishes at both ends of the loop
    const env = Math.sin(Math.PI * clamp(t / T)) ** 2;
    const sway = [Math.sin(t * .63) * .035 * env, Math.sin(t * .47 + 1) * .025 * env];
    camera.position.copy(p);
    camera.position.x += sway[0]; camera.position.y += sway[1];
    // in the waiting room the gaze drifts left to the empty chairs facing the sunlit windows, then back to the exit
    const bStart = tb('threshold', 11.9), bEnd = tb('purpose', 20.3);
    const pan = smoother(clamp((t - bStart + .6) / 2.4)) * (1 - smoother(clamp((t - (bEnd - 3.6)) / 2.6)));
    look.lerp(new THREE.Vector3(-3.2, 1.05, -24.5), pan * .85);
    camera.lookAt(look.x + sway[0] * .5, look.y + sway[1] * .3 - .05, look.z);
    camera.rotation.z += Math.sin(t * .31) * .008 * env;
    // passed through the lone door?  ->  we are in the school corridor again
    const throughPortal = s > sDoorE;
    if (throughPortal) camera.position.add(PORTAL_OFFSET);
    camera.updateMatrixWorld();
    const inE = !throughPortal && p.z < -66;
    portal.visible = inE;
    const mirrorPass = (cam) => {
      world.scale.y = -1; world.updateMatrixWorld(true); floorA.visible = false;
      shared.uniforms.uMirror.value = 1;
      renderer.setRenderTarget(reflRT); renderer.clear(); renderer.render(scene, cam);
      shared.uniforms.uMirror.value = 0; world.scale.y = 1; world.updateMatrixWorld(true); floorA.visible = true;
    };
    if (inE) {
      portalCam.copy(camera); portalCam.position.add(PORTAL_OFFSET); portalCam.updateMatrixWorld();
      portal.visible = false;
      mirrorPass(portalCam); terrazzo.uniforms.uReflOn.value = 1;
      post.renderHDR(scene, portalCam, frame, portalRT);
      portal.visible = true;
    }
    // planar floor reflection for the terrazzo corridor
    const inA = camera.position.z > -20;
    terrazzo.uniforms.uReflOn.value = inA ? 1 : 0;
    if (inA) mirrorPass(camera);
    post.render(scene, camera, frame);
  }
  // event times for the sound design (door crossings, the portal)
  const timeAtS = (target) => { let a = 0, b = T; for (let i = 0; i < 60; i++) { const m = (a + b) / 2; if (dist(m) < target) a = m; else b = m; } return (a + b) / 2; };
  const events = { doorAB: timeAtS(sAtZ(-18)), doorBC: timeAtS(sAtZ(-30)), stairsTop: timeAtS(sAtZ(-41.5)), doorCD: timeAtS(sAtZ(-44)),
    doorDE: timeAtS(sAtZ(-70)), portal: timeAtS(sDoorE), duration: T };
  return { duration: T, render, events };
}
