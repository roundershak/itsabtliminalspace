// PROJECT 1 — THE SUMMER THAT NEVER ENDED
// Location: THE HALCYON BATHS — an endless glass-roofed natatorium built from identical 20 m bays.
// Discovery: the same pink swim ring floats in every bay; the 20-second glide is a perfect loop.
// Lighting is analytic: sunlight is traced through the gabled glass roof grid, the arched side
// windows and the column line, so floor shadows, caustics and volumetric shafts all agree.
import * as THREE from 'three';
import { GLSL_COMMON, Post, surfaceFactory, makeCamera, canvasTexture, rng } from '../../engine/lib/core.js';

const BAY = 20, LOOP = 20, WATER_Y = -0.1, POOL_FLOOR = -1.7;

const LIGHTING = /* glsl */`
uniform vec3 sunDir; uniform vec3 sunCol; uniform float uPhase; uniform float uMirror; uniform float uMirrorY;
vec3 gCam;
const float HW = 17.0, EAVE = 10.5, RIDGE = 18.0, BAYL = 20.0, WY = ${WATER_Y.toFixed(3)}, PX = 9.0, PFLOOR = ${POOL_FLOOR.toFixed(3)};
float roofY(float x){ return EAVE + (RIDGE-EAVE)*(1. - abs(x)/HW); }
float softLine(float x, float spacing, float w, float s){ float d = abs(mod(x + spacing*.5, spacing) - spacing*.5); return 1. - smoothstep(w*.5 - s, w*.5 + s, d); }
// ---- water surface waves: integer temporal harmonics of the 20 s loop => perfectly periodic
vec2 waveGrad(vec2 p){
  vec2 g = vec2(0.);
  for(int i=0;i<9;i++){
    float fi = float(i);
    float ang = fi*2.399 + .3; vec2 d = vec2(cos(ang), sin(ang));
    float k = 1.1 + fi*.83; float n = 3. + mod(fi*5., 7.);
    float a = .010 / (1. + fi*.35);
    float ph = k*dot(d,p) - n*uPhase + fi*1.7;
    g += a*k*d*cos(ph);
  }
  return g;
}
// caustic web — ridged noise drifting on a closed loop in time
float caustic(vec2 p){
  vec2 o1 = vec2(cos(uPhase), sin(uPhase))*.9, o2 = vec2(cos(-2.*uPhase+1.), sin(-2.*uPhase+1.))*.6;
  float a = vnoise(p*1.15 + o1), b = vnoise(p*1.6 - o2 + 7.3), c = vnoise(p*2.3 + o2*.7 + 3.1);
  float r = (1. - abs(a*2.-1.)) * (1. - abs(b*2.-1.)) * (.7 + .6*(1. - abs(c*2.-1.)));
  return pow(r, 3.2)*3.2;
}
// glazing pattern of the roof: two long lantern strips per slope running the length of the hall,
// interrupted only by the ribs — sunlight falls as long converging beams down the pool.
float glazeX(float ax, float pen){
  return smoothstep(3.6 - pen, 3.6 + pen, ax) * (1. - smoothstep(6.0 - pen, 6.0 + pen, ax))
       + smoothstep(9.6 - pen, 9.6 + pen, ax) * (1. - smoothstep(12.0 - pen, 12.0 + pen, ax));
}
float roofGlass(vec3 h, float pen){
  float ax = abs(h.x);
  float rib = softLine(h.z, 10., .5, pen);
  float mull = max(softLine(ax - 3.6, 1.2, .05, pen), softLine(h.z, 1.6, .06, pen));
  float pane = .88 + .12*hash12(floor(vec2(ax/1.2, h.z/1.6)));
  return glazeX(ax, pen) * (1. - max(rib, mull)) * pane;
}
// sunlight visibility through the building envelope (windows, glass roof, column shadows)
float sunMask(vec3 P){
  vec3 L = sunDir;
  float m = 1.;
  // columns at x = ±12, every 10 m: approximate cylinder shadow test
  for(int s=0;s<2;s++){
    float cx = s==0 ? -12. : 12.;
    float t = (cx - P.x)/L.x;
    if(t > 0.){ vec3 h = P + L*t; float zc = floor(h.z/10. + .5)*10.;
      float d = abs(h.z - zc) * length(L.xz)/max(abs(L.x),1e-3);
      if(h.y < roofY(cx)) m *= smoothstep(.22, .22 + .03 + t*.01, d); }
  }
  // side wall (the one facing the sun)
  float sx = L.x < 0. ? -HW : HW;
  float tw = (sx - P.x)/L.x;
  vec3 hw = P + L*tw;
  if(hw.y < EAVE){
    // tall arched windows centred at z = -5 + 10k, width 3.4, sill 1.4, spring 6.2, arch radius 1.7
    float zl = mod(hw.z + 5., 10.) - 5.;
    float pen = .02 + tw*.009;
    float inX = 1. - smoothstep(1.7 - pen, 1.7 + pen, abs(zl));
    float inY = smoothstep(1.4 - pen, 1.4 + pen, hw.y) * (1. - smoothstep(6.2 - pen, 6.2 + pen, hw.y));
    float arch = 1. - smoothstep(1.7 - pen, 1.7 + pen, length(vec2(zl, max(hw.y - 6.2, 0.))));
    float win = max(inX*inY, arch*step(6.2, hw.y)*smoothstep(1.4,1.5,hw.y));
    float bars = softLine(zl, 1.7, .07, pen) + softLine(hw.y - 1.4, 1.2, .07, pen);
    return m * win * (1. - clamp(bars,0.,1.)) * .85;
  }
  // gabled glass roof
  float k = (RIDGE-EAVE)/HW; float best = 1e9; vec3 hr = vec3(0.);
  for(int i=0;i<2;i++){
    float sg = i==0 ? 1. : -1.;
    float den = L.y + k*sg*L.x;
    float t = (EAVE + k*HW - k*sg*P.x - P.y) / den;
    vec3 h = P + L*t;
    if(t > 0. && h.x*sg >= -1e-3 && t < best){ best = t; hr = h; }
  }
  float pen = .015 + best*.0085;
  return m * roofGlass(hr, pen);
}
vec3 skyCol(vec3 d){
  float h = max(d.y, 0.);
  vec3 c = mix(vec3(.70,.83,1.0), vec3(.16,.38,.90), pow(h, .45)) * 1.35;
  vec2 cp = d.xz/(d.y + .12) * .55;
  float cl = fbm(cp + vec2(cos(uPhase), sin(uPhase))*.05 + vec2(3.1, 1.7));
  cl = smoothstep(.48, .78, cl) * smoothstep(.0, .25, d.y);
  c = mix(c, vec3(1.,.98,.95)*1.9, cl*.9);
  float sd = max(dot(d, sunDir), 0.);
  c += sunCol * (pow(sd, 1800.)*14. + pow(sd, 40.)*.2);
  return c;
}
float ao(vec3 P, vec3 N){
  float a = 1.;
  a *= .55 + .45*smoothstep(0., 1.6, HW - abs(P.x) + P.y*.4);                 // floor / wall junction
  if(P.y < WY + .05) a *= .6 + .4*smoothstep(0., 1.2, min(PX - abs(P.x), P.y - PFLOOR)); // pool tank corners
  return a;
}
vec3 skyAmb(vec3 N){ return mix(vec3(.62,.52,.42)*.34, vec3(.55,.70,1.0)*.52, N.y*.5 + .5); }
vec3 shade(vec3 P, vec3 N, vec3 V, vec3 albedo, float rough, float spec){
  float m = sunMask(P + N*.04);
  float ndl = max(dot(N, sunDir), 0.);
  vec3 H = normalize(sunDir + V);
  float sp = pow(max(dot(N,H),0.), mix(900., 12., rough)) * mix(40., 1., rough) * spec;
  vec3 direct = sunCol * m * ndl * (albedo/PI + sp);
  vec3 amb = albedo * skyAmb(N) * ao(P,N);
  vec3 bounce = albedo * vec3(1.,.90,.76) * .26 * (.55 - N.y*.45) ;
  // turquoise light bouncing off the pool onto nearby surfaces
  float nearPool = smoothstep(4., 0., abs(P.x) - PX) * smoothstep(6., 0., P.y);
  bounce += albedo * vec3(.25,.75,.85) * .22 * nearPool * (.6 + .4*caustic(P.xz*.5 + P.y));
  return direct + amb + bounce;
}
vec3 applyFog(vec3 c, vec3 P){
  float d = length(P - gCam);
  float f = 1. - exp(-d*.0042 - max(d - 110., 0.)*.02);
  return mix(c, vec3(.62,.66,.70)*.9, f);
}
`;

