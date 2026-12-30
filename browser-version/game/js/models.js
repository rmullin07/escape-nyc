// Cars and people, built from cross-sections in code.
import * as THREE from 'three';
export const CARS = { // half width, length, wheelbase, mass-ish, top speed m/s, accel
  sedan: { w: .92, L: 4.75, wb: 2.8, v: 48, a: 6.5, hp: 100, name: 'Sedan' }, taxi: { w: .94, L: 4.8, wb: 2.8, v: 46, a: 6.2, hp: 110, name: 'Yellow cab' }, suv: { w: 1.0, L: 4.95, wb: 2.9, v: 44, a: 5.8, hp: 150, name: 'SUV' },
  van: { w: 1.02, L: 5.6, wb: 3.5, v: 36, a: 4.2, hp: 170, name: 'Van' }, truck: { w: 1.18, L: 7.6, wb: 4.6, v: 29, a: 3.1, hp: 260, name: 'Box truck' }, bus: { w: 1.28, L: 12.2, wb: 6.4, v: 26, a: 2.3, hp: 360, name: 'City bus' }, police: { w: .95, L: 4.9, wb: 2.9, v: 56, a: 8.5, hp: 150, name: 'Police car' }, boat: { w: 1.15, L: 6.2, wb: 3.4, v: 18, a: 4.5, hp: 100, name: 'Motorboat' },
};
class CB {
  constructor() { this.p = []; this.n = []; this.c = []; this.i = []; }
  v(p, n, c, k) { this.p.push(...p); this.n.push(...n); this.c.push(...c, k); return this.p.length / 3 - 1; }
  quad(a, b, c, d, col, k) { const U = new THREE.Vector3(...b).sub(new THREE.Vector3(...a)), V = new THREE.Vector3(...d).sub(new THREE.Vector3(...a)), n = U.cross(V).normalize().toArray(), s = this.p.length / 3; for (const q of [a, b, c, d]) this.v(q, n, col, k); this.i.push(s, s + 1, s + 2, s, s + 2, s + 3); }
  box(x, y, z, w, h, d, c, k) { const X = [x - w / 2, x + w / 2], Y = [y, y + h], Z = [z - d / 2, z + d / 2], P = (a, b, e) => [X[a], Y[b], Z[e]]; this.quad(P(0, 0, 1), P(1, 0, 1), P(1, 1, 1), P(0, 1, 1), c, k); this.quad(P(1, 0, 0), P(0, 0, 0), P(0, 1, 0), P(1, 1, 0), c, k); this.quad(P(1, 0, 1), P(1, 0, 0), P(1, 1, 0), P(1, 1, 1), c, k); this.quad(P(0, 0, 0), P(0, 0, 1), P(0, 1, 1), P(0, 1, 0), c, k); this.quad(P(0, 1, 1), P(1, 1, 1), P(1, 1, 0), P(0, 1, 0), c, k); this.quad(P(0, 0, 0), P(1, 0, 0), P(1, 0, 1), P(0, 0, 1), c, k); }
  // Loft: stations [z, halfWidth, yBottom, yTop, shoulder] joined into a smooth skin.
  loft(st, col, k, cut) {
    const ring = s => { const [z, w, b, t, sh = .72, r = .1] = s, h = t - b; return [[w * .9, b, z], [w, b + h * .22, z], [w * 1.0, b + h * sh, z], [w * (1 - r * .45), b + h * (sh + (1 - sh) * .7), z], [w * (1 - r * 1.6), t, z], [0, t + h * .025, z]]; };
    const R = st.map(s => { const r = ring(s); return [...r, ...r.slice(0, -1).reverse().map(p => [-p[0], p[1], p[2]])]; }), m = R[0].length, g = new THREE.BufferGeometry(), P = [], I = [];
    R.forEach(r => r.forEach(q => P.push(...q))); for (let i = 0; i < R.length - 1; i++) for (let j = 0; j < m - 1; j++) { const a = i * m + j; I.push(a, a + 1, a + m + 1, a, a + m + 1, a + m); }
    g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.computeVertexNormals(); const N = g.attributes.normal.array, s = this.p.length / 3; for (let i = 0; i < P.length; i += 3) this.v([P[i], P[i + 1], P[i + 2]], [N[i], N[i + 1], N[i + 2]], col, k); I.forEach(i => this.i.push(s + i));
    for (const e of [0, R.length - 1]) { const r = R[e], c = [0, (st[e][2] + st[e][3]) / 2, st[e][0]]; for (let j = 0; j < m - 1; j++) e ? this.quad(r[j], r[j + 1], c, c, col, k) : this.quad(r[j + 1], r[j], c, c, col, k); e ? this.quad(r[m - 1], r[0], c, c, col, k) : this.quad(r[0], r[m - 1], c, c, col, k); }
  }
  geo() { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(this.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(this.n, 3)); g.setAttribute('aC', new THREE.Float32BufferAttribute(this.c, 4)); g.setIndex(this.i); return g; }
}
const W = [1, 1, 1], K = [0, 0, 0];
export function carGeometry(t) {
  const g = new CB(), d = CARS[t], w = d.w, h = d.L / 2; // front is +z
  const lights = (y, zf, zb, lw = .34, lh = .13) => { for (const s of [-1, 1]) { g.box(s * (w - lw * .72), y, zf, lw, lh, .1, W, 4); g.box(s * (w - lw * .62), y + .08, zb, lw * .9, lh * 1.15, .08, W, 5); } g.box(0, y - .22, zb - .01, .5, .15, .05, [.75, .72, .5], 6); g.box(0, y - .22, zf + .02, .5, .15, .05, [.75, .72, .5], 6); };
  const arch = (r = .39) => { for (const z of [d.wb / 2, -d.wb / 2]) for (const s of [-1, 1]) { const N = 12, x = s * (w + .006); for (let i = 0; i < N; i++) { const a = i / N * Math.PI * 1.16 - .25, b = (i + 1) / N * Math.PI * 1.16 - .25, p = [x, .34 + Math.sin(a) * r, z + Math.cos(a) * r], q = [x, .34 + Math.sin(b) * r, z + Math.cos(b) * r], c = [x, .34, z]; s > 0 ? g.quad(c, q, p, p, K, 2) : g.quad(c, p, q, q, K, 2); } } };
  const cabin = (st, roofIn) => { // st: [z,y,half] polyline of roofline: base front, top front, top back, base back
    const [a, b, c, e] = st, gl = 1, q = (P, Q, R, S, k) => g.quad(P, Q, R, S, W, k), L = (p, s, m = 1) => [s * p[2] * m, p[1], p[0]];
    q(L(a, 1), L(b, 1), L(b, -1), L(a, -1), gl); q(L(e, -1), L(c, -1), L(c, 1), L(e, 1), gl); q(L(b, 1), L(c, 1), L(c, -1), L(b, -1), 0);
    for (const s of [1, -1]) { const A = L(a, s), B = L(b, s), C = L(c, s), E = L(e, s); s > 0 ? q(A, E, C, B, gl) : q(E, A, B, C, gl); const pil = (z0, z1, t) => { const y0 = a[1] + .01, y1 = b[1], x0 = s * (a[2] + .008), x1 = s * (b[2] + .012); s > 0 ? g.quad([x0, y0, z0 + t], [x0, y0, z0 - t], [x1, y1, z1 - t], [x1, y1, z1 + t], W, 0) : g.quad([x0, y0, z0 - t], [x0, y0, z0 + t], [x1, y1, z1 + t], [x1, y1, z1 - t], W, 0); }; pil((a[0] + e[0]) / 2 - .05, (b[0] + c[0]) / 2 - .02, .045); pil(e[0] + .12, c[0] + .06, .1); pil(a[0] - .03, b[0] - .02, .035); }
  };
  const under = () => g.box(0, .2, 0, w * 1.7, .22, d.L * .86, [.02, .02, .02], 2);
  const mir = (z, y) => { for (const s of [-1, 1]) g.box(s * (w + .1), y, z, .2, .13, .1, W, 0); };
  if (t === 'sedan' || t === 'taxi' || t === 'police') {
    g.loft([[-h, w * .82, .42, .78], [-h + .12, w * .93, .3, .93], [-h + .7, w, .24, 1.0], [-1.2, w, .22, .98], [.7, w, .22, .95], [h - .95, w, .22, .87], [h - .25, w * .95, .24, .75], [h - .03, w * .82, .34, .62]], W, 0); under();
    cabin([[1.12, .93, w * .9], [.32, 1.43, w * .7], [-1.02, 1.44, w * .69], [-1.85, .98, w * .84]]); arch(); lights(.56, h - .1, -h + .05); g.box(0, .42, h - .05, w * 1.1, .16, .1, [.03, .03, .03], 2); mir(.85, .95); g.box(w + .004, .8, -.1, .012, .02, 2.6, [.03, .03, .03], 2); g.box(-w - .004, .8, -.1, .012, .02, 2.6, [.03, .03, .03], 2);
    if (t === 'taxi') { g.box(0, 1.46, -.3, .75, .2, .22, [1, .95, .7], 4); for (const s of [-1, 1]) for (let i = 0; i < 12; i++) if (i % 2) g.box(s * (w + .006), .62, -1.2 + i * .2, .012, .1, .2, K, 6); }
    if (t === 'police') { g.box(0, 1.46, -.3, 1.15, .12, .28, [.05, .05, .06], 6); g.box(-.36, 1.47, -.3, .4, .12, .26, [.02, .05, .8], 6); g.box(.36, 1.47, -.3, .4, .12, .26, [.8, .02, .02], 6); for (const s of [-1, 1]) g.box(s * (w + .008), .55, -.3, .014, .26, 2.4, [.03, .08, .3], 6); g.box(0, .35, h + .02, 1.2, .4, .08, [.03, .03, .03], 6); }
  } else if (t === 'suv') {
    g.loft([[-h, w * .88, .45, 1.0], [-h + .1, w * .97, .34, 1.12], [-1.2, w, .28, 1.12], [.9, w, .28, 1.1], [h - .8, w, .28, 1.04], [h - .2, w * .96, .32, .95], [h - .02, w * .85, .42, .78]], W, 0); under(); cabin([[1.2, 1.08, w * .92], [.55, 1.7, w * .77], [-1.95, 1.72, w * .76], [-h + .12, 1.1, w * .88]]); arch(.42); lights(.74, h - .08, -h + .04); g.box(0, .52, h - .03, w * 1.15, .3, .08, [.03, .03, .03], 3); mir(1.0, 1.1); for (const s of [-1, 1]) g.box(s * .62, 1.72, -.7, .05, .06, 1.9, [.1, .1, .1], 3);
  } else if (t === 'van') {
    g.loft([[-h, w * .96, .4, 2.1, .85, .08], [-h + .08, w, .3, 2.2, .85, .08], [.9, w, .3, 2.2, .85, .08], [1.35, w, .3, 2.12, .8, .1], [1.95, w * .98, .3, 1.35, .75], [h - .2, w * .95, .32, 1.12], [h, w * .85, .42, .9]], W, 0); under(); g.quad([w * .88, 1.4, 2.07], [w * .8, 2.1, 1.5], [-w * .8, 2.1, 1.5], [-w * .88, 1.4, 2.07], W, 1); for (const s of [-1, 1]) { const a = [s * (w + .01), 1.25, 1.75], b = [s * (w + .01), 1.25, .75], c = [s * (w * .97), 1.95, .75], e = [s * (w * .97), 1.95, 1.35]; s > 0 ? g.quad(a, b, c, e, W, 1) : g.quad(b, a, e, c, W, 1); } g.box(0, 1.45, -h - .01, 1.5, .5, .02, W, 1); arch(.41); lights(.75, h - .06, -h + .02); mir(1.6, 1.35);
  } else if (t === 'truck') {
    g.box(0, .95, -1.0, w * 2, 2.35, 5.5, [.92, .92, .9], 6); g.box(0, .55, -1, .9, .4, 5.4, [.05, .05, .05], 6); g.loft([[1.85, w * .92, .4, 2.35, .85, .1], [2.6, w * .92, .4, 2.35, .85, .1], [3.15, w * .92, .4, 1.6, .8], [h - .1, w * .9, .4, 1.4], [h, w * .85, .5, 1.2]], W, 0); g.quad([w * .82, 1.62, 3.27], [w * .74, 2.3, 2.77], [-w * .74, 2.3, 2.77], [-w * .82, 1.62, 3.27], W, 1); for (const s of [-1, 1]) g.box(s * w * .925, 1.45, 2.4, .02, .65, .85, W, 1); arch(.46); lights(.8, h - .05, -h + .02); mir(2.7, 1.6);
  } else if (t === 'bus') {
    g.box(0, .35, 0, w * 2, 2.65, d.L - .1, [.55, .6, .66], 0); g.box(0, .36, 0, w * 2.01, .75, d.L - .12, [.05, .16, .42], 6); for (const s of [-1, 1]) for (let i = 0; i < 9; i++) g.box(s * (w + .004), 1.45, -h + 1.1 + i * 1.22, .02, 1.05, 1.1, W, 1); g.box(0, 1.1, h - .04, w * 1.8, 1.5, .03, W, 1); g.box(0, 2.66, h - .03, w * 1.4, .25, .04, [1, .5, .1], 4); g.box(0, 3, -1, 1.6, .25, 5, [.6, .62, .64], 6); g.box(0, 1.5, -h + .04, w * 1.5, .9, .03, W, 1); arch(.5); lights(.6, h - .04, -h + .04);
  } else if (t === 'boat') {
    g.loft([[-h, w * .92, .0, .72, .85], [-1, w, -.1, .74, .85], [1, w, -.1, .82, .85], [2.2, w * .7, .0, .95, .85], [h, .08, .35, 1.1, .85]], W, 0); g.box(0, .74, -1.1, w * 1.5, .04, 2.8, [.25, .24, .22], 6); g.box(0, .75, .15, 1.2, .5, .35, W, 0); g.quad([.6, 1.25, .3], [.5, 1.65, .1], [-.5, 1.65, .1], [-.6, 1.25, .3], W, 1); g.box(0, .75, -.75, .55, .45, .5, [.35, .1, .08], 6); g.box(0, .3, -h - .15, .4, 1.0, .4, [.05, .05, .05], 6);
  }
  return g.geo();
}
export function wheelGeometry() {
  const g = new CB(), r = .345, w = .12, N = 18; for (let i = 0; i < N; i++) { const a = i / N * 6.2832, b = (i + 1) / N * 6.2832, P = (t, q, x) => [x, Math.sin(t) * q, Math.cos(t) * q]; g.quad(P(a, r, w), P(b, r, w), P(b, r, -w), P(a, r, -w), K, 2); for (const s of [1, -1]) { const X = w * s, f = (q0, q1, x0, x1, k) => s > 0 ? g.quad(P(a, q0, x0), P(a, q1, x1), P(b, q1, x1), P(b, q0, x0), K, k) : g.quad(P(b, q0, x0), P(b, q1, x1), P(a, q1, x1), P(a, q0, x0), K, k); f(r, .23, X, X * 1.05, 2); f(.23, .21, X * 1.05, X * .85, 3); f(.21, .07, i % 3 ? X * .55 : X * .85, X * .9, i % 3 ? 2 : 3); f(.07, 0, X * .95, X * .95, 3); } } return g.geo();
}
// ---------------------------------------------------------------- body
export function personGeometry() {
  const P = [], N = [], A = [], I = []; const loft = (st, limb, mat, seg = 8, cx = 0, cz = 0) => { // st: [y, rx, rz, ox, oz, mat?]
    const s = P.length / 3; st.forEach(([y, rx, rz, ox = 0, oz = 0, m]) => { for (let i = 0; i <= seg; i++) { const a = i / seg * 6.2832; P.push(cx + ox + Math.cos(a) * rx, y, cz + oz + Math.sin(a) * rz); N.push(Math.cos(a) / rx * .1, 0, Math.sin(a) / rz * .1); A.push(limb, m ?? mat, 0, 0); } });
    for (let j = 0; j < st.length - 1; j++) for (let i = 0; i < seg; i++) { const a = s + j * (seg + 1) + i, b = a + seg + 1; st[j + 1][0] > st[j][0] ? I.push(a, b, b + 1, a, b + 1, a + 1) : I.push(a, b + 1, b, a, a + 1, b + 1); }
  };
  loft([[.86, .01, .01], [.87, .15, .11], [.9, .164, .118, 0, 0, 1], [.905, .172, .124, 0, 0, 0], [1.0, .163, .113], [1.1, .15, .104], [1.25, .172, .118], [1.37, .185, .115], [1.425, .178, .1], [1.46, .125, .082], [1.49, .075, .066, 0, -.005], [1.5, .06, .06, 0, 0, 2], [1.57, .053, .055, 0, .01, 2]], 0, 0, 12);
  loft([[1.55, .02, .02, 0, .02], [1.558, .05, .058, 0, .03], [1.6, .066, .083, 0, .015], [1.66, .077, .096, 0, .004], [1.72, .078, .098], [1.77, .068, .086, 0, -.004], [1.81, .03, .04, 0, -.006], [1.815, .004, .004]], 1, 2, 12);
  loft([[1.62, .068, .06, 0, -.045], [1.7, .085, .086, 0, -.026], [1.735, .087, .106, 0, -.004], [1.78, .078, .098, 0, -.004], [1.825, .042, .054, 0, -.008], [1.832, .004, .004]], 1, 3, 12); loft([[1.645, .013, .012, 0, .098], [1.68, .008, .01, 0, .096]], 1, 2, 5);
  for (const [s, a, b, c, d] of [[1, 2, 3, 6, 7], [-1, 4, 5, 8, 9]]) {
    loft([[1.462, .012, .015], [1.452, .036, .045], [1.42, .05, .057], [1.35, .054, .058], [1.24, .049, .053], [1.12, .044, .047]], a, 0, 8, s * .203); loft([[1.14, .043, .046], [1.0, .038, .041], [.9, .034, .037], [.885, .03, .035, 0, 0, 2], [.83, .02, .042, 0, .008, 2], [.76, .016, .032, 0, .015, 2], [.74, .006, .01, 0, .015, 2]], b, 0, 8, s * .203);
    loft([[.95, .02, .02], [.94, .09, .1], [.8, .086, .096], [.62, .068, .076], [.47, .056, .063]], c, 1, 8, s * .092); loft([[.5, .057, .063], [.38, .057, .068, 0, -.012], [.2, .046, .053, 0, -.008], [.1, .05, .056, 0, -.004], [.085, .044, .09, 0, .035, 4], [.03, .048, .135, 0, .06, 4], [.0, .045, .13, 0, .06, 4]], d, 1, 8, s * .092);
  }
  loft([[.68, .018, .022, 0, .05], [.8, .018, .022, 0, .01], [.81, .016, .02], [.81, .016, .11, 0, .1], [.85, .016, .12, 0, .1], [.86, .005, .1, 0, .1]], 10, 4, 6, -.203); loft([[.05, .012, .012], [.3, .032, .032], [.55, .03, .03], [.8, .017, .017], [.88, .02, .02]].map(q => [q[0] - .0, q[1], q[2]]), 11, 5, 6, -.203, .02);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('aP', new THREE.Float32BufferAttribute(A, 4)); g.setIndex(I); g.computeVertexNormals(); return g;
}
