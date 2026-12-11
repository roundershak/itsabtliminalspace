// PROJECT 3 — THE ENDLESS YELLOW HALLWAY
// Location: THE MERIDIAN ANNEX — a 1980s office annex, floor 1 of 1.
// No monsters, no jump scares: the architecture is the threat.
//   0.0  a taped sign: IF YOU HAVE PASSED THIS DOOR BEFORE, STOP WALKING.
//   3.2  we walk. EXIT signs point right. We turn right. Four times.
//  28.5  door 114 again — now with tally marks scratched beside it.
//  31.5  we rise through the ceiling; the tiles dissolve: an endless grid of identical lit loops.
//  41.0  we sink into one of them — and the hallway is straight now, and endless (dolly-zoom stretch).
//  46.0  the lights go out, one by one, coming toward us.  51: door 114, "YOU CAN STOP NOW."  52.6: dark.
import * as THREE from 'three';
import { GLSL_COMMON, Post, surfaceFactory, makeCamera, canvasTexture, rng, mergeGeos, textTexture, track,
  smoother, smooth, clamp, lerp, remap } from '../../engine/lib/core.js';

const A = 4.5, HW = 1.2, H = 2.6, GRID = 16, GN = 7;      // loop half-size, corridor half-width, height, grid
const SX = 1000;                                          // x of the straight corridor
const NP = 15;                                            // panels per loop (perimeter 36 m / 2.4 m)

const LIGHTING = /* glsl */`
uniform float panelI[${NP}]; uniform float uDarkK; uniform float uLast; uniform float uTime;
uniform float uDissolve; uniform vec3 uDissolveC;
vec3 gCam;
const float A = ${A.toFixed(2)}, HW = ${HW.toFixed(2)}, CH = ${H.toFixed(2)}, GRID = ${GRID.toFixed(1)}, SX = ${SX.toFixed(1)};
vec3 PANEL = vec3(1.0, .93, .66);
vec2 loopLocal(vec2 p, out vec2 id){ id = floor(p/GRID + .5); return p - id*GRID; }
// perimeter coordinate s (0..36) of the nearest point on the loop centreline
float loopS(vec2 q){
  float ds = abs(q.y - A), dw = abs(q.x + A), dn = abs(q.y + A), de = abs(q.x - A);
  float m = min(min(ds, dw), min(dn, de));
  if(m == ds) return mod(A - q.x, 36.);
  if(m == dw) return 9. + (A - q.y);
  if(m == dn) return 18. + (q.x + A);
  return 27. + (q.y + A);
}
vec2 loopPos(float s){
  s = mod(s, 36.); float side = floor(s/9.); float u = s - side*9.;
  if(side < .5) return vec2(A - u, A);
  if(side < 1.5) return vec2(-A, A - u);
  if(side < 2.5) return vec2(-A + u, -A);
  return vec2(A, -A + u);
}
float panelIntensity(int k, bool hero){ return hero ? panelI[k] : 1.; }
// diffuse light from the ceiling panels (analytic, no shadows), plus the local light level for ambient
vec3 panelLight(vec3 P, vec3 N, out float level){
  vec3 acc = vec3(0.); level = 0.;
  if(P.x > SX - 50.){
    float k0 = floor((P.z - 1.2)/2.4 + .5);
    for(int j=-3;j<=3;j++){
      float k = k0 + float(j); if(k < 0.) continue;
      float I = (k > uDarkK ? 0. : 1.) * uLast;
      vec3 lp = vec3(SX, CH - .03, 1.2 + k*2.4);
      vec3 d = lp - P; float r2 = dot(d,d); vec3 l = d*inversesqrt(r2);
      float em = pow(max(l.y, 0.), .7);
      acc += PANEL * I * 2.4 * em * max(dot(N, l), 0.) / (r2 + .35);
      level += I * exp(-r2*.06);
    }
    return acc;
  }
  vec2 id; vec2 q = loopLocal(P.xz, id);
  bool hero = id.x == 0. && id.y == 0.;
  float s = loopS(q);
  float k0 = floor((s - 1.2)/2.4 + .5);
  for(int j=-2;j<=2;j++){
    float kf = mod(k0 + float(j), ${NP}.);
    int k = int(kf + .5);
    vec2 pp = loopPos(1.2 + kf*2.4);
    vec3 lp = vec3(pp.x + id.x*GRID, CH - .03, pp.y + id.y*GRID);
    vec3 d = lp - P; float r2 = dot(d,d); vec3 l = d*inversesqrt(r2);
    float I = panelIntensity(k, hero);
    float em = pow(max(l.y, 0.), .7);
    acc += PANEL * I * 2.4 * em * max(dot(N, l), 0.) / (r2 + .35);
    level += I * exp(-r2*.06);
  }
  return acc;
}
vec3 shade(vec3 P, vec3 N, vec3 V, vec3 albedo, float rough, float spec){
  float level;
  vec3 dl = panelLight(P, N, level);
  vec3 amb = albedo * vec3(.30,.25,.11) * .55 * clamp(level, 0., 1.6);
  // ceiling/floor bounce: the corridor is a warm yellow box
  amb += albedo * vec3(.36,.30,.12) * .25 * clamp(level, 0., 1.6) * (.5 + .5*N.y);
  vec3 H = normalize(V + vec3(0.,1.,0.));
  float sp = pow(max(dot(N,H),0.), mix(300., 8., rough)) * spec * level * .4;
  return albedo*dl/PI*2.2 + amb + PANEL*sp;
}
vec3 applyFog(vec3 c, vec3 P){
  float d = length(P - gCam);
  return mix(c, vec3(.025,.022,.012), 1. - exp(-d*.0075));
}
`;