export default async function ({ renderer, width, height, format, fps, params }) {
  const shared = {
    lighting: LIGHTING,
    uniforms: {
      sunDir: { value: new THREE.Vector3(-.50, .82, -.26).normalize() },
      sunCol: { value: new THREE.Vector3(1., .88, .70).multiplyScalar(params.sun ?? 9) },
      uPhase: { value: 0 }, uMirror: { value: 0 }, uMirrorY: { value: WATER_Y },
    },
  };
  // patched factory: mirror-aware world position P (for the planar water reflection pass)
  const base = surfaceFactory(shared);
  const surf = (body, extra = {}, opts = {}) => {
    const m = base(/* glsl */`
      vec3 P = vW; gCam = cameraPosition;
      if(uMirror > .5){ P.y = 2.*uMirrorY - P.y; N.y = -N.y; gCam.y = 2.*uMirrorY - gCam.y; V = normalize(gCam - P); if(P.y < uMirrorY - .01) discard; }
      ${body}`, extra, opts);
    m.fragmentShader = m.fragmentShader.replace('vec3 col = shade(vW,', 'vec3 col = shade(P,').replace('applyFog(col, vW)', 'applyFog(col, P)');
    if (opts.customShade) m.fragmentShader = m.fragmentShader.replace(/vec3 col = shade\(P, N, V, albedo, rough, spec\) \+ emissive;/, 'vec3 col = emissive;');
    return m;
  };

  const scene = new THREE.Scene();
  scene.background = new THREE.Color().setRGB(.62 * .9, .66 * .9, .70 * .9, THREE.LinearSRGBColorSpace);
  const world = new THREE.Group(); scene.add(world);
  const Z0 = 70, Z1 = -420; // geometry extent along z
  const LEN = Z0 - Z1, ZC = (Z0 + Z1) / 2;
  const box = (w, h, d, mat, x, y, z, parent = world) => { const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat); m.position.set(x, y, z); parent.add(m); return m; };

  // ---------------------------------------------------------------- materials
  const deckMat = surf(/* glsl */`
    vec2 q = P.xz / .6;
    float g = gridLine(q, vec2(.045));
    vec2 id = floor(q);
    float v = hash12(id);
    albedo = vec3(.86,.84,.79) * (.93 + .07*v);
    albedo = mix(albedo, vec3(.58,.60,.58), g*.8);
    // wet sheen near the pool edge
    float wet = smoothstep(2.4, .3, abs(P.x) - 9.);
    rough = mix(.55, .12, wet*(.6 + .4*fbm(P.xz*.7)));
    spec = .5*wet + .05;
    // blue mosaic edge band
    float band = smoothstep(.0, .02, abs(P.x) - 9.35) * (1. - smoothstep(.62, .64, abs(P.x) - 9.35));
    vec2 mq = P.xz/.12; float mg = gridLine(mq, vec2(.12));
    vec3 mos = mix(vec3(.05,.33,.55), vec3(.10,.52,.68), hash12(floor(mq)));
    albedo = mix(albedo, mix(mos, vec3(.75), mg*.7), band);
  `);
  const tankMat = surf(/* glsl */`
    // underwater tiles with caustics, fake refraction and turquoise absorption
    vec3 Pr = P;
    vec2 wg = waveGrad(P.xz);
    float depth = WY - P.y;
    vec2 tc = abs(N.y) > .5 ? P.xz : (abs(N.x) > .5 ? vec2(P.z, P.y) : vec2(P.x, P.y));
    tc += wg * depth * 3.5;
    vec2 q = tc / .25;
    float g = gridLine(q, vec2(.07));
    albedo = vec3(.80,.90,.92) * (.94 + .06*hash12(floor(q)));
    // dark-blue lane-free decoration: a band at the top of the walls and a long racing-line motif
    if(abs(N.y) < .5 && P.y > WY - .45) albedo = mix(vec3(.04,.25,.48), vec3(.08,.40,.60), hash12(floor(q)));
    float stripe = (1. - smoothstep(.22, .26, abs(P.x))) * step(.5, N.y);
    albedo = mix(albedo, vec3(.05,.22,.45), stripe);
    albedo = mix(albedo, vec3(.42,.55,.58), g*.75);
    // light: sun refracted into the water
    vec3 Lr = normalize(vec3(sunDir.x/1.33, sunDir.y, sunDir.z/1.33));
    float lpath = depth / max(Lr.y, .2);
    vec3 S = P + Lr*lpath; // exit point at the surface
    float m = sunMask(vec3(S.x, WY + .01, S.z));
    // the swim ring's shadow on the floor (one ring per bay)
    vec2 rc = vec2(2.2, floor((S.z + 14.)/BAYL + .5)*BAYL - 14.);
    float rd = length(S.xz - rc);
    m *= mix(1., .25, smoothstep(.16, .06, abs(rd - .55)));
    float ca = caustic(S.xz*1.1) ;
    vec3 Ein = sunCol * m * (.35 + ca) * max(dot(N, Lr), 0.) / PI;
    Ein += skyAmb(N) * .55 * ao(P, N);
    vec3 c = albedo * Ein;
    // view path inside water
    vec3 rd0 = normalize(P - gCam);
    float tw = (WY - gCam.y) / rd0.y;
    float vpath = gCam.y > WY ? length(P - (gCam + rd0*tw)) : length(P - gCam);
    vec3 sig = vec3(.42, .075, .062);
    c *= exp(-sig * (vpath + lpath));
    c += vec3(.05, .42, .48) * 1.1 * (1. - exp(-.28*vpath));
    emissive = c;
  `, {}, { customShade: true });
  const plasterMat = surf(/* glsl */`
    albedo = vec3(.88,.85,.79) * (.96 + .04*fbm(P.yz*.8));
    // turquoise dado tiles to 1.3 m
    if(P.y < 1.3){ vec2 q = vec2(P.z, P.y)/.15; float g = gridLine(q, vec2(.08));
      albedo = mix(vec3(.30,.66,.68)*(.92+.08*hash12(floor(q))), vec3(.85), g*.6); rough = .25; spec = .3; }
    if(abs(P.y - 1.33) < .04) albedo = vec3(.92);
  `);
  const whiteMat = surf(`albedo = vec3(.90,.89,.86); rough = .45; spec = .15;`);
  const steelMat = surf(`albedo = vec3(.92,.92,.90); rough = .5; spec = .2;`);
  const chromeMat = surf(`albedo = vec3(.55,.57,.6); rough = .15; spec = 1.2;`);
  const roofMat = surf(/* glsl */`
    // white coffered roof with long glazed lantern strips — sky seen through the glass
    float ax = abs(P.x);
    float fwx = fwidth(ax);
    float inBand = glazeX(ax, fwx);
    float mull = max(line1((ax - 3.6)/1.2, .05/1.2), line1(P.z/1.6, .06/1.6));
    vec3 dir = -V;
    float pane = .88 + .12*hash12(floor(vec2(ax/1.2, P.z/1.6)));
    vec3 glass = skyCol(dir) * pane;
    float coffer = max(line1(ax/1.8, .07), line1(P.z/2.5, .07));
    vec3 inner = vec3(1.,.90,.76)*.34 + skyAmb(N)*.25;
    vec3 panel = vec3(.86,.84,.80) * inner * (1. - coffer*.3);
    vec3 frame = vec3(.9) * inner * 1.2;
    emissive = mix(panel, mix(glass, frame, mull), inBand);
  `, {}, { customShade: true, side: THREE.DoubleSide });
  const windowMat = surf(/* glsl */`
    // exterior seen through the tall arched windows: overexposed garden + sky
    vec3 dir = -V;
    vec3 ext = skyCol(normalize(vec3(dir.x, max(dir.y, .02) + .05, dir.z)));
    float trees = fbm(vec2(P.z*.35, P.y*.6) + 4.) ;
    float th = 3.4 + trees*2.2;
    ext = mix(ext, vec3(.55,.75,.45)*2.4*(.7 + .5*fbm(P.zy*2.)), smoothstep(th + .2, th - .2, P.y) * .8);
    float zl = mod(P.z + 5., 10.) - 5.;
    float bars = max(line1(zl/1.7 + .5, .07/1.7), line1((P.y - 1.4)/1.2, .07/1.2));
    emissive = mix(ext * 1.15, vec3(.85)*1.1, bars);
  `, {}, { customShade: true });
  const ringMat = surf(/* glsl */`
    float a = atan(vObj.z, vObj.x);
    float st = step(0., sin(a*4.));
    albedo = mix(vec3(.98,.42,.55), vec3(.97,.95,.92), st);
    rough = .3; spec = .4;
  `);
  const loungerMat = surf(/* glsl */`
    albedo = vec3(.95,.95,.93); rough = .35; spec = .25;
    float sl = line1(vObj.x/.09, .25); albedo *= 1. - sl*.25;
  `);
  const towelMat = surf(`albedo = vec3(.98,.80,.38); float s = step(.5, fract(vObj.x*6.)); albedo = mix(albedo, vec3(.97,.95,.9), s); rough = .9; spec = .0;`);
  const planterMat = surf(`albedo = vec3(.82,.80,.76); rough = .6; spec = .05;`);
  const trunkMat = surf(`albedo = vec3(.42,.34,.26) * (.8 + .3*fract(vObj.y*4.)); rough = .9; spec = 0.;`);
  const frondTex = canvasTexture(256, 1024, (g, w, h) => {
    g.clearRect(0, 0, w, h);
    const R = rng(7);
    for (let i = 0; i < 46; i++) {
      const y = 40 + i * 21, len = 118 * Math.sin(Math.PI * (0.12 + 0.86 * i / 46)) + 10;
      for (const s of [-1, 1]) {
        g.save(); g.translate(w / 2, y); g.rotate(s * (0.95 + R() * .15) + Math.PI / 2 * (s < 0 ? 0 : 0));
        const grd = g.createLinearGradient(0, 0, len, 0);
        grd.addColorStop(0, '#3f7a35'); grd.addColorStop(1, '#6fae4a');
        g.fillStyle = grd; g.beginPath(); g.moveTo(0, -3); g.quadraticCurveTo(len * .5, -9, len, 0); g.quadraticCurveTo(len * .5, 6, 0, 3); g.fill();
        g.restore();
      }
    }
    g.fillStyle = '#5b7f33'; g.fillRect(w / 2 - 4, 0, 8, h);
  });
  const frondMat = surf(/* glsl */`
    vec4 tx = texture2D(frondTex, vUv);
    if(tx.a < .45) discard;
    albedo = srgb2lin(tx.rgb) * 1.05; rough = .55; spec = .08;
    // light passing through the leaf
    float m = sunMask(P);
    emissive = albedo * sunCol * m * max(dot(-N, sunDir), 0.) * .18;
  `, { frondTex: { value: frondTex } }, { side: THREE.DoubleSide });

  // ---------------------------------------------------------------- architecture
  // deck strips
  for (const s of [-1, 1]) {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(8, LEN).rotateX(-Math.PI / 2), deckMat);
    m.position.set(s * 13, 0, ZC); world.add(m);
  }
  // pool tank: floor + side walls (open ends — the pool runs the full length of the hall)
  const tankFloor = new THREE.Mesh(new THREE.PlaneGeometry(18, LEN).rotateX(-Math.PI / 2), tankMat);
  tankFloor.position.set(0, POOL_FLOOR, ZC); world.add(tankFloor);
  for (const s of [-1, 1]) {
    const w = new THREE.Mesh(new THREE.PlaneGeometry(LEN, -POOL_FLOOR).rotateY(-s * Math.PI / 2), tankMat);
    w.position.set(s * 9, POOL_FLOOR / 2, ZC); world.add(w);
    box(.34, .06, LEN, whiteMat, s * 9.17, .03, ZC); // coping
    box(.34, .02, LEN, whiteMat, s * 9.17, -.012, ZC);
  }
  // side walls with arched windows (wall built from pieces around the openings)
  const wallH = 10.5;
  const winShape = new THREE.Shape();
  winShape.moveTo(-1.7, 1.4); winShape.lineTo(1.7, 1.4); winShape.lineTo(1.7, 6.2); winShape.absarc(0, 6.2, 1.7, 0, Math.PI, false); winShape.lineTo(-1.7, 1.4);
  const wallShape = new THREE.Shape(); wallShape.moveTo(-5, 0); wallShape.lineTo(5, 0); wallShape.lineTo(5, wallH); wallShape.lineTo(-5, wallH); wallShape.lineTo(-5, 0);
  wallShape.holes.push(winShape);
  const wallGeo = new THREE.ShapeGeometry(wallShape, 24);
  const winGeo = new THREE.ShapeGeometry(winShape, 24);
  for (const s of [-1, 1]) for (let z = 60; z > Z1; z -= 10) {
    const w = new THREE.Mesh(wallGeo, plasterMat); w.rotation.y = -s * Math.PI / 2; w.position.set(s * 17, 0, z - 5); world.add(w);
    const g = new THREE.Mesh(winGeo, windowMat); g.rotation.y = -s * Math.PI / 2; g.position.set(s * 17.25, 0, z - 5); world.add(g);
    // window reveal (depth)
    box(.25, .12, 3.6, whiteMat, s * 17.1, 1.34, z - 5);
  }
  // cornice / eave beam
  for (const s of [-1, 1]) box(.8, .5, LEN, whiteMat, s * 16.8, 10.4, ZC);
  // gabled glass roof
  for (const s of [-1, 1]) {
    const k = (18 - 10.5) / 17, slopeLen = Math.hypot(17, 7.5);
    const g = new THREE.PlaneGeometry(slopeLen, LEN).rotateX(-Math.PI / 2);
    const m = new THREE.Mesh(g, roofMat);
    m.rotation.z = s * Math.atan(k) * -1;
    m.position.set(s * 8.5, 10.5 + 7.5 / 2, ZC); world.add(m);
  }
  // columns + arched roof ribs every 10 m
  const colGeo = new THREE.CylinderGeometry(.22, .22, 1, 20);
  for (let z = 60; z > Z1; z -= 10) {
    for (const s of [-1, 1]) {
      const h = 10.5 + 7.5 * (1 - 12 / 17);
      const c = new THREE.Mesh(colGeo, steelMat); c.scale.y = h; c.position.set(s * 12, h / 2, z); world.add(c);
      const base = new THREE.Mesh(new THREE.CylinderGeometry(.34, .38, .35, 20), whiteMat); base.position.set(s * 12, .17, z); world.add(base);
      // rib: from wall top to ridge along slope, plus a curved haunch
      const rl = Math.hypot(17, 7.5);
      const rib = new THREE.Mesh(new THREE.BoxGeometry(rl, .55, .32), steelMat);
      rib.rotation.z = -s * Math.atan(7.5 / 17); rib.position.set(s * 8.5, 10.5 + 3.75 - .35, z); world.add(rib);
      const tie = new THREE.Mesh(new THREE.BoxGeometry(5, .2, .2), steelMat); tie.position.set(s * 14.5, roofTie(s), z); world.add(tie);
    }
    box(24, .12, .12, steelMat, 0, 12.0, z); // long tie rod across the hall
  }
  function roofTie() { return 12.0; }
  // ridge beam
  box(.5, .5, LEN, steelMat, 0, 17.8, ZC);

  // ---------------------------------------------------------------- furniture & plants (periodic per bay)
  const loungerGeo = (() => {
    const parts = [];
    const add = (w, h, d, x, y, z, rz = 0) => { const g = new THREE.BoxGeometry(w, h, d); g.rotateZ(rz); g.translate(x, y, z); parts.push(g); };
    add(1.45, .06, .68, .25, .36, 0);
    add(.72, .06, .68, -.78, .62, 0, -.75);
    for (const [x, z] of [[.85, .3], [.85, -.3], [-.55, .3], [-.55, -.3]]) add(.05, .36, .05, x, .18, z);
    return mergeGeos(parts);
  })();
  const palms = [];
  const R = rng(3);
  for (let bay = -3; bay < 16; bay++) {
    const z0 = -bay * BAY;
    for (const s of [-1, 1]) {
      const zs = s < 0 ? [-2.5, -7.8, -12.6, -17.6] : [-3.4, -8.2, -13.4];
      for (const dz of zs) {
        const l = new THREE.Mesh(loungerGeo, loungerMat);
        l.position.set(s * 10.9, 0, z0 + dz); l.rotation.y = s > 0 ? Math.PI : 0; world.add(l);
      }
      if (s > 0) { const t = new THREE.Mesh(new THREE.BoxGeometry(1.3, .025, .6), towelMat); t.position.set(10.95, .4, z0 - 8.2); world.add(t); }
      // palms in planters, between the columns near the windows
      for (const dz of [-5, -15]) {
        const p = makePalm(R, frondMat, trunkMat, planterMat);
        p.position.set(s * 14.6, 0, z0 + dz); p.rotation.y = s * .7 + dz; world.add(p);
      }
      // pool ladder
      const lad = new THREE.Group();
      for (const dz of [-.3, .3]) {
        const tube = new THREE.Mesh(new THREE.TorusGeometry(.32, .025, 8, 24, Math.PI), chromeMat);
        tube.rotation.y = Math.PI / 2; tube.position.set(0, .55, dz); tube.rotation.z = 0; lad.add(tube);
        const leg = new THREE.Mesh(new THREE.CylinderGeometry(.025, .025, 1.6, 8), chromeMat); leg.position.set(.32, -.25, dz); lad.add(leg);
      }
      lad.position.set(s * 9.0, 0, z0 - 10); lad.rotation.y = s > 0 ? Math.PI : 0; world.add(lad);
    }
  }
  // the ring — one per bay, always at the same place
  const rings = [];
  for (let bay = -2; bay < 16; bay++) {
    const r = new THREE.Mesh(new THREE.TorusGeometry(.55, .19, 24, 64).rotateX(Math.PI / 2), ringMat);
    r.position.set(2.2, WATER_Y + .06, -bay * BAY - 14); world.add(r); rings.push(r);
  }

  // ---------------------------------------------------------------- water
  const reflScale = .5;
  const reflRT = new THREE.WebGLRenderTarget(Math.ceil(width * reflScale), Math.ceil(height * reflScale), { type: THREE.HalfFloatType, samples: 2 });
  const waterMat = new THREE.ShaderMaterial({
    uniforms: { ...shared.uniforms, tRefl: reflRT.texture, res: { value: new THREE.Vector2(width, height) } },
    vertexShader: `varying vec3 vW; void main(){ vec4 w = modelMatrix*vec4(position,1.); vW = w.xyz; gl_Position = projectionMatrix*viewMatrix*w; }`,
    fragmentShader: GLSL_COMMON + LIGHTING + /* glsl */`
      uniform sampler2D tRefl; uniform vec2 res; varying vec3 vW;
      void main(){
        gCam = cameraPosition;
        vec2 g = waveGrad(vW.xz);
        // fine ripples
        vec2 o = vec2(cos(uPhase*2.), sin(uPhase*2.))*.4;
        g += (vec2(vnoise(vW.xz*3.1 + o), vnoise(vW.xz*3.1 + o + 5.2)) - .5)*.05;
        vec3 N = normalize(vec3(-g.x, 1., -g.y));
        vec3 V = normalize(cameraPosition - vW);
        float cosT = max(dot(N, V), 0.);
        float F = .02 + .98*pow(1. - cosT, 5.);
        vec2 suv = gl_FragCoord.xy / res;
        float dist = length(cameraPosition - vW);
        vec3 refl = texture2D(tRefl, suv + N.xz * vec2(.6, 1.) * .18 / (1. + dist*.06)).rgb;
        float m = sunMask(vW + vec3(0.,.01,0.));
        vec3 H = normalize(sunDir + V);
        vec3 glint = sunCol * m * pow(max(dot(N,H),0.), 2500.) * 30.;
        vec3 c = refl*F + glint;
        c = applyFog(c, vW);
        gl_FragColor = vec4(c, F);
      }`,
    transparent: true, depthWrite: true,
    blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor,
  });
  const water = new THREE.Mesh(new THREE.PlaneGeometry(18, LEN).rotateX(-Math.PI / 2), waterMat);
  water.position.set(0, WATER_Y, ZC); scene.add(water);

  // ---------------------------------------------------------------- camera
  const camera = makeCamera(format, width, height, { vfovVertical: 74, vfovHorizontal: 50, near: .05, far: 500 });
  const volumetric = LIGHTING.replace('vec3 gCam;', `vec3 gCam; const float params_volDensity = ${(params.vol ?? .045).toFixed(4)};`) + /* glsl */`
    vec3 inscatter(vec3 ro, vec3 rd, float tmax, float jit){
      gCam = ro;
      float T = min(tmax, 95.); const int STEPS = 30; float dt = T/float(STEPS);
      float g = .35; float mu = dot(rd, sunDir);
      float phase = (1.-g*g)/pow(1. + g*g - 2.*g*mu, 1.5) * .08;
      vec3 acc = vec3(0.);
      for(int i=0;i<STEPS;i++){
        float t = (float(i) + jit)*dt;
        vec3 p = ro + rd*t;
        if(p.y < WY) break;
        float dens = (params_volDensity) * (.75 + .5*vnoise3(p*.25 + vec3(0., 0., uPhase*.0)));
        acc += sunMask(p) * dens * dt * exp(-t*.012);
      }
      return acc * sunCol * phase;
    }`;
  const post = new Post(renderer, width, height, {
    volumetric, volUniforms: shared.uniforms, volScale: .5,
    bloom: { threshold: 1.6, strength: .28 },
    grade: { exposure: .82, lift: [.02, .015, .01], gamma: [1.0, 1.0, 1.02], gain: [1.03, 1.0, .97], saturation: 1.06,
      vignette: .18, grain: .028, ca: .0012, contrast: 1.04, halation: .05 },
  });

  const TAU = Math.PI * 2;
  function render(t, frame) {
    const ph = TAU * (t / LOOP);
    shared.uniforms.uPhase.value = ph;
    // camera: 1 m/s glide; height & sway are 20 s periodic -> the last frame matches the first
    const z = 6 - t * (BAY / LOOP);
    const y = 1.32 - .86 * Math.cos(ph);
    const x = -1.4 + .9 * Math.sin(ph) * (format === 'vertical' ? 1 : 1.5);
    camera.position.set(x, y, z);
    const yaw = .055 * Math.sin(ph + .6) + (format === 'vertical' ? .04 : .03);
    const pitch = -.03 - .085 * (1 - Math.cos(ph)) * .5 + .02 * Math.sin(ph * 2) + (format === 'horizontal' ? .045 : 0);
    const roll = .012 * Math.sin(ph + 1.1);
    camera.rotation.set(pitch, yaw, roll, 'YXZ');
    camera.updateMatrixWorld();
    // the ring drifts lazily and turns exactly 1/8 of a revolution per loop (its stripes repeat every 45°)
    for (const r of rings) { r.rotation.y = ph / 8; r.position.y = WATER_Y + .05 + .015 * Math.sin(ph * 3); }
    // planar reflection pass (mirror the world about the water plane)
    water.visible = false;
    world.scale.y = -1; world.position.y = 2 * WATER_Y; world.updateMatrixWorld(true);
    shared.uniforms.uMirror.value = 1;
    renderer.setRenderTarget(reflRT); renderer.clear(); renderer.render(scene, camera);
    shared.uniforms.uMirror.value = 0;
    world.scale.y = 1; world.position.y = 0; world.updateMatrixWorld(true);
    water.visible = true;
    post.render(scene, camera, frame);
  }
  return { duration: LOOP, render };
}

