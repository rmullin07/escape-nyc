// Turns map records into the visible city, a 250 m tile at a time, around the player.
import * as THREE from 'three';
import { TILE, hash, rng, inRing, hyp, pick } from './util.js';
import { facade, roofMat, propMat, landMat, greenMat, roadMat, waterMat, leafMat } from './materials.js';
import { Mesh3 } from './geo.js';
import { RETAIL } from './data.js';

const lin = c => { const k = new THREE.Color(c); return [k.r, k.g, k.b]; };
const PAL = [
  ['#8a4a35', '#7a3f2e', '#96583f', '#a5694b', '#6e3a2c', '#b08a68', '#8f5b48', '#c2a582'], ['#6b4635', '#7a5240', '#5d3c30', '#8a6450', '#a58a72', '#b9a58c'], ['#b39a7a', '#a88b6c', '#c4b298', '#96745a', '#8c5a44', '#cbbfa9', '#a99a86'],
  ['#aaa396', '#a3937c', '#94694f', '#b3ada2', '#9c978f', '#86573f'], ['#4d5a63', '#38444c', '#5f6c74', '#2f3a40', '#6e7a80', '#4a4038'], ['#b5ad9f', '#a39c90', '#c6bfb2', '#8e8a83', '#777672'],
  ['#b8b2a4', '#aca493', '#a39c8c', '#c2bcb0', '#84918b', '#97432e'], ['#8f5a44', '#7d4a37', '#a67a5e', '#9a8f80'], ['#94573f', '#a06247', '#8a5039', '#ac7355']].map(a => a.map(lin));
export const NAMES = {
  1: ['Corner Drugs', 'Hudson Pharmacy', 'Five Boro Rx', 'Mercer Chemists', 'Allwell Drugs'], 2: ['Lucky 7 Deli', 'Sunrise Grocery', 'Big Apple Gourmet', 'Avenue Fruit & Veg', 'Empire Market', 'Night Owl Deli', 'Three Star Grocery'],
  6: ['Gas & Go', 'West Side Fuel'], 7: ['Kessler Hardware', 'Bolt & Beam', 'True North Tools', 'Lock & Key Supply'], 8: ['Uptown Athletics', 'Summit Outfitters', 'Ringside Sports'], 9: ['Hotel Marlowe', 'The Carrow', 'Grand Alder Hotel'],
  12: ['First Harbor Bank', 'Knickerbocker Trust', 'Union Federal'], 13: ['The Blind Pigeon', "Mulvaney's", 'Red Hook Tap', 'Last Call', 'The Iron Horse'], 14: ['Circuit Block', 'Phone & Fix', 'Volt Electronics'],
  15: ['Thread & Co', 'Mott Denim', 'Second Skin', 'Garment House', 'Off The Rack'], 16: ['Daily Grind', 'Bodega Beans', 'Corner Cup', 'Slow Drip'], 17: ["Sal's Pizza", 'Golden Wok', 'Taqueria Luna', 'Bombay Grill', 'Noodle House', 'Ocean Diner', 'Blue Plate', 'Pho 88', 'Falafel King', 'Steak & Ale'],
  18: ['Spin City Wash', 'Bubble Laundromat', '24 Hr Laundry'], 19: ['Iron Yard Gym', 'Grit Gym'],
};
export const shopName = b => NAMES[b.use] ? NAMES[b.use][Math.floor(hash(b.id * 3.3) * NAMES[b.use].length)] : b.name;

