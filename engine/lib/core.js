// Liminal Worlds — shared rendering core.
// Everything here is deterministic: time comes from the frame index, randomness from seeded RNGs.
import * as THREE from 'three';

// ---------------------------------------------------------------- math / timing
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const lerp = (a, b, t) => a + (b - a) * t;
export const smooth = t => { t = clamp(t); return t * t * (3 - 2 * t); };
export const smoother = t => { t = clamp(t); return t * t * t * (t * (t * 6 - 15) + 10); };
export const easeInOut = (t, p = 2) => { t = clamp(t); return t < .5 ? Math.pow(2 * t, p) / 2 : 1 - Math.pow(2 - 2 * t, p) / 2; };
export const remap = (x, a, b) => clamp((x - a) / (b - a));
export function rng(seed = 1) { let s = seed >>> 0; return () => { s = (s + 0x6D2B79F5) >>> 0; let t = s; t = Math.imul(t ^ t >>> 15, t | 1); t ^= t + Math.imul(t ^ t >>> 7, t | 61); return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }

// Piecewise keyframe track: keys = [[time, value(number|array)], ...], with per-segment easing.
export function track(keys, ease = smoother) {
  return t => {
    if (t <= keys[0][0]) return keys[0][1];
    for (let i = 0; i < keys.length - 1; i++) {
      const [t0, v0] = keys[i], [t1, v1, e] = keys[i + 1];
      if (t <= t1) {
        const u = (e || ease)((t - t0) / (t1 - t0));
        return Array.isArray(v0) ? v0.map((v, j) => lerp(v, v1[j], u)) : lerp(v0, v1, u);
      }
    }
    return keys[keys.length - 1][1];
  };
}

// Smooth spline camera path: positions are sampled along a centripetal Catmull-Rom curve with
// arc-length parameterisation; progress(t) maps time -> [0,1] along the curve.
export function splinePath(points, closed = false) {
  const c = new THREE.CatmullRomCurve3(points.map(p => new THREE.Vector3(...p)), closed, 'centripetal');
  c.arcLengthDivisions = 2000;
  return { curve: c, at: u => c.getPointAt(clamp(u)), length: c.getLength() };
}

// Beat timeline: maps named beats (from narration timing or a fixed plan) to times.
// beats: [{id, start, end}] ; returns helpers to query local progress inside a beat.
export function beats(list) {
  const byId = Object.fromEntries(list.map(b => [b.id, b]));
  return {
    list, byId,
    start: id => byId[id].start, end: id => byId[id].end,
    local: (id, t) => remap(t, byId[id].start, byId[id].end),
  };
}

// ------------------------------------------------------------------- GLSL library
export const GLSL_COMMON = /* glsl */`
#define PI 3.14159265359
float hash11(float p){ p = fract(p*.1031); p *= p+33.33; p *= p+p; return fract(p); }
float hash12(vec2 p){ vec3 p3 = fract(vec3(p.xyx)*.1031); p3 += dot(p3, p3.yzx+33.33); return fract((p3.x+p3.y)*p3.z); }
float hash13(vec3 p3){ p3 = fract(p3*.1031); p3 += dot(p3, p3.zyx+31.32); return fract((p3.x+p3.y)*p3.z); }
vec2 hash22(vec2 p){ vec3 p3 = fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); p3 += dot(p3,p3.yzx+33.33); return fract((p3.xx+p3.yz)*p3.zy); }
float vnoise(vec2 p){ vec2 i=floor(p), f=fract(p); vec2 u=f*f*(3.-2.*f);
  return mix(mix(hash12(i),hash12(i+vec2(1,0)),u.x), mix(hash12(i+vec2(0,1)),hash12(i+vec2(1,1)),u.x), u.y); }
float vnoise3(vec3 p){ vec3 i=floor(p), f=fract(p); vec3 u=f*f*(3.-2.*f);
  float a=hash13(i), b=hash13(i+vec3(1,0,0)), c=hash13(i+vec3(0,1,0)), d=hash13(i+vec3(1,1,0));
  float e=hash13(i+vec3(0,0,1)), g=hash13(i+vec3(1,0,1)), h=hash13(i+vec3(0,1,1)), k=hash13(i+vec3(1,1,1));
  return mix(mix(mix(a,b,u.x),mix(c,d,u.x),u.y), mix(mix(e,g,u.x),mix(h,k,u.x),u.y), u.z); }
float fbm(vec2 p){ float a=.5, s=0.; for(int i=0;i<5;i++){ s+=a*vnoise(p); p=mat2(1.6,1.2,-1.2,1.6)*p; a*=.5; } return s; }
float fbm3(vec3 p){ float a=.5, s=0.; for(int i=0;i<4;i++){ s+=a*vnoise3(p); p=p*2.03+vec3(1.7,9.2,3.1); a*=.5; } return s; }
// anti-aliased grid line mask: 1 on lines of width w (in cell units) — filtered by pixel footprint
float gridLine(vec2 p, vec2 w){ vec2 fw = max(fwidth(p), 1e-4); vec2 g = abs(fract(p - .5) - .5);
  vec2 l = 1. - smoothstep(w*.5 - fw, w*.5 + fw, g); l *= 1. - smoothstep(.15, .5, fw); return max(l.x, l.y); }
// 1-D anti-aliased line mask: lines every 1 unit, width w (in units)
float line1(float x, float w){ float fw = max(fwidth(x), 1e-4); float g = abs(fract(x - .5) - .5);
  return (1. - smoothstep(w*.5 - fw, w*.5 + fw, g)) * (1. - smoothstep(.2, .6, fw)) + smoothstep(.2, .6, fw)*w; }
float aaStep(float edge, float x){ float fw = max(fwidth(x), 1e-5); return smoothstep(edge - fw, edge + fw, x); }
vec3 srgb2lin(vec3 c){ return pow(c, vec3(2.2)); }
`;

// Standard varyings for surface shaders.
export const SURFACE_VERT = /* glsl */`
varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying vec3 vObj;
void main(){
#ifdef USE_INSTANCING
  mat4 M = modelMatrix * instanceMatrix;
#else
  mat4 M = modelMatrix;
#endif
  vec4 w = M * vec4(position,1.); vW = w.xyz; vObj = position;
  vN = normalize(mat3(M) * normal); vUv = uv; gl_Position = projectionMatrix * viewMatrix * w; }`;

export function declareUniforms(u) {
  return Object.entries(u).map(([k, o]) => {
    const v = o.value;
    const t = v && v.isTexture ? 'sampler2D' : v && v.isVector2 ? 'vec2' : v && v.isVector3 ? 'vec3' : v && v.isVector4 ? 'vec4'
      : v && v.isColor ? 'vec3' : v && v.isMatrix4 ? 'mat4' : 'float';
    return `uniform ${t} ${k};`;
  }).join('\n');
}

// Build a surface material: `lighting` is scene-shared GLSL that must define
//   vec3 shade(vec3 P, vec3 N, vec3 V, vec3 albedo, float rough, float spec)
// `body` computes albedo/rough/spec/emissive from vW, vN, vUv, vObj.
export function surfaceFactory(shared) {
  return (body, extraUniforms = {}, opts = {}) => new THREE.ShaderMaterial({
    uniforms: { ...shared.uniforms, ...extraUniforms },
    vertexShader: SURFACE_VERT,
    fragmentShader: GLSL_COMMON + shared.lighting + /* glsl */`
      varying vec3 vW; varying vec3 vN; varying vec2 vUv; varying vec3 vObj;
      ${declareUniforms(extraUniforms)}
      ${opts.decl || ''}
      void main(){
        vec3 N = normalize(vN); if(!gl_FrontFacing) N = -N;
        vec3 V = normalize(cameraPosition - vW);
        vec3 albedo = vec3(.8); float rough = .8; float spec = .04; vec3 emissive = vec3(0.); float alpha = 1.;
        ${body}
        vec3 col = shade(vW, N, V, albedo, rough, spec) + emissive;
        col = applyFog(col, vW);
        gl_FragColor = vec4(col, alpha);
      }`,
    side: opts.side ?? THREE.FrontSide,
    transparent: !!opts.transparent,
    depthWrite: opts.depthWrite ?? true,
    blending: opts.blending ?? THREE.NormalBlending,
  });
}

// ----------------------------------------------------------------- post pipeline
const QUAD_VERT = `varying vec2 vUv; void main(){ vUv = uv; gl_Position = vec4(position.xy, 0., 1.); }`;

export class Post {
  // opts: { volumetric: glsl defining vec3 inscatter(vec3 ro, vec3 rd, float tmax, float jitter), volScale,
  //         bloom: {threshold, strength}, grade: {...} }
  constructor(renderer, width, height, opts = {}) {
    this.r = renderer; this.w = width; this.h = height; this.opts = opts;
    const msaa = opts.msaa ?? 4;
    this.sceneRT = new THREE.WebGLRenderTarget(width, height, { type: THREE.HalfFloatType, samples: msaa,
      depthTexture: new THREE.DepthTexture(width, height) });
    this.quadScene = new THREE.Scene();
    this.quadCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
    this.quad = new THREE.Mesh(new THREE.PlaneGeometry(2, 2));
    this.quad.frustumCulled = false;
    this.quadScene.add(this.quad);
    const half = (s) => new THREE.WebGLRenderTarget(Math.ceil(width * s), Math.ceil(height * s), { type: THREE.HalfFloatType });
    const vs = opts.volScale ?? .5;
    if (opts.volumetric) {
      this.volRT = half(vs);
      this.volMat = new THREE.ShaderMaterial({
        uniforms: { ...(opts.volUniforms || {}), tDepth: { value: null }, invProj: { value: new THREE.Matrix4() }, camWorld: { value: new THREE.Matrix4() },
          camPos: { value: new THREE.Vector3() }, frame: { value: 0 } },
        vertexShader: QUAD_VERT,
        fragmentShader: GLSL_COMMON + opts.volumetric + /* glsl */`
          uniform sampler2D tDepth; uniform mat4 invProj; uniform mat4 camWorld; uniform vec3 camPos; uniform float frame; varying vec2 vUv;
          void main(){
            float d = texture2D(tDepth, vUv).x;
            vec4 ndc = vec4(vUv*2.-1., d*2.-1., 1.);
            vec4 vp = invProj * ndc; vp /= vp.w;
            vec3 wp = (camWorld * vec4(vp.xyz,1.)).xyz;
            vec3 rd = normalize(wp - camPos); float tmax = length(wp - camPos);
            float jit = fract(hash12(gl_FragCoord.xy) + frame*0.6180339);
            gl_FragColor = vec4(inscatter(camPos, rd, tmax, jit), 1.);
          }` });
    }
    // bloom chain
    this.bloomRTs = [half(1 / 4), half(1 / 4), half(1 / 8), half(1 / 8), half(1 / 16), half(1 / 16)];
    this.brightMat = new THREE.ShaderMaterial({ uniforms: { tSrc: { value: null }, threshold: { value: opts.bloom?.threshold ?? 1.0 } },
      vertexShader: QUAD_VERT, fragmentShader: `uniform sampler2D tSrc; uniform float threshold; varying vec2 vUv;
        void main(){ vec3 c = texture2D(tSrc, vUv).rgb; float l = max(c.r,max(c.g,c.b)); gl_FragColor = vec4(c * max(l-threshold,0.)/max(l,1e-4), 1.); }` });
    this.blurMat = new THREE.ShaderMaterial({ uniforms: { tSrc: { value: null }, dir: { value: new THREE.Vector2() } },
      vertexShader: QUAD_VERT, fragmentShader: `uniform sampler2D tSrc; uniform vec2 dir; varying vec2 vUv;
        void main(){ vec3 s = texture2D(tSrc, vUv).rgb*.227;
          s += (texture2D(tSrc, vUv+dir*1.384).rgb + texture2D(tSrc, vUv-dir*1.384).rgb)*.316;
          s += (texture2D(tSrc, vUv+dir*3.230).rgb + texture2D(tSrc, vUv-dir*3.230).rgb)*.070;
          gl_FragColor = vec4(s,1.); }` });
    this.copyMat = new THREE.ShaderMaterial({ uniforms: { tSrc: { value: null } }, vertexShader: QUAD_VERT,
      fragmentShader: `uniform sampler2D tSrc; varying vec2 vUv; void main(){ gl_FragColor = texture2D(tSrc, vUv); }` });
    const g = opts.grade || {};
    this.gradeMat = new THREE.ShaderMaterial({
      uniforms: {
        tScene: { value: this.sceneRT.texture }, tVol: { value: this.volRT ? this.volRT.texture : null },
        tB1: { value: this.bloomRTs[1].texture }, tB2: { value: this.bloomRTs[3].texture }, tB3: { value: this.bloomRTs[5].texture },
        exposure: { value: g.exposure ?? 1 }, bloomStrength: { value: opts.bloom?.strength ?? .15 },
        lift: { value: new THREE.Vector3(...(g.lift || [0, 0, 0])) }, gamma: { value: new THREE.Vector3(...(g.gamma || [1, 1, 1])) },
        gain: { value: new THREE.Vector3(...(g.gain || [1, 1, 1])) }, saturation: { value: g.saturation ?? 1 },
        vignette: { value: g.vignette ?? .25 }, grain: { value: g.grain ?? .035 }, ca: { value: g.ca ?? .0015 },
        fade: { value: 0 }, fadeColor: { value: new THREE.Vector3(0, 0, 0) }, frame: { value: 0 }, aspect: { value: width / height },
        contrast: { value: g.contrast ?? 1 }, warp: { value: g.warp ?? 0 }, hasVol: { value: this.volRT ? 1 : 0 },
        volStrength: { value: 1 }, halation: { value: g.halation ?? 0 },
      },
      vertexShader: QUAD_VERT,
      fragmentShader: GLSL_COMMON + /* glsl */`
        uniform sampler2D tScene, tVol, tB1, tB2, tB3; uniform float exposure, bloomStrength, saturation, vignette, grain, ca, fade, frame, aspect, contrast, warp, hasVol, volStrength, halation;
        uniform vec3 lift, gamma, gain, fadeColor; varying vec2 vUv;
        vec3 aces(vec3 x){ const float a=2.51,b=.03,c=2.43,d=.59,e=.14; return clamp((x*(a*x+b))/(x*(c*x+d)+e),0.,1.); }
        vec3 sceneAt(vec2 uv){ vec3 c = texture2D(tScene, uv).rgb; if(hasVol>.5) c += texture2D(tVol, uv).rgb*volStrength; return c; }
        void main(){
          vec2 uv = vUv; vec2 cc = uv - .5;
          uv += cc * dot(cc,cc) * warp;
          vec2 off = cc * ca;
          vec3 col = vec3(sceneAt(uv + off).r, sceneAt(uv).g, sceneAt(uv - off).b);
          vec3 bl = texture2D(tB1, uv).rgb*.5 + texture2D(tB2, uv).rgb*.3 + texture2D(tB3, uv).rgb*.2;
          col += bl * bloomStrength;
          col += bl * halation * vec3(1., .35, .15);
          col *= exposure;
          col = aces(col);
          col = pow(col, vec3(1./2.2));
          // grade: lift / gamma / gain + contrast + saturation
          col = gain * (col + lift * (1. - col));
          col = pow(max(col, 0.), 1. / gamma);
          col = (col - .5) * contrast + .5;
          float l = dot(col, vec3(.2126,.7152,.0722)); col = mix(vec3(l), col, saturation);
          vec2 vc = cc * vec2(aspect, 1.) / max(aspect, 1.);
          col *= 1. - vignette * smoothstep(.25, .95, length(vc) * 1.35);
          float gr = hash12(gl_FragCoord.xy + fract(frame*.1313)*917.) + hash12(gl_FragCoord.yx*1.3 + frame*.71) - 1.;
          col += gr * grain * (1. - l*.6);
          col = mix(col, fadeColor, fade);
          gl_FragColor = vec4(clamp(col,0.,1.), 1.);
        }` });
  }
  // Render scene + volumetrics into an HDR target (used for portals / nested views).
  renderHDR(scene, camera, frame, target) {
    const r = this.r;
    r.setRenderTarget(this.sceneRT); r.clear(); r.render(scene, camera);
    if (this.volMat) {
      const u = this.volMat.uniforms;
      u.tDepth.value = this.sceneRT.depthTexture;
      u.invProj.value.copy(camera.projectionMatrixInverse); u.camWorld.value.copy(camera.matrixWorld);
      u.camPos.value.copy(camera.position); u.frame.value = frame;
      this.pass(this.volMat, this.volRT);
    }
    if (!this.addMat) this.addMat = new THREE.ShaderMaterial({ uniforms: { a: { value: null }, b: { value: null }, hb: { value: 0 } }, vertexShader: QUAD_VERT,
      fragmentShader: `uniform sampler2D a, b; uniform float hb; varying vec2 vUv; void main(){ vec3 c = texture2D(a, vUv).rgb; if(hb > .5) c += texture2D(b, vUv).rgb; gl_FragColor = vec4(c, 1.); }` });
    this.addMat.uniforms.a.value = this.sceneRT.texture; this.addMat.uniforms.b.value = this.volRT ? this.volRT.texture : null; this.addMat.uniforms.hb.value = this.volRT ? 1 : 0;
    this.pass(this.addMat, target);
  }
  pass(mat, target) { this.quad.material = mat; this.r.setRenderTarget(target); this.r.render(this.quadScene, this.quadCam); }
  render(scene, camera, frame) {
    const r = this.r;
    r.setRenderTarget(this.sceneRT); r.clear(); r.render(scene, camera);
    if (this.volMat) {
      const u = this.volMat.uniforms;
      u.tDepth.value = this.sceneRT.depthTexture;
      u.invProj.value.copy(camera.projectionMatrixInverse); u.camWorld.value.copy(camera.matrixWorld);
      u.camPos.value.copy(camera.position); u.frame.value = frame;
      this.pass(this.volMat, this.volRT);
      if (this.opts.volBlur !== false) {
        if (!this.volTmp) this.volTmp = new THREE.WebGLRenderTarget(this.volRT.width, this.volRT.height, { type: THREE.HalfFloatType });
        for (const [src, dst, dx, dy] of [[this.volRT, this.volTmp, 1, 0], [this.volTmp, this.volRT, 0, 1]]) {
          this.blurMat.uniforms.tSrc.value = src.texture; this.blurMat.uniforms.dir.value.set(dx / src.width, dy / src.height); this.pass(this.blurMat, dst);
        }
      }
    }
    const b = this.bloomRTs;
    this.brightMat.uniforms.tSrc.value = this.sceneRT.texture; this.pass(this.brightMat, b[0]);
    for (let i = 0; i < 3; i++) {
      const src = i === 0 ? b[0] : b[i * 2 - 1];
      if (i > 0) { this.copyMat.uniforms.tSrc.value = src.texture; this.pass(this.copyMat, b[i * 2]); }
      const rt = b[i * 2];
      this.blurMat.uniforms.tSrc.value = rt.texture; this.blurMat.uniforms.dir.value.set(1 / rt.width, 0); this.pass(this.blurMat, b[i * 2 + 1]);
      this.blurMat.uniforms.tSrc.value = b[i * 2 + 1].texture; this.blurMat.uniforms.dir.value.set(0, 1 / rt.height); this.pass(this.blurMat, rt);
      this.copyMat.uniforms.tSrc.value = rt.texture; this.pass(this.copyMat, b[i * 2 + 1]);
    }
    this.gradeMat.uniforms.frame.value = frame;
    this.pass(this.gradeMat, null);
  }
}

// --------------------------------------------------------------- canvas textures
export function canvasTexture(w, h, draw, { repeat = false, srgb = true, mipmaps = true } = {}) {
  const c = document.createElement('canvas'); c.width = w; c.height = h;
  const g = c.getContext('2d'); draw(g, w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8; t.generateMipmaps = mipmaps;
  t.minFilter = mipmaps ? THREE.LinearMipmapLinearFilter : THREE.LinearFilter;
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; }
  return t;
}

// Camera helper honouring format: vertical gets a taller FOV so framing stays intentional.
export function makeCamera(format, width, height, { vfovVertical = 72, vfovHorizontal = 48, near = .05, far = 600 } = {}) {
  const cam = new THREE.PerspectiveCamera(format === 'vertical' ? vfovVertical : vfovHorizontal, width / height, near, far);
  return cam;
}

// Handheld / walking motion: smooth deterministic noise for subtle camera life.
export function handheld(t, amp = 1, seed = 0) {
  const n = (f, p) => Math.sin(t * f + p + seed) * .5 + Math.sin(t * f * 2.13 + p * 1.7 + seed) * .3 + Math.sin(t * f * 4.7 + p * .3) * .2;
  return [n(.71, 0) * amp, n(.53, 2) * amp, n(.37, 4) * amp];
}

// ---------------------------------------------------------------- building helpers
// Wall in local XY (u = x, v = y), facing +Z, with rectangular (optionally arched) openings.
export function wallWithHoles(width, height, holes = [], curveSegs = 16) {
  const s = new THREE.Shape();
  s.moveTo(0, 0); s.lineTo(width, 0); s.lineTo(width, height); s.lineTo(0, height); s.lineTo(0, 0);
  for (const h of holes) {
    const p = new THREE.Path();
    if (h.arch) {
      const r = (h.u1 - h.u0) / 2, cx = (h.u0 + h.u1) / 2, spring = h.v1 - r;
      p.moveTo(h.u0, h.v0); p.lineTo(h.u1, h.v0); p.lineTo(h.u1, spring); p.absarc(cx, spring, r, 0, Math.PI, false); p.lineTo(h.u0, h.v0);
    } else { p.moveTo(h.u0, h.v0); p.lineTo(h.u1, h.v0); p.lineTo(h.u1, h.v1); p.lineTo(h.u0, h.v1); p.lineTo(h.u0, h.v0); }
    s.holes.push(p);
  }
  const g = new THREE.ShapeGeometry(s, curveSegs);
  // UVs in metres
  const pos = g.attributes.position, uv = g.attributes.uv;
  for (let i = 0; i < pos.count; i++) uv.setXY(i, pos.getX(i), pos.getY(i));
  return g;
}

// Merge geometries (non-indexed position/normal/uv)
export function mergeGeos(geos) {
  const out = new THREE.BufferGeometry();
  const ps = [], ns = [], us = [];
  for (const g0 of geos) {
    const g = g0.index ? g0.toNonIndexed() : g0;
    ps.push(...g.attributes.position.array); ns.push(...g.attributes.normal.array);
    us.push(...(g.attributes.uv ? g.attributes.uv.array : new Float32Array(g.attributes.position.count * 2)));
  }
  out.setAttribute('position', new THREE.Float32BufferAttribute(ps, 3));
  out.setAttribute('normal', new THREE.Float32BufferAttribute(ns, 3));
  out.setAttribute('uv', new THREE.Float32BufferAttribute(us, 2));
  return out;
}

// Text / sign texture
export function textTexture(text, { w = 512, h = 128, bg = '#ffffff', fg = '#222222', font = '600 72px "Inter Display", "DejaVu Sans", sans-serif', align = 'center', pad = 24, border = null, draw = null } = {}) {
  return canvasTexture(w, h, (g) => {
    if (bg) { g.fillStyle = bg; g.fillRect(0, 0, w, h); }
    if (border) { g.strokeStyle = border; g.lineWidth = 6; g.strokeRect(5, 5, w - 10, h - 10); }
    g.fillStyle = fg; g.font = font; g.textBaseline = 'middle'; g.textAlign = align;
    g.fillText(text, align === 'center' ? w / 2 : pad, h / 2 + 2);
    if (draw) draw(g, w, h);
  });
}

// Monotone cubic (PCHIP) interpolation for smooth time->distance camera progress.
export function pchip(xs, ys) {
  const n = xs.length, d = new Array(n), h = [], m = [];
  for (let i = 0; i < n - 1; i++) { h.push(xs[i + 1] - xs[i]); m.push((ys[i + 1] - ys[i]) / h[i]); }
  d[0] = m[0]; d[n - 1] = m[n - 2];
  for (let i = 1; i < n - 1; i++) {
    if (m[i - 1] * m[i] <= 0) d[i] = 0;
    else { const w1 = 2 * h[i] + h[i - 1], w2 = h[i] + 2 * h[i - 1]; d[i] = (w1 + w2) / (w1 / m[i - 1] + w2 / m[i]); }
  }
  return x => {
    if (x <= xs[0]) return ys[0] + d[0] * (x - xs[0]);
    if (x >= xs[n - 1]) return ys[n - 1] + d[n - 1] * (x - xs[n - 1]);
    let i = 0; while (x > xs[i + 1]) i++;
    const t = (x - xs[i]) / h[i], t2 = t * t, t3 = t2 * t;
    return (2 * t3 - 3 * t2 + 1) * ys[i] + (t3 - 2 * t2 + t) * h[i] * d[i] + (-2 * t3 + 3 * t2) * ys[i + 1] + (t3 - t2) * h[i] * d[i + 1];
  };
}
