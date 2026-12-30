// A tiny mesh builder: boxes, cylinders, quads merged into one geometry with colour and a material number.
import * as THREE from 'three';
export class Mesh3 {
  constructor() { this.p = []; this.n = []; this.c = []; this.m = []; this.i = []; }
  col(c) { return typeof c === 'number' ? [((c >> 16 & 255) / 255) ** 2.2, ((c >> 8 & 255) / 255) ** 2.2, ((c & 255) / 255) ** 2.2] : c; }
  quad(a, b, c, d, col, m = 0) {
    const u = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], v = [d[0] - a[0], d[1] - a[1], d[2] - a[2]];
    let n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]; const l = Math.hypot(...n) || 1; n = n.map(x => x / l);
    const s = this.p.length / 3, k = this.col(col);
    for (const q of [a, b, c, d]) { this.p.push(...q); this.n.push(...n); this.c.push(...k); this.m.push(m); }
    this.i.push(s, s + 1, s + 2, s, s + 2, s + 3); return this;
  }
  // Box centred on x,z with its base at y; optional yaw.
  box(x, y, z, w, h, d, col, m = 0, yaw = 0, taper = 1) {
    const c = Math.cos(yaw), s = Math.sin(yaw), P = (a, b, e) => { const t = b ? taper : 1, X = a * w / 2 * t, Z = e * d / 2 * t; return [x + X * c + Z * s, y + b * h, z - X * s + Z * c]; };
    const A = P(-1, 0, 1), B = P(1, 0, 1), C = P(1, 1, 1), D = P(-1, 1, 1), E = P(-1, 0, -1), F = P(1, 0, -1), G = P(1, 1, -1), H = P(-1, 1, -1);
    this.quad(A, B, C, D, col, m).quad(F, E, H, G, col, m).quad(B, F, G, C, col, m).quad(E, A, D, H, col, m).quad(D, C, G, H, col, m);
    if (y > .06) this.quad(E, F, B, A, col, m); return this;
  }
  cyl(x, y, z, r, h, col, m = 0, seg = 8, r2 = r) {
    for (let i = 0; i < seg; i++) {
      const a = i / seg * Math.PI * 2, b = (i + 1) / seg * Math.PI * 2, p = (t, q, Y) => [x + Math.cos(t) * q, Y, z + Math.sin(t) * q];
      this.quad(p(b, r, y), p(a, r, y), p(a, r2, y + h), p(b, r2, y + h), col, m); if (r2 > .001) this.quad(p(b, r2, y + h), p(a, r2, y + h), [x, y + h, z], [x, y + h, z], col, m);
    } return this;
  }
  // Tube between two points.
  bar(a, b, r, col, m = 0) {
    const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], l = Math.hypot(...d) || 1; let u = Math.abs(d[1]) > l * .9 ? [1, 0, 0] : [0, 1, 0];
    const cr = (p, q) => { const v = [p[1] * q[2] - p[2] * q[1], p[2] * q[0] - p[0] * q[2], p[0] * q[1] - p[1] * q[0]], k = Math.hypot(...v) || 1; return v.map(e => e / k * r); };
    const s = cr(d, u), t = cr(d, s), P = (o, i, j) => [o[0] + s[0] * i + t[0] * j, o[1] + s[1] * i + t[1] * j, o[2] + s[2] * i + t[2] * j], k = [[-1, -1], [1, -1], [1, 1], [-1, 1]];
    for (let i = 0; i < 4; i++) { const e = k[i], f = k[(i + 1) % 4]; this.quad(P(a, ...e), P(b, ...e), P(b, ...f), P(a, ...f), col, m); } return this;
  }
  get empty() { return !this.i.length; }
  build() {
    const g = new THREE.BufferGeometry(), f = (a, n) => new THREE.Float32BufferAttribute(a, n);
    g.setAttribute('position', f(this.p, 3)); g.setAttribute('normal', f(this.n, 3)); g.setAttribute('color', f(this.c, 3)); g.setAttribute('aM', f(this.m, 1)); g.setIndex(this.i); return g;
  }
}