export class City {
  constructor(scene, map, q) {
    this.scene = scene; this.map = map; this.q = q; this.tiles = new Map(); this.queue = []; this.last = '';
    this.signAtlas(); this.base(); this.props(); this.bridges();
  }
  // ------------------------------------------------------------ water, land, the far shore
  base() {
    const m = this.map.meta, add = (g, mat, o) => { const e = new THREE.Mesh(g, mat); e.renderOrder = o; e.receiveShadow = o > -90; e.frustumCulled = false; e.matrixAutoUpdate = false; this.scene.add(e); return e; };
    const w = new THREE.PlaneGeometry(60000, 60000); w.rotateX(-Math.PI / 2); add(w, waterMat, -100);
    const shape = p => { const f = (Q, a) => { for (let i = 0; i < a.length; i += 2) i ? Q.lineTo(a[i], a[i + 1]) : Q.moveTo(a[i], a[i + 1]); return Q; }, s = f(new THREE.Shape(), p[0]); for (const h of p.slice(1)) s.holes.push(f(new THREE.Path(), h)); return s; };
    const flat = l => { const g = new THREE.ShapeGeometry(l.map(shape)); g.rotateX(Math.PI / 2); const n = g.attributes.normal; for (let i = 0; i < n.count; i++) n.setXYZ(i, 0, 1, 0); const x = g.index.array; for (let i = 0; i < x.length; i += 3) { const t = x[i]; x[i] = x[i + 1]; x[i + 1] = t; } return g; };
    landMat.side = greenMat.side = roadMat.side = THREE.DoubleSide;
    const og = flat(m.other), om = greenMat; og.setAttribute('aK', new THREE.Float32BufferAttribute(new Float32Array(og.attributes.position.count).fill(8), 1)); add(og, om, -99);
    add(flat(m.land), landMat, -98);
    const FW = { p: [], n: [], c: [], f: [], g: [], i: [] }; m.far.forEach((b, i) => {
      const [ax, az, bx, bz, cx, cz, h] = b, dx = ax + cx - bx, dz = az + cz - bz, P = [[ax, az], [bx, bz], [cx, cz], [dx, dz]];
      const ar = (bx - ax) * (cz - bz) - (bz - az) * (cx - bx); if (ar < 0) P.reverse();
      const u = hash(ax); this.walls(FW, { id: 60000 + i, h, base: 0, style: h > 70 ? (u < .6 ? 4 : 3) : u < .35 ? 0 : u < .6 ? 7 : u < .85 ? 3 : 5, use: 0, col: -1, part: false, dk: -1, ef: '0000', rs: 0, rh: 0, rings: [new Float32Array(P.flat())] }, true);
    });
    const f = this.wallMesh(FW); f.frustumCulled = false; this.scene.add(f);
  }
  // Cheap skyline for everything beyond the detailed radius.
  async skyline(prog) {
    this.sky = new Map(); let n = 0; const N = this.map.raw.size;
    for (const [k, t] of this.map.raw) {
      const W = { p: [], n: [], c: [], f: [], g: [], i: [] };
      t[2].forEach((r, i) => { const h = r[0] / 10; if (h < 13 || r[5] === 1 && h < 60) return; this.walls(W, this.lite(t, r, i), true); });
      if (W.i.length) { const m = this.wallMesh(W); m.castShadow = false; this.scene.add(m); this.sky.set(k, m); }
      if (++n % 60 === 0) { prog(n / N); await new Promise(r => setTimeout(r)); }
    }
  }
  lite(t, r, i) {
    const o = new Float32Array(r[11].length); let x = 0, z = 0; for (let j = 0; j < o.length; j += 2) { x += r[11][j]; z += r[11][j + 1]; o[j] = x / 10 + t[0] * TILE; o[j + 1] = z / 10 + t[1] * TILE; }
    return { id: t.id0 + i, h: r[0] / 10, base: r[1] / 10, style: r[2], use: r[3], col: r[4], part: r[5] === 2, dk: -1, ef: r[10], rs: r[8], rh: r[9] / 10, rings: [o] };
  }
  color(b) {
    const p = PAL[b.style] || PAL[0], c = p[Math.floor(hash(b.id * 1.37) * p.length)], v = .85 + hash(b.id * 2.9) * .3;
    if (b.col > 0 && b.col !== 0xffffff) { const k = new THREE.Color(b.col), m = .8 / Math.max(.8, Math.max(k.r, k.g, k.b) * 1.3); return [k.r * m * .85, k.g * m * .85, k.b * m * .85]; }
    const g = (c[0] * .4 + c[1] * .5 + c[2] * .1), m = .3; return [(c[0] + (g - c[0]) * m) * v, (c[1] + (g - c[1]) * m) * v, (c[2] + (g - c[2]) * m) * v];
  }
  walls(W, b, lite) {
    const col = this.color(b), H = b.h, B = b.base; let top = H - (b.rh && b.rs ? Math.min(b.rh, H - B) : 0), id = b.id;
    const parap = !lite && !b.part && H > 9 ? .9 : 0;
    const vert = (x, y, z, nx, ny, nz, u, L, ef, c = col) => { W.p.push(x, y, z); W.n.push(nx, ny, nz); W.c.push(...c); W.f.push(u, L, H, B); W.g.push(b.style, id, b.use, ef); };
    b.rings.forEach((R, ri) => {
      const n = R.length / 2; for (let k = 0; k < n; k++) {
        const j = (k + 1) % n, ax = R[k * 2], az = R[k * 2 + 1], bx = R[j * 2], bz = R[j * 2 + 1], L = hyp(bx - ax, bz - az); if (L < .05) continue;
        const nx = (bz - az) / L, nz = -(bx - ax) / L; let ef = ri ? 0 : +b.ef[k] || 0; if (ri === 0 && k === b.dk) ef = 3; if (b.part) ef = 0;
        let s = W.p.length / 3;
        vert(bx, B, bz, nx, 0, nz, L, L, ef); vert(ax, B, az, nx, 0, nz, 0, L, ef); vert(ax, top, az, nx, 0, nz, 0, L, ef); vert(bx, top, bz, nx, 0, nz, L, L, ef); W.i.push(s, s + 1, s + 2, s, s + 2, s + 3);
        if (parap) { s += 4; const c = [.28, .26, .24]; vert(ax, H - .9, az, -nx, 0, -nz, 0, L, 1, c); vert(bx, H - .9, bz, -nx, 0, -nz, L, L, 1, c); vert(bx, H, bz, -nx, 0, -nz, L, L, 1, c); vert(ax, H, az, -nx, 0, -nz, 0, L, 1, c); W.i.push(s, s + 1, s + 2, s, s + 2, s + 3); }
      }
    });
    // roof
    const O = b.rings[0], n = O.length / 2, ry = H - parap, rc = b.rs ? [col[0] * .8, col[1] * .8, col[2] * .8] : hash(id * 5.1) < .3 ? [.42, .42, .41] : hash(id * 5.1) < .75 ? [.11, .108, .105] : [.22, .2, .185];
    const RW = lite ? W : W.roof; const rv = (x, y, z, nx = 0, ny = 1, nz = 0) => { if (lite) vert(x, y, z, nx, ny, nz, 0, .5, 1, rc); else { RW.p.push(x, y, z); RW.n.push(nx, ny, nz); RW.c.push(...rc); } };
    if (b.rs && b.rh > .4) {
      let cx = 0, cz = 0; for (let k = 0; k < n; k++) { cx += O[k * 2]; cz += O[k * 2 + 1]; } cx /= n; cz /= n;
      const steps = b.rs === 2 ? 5 : 1, rise = H - top, prof = i => b.rs === 2 ? [Math.cos(i / steps * Math.PI / 2), Math.sin(i / steps * Math.PI / 2)] : b.rs === 3 ? [1 - i * .62, i] : [1 - i * .985, i];
      for (let i = 0; i < steps; i++) { const [s0, h0] = prof(i), [s1, h1] = prof(i + 1); for (let k = 0; k < n; k++) { const j = (k + 1) % n, P = (q, s, h) => [cx + (O[q * 2] - cx) * s, top + rise * h, cz + (O[q * 2 + 1] - cz) * s], A = P(k, s0, h0), Bp = P(j, s0, h0), C = P(j, s1, h1), D = P(k, s1, h1), ex = Bp[0] - A[0], ez = Bp[2] - A[2], l = hyp(ex, ez) || 1, s = RW.p.length / 3; for (const q of [Bp, A, D, C]) rv(...q, ez / l * .75, .65, -ex / l * .75); RW.i.push(s, s + 1, s + 2, s, s + 2, s + 3); } }
      if (b.rs === 3) { const s = RW.p.length / 3, v = []; for (let k = 0; k < n; k++) { const x = cx + (O[k * 2] - cx) * .38, z = cz + (O[k * 2 + 1] - cz) * .38; v.push(new THREE.Vector2(x, z)); rv(x, H, z); } for (const t of THREE.ShapeUtils.triangulateShape(v, [])) RW.i.push(s + t[0], s + t[2], s + t[1]); }
    } else {
      const v = b.rings.map(R => { const o = []; for (let k = 0; k < R.length; k += 2) o.push(new THREE.Vector2(R[k], R[k + 1])); return o; }), s = RW.p.length / 3;
      for (const r of v) for (const q of r) rv(q.x, ry, q.y);
      for (const t of THREE.ShapeUtils.triangulateShape(v[0], v.slice(1))) { const all = v.flat(), [a, c, d] = t.map(i => all[i]); const cr = (c.x - a.x) * (d.y - a.y) - (c.y - a.y) * (d.x - a.x); cr > 0 ? RW.i.push(s + t[0], s + t[2], s + t[1]) : RW.i.push(s + t[0], s + t[1], s + t[2]); }
    }
  }
  wallMesh(W) {
    const g = new THREE.BufferGeometry(), f = (a, n) => new THREE.Float32BufferAttribute(a, n);
    g.setAttribute('position', f(W.p, 3)); g.setAttribute('normal', f(W.n, 3)); g.setAttribute('color', f(W.c, 3)); g.setAttribute('aF', f(W.f, 4)); g.setAttribute('aG', f(W.g, 4)); g.setIndex(W.i);
    const m = new THREE.Mesh(g, facade); m.matrixAutoUpdate = false; m.receiveShadow = true; return m;
  }
  // ------------------------------------------------------------ one detailed tile
  build(k) { const it = this.make(k); let r; do r = it.next(); while (!r.done); return r.value; }
  *make(k) {
    const T = this.map.tile(k); if (!T) return null; const G = new THREE.Group(); G.matrixAutoUpdate = false;
    const W = { p: [], n: [], c: [], f: [], g: [], i: [], roof: { p: [], n: [], c: [], i: [] } }, X = new Mesh3(), S = { p: [], u: [], i: [], n: [] };
    for (const b of T.b) { if (!b.ghost) this.walls(W, b); this.trim(X, S, b); yield; }
    if (W.i.length) { const m = this.wallMesh(W); m.castShadow = true; G.add(m); const g = new THREE.BufferGeometry(), f = (a, n) => new THREE.Float32BufferAttribute(a, n), R = W.roof; g.setAttribute('position', f(R.p, 3)); g.setAttribute('normal', f(R.n, 3)); g.setAttribute('color', f(R.c, 3)); g.setIndex(R.i); const r = new THREE.Mesh(g, roofMat); r.castShadow = r.receiveShadow = true; r.matrixAutoUpdate = false; G.add(r); } yield;
    if (!X.empty) { const m = new THREE.Mesh(X.build(), propMat); m.castShadow = m.receiveShadow = true; m.matrixAutoUpdate = false; G.add(m); } yield;
    if (S.i.length) { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(S.p, 3)); g.setAttribute('normal', new THREE.Float32BufferAttribute(S.n, 3)); g.setAttribute('uv', new THREE.Float32BufferAttribute(S.u, 2)); g.setIndex(S.i); const m = new THREE.Mesh(g, this.signMat); m.matrixAutoUpdate = false; G.add(m); }
    yield; this.ground(G, T, k); this.scene.add(G); return G;
  }
  // Cornices, fire escapes, awnings, stoops, water towers, rooftop machinery.
  trim(X, S, b) {
    if (b.part) return; const r = rng(b.id), O = b.rings[0], n = O.length / 2, H = b.h;
    if (b.door) {
      const d = b.door, P = (a, o, y) => [d.x + d.tx * a + d.nx * o, y, d.z + d.tz * a + d.nz * o], bx = (a0, a1, o0, o1, y0, y1, c, m = 0) => {
        const p = [P(a0, o1, y0), P(a1, o1, y0), P(a1, o1, y1), P(a0, o1, y1), P(a0, o0, y0), P(a1, o0, y0), P(a1, o0, y1), P(a0, o0, y1)];
        X.quad(p[1], p[0], p[3], p[2], c, m).quad(p[0], p[4], p[7], p[3], c, m).quad(p[5], p[1], p[2], p[6], c, m).quad(p[2], p[3], p[7], p[6], c, m).quad(p[0], p[1], p[5], p[4], c, m);
      };
      if (RETAIL.has(b.use)) {
        const w = Math.min(d.L * .5 - .2, 7), c = lin(pick(r, ['#1f4a33', '#5c1620', '#1b2a4a', '#1a1a1a', '#a3241f', '#b8860b', '#d8d2c2', '#1d5a5e', '#3a2a20', '#7a3b12', '#2f3d2a', '#444a52', '#8c1c2e', '#e3dccb']));
        if (w > 1) {
          bx(-w, w, 0, .16, 3.12, 4.05, c);
          if (r() < .5 && b.use !== 12) { const y = 2.95, o = 1.25; X.quad(P(w, o, y - .35), P(-w, o, y - .35), P(-w, .02, y + .3), P(w, .02, y + .3), c, 6); X.quad(P(-w, o, y - .35), P(w, o, y - .35), P(w, .02, y + .28), P(-w, .02, y + .28), c.map(v => v * .4), 6); X.quad(P(w, o, y - .6), P(-w, o, y - .6), P(-w, o, y - .35), P(w, o, y - .35), c, 6); }
          const nm = shopName(b), a = this.sign(nm, b.use), hh = .38, hw = Math.min(w * .94, hh * a.r), s = S.p.length / 3;
          for (const [q, y, u, v] of [[hw, 3.58 - hh, a.u0, a.v0], [-hw, 3.58 - hh, a.u1, a.v0], [-hw, 3.58 + hh, a.u1, a.v1], [hw, 3.58 + hh, a.u0, a.v1]]) { S.p.push(...P(q, .18, y)); S.u.push(u, v); S.n.push(d.nx, 0, d.nz); } S.i.push(s, s + 1, s + 2, s, s + 2, s + 3);
        }
      } else {
        bx(-1.15, 1.15, 0, .5, 2.8, 2.95, 0x3a3530); bx(-.12, .12, .1, .3, 2.62, 2.78, 0xffe0b0, 2);
        if (b.style === 1) for (let i = 0; i < 3; i++) bx(-1, 1, 0, .9 - i * .3, i * .0, .05 + i * .05, 0x6b5548);
        if (H > 40 && b.style !== 4 && r() < .55) { const c = pick(r, [0x1d3b2a, 0x5a1620, 0x1c2742, 0x222222]); bx(-1.5, 1.5, 0, 3.4, 2.95, 3.35, c, 6); bx(-1.45, -1.4, 3.3, 3.35, 0, 2.95, 0xb08d4a, 1); bx(1.4, 1.45, 3.3, 3.35, 0, 2.95, 0xb08d4a, 1); }
      }
      if (b.use === 3) { bx(-4, 4, 0, .3, 4.2, 5.2, 0xb01818, 2); bx(-.2, .2, .3, .36, 4.35, 5.05, 0xffffff, 3); bx(-.35, .35, .3, .36, 4.55, 4.85, 0xffffff, 3); }
      if (b.use === 4) { bx(-1.7, -1.45, .1, .35, 2.2, 2.6, 0x30a050, 3); bx(1.45, 1.7, .1, .35, 2.2, 2.6, 0x30a050, 3); bx(-3, 3, 0, .2, 3.2, 4, 0x14264d); }
      if (b.use === 5) for (const q of [-4.5, 4.5]) if (Math.abs(q) + 2 < d.L / 2) bx(q - 1.8, q + 1.8, 0, .08, 0, 3.7, 0xa01512);
    }
    // cornice and fire escapes on the street side
    for (let k = 0; k < n; k++) {
      const f = +b.ef[k]; if (f === 1) continue; const j = (k + 1) % n, ax = O[k * 2], az = O[k * 2 + 1], bx = O[j * 2], bz = O[j * 2 + 1], L = hyp(bx - ax, bz - az); if (L < 3) continue;
      const tx = (bx - ax) / L, tz = (bz - az) / L, nx = tz, nz = -tx, P = (a, o, y) => [ax + tx * a + nx * o, y, az + tz * a + nz * o];
      const bar = (a0, a1, o, y0, y1, c) => { X.quad(P(a1, o, y0), P(a0, o, y0), P(a0, o, y1), P(a1, o, y1), c); X.quad(P(a1, o, y1), P(a0, o, y1), P(a0, 0, y1), P(a1, 0, y1), c); X.quad(P(a0, o, y0), P(a1, o, y0), P(a1, 0, y0), P(a0, 0, y0), c); X.quad(P(a0, o, y0), P(a0, 0, y0), P(a0, 0, y1), P(a0, o, y1), c); X.quad(P(a1, 0, y0), P(a1, o, y0), P(a1, o, y1), P(a1, 0, y1), c); };
      const c = this.color(b).map(v => Math.min(.5, v * 1.15 + .03));
      if (f === 2 && !b.ghost && H > 9 && b.style !== 4 && b.style !== 8 && H < 90) { bar(0, L, .5, H - .32, H + .05, c); bar(0, L, .28, H - .85, H - .32, c); if (b.style < 3 && H > 16) bar(0, L, .14, 4.15, 4.4, c); }
      if (b.style === 0 && H > 11 && H < 27 && (f === 2 || (f === 0 && L > 5 && r() < .4)) && L > 4.5) {
        const fh = (H - 5.6) / Math.max(1, Math.floor((H - 5.6) / 3.1)), col = 0x17191a, m = L * .5, w = Math.min(2.1, L * .36); let side = 1;
        for (let y = 4.4 + .55; y < H - 2.2; y += fh) {
          for (let i = 0; i <= 5; i++) X.quad(P(m - w, .1 + i * .19, y), P(m + w, .1 + i * .19, y), P(m + w, .16 + i * .19, y), P(m - w, .16 + i * .19, y), col, 1).quad(P(m - w, .16 + i * .19, y), P(m + w, .16 + i * .19, y), P(m + w, .1 + i * .19, y), P(m - w, .1 + i * .19, y), col, 1);
          for (const h of [.05, .5, .95]) X.bar(P(m - w, 1.1, y + h), P(m + w, 1.1, y + h), .018, col, 1);
          for (let q = -w; q <= w + .01; q += w / 5) X.bar(P(m + q, 1.1, y), P(m + q, 1.1, y + .95), .012, col, 1);
          for (const q of [-w, w]) X.bar(P(m + q, 0, y + .95), P(m + q, 1.1, y + .95), .018, col, 1).bar(P(m + q, 0, y - .7), P(m + q, 1.05, y), .022, col, 1);
          if (y + fh < H - 2.2) for (const o of [.35, .75]) X.bar(P(m - w * .7 * side, o, y), P(m + w * .55 * side, o, y + fh), .025, col, 1); side = -side;
        }
      }
    }
    if (b.ghost || H < 9) return;
    // rooftop
    const a = this.spot(b); if (!a) return; const [cx, cz, rad] = a, y = H - .9, yaw = Math.atan2(O[3] - O[1], O[2] - O[0]) * -1;
    if (rad > 2) X.box(cx, y, cz, 3, 2.7, 3.6, 0x6b5c50, 0, yaw);
    if (rad > 3.4 && H > 19 && H < 110 && b.style !== 4 && r() < .62) {
      const x = cx + Math.cos(yaw) * 0, z = cz, h = 2.7; for (const [i, j] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) X.bar([x + i * 1.35, y + h, z + j * 1.35], [x + i * 1.2, y + h + 3, z + j * 1.2], .07, 0x2c2624, 1);
      X.cyl(x, y + h + 3, z, 1.75, 3.4, 0x6d4e38, 5, 14, 1.65).cyl(x, y + h + 6.4, z, 1.85, 1.3, 0x3d3530, 0, 14, .05); for (let i = 0; i < 4; i++) X.cyl(x, y + h + 3.3 + i * .8, z, 1.78, .05, 0x222222, 1, 14);
    }
    const m = Math.min(7, Math.floor(rad / 1.7)); for (let i = 0; i < m; i++) { const q = r() * 6.28, d = 3 + r() * Math.max(0, rad - 3.4), x = cx + Math.cos(q) * d, z = cz + Math.sin(q) * d; if (d > rad - .8) continue; r() < .6 ? X.box(x, y, z, 1.2 + r() * 1.4, .9 + r() * .8, 1 + r(), pick(r, [0x9a9c9c, 0x868a8a, 0xa8a39a]), 1, yaw) : X.cyl(x, y, z, .16, .9 + r(), 0x8d8f8f, 1, 7); }
    if (H > 14 && r() < .3) X.bar([cx + rad * .6, y, cz], [cx + rad * .6, y + 3.5, cz], .025, 0x888888, 1).bar([cx + rad * .6 - .7, y + 3, cz], [cx + rad * .6 + .7, y + 3, cz], .02, 0x888888, 1);
  }
  // Roomiest point inside a footprint and its clearance.
  spot(b) {
    if (b.sp !== undefined) return b.sp; const O = b.rings[0], N = 6; let best = null;
    for (let i = 1; i < N; i++) for (let j = 1; j < N; j++) { const x = b.x0 + (b.x1 - b.x0) * i / N, z = b.z0 + (b.z1 - b.z0) * j / N; if (!inRing(O, x, z)) continue; let d = 99; for (const R of b.rings) for (let k = 0, q = R.length - 2; k < R.length; q = k, k += 2) { const ex = R[k] - R[q], ez = R[k + 1] - R[q + 1], l = ex * ex + ez * ez || 1, t = Math.max(0, Math.min(1, ((x - R[q]) * ex + (z - R[q + 1]) * ez) / l)); d = Math.min(d, hyp(R[q] + ex * t - x, R[q + 1] + ez * t - z)); } if (b.rings.slice(1).some(h => inRing(h, x, z))) continue; if (!best || d > best[2]) best = [x, z, d]; }
    return b.sp = best;
  }
  // ------------------------------------------------------------ parks, paths, streets
  ground(G, T, k) {
    const p = [], K = [], idx = []; const y = 0;
    const addPoly = (rings, kind) => { const v = rings.map(R => { const o = []; for (let i = 0; i < R.length; i += 2) o.push(new THREE.Vector2(R[i], R[i + 1])); return o; }), s = p.length / 3; for (const q of v.flat()) { p.push(q.x, y, q.y); K.push(kind); } for (const t of THREE.ShapeUtils.triangulateShape(v[0], v.slice(1))) idx.push(s + t[0], s + t[1], s + t[2]); };
    const line = (R, w, kind) => { for (let i = 2; i < R.length; i += 2) { const dx = R[i] - R[i - 2], dz = R[i + 1] - R[i - 1], l = hyp(dx, dz) || 1, ex = dx / l * w * .3, ez = dz / l * w * .3, nx = -dz / l * w, nz = dx / l * w, s = p.length / 3; for (const q of [[R[i - 2] - ex + nx, R[i - 1] - ez + nz], [R[i - 2] - ex - nx, R[i - 1] - ez - nz], [R[i] + ex - nx, R[i + 1] + ez - nz], [R[i] + ex + nx, R[i + 1] + ez + nz]]) { p.push(q[0], y, q[1]); K.push(kind); } idx.push(s, s + 1, s + 2, s, s + 2, s + 3); } };
    for (const pass of [0, 1]) for (const g of T.ground) if (pass === 0 ? g.kind < 7 : false) addPoly(g.rings, g.kind);
    for (const g of T.ground) if (g.kind > 7) line(g.rings[0], g.kind === 9 ? 1.4 : 1.7, g.kind);
    for (const g of T.ground) if (g.kind === 7) addPoly(g.rings, 7);
    if (idx.length) { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('normal', up(p.length / 3)); g.setAttribute('aK', new THREE.Float32BufferAttribute(K, 1)); g.setIndex(idx); const m = new THREE.Mesh(g, greenMat); m.renderOrder = -90; m.receiveShadow = true; m.matrixAutoUpdate = false; G.add(m); }
    const E = this.map.edgeTiles.get(k); if (!E) return;
    const mk = curb => {
      const q = [], R = [], S = [], ix = [];
      for (const e of E) {
        const w = e.w + (curb ? .17 : 0), n = e.s.length, s = q.length / 3, cls = curb ? -1 : e.cls;
        for (let i = 0; i < n; i++) {
          const j = i * 2, P = e.p; let dx = 0, dz = 0; if (i > 0) { const a = P[j] - P[j - 2], b = P[j + 1] - P[j - 1], l = hyp(a, b) || 1; dx += a / l; dz += b / l; } if (i < n - 1) { const a = P[j + 2] - P[j], b = P[j + 3] - P[j + 1], l = hyp(a, b) || 1; dx += a / l; dz += b / l; }
          const l = hyp(dx, dz) || 1, sc = i > 0 && i < n - 1 ? Math.min(1.6, 2 / l) : 1, nx = -dz / l * w * sc, nz = dx / l * w * sc;
          q.push(P[j] + nx, 0, P[j + 1] + nz, P[j] - nx, 0, P[j + 1] - nz); R.push(w, e.s[i], e.w, e.L, -w, e.s[i], e.w, e.L); for (let z = 0; z < 2; z++) S.push(e.t0, e.t1, e.ow, cls);
          if (i) { const a = s + i * 2; ix.push(a - 2, a - 1, a + 1, a - 2, a + 1, a); }
        }
        for (const nd of [e.a, e.b]) if (this.map.adj[nd].length > 1) { const c = this.map.nodes[nd], s2 = q.length / 3, N = 10; q.push(c[0], 0, c[1]); R.push(0, 0, 99, 0); S.push(0, 0, 0, curb ? -1 : -2); for (let a = 0; a <= N; a++) { q.push(c[0] + Math.cos(a / N * 6.2832) * w * .985, 0, c[1] + Math.sin(a / N * 6.2832) * w * .985); R.push(0, 0, 99, 0); S.push(0, 0, 0, curb ? -1 : -2); if (a) ix.push(s2, s2 + a, s2 + a + 1); } }
      }
      const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(q, 3)); g.setAttribute('normal', up(q.length / 3)); g.setAttribute('aR', new THREE.Float32BufferAttribute(R, 4)); g.setAttribute('aS', new THREE.Float32BufferAttribute(S, 4)); g.setIndex(ix);
      const m = new THREE.Mesh(g, roadMat); m.renderOrder = curb ? -80 : -70; m.receiveShadow = true; m.matrixAutoUpdate = false; G.add(m);
    }; mk(true); mk(false);
  }
  // ------------------------------------------------------------ signs with lettering
  signAtlas() {
    const c = this.cv = document.createElement('canvas'); c.width = c.height = 2048; this.cx = c.getContext('2d'); this.cx.clearRect(0, 0, 2048, 2048); this.slots = new Map(); this.sy = 0; this.sx = 0;
    this.tex = new THREE.CanvasTexture(c); this.tex.colorSpace = THREE.SRGBColorSpace; this.tex.anisotropy = 8;
    this.signMat = new THREE.MeshStandardMaterial({ map: this.tex, transparent: true, roughness: .6, emissive: 0xffffff, emissiveMap: this.tex, emissiveIntensity: .1, polygonOffset: true, polygonOffsetFactor: -2 });
    for (const u in NAMES) for (const n of NAMES[u]) this.sign(n, +u); this.tex.needsUpdate = true;
  }
  sign(t, u) {
    const k = t; if (this.slots.has(k)) return this.slots.get(k); const g = this.cx, H = 96, fs = ['900 62px Arial Black, Arial', '700 64px Georgia, serif', 'italic 700 66px Georgia, serif', '700 62px "Trebuchet MS", sans-serif', '800 60px Impact, "Arial Narrow", sans-serif'];
    const s = [...t].reduce((a, c) => a * 31 + c.charCodeAt(0) | 0, 7) >>> 0; g.font = fs[s % 5]; const w = Math.min(1000, g.measureText(t).width + 30); if (this.sx + w > 2048) { this.sx = 0; this.sy += H; }
    if (this.sy + H > 2048) return { u0: 0, u1: .1, v0: .9, v1: 1, r: 3 };
    g.textBaseline = 'middle'; g.strokeStyle = 'rgba(0,0,0,.6)'; g.lineWidth = 9; g.lineJoin = 'round'; g.strokeText(t, this.sx + 14, this.sy + 48, 970); g.lineWidth = 3; g.fillStyle = ['#fff', '#ffe9a8', '#ffd23c', '#f6f1e4', '#ff6a55', '#bfe8ff'][(s >> 4) % 6]; g.fillText(t, this.sx + 14, this.sy + 48, 970);
    const r = { u0: this.sx / 2048, u1: (this.sx + w) / 2048, v0: 1 - (this.sy + H) / 2048, v1: 1 - this.sy / 2048, r: w / H }; this.sx += w; this.slots.set(k, r); return r;
  }
  // Green street-name blades at the closest corners.
  blade(t) {
    this.blades ??= new Map(); if (this.blades.has(t)) return this.blades.get(t); const c = document.createElement('canvas'); c.width = 512; c.height = 96; const g = c.getContext('2d'); g.fillStyle = '#0b5a36'; g.fillRect(0, 0, 512, 96); g.strokeStyle = '#e9efe9'; g.lineWidth = 5; g.strokeRect(6, 6, 500, 84); g.fillStyle = '#fff'; g.font = '700 58px "Arial Narrow", Arial, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText(t.replace('Street', 'St').replace('Avenue', 'Av').replace(/^West /, 'W ').replace(/^East /, 'E ').replace('Boulevard', 'Blvd').replace('Place', 'Pl'), 256, 51, 480); const x = new THREE.CanvasTexture(c); x.colorSpace = THREE.SRGBColorSpace; x.anisotropy = 4; const m = new THREE.MeshStandardMaterial({ map: x, side: THREE.DoubleSide, roughness: .5, emissive: 0xffffff, emissiveMap: x, emissiveIntensity: .06 }); this.blades.set(t, m); return m;
  }
  streetSigns(x, z) {
    this.sg ??= (() => { const g = new THREE.Group(); this.scene.add(g); return g; })(); const L = [];
    for (const e of this.map.edgesNear(x, z, 90)) if (e.cls < 6 && e.name) for (const [n, d] of [[e.a, 0], [e.b, e.L]]) { const c = this.map.nodes[n], q = hyp(c[0] - x, c[1] - z); if (q < 85 && this.map.adj[n].length > 2) L.push([q, n, e, d]); }
    L.sort((a, b) => a[0] - b[0]); const seen = new Set(); let i = 0; const geo = this.bg ??= new THREE.PlaneGeometry(1.15, .215);
    for (const [, n, e, d] of L) { const k = n + e.name; if (seen.has(k) || i > 23) continue; seen.add(k); const c = this.corner(n), y = 3.05 + (seen.has(n) ? .28 : 0); seen.add(n); const p = this.map.edgePoint(e, d); let m = this.sg.children[i]; if (!m) { m = new THREE.Mesh(geo, this.blade(e.name)); this.sg.add(m); } m.visible = true; m.material = this.blade(e.name); m.position.set(c[0], y, c[1]); m.rotation.y = -Math.atan2(p[3], p[2]); i++; }
    for (; i < this.sg.children.length; i++) this.sg.children[i].visible = false;
  }
  corner(n) { // a sidewalk spot at an intersection
    this.cn ??= new Map(); if (this.cn.has(n)) return this.cn.get(n); const N = this.map.nodes[n], A = this.map.adj[n].filter(e => e.cls < 6), v = [];
    for (const e of A) { const p = this.map.edgePoint(e, e.a === n ? 0 : e.L), s = e.a === n ? 1 : -1; v.push([p[2] * s, p[3] * s, e.w]); }
    let best = [N[0] + 6, N[1] + 6]; for (let i = 0; i < v.length; i++) for (let j = 0; j < v.length; j++) { const a = v[i], b = v[j], cr = a[0] * b[1] - a[1] * b[0]; if (cr > .5) { best = [N[0] + a[0] * (b[2] + .9) / cr + b[0] * (a[2] + .9) / cr, N[1] + a[1] * (b[2] + .9) / cr + b[1] * (a[2] + .9) / cr]; i = 99; break; } } this.cn.set(n, best); return best;
  }
  // ------------------------------------------------------------ street furniture and trees (instanced)
  props() {
    const L = this.leafTex(), I = (g, m, n, sh = true) => { const e = new THREE.InstancedMesh(g, m, n); e.count = 0; e.frustumCulled = false; e.castShadow = sh; e.receiveShadow = true; this.scene.add(e); return e; };
    const lamp = new Mesh3().cyl(0, 0, 0, .16, .7, 0x3b3f3e, 1, 8, .11).cyl(0, .7, 0, .075, 7.3, 0x4a4e4d, 1, 7, .055).bar([0, 7.9, 0], [0, 8.4, 2.1], .04, 0x4a4e4d, 1).box(0, 8.3, 2.3, .3, .12, .7, 0x3b3f3e, 1).box(0, 8.27, 2.3, .22, .04, .5, 0xffc98a, 2);
    const hyd = new Mesh3().cyl(0, 0, 0, .16, .08, 0x1c1c1c, 1, 10).cyl(0, .08, 0, .11, .5, 0x26282a, 1, 10).cyl(0, .58, 0, .13, .05, 0xb9bcbd, 1, 10).cyl(0, .63, 0, .11, .13, 0xb9bcbd, 1, 10, .03).box(0, .36, 0, .4, .1, .1, 0xb9bcbd, 1).box(0, .33, .1, .13, .13, .14, 0x26282a, 1);
    const ben = new Mesh3(); for (let i = 0; i < 4; i++) ben.box(0, .43, -.2 + i * .13, 1.7, .035, .1, 0x5c3e25, 5); for (let i = 0; i < 3; i++) ben.box(0, .56 + i * .13, -.28 - i * .03, 1.7, .1, .03, 0x5c3e25, 5); for (const q of [-.75, 0, .75]) ben.box(q, 0, -.05, .06, .43, .5, 0x222222, 1).box(q, .43, -.28, .06, .5, .05, 0x222222, 1);
    const bus = new Mesh3(); bus.box(0, 2.5, 0, 4.2, .1, 1.5, 0x2a2d2f, 1); for (const q of [-2, 0, 2]) bus.box(q, 0, -.65, .08, 2.5, .08, 0x55595b, 1); bus.box(-1, .4, -.66, 1.85, 1.9, .02, 0x9fb4b8, 4).box(1, .4, -.66, 1.85, 1.9, .02, 0x9fb4b8, 4).box(2.03, .3, 0, .1, 2, 1.2, 0xdfe6e8, 2).box(0, .45, -.35, 2.6, .05, .35, 0x7a7d7e, 1);
    const bin = new Mesh3().cyl(0, 0, 0, .28, .85, 0x2c4a37, 1, 10, .33).cyl(0, .8, 0, .3, .1, 0x8a8a80, 0, 7, .1);
    const post = new Mesh3().box(0, .25, 0, .55, .85, .5, 0x1b3a78, 1).cyl(0, 1.0, 0, .27, .2, 0x1b3a78, 1, 8, .18).box(-.2, 0, 0, .06, .25, .4, 0x15264d, 1).box(.2, 0, 0, .06, .25, .4, 0x15264d, 1);
    const sub = new Mesh3(); for (const q of [-.95, .95]) { sub.box(q, .85, 0, .07, .07, 3.8, 0x1e4d33, 1).box(q, 0, 0, .06, .16, 3.8, 0x555555); for (let i = 0; i < 13; i++) sub.box(q, .1, -1.85 + i * .31, .03, .8, .03, 0x1e4d33, 1); } for (let i = 0; i < 6; i++) sub.box(0, .01 + i * .012, 1.6 - i * .55, 1.8, .012, .5, i % 2 ? 0x1a1a1a : 0x0a0a0a); sub.box(0, .85, -1.9, 1.96, .07, .07, 0x1e4d33, 1).box(0, 1.7, -1.9, 1.9, .42, .06, 0x111111, 0).box(0, 1.76, -1.86, 1.6, .25, .01, 0xf2f2f2, 3); for (const q of [-.95, .95]) sub.cyl(q, 0, 1.9, .05, 1.9, 0x1e4d33, 1, 6).cyl(q, 1.9, 1.9, .2, .22, 0x2fae62, 2, 8, .16).cyl(q, 0, -1.9, .05, 1.7, 0x1e4d33, 1, 6);
    const bike = new Mesh3(); for (let i = -4; i <= 4; i++) { bike.box(i * .8, 0, 0, .3, .75, .25, 0x7c8285, 1); if ((i * 7 & 3) !== 1) bike.box(i * .8, .45, .7, .07, .1, 1.1, 0x1d5fae, 1).cyl(i * .8, .02, .1, .05, .6, 0x111111, 0, 5).box(i * .8, .02, 1.2, .05, .62, .62, 0x15181a).box(i * .8, .02, .35, .05, .62, .62, 0x15181a).box(i * .8, .95, 1.1, .5, .05, .05, 0x222222); }
    const sig = new Mesh3().cyl(0, 0, 0, .2, .5, 0x4a4e4d, 1, 8, .12).cyl(0, .5, 0, .08, 5.7, 0x5c605e, 1, 8, .06).bar([0, 5.9, 0], [0, 6.2, 4.6], .05, 0x5c605e, 1); for (const [zz, yy] of [[4.4, 5.35], [0, 3.3]]) sig.box(0, yy, zz + (zz ? 0 : .22), .34, .95, .22, 0xc79a12); sig.box(.22, 2.2, 0, .12, .4, .42, 0x222222);
    const lg = new Mesh3(); [[0xff2010], [0xffa000], [0x18ff70]].forEach(([c], i) => { for (const [zz, yy] of [[4.4, 5.35], [0, 3.3]]) { const y = yy + .8 - i * .3, z = zz + (zz ? 0 : .22), r = .1; lg.quad([.18, y - r, z + r], [.18, y - r, z - r], [.18, y + r, z - r], [.18, y + r, z + r], c, i); } });
    this.sigMat = new THREE.ShaderMaterial({ uniforms: { uPhase: { value: 0 }, uOn: { value: 1 } }, vertexShader: 'attribute float aM;attribute float iP;varying vec3 c;uniform float uPhase,uOn;void main(){float p=mod(uPhase+iP*30.,60.);float s=p<25.?2.:p<28.?1.:0.;c=color*(abs(s-aM)<.5?3.*uOn:.04);gl_Position=projectionMatrix*viewMatrix*modelMatrix*instanceMatrix*vec4(position,1.);}', fragmentShader: 'varying vec3 c;void main(){gl_FragColor=vec4(c,1.);\n#include <tonemapping_fragment>\n#include <colorspace_fragment>\n}', vertexColors: true });
    const trunk = new Mesh3(), hsh = rng(5); trunk.cyl(0, 0, 0, .17, 3, 0x4b4038, 5, 7, .12); const cards = [], cn = [], cu = [], ci = [];
    for (let i = 0; i < 7; i++) { const a = i / 7 * 6.28 + hsh(), h = 2.2 + hsh() * 1.1, r = 1.2 + hsh() * 1.1; trunk.bar([0, h, 0], [Math.cos(a) * r, h + 1.6 + hsh() * 1.6, Math.sin(a) * r], .045, 0x4b4038, 5); }
    for (let i = 0; i < 64; i++) { const a = hsh() * 6.28, v = hsh() * 2 - 1, r = 2.25 * Math.cbrt(.2 + hsh() * .8), q = Math.sqrt(1 - v * v), P = new THREE.Vector3(Math.cos(a) * q * r, 5 + v * r * 1.05, Math.sin(a) * q * r), N = P.clone().sub(new THREE.Vector3(0, 4.2, 0)).normalize(), A = new THREE.Vector3(hsh() - .5, hsh() - .5, hsh() - .5).normalize(), B = A.clone().cross(N).normalize(), C = B.clone().cross(A), z = .8 + hsh() * .6, s = cards.length / 3; for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const w = P.clone().addScaledVector(B, x * z).addScaledVector(C, y * z); cards.push(w.x, w.y, w.z); cn.push(N.x, N.y, N.z); cu.push((x + 1) / 2, (y + 1) / 2); } ci.push(s, s + 1, s + 2, s, s + 2, s + 3); }
    const leaf = new THREE.BufferGeometry(); leaf.setAttribute('position', new THREE.Float32BufferAttribute(cards, 3)); leaf.setAttribute('normal', new THREE.Float32BufferAttribute(cn, 3)); leaf.setAttribute('uv', new THREE.Float32BufferAttribute(cu, 2)); leaf.setIndex(ci);
    const nT = this.q.trees; this.im = { 0: I(trunk.build(), propMat, nT), leaf: I(leaf, leafMat(L), nT), 1: I(lamp.build(), propMat, 1200), 2: I(hyd.build(), propMat, 200), 3: I(ben.build(), propMat, 700), 4: I(bus.build(), propMat, 80), 5: I(bin.build(), propMat, 300), 6: I(post.build(), propMat, 80), 7: I(sub.build(), propMat, 60), 8: I(bike.build(), propMat, 40), 9: I(sig.build(), propMat, 700), 10: I(lg.build(), this.sigMat, 700, false) };
    this.im.leaf.customDepthMaterial = new THREE.MeshDepthMaterial({ depthPacking: THREE.RGBADepthPacking, map: L, alphaTest: .45 });
    this.iP = new THREE.InstancedBufferAttribute(new Float32Array(700), 1); this.im[10].geometry.setAttribute('iP', this.iP);
    const pool = new THREE.PlaneGeometry(1, 1); pool.rotateX(-Math.PI / 2); this.poolMat = new THREE.MeshBasicMaterial({ map: this.glowTex(), transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, depthTest: true, color: 0xffb060, opacity: 0, polygonOffset: true, polygonOffsetFactor: -4, polygonOffsetUnits: -4 });
    this.pools = I(pool, this.poolMat, 1200, false); this.pools.renderOrder = 5; this.pools.receiveShadow = false; this.solid = [];
  }
  leafTex() { const c = document.createElement('canvas'); c.width = c.height = 128; const g = c.getContext('2d'), r = rng(9); g.clearRect(0, 0, 128, 128); for (let i = 0; i < 170; i++) { const a = r() * 6.28, d = Math.sqrt(r()) * 60, x = 64 + Math.cos(a) * d, y = 64 + Math.sin(a) * d, l = 40 + r() * 60; g.fillStyle = `rgb(${l * 1.05 | 0},${l * 1.25 | 0},${l * .42 | 0})`; g.save(); g.translate(x, y); g.rotate(r() * 6.28); g.beginPath(); g.ellipse(0, 0, 5.4, 2.5, 0, 0, 6.28); g.fill(); g.restore(); } const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; }
  glowTex() { const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d'), k = g.createRadialGradient(32, 32, 0, 32, 32, 32); k.addColorStop(0, 'rgba(255,255,255,.75)'); k.addColorStop(.4, 'rgba(255,255,255,.28)'); k.addColorStop(1, 'rgba(255,255,255,0)'); g.fillStyle = k; g.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); }
  placeProps(x, z) {
    const M = new THREE.Matrix4(), Q = new THREE.Quaternion(), Y = new THREE.Vector3(0, 1, 0), P = new THREE.Vector3(), S = new THREE.Vector3(), n = {}, C = new THREE.Color(); this.solid = [];
    for (const k in this.im) n[k] = 0; let np = 0; const put = (k, px, pz, yaw, s = 1, sy = s) => { const e = this.im[k]; if (n[k] >= e.instanceMatrix.count) return; M.compose(P.set(px, 0, pz), Q.setFromAxisAngle(Y, yaw), S.set(s, sy, s)); e.setMatrixAt(n[k]++, M); };
    const R = this.q.props, tiles = [...this.map.near(x, z, R)].sort((a, b) => hyp(a.ox + 125 - x, a.oz + 125 - z) - hyp(b.ox + 125 - x, b.oz + 125 - z));
    for (const t of tiles) for (const p of t.props) {
      const px = t.ox + p[1] / 10, pz = t.oz + p[2] / 10, d = hyp(px - x, pz - z); if (d > R || (d > R * .55 && p[0] !== 0 && p[0] !== 1)) continue; const h = hash(px * 1.7 + pz * .31);
      if (p[0] === 0) { const s = .85 + h * .75, i = n.leaf; put('leaf', px, pz, h * 6.28, s, s * (.95 + hash(px) * .35)); put(0, px, pz, h * 6.28, s); if (n.leaf > i) this.im.leaf.setColorAt(i, h < .45 ? C.setRGB(1, 1, 1) : h < .7 ? C.setRGB(1.45, 1.05, .55) : h < .88 ? C.setRGB(1.6, .75, .4) : C.setRGB(1.35, .45, .32)); if (d < 80) this.solid.push([px, pz, .22, 0]); }
      else { let yaw = p.length > 3 ? p[3] / 100 : 0; if (p.length <= 3 && p[0] > 2) { const e = this.map.nearestEdge(px, pz, null, 60); if (e) yaw = Math.atan2(e.x - px, e.z - pz); } put(p[0], px, pz, yaw); if (p[0] === 1 && np < 1200) { M.compose(P.set(px + Math.sin(yaw) * 2.3, .03, pz + Math.cos(yaw) * 2.3), Q.identity(), S.set(19, 1, 19)); this.pools.setMatrixAt(np++, M); } if (d < 80 && p[0] !== 7 && p[0] !== 4) this.solid.push([px, pz, p[0] === 8 ? .9 : .25, p[0]]); }
    }
    for (const t of tiles) for (const nd of this.map.nodeTiles.get(t.k) || []) if (this.map.sig.has(nd)) {
      const N = this.map.nodes[nd]; if (hyp(N[0] - x, N[1] - z) > R * .8) continue; const used = new Set();
      for (const e of this.map.adj[nd]) { if (e.cls > 5) continue; const inc = e.b === nd; if ((e.ow === 1 && !inc) || (e.ow === -1 && inc)) continue; const p = this.map.edgePoint(e, inc ? e.L : 0), s = inc ? 1 : -1, dx = p[2] * s, dz = p[3] * s, far = (inc ? e.t1 : e.t0) + .8, px = N[0] + dx * far - dz * (e.w + .8), pz = N[1] + dz * far + dx * (e.w + .8), key = Math.round(Math.atan2(dz, dx) * 2); if (used.has(key) || n[9] > 699) continue; used.add(key); const yaw = Math.atan2(dz, -dx) , i = n[9]; put(9, px, pz, Math.atan2(dz, -dx)); put(10, px, pz, yaw); this.iP.array[i] = this.phase(dx, dz); if (hyp(px - x, pz - z) < 80) this.solid.push([px, pz, .22, 9]); }
    }
    for (const k in this.im) { this.im[k].count = n[k]; this.im[k].instanceMatrix.needsUpdate = true; } this.im.leaf.instanceColor && (this.im.leaf.instanceColor.needsUpdate = true); this.iP.needsUpdate = true; this.pools.count = np; this.pools.instanceMatrix.needsUpdate = true;
  }
  phase(dx, dz) { return Math.abs(dx * .8746 + dz * .4848) > .7 ? 0 : 1; } // cross streets and avenues alternate
  isGreen(dx, dz) { if (this.sigMat.uniforms.uOn.value < .5) return true; const p = (this.sigMat.uniforms.uPhase.value + this.phase(dx, dz) * 30) % 60; return p < 26; }
  // ------------------------------------------------------------ bridges
  bridges() {
    const X = new Mesh3(); for (const c of this.map.meta.cross) {
      const st = 14, N = Math.ceil(c.L / st), big = c.h > 35 || c.n.includes('Kennedy'), col = { 'Brooklyn Bridge': 0x8f7f69, 'Manhattan Bridge': 0x4c6f8f, 'Williamsburg Bridge': 0x7f8388, 'Queensboro Bridge': 0x8d7d66, 'George Washington Bridge Upper Level': 0x8e959a }[c.n] || 0x6f7a72, at = d => { const p = this.map.bridgeAt(c, d); return [p[0], this.map.deckY(c, d), p[1], -p[3], p[2]]; };
      const P = (a, o, y) => [a[0] + a[3] * o, a[1] + y, a[2] + a[4] * o]; let prev = null;
      for (let i = 0; i <= N; i++) {
        const a = at(Math.min(c.L, i * st)); if (prev) {
          const b = prev, w = c.w; X.quad(P(a, w, 0), P(a, -w, 0), P(b, -w, 0), P(b, w, 0), 0x2c2d2f); X.quad(P(b, w, -1.6), P(b, -w, -1.6), P(a, -w, -1.6), P(a, w, -1.6), 0x3b3b39);
          for (const s of [-1, 1]) { const o = w * s, q = [P(a, o, -1.6), P(b, o, -1.6), P(b, o, 1), P(a, o, 1)]; X.quad(...q, col, 1); X.quad(q[1], q[0], q[3], q[2], col, 1); X.quad(P(a, o * .985, .02), P(b, o * .985, .02), P(b, o * .96, .02), P(a, o * .96, .02), 0xb8b8b0); X.quad(P(b, o * .985, .02), P(a, o * .985, .02), P(a, o * .96, .02), P(b, o * .96, .02), 0xb8b8b0); }
          if (i % 2) X.quad(P(a, .1, .02), P(a, -.1, .02), P(b, -.1, .02), P(b, .1, .02), 0xc9a02a); if (a[1] > 5 && i % 3 === 0) for (const s of [-.7, .7]) X.box(a[0] + a[3] * w * s, 0, a[2] + a[4] * w * s, 1.6, a[1] - 1.5, 1.6, 0x77736b);
          if (i % 3 === 0 && c.h > 25) X.bar(P(a, w, 0), P(a, w, 8), .07, 0x555a5c, 1).box(P(a, w * .9, 0)[0], a[1] + 8, P(a, w * .9, 0)[2], .8, .12, .3, 0xffd2a0, 2);
        } prev = a;
      }
      if (big && c.h > 35) {
        const s0 = c.shore + 40, s1 = Math.max(s0 + 200, Math.min(c.L - c.ramp * .6, s0 + { 'George Washington Bridge Upper Level': 1067, 'Brooklyn Bridge': 486, 'Manhattan Bridge': 448, 'Williamsburg Bridge': 488, 'Queensboro Bridge': 700 }[c.n] || 500)), th = { 'George Washington Bridge Upper Level': 184, 'Brooklyn Bridge': 84, 'Manhattan Bridge': 98, 'Williamsburg Bridge': 102 }[c.n] || 98, w = c.w + 1.5;
        for (const d of [s0, s1]) { const a = at(d), yaw = Math.atan2(a[3], a[4]) - Math.PI / 2, stone = c.n === 'Brooklyn Bridge'; for (const s of stone ? [-1, 0, 1] : [-1, 1]) X.box(a[0] + a[3] * w * s, 0, a[2] + a[4] * w * s, stone ? 4 : 3, th, stone ? 7 : 5, stone ? 0x8f7f69 : col, stone ? 0 : 1, yaw, stone ? .85 : .8); for (const y of stone ? [th - 9, th - 4] : [a[1] + 12, a[1] + (th - a[1]) * .55, th - 5]) X.box(a[0], y, a[2], w * 2 + 3, stone ? 4.5 : 3.4, stone ? 5 : 2.6, stone ? 0x8f7f69 : col, 0, yaw); }
        const cab = d => { if (d < s0) return Math.max(at(d)[1] + 2, th - (s0 - d) / s0 * (th - 2)); if (d > s1) return Math.max(at(d)[1] + 2, th - (d - s1) / (c.L - s1) * (th - 2)); const t = (d - s0) / (s1 - s0) * 2 - 1; return at(d)[1] + 4 + (th - at(d)[1] - 4) * t * t; };
        for (const s of [-1, 1]) { let q = null; for (let d = Math.max(20, s0 - 260); d <= Math.min(c.L - 20, s1 + 260); d += 12) { const a = at(d), y = cab(d), p = [a[0] + a[3] * w * s, y, a[2] + a[4] * w * s]; if (q) X.bar(q, p, .32, col, 1); X.bar(p, [p[0], a[1], p[2]], .05, col, 1); q = p; } }
      }
    }
    const m = new THREE.Mesh(X.build(), propMat); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; this.scene.add(m);
  }
  // ------------------------------------------------------------ streaming
  update(x, z, budget = 1) {
    const live = budget === 0;
    const R = this.q.radius, i0 = Math.floor(x / TILE), j0 = Math.floor(z / TILE), key = i0 + ',' + j0;
    if (key !== this.last) {
      this.last = key; this.job = null; const want = new Set(), n = Math.ceil(R / TILE); this.queue = [];
      for (let i = -n; i <= n; i++) for (let j = -n; j <= n; j++) { const k = (i0 + i) + ',' + (j0 + j); if (hyp(i, j) * TILE < R + 60 && this.map.raw.has(k)) { want.add(k); if (!this.tiles.has(k)) this.queue.push([hyp(i, j), k]); } }
      this.queue.sort((a, b) => a[0] - b[0]);
      for (const [k, g] of this.tiles) if (!want.has(k)) { g.traverse(o => o.geometry && o.geometry.dispose()); this.scene.remove(g); this.tiles.delete(k); const s = this.sky?.get(k); if (s) s.visible = true; }
    }
    while (budget-- > 0 && this.queue.length) { const [, k] = this.queue.shift(); const g = this.build(k); if (g) { this.tiles.set(k, g); const s = this.sky?.get(k); if (s) s.visible = false; } }
    // While playing, a tile is assembled a few milliseconds per frame so driving never hitches.
    if (live && (this.job || this.queue.length)) {
      const t = performance.now(); if (!this.job) { const k = this.queue[0][1]; this.job = [k, this.make(k)]; } let r; do r = this.job[1].next(); while (!r.done && performance.now() - t < 4);
      if (r.done) { const k = this.job[0]; this.job = null; this.queue.shift(); if (r.value) { this.tiles.set(k, r.value); const s = this.sky?.get(k); if (s) s.visible = false; } }
    }
    if (!this.pp || hyp(this.pp[0] - x, this.pp[1] - z) > 28) { this.pp = [x, z]; this.placeProps(x, z); this.streetSigns(x, z); }
  }
}
const up = n => { const a = new Float32Array(n * 3); for (let i = 1; i < a.length; i += 3) a[i] = 1; return new THREE.BufferAttribute(a, 3); };
