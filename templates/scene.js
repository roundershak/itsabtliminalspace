// TEMPLATE SCENE — an empty room with one sunlit window and a slow dolly. Replace everything.
// Contract: export default async ({THREE, renderer, width, height, format, fps, timeline, params}) =>
//           ({ duration, render(t, frame), events? })   — render must be deterministic in t.
import * as THREE from 'three';
import { Post, surfaceFactory, makeCamera, smoother, remap } from '../../engine/lib/core.js';

const LIGHTING = /* glsl */`
uniform vec3 sunDir; uniform vec3 sunCol; vec3 gCam;
// sunlight through a 2 x 2.4 m window in the wall x = -3 (z -1..1, y .6..3)
float sunMask(vec3 P){
  float t = (-3. - P.x) / sunDir.x; if(t <= 0.) return 0.;
  vec3 h = P + sunDir*t; float pen = .01 + t*.01;
  return smoothstep(-1. - pen, -1. + pen, h.z) * (1. - smoothstep(1. - pen, 1. + pen, h.z))
       * smoothstep(.6 - pen, .6 + pen, h.y) * (1. - smoothstep(3. - pen, 3. + pen, h.y));
}
vec3 shade(vec3 P, vec3 N, vec3 V, vec3 albedo, float rough, float spec){
  float ndl = max(dot(N, sunDir), 0.);
  return sunCol * sunMask(P + N*.02) * ndl * albedo / PI + albedo * mix(vec3(.25,.22,.2), vec3(.45,.5,.6), N.y*.5+.5);
}
vec3 applyFog(vec3 c, vec3 P){ return mix(c, vec3(.6,.58,.55), 1. - exp(-length(P - gCam)*.02)); }
`;

export default async function ({ renderer, width, height, format, timeline }) {
  const uniforms = { sunDir: { value: new THREE.Vector3(-.8, .45, -.2).normalize() }, sunCol: { value: new THREE.Vector3(1, .85, .65).multiplyScalar(6) } };
  const base = surfaceFactory({ lighting: LIGHTING, uniforms });
  const surf = (body) => base(`gCam = cameraPosition;\n${body}`);
  const scene = new THREE.Scene();
  const floor = surf(`albedo = vec3(.75,.72,.66) * (.9 + .1*gridLine(vW.xz/.5, vec2(.03)));`);
  const wall = surf(`albedo = vec3(.86,.83,.78);`);
  const room = new THREE.Mesh(new THREE.BoxGeometry(6, 3.4, 16), wall); room.material.side = THREE.BackSide; room.position.set(0, 1.7, -6); scene.add(room);
  const f = new THREE.Mesh(new THREE.PlaneGeometry(5.98, 15.98).rotateX(-Math.PI / 2), floor); f.position.set(0, .001, -6); scene.add(f);
  const camera = makeCamera(format, width, height, { vfovVertical: 70, vfovHorizontal: 48 });
  const post = new Post(renderer, width, height, { bloom: { threshold: 1.2, strength: .3 }, grade: { exposure: 1, grain: .03 } });
  const T = timeline?.duration || 12;
  return {
    duration: T,
    render(t, frame) {
      camera.position.set(.5, 1.6, 1 - 8 * smoother(remap(t, 0, T)));
      camera.lookAt(-1, 1.3, camera.position.z - 4);
      post.render(scene, camera, frame);
    },
  };
}