export default async function ({ renderer, width, height, format, fps }) {
  const uniforms = {
    panelI: { value: new Array(NP).fill(1) }, uDarkK: { value: 1e6 }, uLast: { value: 1 }, uTime: { value: 0 },
    uDissolve: { value: -100 }, uDissolveC: { value: new THREE.Vector3() },
  };
  const surf = (() => { const f = surfaceFactory({ lighting: LIGHTING, uniforms }); return (body, extra = {}, opts = {}) => {
    const m = f(`vec3 P = vW; gCam = cameraPosition;\n${body}`, extra, opts);
    if (opts.customShade) m.fragmentShader = m.fragmentShader.replace(/vec3 col = shade\(vW, N, V, albedo, rough, spec\) \+ emissive;/, 'vec3 col = emissive;');
    return m; }; })();

  // ---------------------------------------------------------------- materials
  const carpet = surf(/* glsl */`
    float n = fbm(P.xz*3.1);
    albedo = vec3(.40,.36,.17) * (.82 + .25*n);
    albedo *= .9 + .1*step(.5, hash12(floor(P.xz*90.)));           // pile fleck
    float stain = smoothstep(.62, .78, fbm(P.xz*.35 + 11.));          // damp patches
    albedo = mix(albedo, albedo*vec3(.62,.6,.5), stain*.8);
    rough = mix(.95, .5, stain); spec = stain*.25;
  `);
  const wallpaper = surf(/* glsl */`
    float u = abs(N.x) > .5 ? P.z : P.x;
    float pin = line1(u/.115, .09);
    albedo = mix(vec3(.80,.67,.30), vec3(.72,.59,.25), pin*.6);
    albedo *= .93 + .07*fbm(vec2(u*1.3, P.y*2.));
    // water stains creeping down from the ceiling
    float st = smoothstep(.55, .75, fbm(vec2(u*.6, P.y*.9) + 4.)) * smoothstep(1.4, 2.5, P.y);
    albedo = mix(albedo, albedo*vec3(.66,.55,.36), st);
    float base = 1. - aaStep(.11, P.y); albedo = mix(albedo, vec3(.26,.18,.10), base);
    rough = .85; spec = .03;
  `);
  const ceiling = surf(/* glsl */`
    vec2 q = P.xz/.6;
    float g = gridLine(q, vec2(.035));
    vec2 tid = floor(q);
    // tile dissolve (architectural cutaway): a wave of tiles disappearing outward from uDissolveC
    float dd = length(P.xz - uDissolveC.xz);
    if(hash12(tid + 17.)*6. + dd*.08 < uDissolve) discard;
    albedo = vec3(.80,.76,.60) * (.92 + .08*hash12(tid));
    albedo = mix(albedo, albedo*vec3(.75,.68,.45), smoothstep(.6, .8, fbm(P.xz*.5 + 2.)));
    albedo = mix(albedo, vec3(.42,.38,.28), g*.8);
    // light panels: 0.6 x 1.2 at the panel positions
    float level; float I = 0.;
    bool isPanel = false;
    if(P.x > SX - 50.){
      float k = floor((P.z - 1.2)/2.4 + .5);
      vec2 d = vec2(P.x - SX, P.z - (1.2 + k*2.4));
      if(abs(d.x) < .3 && abs(d.y) < .6 && k >= 0.){ isPanel = true; I = (k > uDarkK ? 0. : 1.) * uLast; }
    } else {
      vec2 id; vec2 lq = loopLocal(P.xz, id);
      float s = loopS(lq);
      float kf = mod(floor((s - 1.2)/2.4 + .5), ${NP}.);
      vec2 pp = loopPos(1.2 + kf*2.4);
      vec2 d = lq - pp;
      // panel long axis follows the corridor
      bool alongX = abs(abs(pp.y) - A) < .01 && abs(abs(pp.x) - A) > .01;
      vec2 hd = alongX ? vec2(.6, .3) : vec2(.3, .6);
      if(abs(d.x) < hd.x && abs(d.y) < hd.y){ isPanel = true; I = panelIntensity(int(kf + .5), id.x == 0. && id.y == 0.); }
    }
    if(!gl_FrontFacing){ // seen from above: dusty tile backs in the plenum
      albedo = vec3(.16,.14,.10) * (.8 + .4*hash12(tid)); emissive = vec3(0.);
      gl_FragColor = vec4(applyFog(albedo*.25, P), 1.); return;
    }
    if(isPanel){ vec2 c = fract(q); albedo = vec3(.9); emissive = PANEL * I * (2.6 + .4*sin(P.x*40.)*0.) ; }
  `, {}, { side: THREE.DoubleSide });
  const capMat = surf(`albedo = vec3(.55,.48,.28); emissive = vec3(.10,.085,.04);`, {}, {});
  const doorMat = surf(/* glsl */`
    albedo = vec3(.58,.42,.26) * (.85 + .15*fbm(vec2(vObj.x*4., vObj.y*60.)));
    float kick = 1. - aaStep(.22, vObj.y + 1.05);
    albedo = mix(albedo, vec3(.55,.55,.52), kick); rough = mix(.5, .3, kick); spec = .15 + kick*.3;
  `);
  const frameMat = surf(`albedo = vec3(.32,.24,.16); rough = .5; spec = .2;`);
  const metalMat = surf(`albedo = vec3(.65,.64,.6); rough = .3; spec = .7;`);
  const texMat = (tex, glow = 0) => surf(`vec4 tx = texture2D(t, vUv); if(tx.a < .3) discard; albedo = srgb2lin(tx.rgb); rough = .6; spec = .05; emissive = albedo * ${glow.toFixed(2)};`, { t: { value: tex } });
  const blackVoid = surf(`albedo = vec3(.03,.028,.02); rough = 1.;`);

  const scene = new THREE.Scene();
  scene.background = new THREE.Color(.004, .0035, .002);
  const add = (geo, mat, x = 0, y = 0, z = 0, ry = 0, parent = scene) => { const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); m.rotation.y = ry; parent.add(m); return m; };

  // ---------------------------------------------------------------- loop geometry (shared by hero + instances)
  const outer = A + HW, inner = A - HW;
  const ringFloor = (() => {
    const s = new THREE.Shape(); s.moveTo(-outer, -outer); s.lineTo(outer, -outer); s.lineTo(outer, outer); s.lineTo(-outer, outer); s.lineTo(-outer, -outer);
    const h = new THREE.Path(); h.moveTo(-inner, -inner); h.lineTo(inner, -inner); h.lineTo(inner, inner); h.lineTo(-inner, inner); h.lineTo(-inner, -inner); s.holes.push(h);
    return new THREE.ShapeGeometry(s);
  })();
  const floorGeo = ringFloor.clone().rotateX(-Math.PI / 2);
  const ceilGeo = ringFloor.clone().rotateX(Math.PI / 2).translate(0, H, 0);
  // walls: four outer walls facing inward, four inner walls facing outward
  const wallParts = [];
  for (let side = 0; side < 4; side++) {
    const ry = side * Math.PI / 2;
    const o = new THREE.PlaneGeometry(outer * 2, H).translate(0, H / 2, -outer).rotateY(ry);          // faces +z before rotation -> inward
    const i = new THREE.PlaneGeometry(inner * 2, H).rotateY(Math.PI).translate(0, H / 2, -inner).rotateY(ry); // faces -z -> outward from the block
    wallParts.push(o, i);
  }
  const wallGeo = mergeGeos(wallParts);
  const capParts = [];
  for (let side = 0; side < 4; side++) {
    const ry = side * Math.PI / 2;
    capParts.push(new THREE.BoxGeometry(outer * 2 + .3, .06, .15).translate(0, H + .03, -outer - .075).rotateY(ry));
    capParts.push(new THREE.BoxGeometry(inner * 2, .06, .15).translate(0, H + .03, -inner + .075).rotateY(ry));
  }
  const capGeo = mergeGeos(capParts);
  // hero loop
  add(floorGeo, carpet); add(ceilGeo, ceiling); add(wallGeo, wallpaper); add(capGeo, capMat);
  // the endless grid of identical loops (instanced)
  const inst = [];
  for (let i = -GN; i <= GN; i++) for (let j = -GN; j <= GN; j++) if (i || j) inst.push([i * GRID, j * GRID]);
  const mkInst = (geo, mat) => { const im = new THREE.InstancedMesh(geo, mat, inst.length); const m4 = new THREE.Matrix4();
    inst.forEach(([x, z], k) => { m4.makeTranslation(x, 0, z); im.setMatrixAt(k, m4); }); im.frustumCulled = false; scene.add(im); return im; };
  const gridMeshes = [mkInst(floorGeo, carpet), mkInst(ceilGeo, ceiling), mkInst(wallGeo, wallpaper), mkInst(capGeo, capMat)];

  // ---------------------------------------------------------------- props & signs (hero loop)
  const sign1 = canvasTexture(512, 680, (g, w, h) => {
    g.fillStyle = '#f4f1e6'; g.fillRect(0, 0, w, h);
    g.fillStyle = 'rgba(220,210,170,.55)'; g.fillRect(180, -10, 150, 60); // tape
    g.fillStyle = '#1d1d1d'; g.textAlign = 'center'; g.font = '700 58px "DejaVu Sans", sans-serif';
    ['IF YOU HAVE', 'PASSED THIS', 'DOOR BEFORE,'].forEach((l, i) => g.fillText(l, w / 2, 150 + i * 78));
    g.font = '800 82px "DejaVu Sans", sans-serif'; g.fillStyle = '#a3241c';
    g.fillText('STOP', w / 2, 470); g.fillText('WALKING.', w / 2, 560);
  });
  const tally = canvasTexture(512, 512, (g, w, h) => {
    g.clearRect(0, 0, w, h); g.strokeStyle = 'rgba(40,36,30,.85)'; g.lineCap = 'round';
    const R = rng(114); let n = 0;
    for (let row = 0; row < 6; row++) for (let grp = 0; grp < 3; grp++) {
      if (n >= 83) break;
      const x0 = 30 + grp * 150 + R() * 8, y0 = 30 + row * 80 + R() * 6;
      for (let k = 0; k < 4; k++) { g.lineWidth = 4 + R() * 2; g.beginPath(); g.moveTo(x0 + k * 24 + R() * 4, y0 + R() * 4); g.lineTo(x0 + k * 24 + R() * 6 - 3, y0 + 58 + R() * 6); g.stroke(); }
      g.beginPath(); g.moveTo(x0 - 8, y0 + 50 + R() * 6); g.lineTo(x0 + 92, y0 + 6 + R() * 6); g.stroke();
      n += 5;
    }
  }, { mipmaps: true });
  const finalSign = canvasTexture(512, 680, (g, w, h) => {
    g.fillStyle = '#f4f1e6'; g.fillRect(0, 0, w, h);
    g.fillStyle = 'rgba(220,210,170,.55)'; g.fillRect(180, -10, 150, 60);
    g.fillStyle = '#1d1d1d'; g.textAlign = 'center'; g.font = '700 74px "DejaVu Sans", sans-serif';
    ['YOU CAN', 'STOP', 'NOW.'].forEach((l, i) => g.fillText(l, w / 2, 230 + i * 120));
  });
  const plaque = (n) => textTexture(String(n), { w: 256, h: 128, bg: '#ebe7da', fg: '#1a1a1a', font: '700 86px "DejaVu Sans", sans-serif', border: '#6b6250' });
  const exitTex = canvasTexture(512, 192, (g, w, h) => {
    g.fillStyle = '#1b1310'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#ff3b2e'; g.font = '800 120px "DejaVu Sans", sans-serif'; g.textBaseline = 'middle'; g.fillText('EXIT', 40, h / 2 + 4);
    g.beginPath(); g.moveTo(370, 60); g.lineTo(450, 96); g.lineTo(370, 132); g.closePath(); g.fill(); g.fillRect(330, 84, 50, 24);
  });
  const mapTex = canvasTexture(640, 480, (g, w, h) => {
    g.fillStyle = '#f2eee2'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#1e1e1e'; g.font = '700 30px "DejaVu Sans", sans-serif'; g.fillText('EVACUATION PLAN', 30, 48);
    g.font = '400 20px "DejaVu Sans", sans-serif'; g.fillText('MERIDIAN ANNEX — FLOOR 1 OF 1', 30, 78);
    g.strokeStyle = '#2a2a2a'; g.lineWidth = 30; g.strokeRect(190, 130, 260, 260);
    g.strokeStyle = '#2d7d3a'; g.lineWidth = 4; g.setLineDash([12, 10]); g.strokeRect(190, 130, 260, 260); g.setLineDash([]);
    g.fillStyle = '#2d7d3a';
    for (const [x, y, a] of [[320, 130, 0], [450, 260, Math.PI / 2], [320, 390, Math.PI], [190, 260, -Math.PI / 2]]) { g.save(); g.translate(x, y); g.rotate(a); g.beginPath(); g.moveTo(14, 0); g.lineTo(-8, -10); g.lineTo(-8, 10); g.fill(); g.restore(); }
    g.fillStyle = '#c9271c';
    const R = rng(3);
    for (let k = 0; k < 16; k++) { const s = k / 16 * 4, side = Math.floor(s), u = s - side; const pts = [[190 + u * 260, 130], [450, 130 + u * 260], [450 - u * 260, 390], [190, 390 - u * 260]][side]; g.beginPath(); g.arc(pts[0], pts[1], 7, 0, 7); g.fill(); }
    g.font = '700 18px "DejaVu Sans", sans-serif'; g.fillText('● YOU ARE HERE', 470, 440);
    g.fillStyle = '#2d7d3a'; g.fillText('EXIT: FOLLOW THE ARROWS', 30, 440);
  });
  // door on a wall: centre (x,z) on the wall plane, wall normal direction (nx,nz) pointing into the corridor
  const doorGroup = (x, z, nx, nz, num, extraTex) => {
    const g = new THREE.Group();
    add(new THREE.BoxGeometry(1.0, 2.1, .05), doorMat, 0, 1.05, .03, 0, g);
    add(new THREE.BoxGeometry(.08, 2.18, .09), frameMat, -.54, 1.09, .03, 0, g);
    add(new THREE.BoxGeometry(.08, 2.18, .09), frameMat, .54, 1.09, .03, 0, g);
    add(new THREE.BoxGeometry(1.16, .08, .09), frameMat, 0, 2.17, .03, 0, g);
    add(new THREE.CylinderGeometry(.03, .03, .14, 10).rotateX(Math.PI / 2), metalMat, .38, 1.0, .1, 0, g);
    if (num) add(new THREE.PlaneGeometry(.22, .11), texMat(plaque(num)), 0, 1.78, .062, 0, g);
    if (extraTex) add(new THREE.PlaneGeometry(.42, .56), texMat(extraTex), 0, 1.32, .062, 0, g);
    g.position.set(x, 0, z); g.rotation.y = Math.atan2(nx, nz); scene.add(g);
    return g;
  };
  // south side (z = +A): walking -x.  Door 114 on the outer wall (z = outer, facing -z)
  const d114 = doorGroup(-1.5, outer, 0, -1, 114, sign1);
  const tallyMesh = add(new THREE.PlaneGeometry(.62, .62), texMat(tally), -1.5, .72, outer - .07, Math.PI);
  tallyMesh.visible = false;
  doorGroup(2.2, outer, 0, -1, 119);
  doorGroup(-inner + .0, 1.5, 1, 0, null).visible = false;
  // west side (x = -A): walking -z.  door 115 outer (x = -outer, facing +x); evacuation plan on inner wall
  doorGroup(-outer, 1.0, 1, 0, 115);
  add(new THREE.PlaneGeometry(.8, .6), texMat(mapTex), -inner + .01, 1.5, -1.2, Math.PI / 2);
  add(new THREE.BoxGeometry(.03, .7, .9), frameMat, -inner + .0, 1.5, -1.2);
  // north side (z = -A): walking +x.  doors 116, 117 outer (z = -outer, facing +z); a lone office chair
  doorGroup(-2.0, -outer, 0, 1, 116); doorGroup(2.6, -outer, 0, 1, 117);
  const chair = new THREE.Group();
  const chairMat = surf(`albedo = vec3(.18,.20,.24); rough = .7; spec = .1;`);
  add(new THREE.BoxGeometry(.48, .08, .46), chairMat, 0, .48, 0, 0, chair);
  add(new THREE.BoxGeometry(.46, .52, .06), chairMat, 0, .8, .22, 0, chair);
  add(new THREE.CylinderGeometry(.03, .03, .4, 8), metalMat, 0, .26, 0, 0, chair);
  for (let k = 0; k < 5; k++) { const a = k / 5 * Math.PI * 2; add(new THREE.BoxGeometry(.03, .03, .3).translate(0, .05, .15), metalMat, 0, 0, 0, a, chair); }
  chair.position.set(.4, 0, -A - .4); chair.rotation.y = .5; scene.add(chair); // facing the wall
  // east side (x = +A): walking +z.  water cooler, door 118
  doorGroup(outer, 1.6, -1, 0, 118);
  const cooler = new THREE.Group();
  add(new THREE.BoxGeometry(.32, 1.0, .32), surf(`albedo = vec3(.86,.85,.80); rough = .5; spec = .1;`), 0, .5, 0, 0, cooler);
  add(new THREE.CylinderGeometry(.14, .14, .42, 20), surf(`albedo = vec3(.35,.55,.75); rough = .1; spec = .8;`), 0, 1.22, 0, 0, cooler);
  cooler.position.set(outer - .25, 0, -2.4); scene.add(cooler);
  // EXIT signs facing you on approach to each corner, arrows pointing right (the way you turn)
  const exitMat = surf(`vec4 tx = texture2D(t, vUv); albedo = srgb2lin(tx.rgb); emissive = srgb2lin(tx.rgb)*1.6;`, { t: { value: exitTex } });
  const exitAt = (x, z, ry) => { const g = new THREE.Group(); add(new THREE.BoxGeometry(.5, .2, .06), surf(`albedo = vec3(.9);`), 0, 0, -.035, 0, g); add(new THREE.PlaneGeometry(.48, .18), exitMat, 0, 0, 0, 0, g); g.position.set(x, 2.28, z); g.rotation.y = ry; scene.add(g); };
  exitAt(-outer + .01, A, Math.PI / 2);        // end of south side (facing +x)
  exitAt(-A, -outer + .01, 0);                 // end of west side (facing +z)
  exitAt(outer - .01, -A, -Math.PI / 2);       // end of north side (facing -x)
  exitAt(A, outer - .01, Math.PI);             // end of east side (facing -z)

  // ---------------------------------------------------------------- the straight corridor (x = SX, z 0..420)
  const SL = 420;
  add(new THREE.PlaneGeometry(HW * 2, SL).rotateX(-Math.PI / 2), carpet, SX, 0, SL / 2 - 4);
  add(new THREE.PlaneGeometry(HW * 2, SL).rotateX(Math.PI / 2), ceiling, SX, H, SL / 2 - 4);
  add(new THREE.PlaneGeometry(SL, H), wallpaper, SX - HW, H / 2, SL / 2 - 4, Math.PI / 2);
  add(new THREE.PlaneGeometry(SL, H), wallpaper, SX + HW, H / 2, SL / 2 - 4, -Math.PI / 2);
  add(new THREE.PlaneGeometry(HW * 2, H), wallpaper, SX, H / 2, -4, 0);
  // doors without numbers, both walls, instanced
  const doorLeafGeo = new THREE.BoxGeometry(.05, 2.1, 1.0).translate(0, 1.05, 0);
  const frameGeo = mergeGeos([new THREE.BoxGeometry(.09, 2.18, .08).translate(0, 1.09, -.54), new THREE.BoxGeometry(.09, 2.18, .08).translate(0, 1.09, .54), new THREE.BoxGeometry(.09, .08, 1.16).translate(0, 2.17, 0)]);
  const plaqueGeo = new THREE.BoxGeometry(.012, .11, .22).translate(0, 1.78, 0);
  const sd = [];
  for (let k = 0; k < 85; k++) { sd.push([SX - HW + .03, 5 + k * 4.8, 1]); sd.push([SX + HW - .03, 7.4 + k * 4.8, -1]); }
  const blankPlaque = surf(`albedo = vec3(.86,.84,.78);`);
  for (const [geo, mat] of [[doorLeafGeo, doorMat], [frameGeo, frameMat], [plaqueGeo, blankPlaque]]) {
    const im = new THREE.InstancedMesh(geo, mat, sd.length); const m4 = new THREE.Matrix4();
    sd.forEach(([x, z, s], k) => { m4.makeTranslation(x + s * .0, 0, z); im.setMatrixAt(k, m4); }); im.frustumCulled = false; scene.add(im);
  }
  // final door 114 on the left wall (x = SX - HW) near where we stop
  

  // ---------------------------------------------------------------- title overlay
  const overlay = new THREE.Scene(); const oCam = new THREE.OrthographicCamera(-width / 2, width / 2, height / 2, -height / 2, 0, 10);
  const titleTex = canvasTexture(1024, 256, (g, w, h) => {
    g.clearRect(0, 0, w, h); g.fillStyle = '#d8cfa8'; g.textAlign = 'center';
    g.font = '500 64px "Inter Display", sans-serif'; g.letterSpacing = '14px'; g.fillText('THE MERIDIAN ANNEX', w / 2, 110);
    g.font = '400 34px "Inter Display", sans-serif'; g.fillStyle = '#8f876c'; g.fillText('floor 1 of 1', w / 2, 180);
  }, { mipmaps: false });
  const titleMat = new THREE.MeshBasicMaterial({ map: titleTex, transparent: true, opacity: 0 });
  const tw = Math.min(width * .82, 900);
  overlay.add(new THREE.Mesh(new THREE.PlaneGeometry(tw, tw / 4), titleMat));

  // ---------------------------------------------------------------- choreography
  const camera = makeCamera(format, width, height, { vfovVertical: 64, vfovHorizontal: 44, near: .03, far: 700 });
  const T = 56;
  const WALK_START = 3.2, SPEED = 1.62;
  // walking path around the loop (centreline offset slightly to keep doors framed), parameterised by distance
  const corners = [[-1.5, A], [-A, A], [-A, -A], [A, -A], [A, A], [-1.5, A]];
  const legs = []; let total = 0;
  for (let i = 0; i < corners.length - 1; i++) { const [x0, z0] = corners[i], [x1, z1] = corners[i + 1]; const L = Math.hypot(x1 - x0, z1 - z0); legs.push({ x0, z0, x1, z1, L, s0: total }); total += L; }
  const WALK_LEN = total; // 36 m
  // distance(t): ease in, constant pace, ease out onto door 114
  const WALK_END = WALK_START + WALK_LEN / SPEED + 1.4;
  const walkDist = (t) => {
    if (t <= WALK_START) return 0;
    const u = (t - WALK_START) / (WALK_END - WALK_START);
    const ramp = .06;
    // smooth start/stop with linear middle
    const f = u < ramp ? (u * u) / (2 * ramp * (1 - ramp)) : u > 1 - ramp ? 1 - ((1 - u) ** 2) / (2 * ramp * (1 - ramp)) : (u - ramp / 2) / (1 - ramp);
    return clamp(f) * WALK_LEN;
  };
  const posAt = (s) => {
    s = clamp(s, 0, WALK_LEN);
    for (const l of legs) if (s <= l.s0 + l.L + 1e-6) { const u = (s - l.s0) / l.L; return [lerp(l.x0, l.x1, u), lerp(l.z0, l.z1, u)]; }
    return corners[corners.length - 1];
  };
  // heading: smoothed look-ahead so corners are turned like a person would
  const headingAt = (s) => {
    const [x0, z0] = posAt(s - .6), [x1, z1] = posAt(s + 1.6);
    return Math.atan2(-(x1 - x0), -(z1 - z0)); // yaw (camera looks -z at yaw 0)
  };
  const unwrap = (a, ref) => { while (a - ref > Math.PI) a -= 2 * Math.PI; while (a - ref < -Math.PI) a += 2 * Math.PI; return a; };
  // panel flicker on the east side, deterministic
  const flickerK = 12; const FL0 = 20.2, FL1 = 23.4;
  const flick = (t) => { if (t < FL0 || t > FL1) return 1; const R = Math.sin(t * 91.7) * Math.sin(t * 13.1 + 1) ; return R > .35 ? .08 : R > -.2 ? 1 : .55; };
  // timing of the second half
  const T_DOOR2 = WALK_END, T_RISE0 = T_DOOR2 + 2.6, T_TOP = T_RISE0 + 5.5, T_DESC0 = T_TOP + 2.6, T_LAND = T_DESC0 + 4.2;
  const T_DARK0 = T_LAND + 2.2, T_STOP = T_LAND + 7.6, T_OUT = T_STOP + 2.4, T_TITLE = T_OUT + .9;
  const TARGET = [GRID, -GRID];          // the loop we sink into
  const TOP_H = 80;

  const steps = [];  // footstep times for the sound design
  { let ph = 0, last = -1; for (let f = 0; f < T * fps; f++) { const t = f / fps; const v = (walkDist(t + .5 / fps) - walkDist(t - .5 / fps)) * fps; const vs = t > T_LAND + .4 && t < T_STOP ? straightSpeed(t) : v; ph += vs / fps / .74; const k = Math.floor(ph); if (k !== last && vs > .2) { steps.push(+t.toFixed(3)); last = k; } } }
  function straightSpeed(t) { return 1.25 * smooth(remap(t, T_LAND + .4, T_LAND + 1.6)) * (1 - smooth(remap(t, T_STOP - 1.6, T_STOP))); }
  const straightZ = (t) => { let z = 2.2, dt = 1 / 60; for (let x = T_LAND + .4; x < t; x += dt) z += straightSpeed(x) * dt; return z; };
  const zStop = straightZ(T_STOP);
  // panels switching off, approaching the camera (indices in the straight corridor)
  const kCam = Math.floor((zStop - 1.2) / 2.4 + .5);
  doorGroup(SX + HW, zStop + .55, -1, 0, 114, finalSign);
  const darkK = (t) => { if (t < T_DARK0) return 1e6; const u = clamp((t - T_DARK0) / (T_STOP - T_DARK0)); return kCam + 1 + Math.floor(120 * Math.pow(1 - u, 2.2)); };
  const lightsOff = []; { let prev = darkK(T_DARK0); for (let f = Math.round(T_DARK0 * fps); f < T_STOP * fps; f++) { const k = darkK(f / fps); if (k < prev) { for (let j = prev - 1; j >= k; j--) lightsOff.push({ t: +(f / fps).toFixed(3), k: j, dist: +((1.2 + j * 2.4) - straightZ(f / fps)).toFixed(2) }); prev = k; } } }
  const lastFlick = (t) => { if (t < T_OUT - 1.2) return 1; if (t > T_OUT) return 0; const x = (t - (T_OUT - 1.2)) / 1.2; return (Math.sin(x * 37) > .1 ? 1 : .15) * (x < .85 ? 1 : 0); };

  function pose(t) {
    let x, y, z, yaw, pitch = -.04, roll = 0, fov = format === 'vertical' ? 64 : 44, bob = 0;
    if (t < T_DOOR2) {
      const s = walkDist(t);
      [x, z] = posAt(s);
      // offset toward the outer wall slightly (people hug walls in corridors)
      const h0 = headingAt(s);
      const hold = 1 - smoother(remap(t, WALK_START - 1.0, WALK_START + .9));        // facing door 114 at the start
      const atEnd = smoother(remap(t, T_DOOR2 - 2.2, T_DOOR2 - .2));                  // turning left to face it again
      yaw = h0;
      const faceDoor = Math.PI; // looking +z
      yaw = lerp(unwrap(yaw, faceDoor), faceDoor, Math.max(hold, atEnd));
      if (t < WALK_START) { z = A + .05 - .25 * smooth(t / WALK_START); x = -1.5; pitch = -.03; }
      const speed = (walkDist(t + .02) - walkDist(t - .02)) / .04;
      bob = speed / SPEED;
      y = 1.62;
      if (atEnd > 0) z = lerp(z, A - .25, atEnd);
      pitch = lerp(pitch, -.16, atEnd);
    } else if (t < T_TOP) {
      // look at the tally marks, then rise through the ceiling, tilting down
      x = -1.5 + .05 * smooth(remap(t, T_DOOR2, T_RISE0)); z = A - .25; yaw = Math.PI;
      const u = smoother(remap(t, T_RISE0, T_TOP));
      y = 1.62 + (TOP_H - 1.62) * Math.pow(u, 2.3);
      pitch = lerp(-.16, -Math.PI / 2 + .001, smoother(remap(t, T_RISE0 + .4, T_RISE0 + 3.2)));
      z = lerp(A - .25, A - .2, smooth(remap(t, T_RISE0, T_RISE0 + 1)));
      yaw = Math.PI + .35 * smoother(remap(t, T_RISE0 + 2, T_TOP + 2.6));
    } else if (t < T_DESC0) {
      const u = smoother(remap(t, T_TOP, T_DESC0 + 3.0));
      x = lerp(-1.5, TARGET[0] + .8, u * .5); z = lerp(A - .2, TARGET[1] + A, u * .5); y = TOP_H; pitch = -Math.PI / 2 + .001;
      yaw = Math.PI + .35 - .35 * smoother(remap(t, T_TOP, T_DESC0 + 3));
    } else if (t < T_LAND) {
      const u = smoother(remap(t, T_TOP, T_DESC0 + 3.0));
      x = lerp(-1.5, TARGET[0] + .8, Math.min(1, .5 + (u - .5))); z = lerp(A - .2, TARGET[1] + A, Math.min(1, .5 + (u - .5)));
      const v = remap(t, T_DESC0, T_LAND);
      y = lerp(TOP_H, 1.62, 1 - Math.pow(1 - smoother(v), 2.2));
      yaw = Math.PI + .35 - .35 * smoother(remap(t, T_TOP, T_DESC0 + 3));
      pitch = lerp(-Math.PI / 2 + .001, -.04, smoother(remap(t, T_LAND - 1.6, T_LAND)));
      // inside the ceiling plenum -> we are now in the straight corridor
      if (y < H + .35) { x = SX + (x - (TARGET[0] + .8)); z = 2.2 - .0; }
    } else {
      // the straight corridor: walking +z, dolly-zoom stretch, then stop beside the last door
      x = SX + .02 - .55 * smoother(remap(t, T_STOP - 1.4, T_STOP + .4)); z = straightZ(t); y = 1.62; yaw = Math.PI;
      const sp = straightSpeed(t); bob = sp / SPEED;
      const dz = smoother(remap(t, T_LAND + .6, T_STOP - .4));
      fov = lerp(format === 'vertical' ? 64 : 44, format === 'vertical' ? 98 : 74, dz);
      // turn left toward door 114 ("YOU CAN STOP NOW.")
      const turn = smoother(remap(t, T_STOP - 1.2, T_STOP + .6));
      yaw = Math.PI + turn * 1.32;
      pitch = lerp(pitch, -.07, turn);
      fov = lerp(fov, format === 'vertical' ? 66 : 46, smoother(remap(t, T_STOP - .6, T_STOP + 1.0)));
    }
    // walking life: head bob & sway, deterministic
    const ph = t * 2 * Math.PI * (SPEED / .74 / 2);
    y += Math.abs(Math.sin(ph)) * .028 * bob - .014 * bob;
    roll += Math.sin(ph) * .006 * bob + Math.sin(t * .7) * .004;
    yaw += Math.sin(t * .53) * .012 + Math.sin(ph) * .004 * bob;
    pitch += Math.sin(t * .41 + 1) * .008;
    return { x, y, z, yaw, pitch, roll, fov };
  }

  // ---------------------------------------------------------------- post
  const post = new Post(renderer, width, height, {
    bloom: { threshold: 1.0, strength: .32 },
    grade: { exposure: 1.05, lift: [.012, .010, -.004], gamma: [1.0, 1.02, .9], gain: [1.04, 1.0, .82], saturation: .82,
      vignette: .38, grain: .055, ca: .0018, contrast: 1.08, halation: .06, warp: .03 },
  });
  renderer.autoClear = true;

  function render(t, frame) {
    uniforms.uTime.value = t;
    const p = pose(t);
    camera.position.set(p.x, p.y, p.z);
    camera.rotation.set(p.pitch, p.yaw, p.roll, 'YXZ');
    if (camera.fov !== p.fov) { camera.fov = p.fov; camera.updateProjectionMatrix(); }
    camera.updateMatrixWorld();
    // hero-loop panels (east-side flicker)
    const pi = uniforms.panelI.value; for (let k = 0; k < NP; k++) pi[k] = 1; pi[flickerK] = flick(t);
    // tally marks appear for the second visit
    tallyMesh.visible = t > T_DOOR2 - 4;
    // ceiling dissolve: outward wave from the hero loop on the way up; inward return around the target on the way down
    if (t < T_DESC0 + .5) { uniforms.uDissolve.value = -2 + 24 * smooth(remap(t, T_RISE0 + 1.2, T_RISE0 + 5.4)); uniforms.uDissolveC.value.set(-1.5, 0, A); }
    else { uniforms.uDissolve.value = 24 * (1 - smooth(remap(t, T_DESC0 - .6, T_LAND - 1.3))) - 2; uniforms.uDissolveC.value.set(TARGET[0], 0, TARGET[1]); }
    uniforms.uDarkK.value = darkK(t);
    uniforms.uLast.value = lastFlick(t);
    post.render(scene, camera, frame);
    // title
    titleMat.opacity = smooth(remap(t, T_TITLE, T_TITLE + 1.2)) * (1 - smooth(remap(t, T - .9, T - .1)));
    if (titleMat.opacity > 0) { renderer.autoClear = false; renderer.setRenderTarget(null); renderer.render(overlay, oCam); renderer.autoClear = true; }
  }
  const events = { duration: T, walkStart: WALK_START, door2: T_DOOR2, rise: T_RISE0, top: T_TOP, descend: T_DESC0, land: T_LAND,
    dark0: T_DARK0, stop: T_STOP, out: T_OUT, title: T_TITLE, flicker: [FL0, FL1], steps, lightsOff,
    corners: [1, 2, 3, 4].map(i => { const s = legs[i].s0; let a = 0, b = WALK_END; for (let k = 0; k < 50; k++) { const m = (a + b) / 2; if (walkDist(m) < s) a = m; else b = m; } return +a.toFixed(3); }) };
  return { duration: T, render, events };
}