function makePalm(R, frondMat, trunkMat, planterMat) {
  const g = new THREE.Group();
  const planter = new THREE.Mesh(new THREE.CylinderGeometry(.75, .6, .9, 24), planterMat); planter.position.y = .45; g.add(planter);
  const h = 4.2 + R() * 1.6, lean = (R() - .5) * .5;
  const pts = [0, .33, .66, 1].map(u => new THREE.Vector3(lean * u * u, .85 + u * h, lean * .3 * u * u));
  const curve = new THREE.CatmullRomCurve3(pts);
  const trunk = new THREE.Mesh(new THREE.TubeGeometry(curve, 16, .13, 10), trunkMat); g.add(trunk);
  const top = pts[3];
  const n = 11;
  for (let i = 0; i < n; i++) {
    const len = 2.4 + R() * .8, segs = 14;
    const geo = new THREE.PlaneGeometry(1.0, len, 2, segs);
    const pos = geo.attributes.position;
    for (let j = 0; j < pos.count; j++) {
      const x = pos.getX(j), y = pos.getY(j) + len / 2; // 0..len along frond
      const u = Math.max(0, Math.min(1, y / len));
      const droop = -Math.pow(u, 1.8) * (1.1 + R() * 0) * len * .55;
      pos.setXYZ(j, x * (1 - u * .3), y * .9, droop + Math.abs(x) * .25);
    }
    geo.computeVertexNormals();
    const f = new THREE.Mesh(geo, frondMat);
    f.position.copy(top);
    f.rotation.set(-Math.PI / 2 + .55 + R() * .5, (i / n) * Math.PI * 2 + R() * .3, 0, 'YXZ');
    g.add(f);
  }
  return g;
}

function mergeGeos(geos) {
  // minimal merge (positions/normals/uvs, non-indexed)
  const out = new THREE.BufferGeometry();
  const ps = [], ns = [], us = [];
  for (const g0 of geos) {
    const g = g0.index ? g0.toNonIndexed() : g0;
    ps.push(...g.attributes.position.array); ns.push(...g.attributes.normal.array); us.push(...g.attributes.uv.array);
  }
  out.setAttribute('position', new THREE.Float32BufferAttribute(ps, 3));
  out.setAttribute('normal', new THREE.Float32BufferAttribute(ns, 3));
  out.setAttribute('uv', new THREE.Float32BufferAttribute(us, 2));
  return out;
}
