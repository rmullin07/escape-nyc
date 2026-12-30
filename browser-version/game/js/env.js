// Sun, sky, haze and the light that bounces between buildings, all driven by the hour.
import * as THREE from 'three';
import { Sky } from 'three/addons/objects/Sky.js';
import { U } from './materials.js';
import { clamp, lerp } from './util.js';
const ss = (a, b, x) => { x = clamp((x - a) / (b - a), 0, 1); return x * x * (3 - 2 * x); };
export class Env {
  constructor(scene, renderer, q) {
    this.scene = scene; this.r = renderer; this.q = q;
    this.sun = new THREE.DirectionalLight(0xffffff, 3); this.sun.castShadow = true; const s = this.sun.shadow, R = q.shadowR; s.mapSize.set(q.shadow, q.shadow); Object.assign(s.camera, { left: -R, right: R, top: R, bottom: -R, near: 10, far: 1500 }); s.bias = -.0004; s.normalBias = .35; scene.add(this.sun, this.sun.target);
    this.hemi = new THREE.HemisphereLight(0xbfd4ee, 0x5b5248, 1); scene.add(this.hemi);
    this.sky = new Sky(); this.sky.scale.setScalar(20000); this.sky.renderOrder = -200; this.sky.material.depthTest = false; this.sky.frustumCulled = false; scene.add(this.sky);
    // clouds and stars painted over the sky
    this.dome = new THREE.Mesh(new THREE.SphereGeometry(9000, 32, 16), new THREE.ShaderMaterial({ side: THREE.BackSide, transparent: false, blending: THREE.CustomBlending, blendSrc: THREE.SrcAlphaFactor, blendDst: THREE.OneMinusSrcAlphaFactor, depthWrite: false, depthTest: false, uniforms: { uTime: U.uTime, uN: { value: 0 }, uC: { value: new THREE.Color(1, 1, 1) }, uCov: { value: .5 } }, vertexShader: 'varying vec3 d;void main(){d=position;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}', fragmentShader: `varying vec3 d;uniform float uTime,uN,uCov;uniform vec3 uC;float h(vec2 p){vec3 q=fract(vec3(p.xyx)*.1031);q+=dot(q,q.yzx+33.33);return fract((q.x+q.y)*q.z);}float n(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h(i),h(i+vec2(1,0)),f.x),mix(h(i+vec2(0,1)),h(i+vec2(1,1)),f.x),f.y);}float fb(vec2 p){float a=.5,s=0.;for(int i=0;i<5;i++){s+=a*n(p);p=p*2.03+7.;a*=.5;}return s;}
void main(){vec3 v=normalize(d);if(v.y<.0){discard;}vec2 p=v.xz/(v.y+.12)*1.3+uTime*.004;float c=fb(p),c2=fb(p+.08);float a=smoothstep(1.-uCov,1.25-uCov,c)*smoothstep(0.,.18,v.y);float sh=clamp(.75+(c-c2)*2.2,.35,1.15);vec3 col=uC*sh;vec2 g=floor(v.xz/(v.y+.4)*170.);float st=step(.9985,h(g))*uN*(1.-a);gl_FragColor=vec4(col+st,max(a*.85,st));
#include <tonemapping_fragment>
#include <colorspace_fragment>
}` })); this.dome.renderOrder = -199; this.dome.frustumCulled = false; scene.add(this.dome);
    scene.fog = new THREE.FogExp2(0xaab4bf, .00042); this.pm = new THREE.PMREMGenerator(renderer); this.es = new THREE.Scene(); this.esky = new Sky(); this.esky.scale.setScalar(1000); this.es.add(this.esky);
    const gr = new THREE.Mesh(new THREE.CircleGeometry(900, 24), new THREE.MeshBasicMaterial({ color: 0x55524d })); gr.rotation.x = -Math.PI / 2; gr.position.y = -40; this.es.add(gr); this.gr = gr; this.cur = -99; this.dir = new THREE.Vector3();
  }
  set(h, smoke, force) { // h = hour 0..24
    const a = (h - 6.4) / 12.2 * Math.PI, el = Math.sin(a) * .82, az = -Math.cos(a), day = ss(-.09, .2, el), night = 1 - ss(-.12, .1, el);
    this.dir.set(az * -1 * .95, Math.max(el, -.35), .62).normalize(); if (h < 6.4 || h > 18.6) { this.dir.y = -Math.abs(Math.sin(a)) * .5 - .01; }
    const low = 1 - ss(.05, .5, el);
    for (const S of [this.sky, this.esky]) { const u = S.material.uniforms; u.turbidity.value = 4 + smoke * 8; u.rayleigh.value = lerp(1.1, 2.6, low) * (1 - night * .93); u.mieCoefficient.value = .004 + smoke * .01; u.mieDirectionalG.value = .8; u.sunPosition.value.copy(this.dir); }
    const moon = night > .5, sd = moon ? new THREE.Vector3(-.4, .75, .5).normalize() : this.dir; this.sd = sd;
    this.sun.color.setRGB(...(moon ? [.55, .68, 1] : [1, lerp(.97, .56, low), lerp(.9, .28, low)])); this.sun.intensity = moon ? .75 : 5 * ss(-.01, .16, el);
    this.hemi.intensity = lerp(.5, .95, day); this.hemi.color.setRGB(lerp(.35, .72, day), lerp(.42, .83, day), lerp(.68, 1, day)); this.hemi.groundColor.setRGB(lerp(.35, .36, day), lerp(.22, .38, day), lerp(.15, .33, day));
    const f = this.scene.fog; f.density = .00034 + smoke * .0011 + low * .0001; const c = new THREE.Color().setRGB(lerp(.012, .60, day), lerp(.016, .67, day), lerp(.03, .76, day)); if (!moon) c.lerp(new THREE.Color(.78, .43, .24), low * day * .5); c.lerp(new THREE.Color(.2 * day + .01, .17 * day + .01, .14 * day + .01), smoke * .45); f.color.copy(c);
    const d = this.dome.material.uniforms; d.uN.value = night; d.uC.value.setRGB(lerp(.0035, 1, day), lerp(.0045, lerp(.98, .68, low), day), lerp(.009, lerp(1, .55, low), day)); d.uCov.value = .46 + smoke * .25;
    U.uNight.value = night; this.night = night; this.sky.visible = night < .96; this.scene.background ??= new THREE.Color(); this.scene.background.setRGB(.006, .009, .019); this.scene.environmentIntensity = lerp(.35, .36, day);
    if (force || Math.abs(this.cur - h) > .35) { this.cur = h; this.gr.material.color.setScalar(lerp(.01, .22, day)); const old = this.rt; this.rt = this.pm.fromScene(this.es, .02, .1, 2000); this.scene.environment = this.rt.texture; old?.dispose(); }
  }
  follow(p, cam) { const R = this.q.shadowR * 2 / this.q.shadow, x = Math.round(p.x / R / 8) * R * 8, z = Math.round(p.z / R / 8) * R * 8; this.sun.target.position.set(x, 0, z); this.sun.position.set(x, 0, z).addScaledVector(this.sd, 760); this.sky.position.copy(cam.position); this.dome.position.set(cam.position.x, cam.position.y - 200, cam.position.z); }
}
