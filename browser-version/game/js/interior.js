// Any street door in Manhattan opens. The room is laid out inside the real footprint, to suit what the place really is.
import * as THREE from 'three';
import { inRing, rng, pick, clamp, hyp } from './util.js';
import { Mesh3 } from './geo.js';
import { propMat, U } from './materials.js';
import { RETAIL } from './data.js';
import { shopName } from './city.js';
const LOOT = { 1: ['meds', 'meds', 'insulin', 'food'], 2: ['food', 'food', 'food', 'water', 'cash'], 3: ['meds', 'meds', 'bandage'], 4: ['ammo', 'ammo', 'pistol', 'vest'], 5: ['axe', 'meds', 'rope'], 6: ['fuel', 'food', 'cash'], 7: ['crowbar', 'tape', 'rope', 'parts'], 8: ['bat', 'vest', 'food'], 9: ['cash', 'food', 'meds'], 12: ['cash', 'cash'], 13: ['bottle', 'cash', 'food'], 14: ['radio', 'parts', 'cash'], 15: ['jacket', 'cash'], 16: ['food', 'cash'], 17: ['food', 'knife', 'cash'], 0: ['food', 'cash', 'meds', 'parts', 'bandage', 'ammo'] };
export class Interior {
  constructor(scene, map) { this.scene = scene; this.map = map; this.room = null; this.light = new THREE.PointLight(0xffe2b8, 0, 22, 1.6); scene.add(this.light); this.light2 = this.light.clone(); scene.add(this.light2); this.looted = new Set(); }
  fits(b, d, w, dep) { for (const [a, o] of [[-w, .25], [w, .25], [-w, dep], [w, dep], [0, dep], [-w, dep / 2], [w, dep / 2], [-w / 2, dep], [w / 2, dep]]) { const x = d.x + d.tx * a - d.nx * o, z = d.z + d.tz * a - d.nz * o; if (!inRing(b.rings[0], x, z)) return false; for (let i = 1; i < b.rings.length; i++) if (inRing(b.rings[i], x, z)) return false; } return true; }
  layout(b) {
    if (b.lay) return b.lay; const d = b.door, big = [3, 9, 10, 11, 12, 19, 20].includes(b.use) ? 9 : b.use ? 6.5 : 4.2; let best = null; for (let w = Math.min(big, d.L / 2 - .2); w >= .9; w -= .5) for (let dep = big * 2.3; dep >= 2.5; dep -= 1) if (this.fits(b, d, w, dep)) { const a = Math.min(w, dep) * 3 + w * dep * .25; if (!best || a > best.a) best = { w, dep, a }; break; }
    return b.lay = best || { w: 1.2, dep: 2.6 };
  }
  // floor 0 = street level; higher floors are flats
  open(b, floor = 0) {
    const key = b.id + ':' + floor; if (this.room?.key === key) return this.room; this.close(); const d = b.door, { w, dep } = this.layout(b), r = rng(b.id * 7 + floor * 13), use = floor ? -1 : b.use, y0 = floor ? 4.3 + (floor - 1) * 3.1 : .02, H = floor ? 2.75 : Math.min(3.4, b.h - .4), M = new Mesh3();
    const R = this.room = { key, b, d, w, dep, y0, H, floor, use, solids: [], loot: [], spots: [], name: floor ? `Apartment ${floor}${'ABCD'[b.id % 4]}` : (RETAIL.has(b.use) || b.use === 9 ? shopName(b) : b.name) || ['Lobby', 'Pharmacy', 'Grocery', 'Hospital', 'Police station', 'Firehouse', 'Gas station', 'Hardware store', 'Sporting goods', 'Hotel', 'House of worship', 'Museum', 'Bank', 'Bar', 'Electronics', 'Clothing', 'Cafe', 'Restaurant', 'Laundromat', 'Gym', 'School'][b.use] };
    const yaw = Math.atan2(d.nx, d.nz), W = (a, o) => [d.x + d.tx * a - d.nx * o, d.z + d.tz * a - d.nz * o]; R.W = W;
    const P = (a, o, y) => { const q = W(a, o); return [q[0], y0 + y, q[1]]; };
    const bx = (a, o, y, bw, h, bd, c, m = 0) => { const q = W(a, o); M.box(q[0], y0 + y, q[1], bw, h, bd, c, m, yaw); return this; };
    const solid = (a, o, bw, bd, h = 1) => R.solids.push([a - bw / 2, a + bw / 2, o - bd / 2, o + bd / 2, h]);
    const S = (a, o, y, bw, h, bd, c, m) => { bx(a, o, y, bw, h, bd, c, m); solid(a, o, bw, bd, h + y); };
    const loot = (a, o, y, n) => { const t = LOOT[use < 0 ? 0 : use] || LOOT[0], id = key + ':' + R.loot.length; const q = W(a, o); R.loot.push({ id, x: q[0], y: y0 + y, z: q[1], n, item: pick(r, t) }); };
    const wallC = use === 3 || use === 1 ? 0xa3b0ae : pick(r, [0x968a74, 0x89837a, 0x7a8577, 0x967c62, 0x6b7882, 0x9c9384]), floorC = use < 0 || use === 13 || use === 16 ? 0x6a4a30 : use === 9 || use === 12 ? 0x8d8478 : pick(r, [0x6b675f, 0x57524c, 0x7a756b]), fm = floorC === 0x6a4a30 ? 5 : 8;
    // shell
    const Q = (e, f, g, h, c, m) => M.quad(f, e, h, g, c, m);
    Q(P(-w, .06, 0), P(w, .06, 0), P(w, dep, 0), P(-w, dep, 0), floorC, fm); Q(P(w, .06, H), P(-w, .06, H), P(-w, dep, H), P(w, dep, H), 0xc4c0b6, use < 0 ? 0 : 9);
    Q(P(-w, dep, 0), P(w, dep, 0), P(w, dep, H), P(-w, dep, H), wallC); Q(P(-w, .06, 0), P(-w, dep, 0), P(-w, dep, H), P(-w, .06, H), wallC); Q(P(w, dep, 0), P(w, .06, 0), P(w, .06, H), P(w, dep, H), wallC);
    const fr = (a0, a1, y1, y2) => a1 > a0 && y2 > y1 && Q(P(a1, .08, y1), P(a0, .08, y1), P(a0, .08, y2), P(a1, .08, y2), wallC);
    if (floor) { const n = Math.max(1, Math.round(w * 2 / 2.4)), s = w * 2 / n; for (let i = 0; i < n; i++) { const a = -w + s * i, e = a + s, x0 = a + s * .26, x1 = e - s * .26; fr(a, x0, 0, H); fr(x1, e, 0, H); fr(x0, x1, 0, .8); fr(x0, x1, 2.2, H); bx((x0 + x1) / 2, .1, .78, x1 - x0 + .1, .04, .2, 0xd8d4ca); bx((x0 + x1) / 2, .08, 1.48, x1 - x0, .05, .05, 0xd8d4ca); } }
    else if (RETAIL.has(use)) { fr(-w, -.62, 0, .55); fr(.62, w, 0, .55); fr(-w, w, 2.95, H); fr(-w, -w + .1, .55, 2.95); fr(w - .1, w, .55, 2.95); }
    else { fr(-w, -.62, 0, H); fr(.62, w, 0, H); fr(-.62, .62, 2.4, H); }
    // wall panelling and posters in public rooms
    if (use >= 0) for (const s of [-1, 1]) { bx(s * (w - .015), dep / 2, .1, .03, .95, dep - .15, 0x5b5348, use === 13 || use === 10 || use === 9 ? 5 : 0); bx(s * (w - .03), dep / 2, 1.05, .06, .05, dep - .15, 0x3a342c); for (let o = 2; o < dep - 1; o += 3.2) if (![1, 2, 7, 8, 14, 6, 18].includes(use)) { bx(s * (w - .02), o, 1.45, .04, .85, .62, 0x1d1a17); bx(s * (w - .045), o, 1.5, .01, .75, .52, pick(r, [0x7a5038, 0x46606a, 0x8d7a4a, 0x5a3440, 0x3e5a48, 0x99907c])); } }
    // skirting, ceiling lights
    for (const s of [-1, 1]) bx(s * (w - .02), dep / 2, 0, .04, .12, dep - .2, 0x4a4540); const nl = Math.max(1, Math.round(dep / 4)); for (let i = 0; i < nl; i++) for (const s of w > 3.5 ? [-.5, .5] : [0]) use < 0 || use === 13 || use === 17 ? bx(s * w, (i + .5) * dep / nl, H - .3, .28, .16, .28, 0xffc27a, 3) : bx(s * w, (i + .5) * dep / nl, H - .05, 1.3, .05, .35, 0xf2f6ff, 3);
    const pic = (s, o, y = 1.35, pw = .8, ph = .6) => { bx(s * (w - .02), o, y, .04, ph, pw, 0x1c1814, 5); bx(s * (w - .045), o, y + .05, .02, ph - .1, pw - .1, pick(r, [0x6b7f86, 0x8a5a3c, 0x3f5a4a, 0xa89468, 0x4a4460])); };
    const chair = (a, o, c = 0x3a2a1e) => { bx(a, o, .42, .42, .05, .42, c, 5); for (const i of [-.17, .17]) for (const j of [-.17, .17]) bx(a + i, o + j, 0, .04, .42, .04, c); bx(a, o + .2, .47, .42, .45, .04, c, 5); };
    const table = (a, o, bw = .8, bd = .8, c = 0x5a3d28) => { bx(a, o, .72, bw, .05, bd, c, 5); bx(a, o, 0, .08, .72, .08, 0x222222, 1); bx(a, o, 0, .45, .04, .45, 0x222222, 1); solid(a, o, bw, bd, .77); };
    const shelf = (a, o, bw, bd, h) => { S(a, o, .1, bw - .06, h - .1, bd - .06, 0xffffff, 7); bx(a, o, 0, bw, .1, bd, 0x555555, 1); for (let y = .55; y < h; y += .44) bx(a, o, y, bw + .02, .03, bd + .1, 0x8a8a88, 1); bx(a, o, h, bw, .05, bd, 0x666666, 1); };
    const counter = (a, o, bw, c = 0x4a3a2c) => { S(a, o, 0, bw, .95, .6, c, 5); bx(a, o, .95, bw + .08, .05, .68, 0x2b2b2b, 1); bx(a, o, 1, .38, .28, .32, 0x1c1c1e); bx(a, o + .02, 1.25, .34, .22, .03, 0x3fa0c0, 3); };
    const sofa = (a, o, bw = 1.9, c = 0x4d5b52) => { bx(a, o, .1, bw, .32, .85, c, 6); bx(a, o + .34, .4, bw, .45, .2, c, 6); for (const s of [-1, 1]) bx(a + s * (bw / 2 - .1), o, .4, .2, .22, .85, c, 6); solid(a, o, bw, .85, .85); };
    const deep = dep - .5;
    if ([1, 2, 7, 8, 14, 6].includes(use)) {
      const n = Math.max(0, Math.floor((w * 2 - 2.6) / 1.75)); for (let i = 0; i < n; i++) { const a = -w + 1.9 + i * 1.75; if (dep > 7) { shelf(a, dep * .55, .55, dep - 6, 1.65); loot(a - .45, dep * .55, .8, 'Search shelf'); } }
      shelf(-w + .3, dep * .5, .5, dep - 2.6, 2.2); shelf(w - .3, dep * .56, .5, dep - 4, 2.2); loot(w - .8, dep * .6, .9, 'Search shelf'); loot(-w + .85, dep * .35, .9, 'Search shelf');
      counter(clamp(w - 1.2, 1.2, 9), 1.9, Math.min(1.8, w)); loot(clamp(w - 1.2, 1.2, 9), 1.45, 1, 'Search register');
      if (use === 2) { S(0, deep + .15, 0, w * 1.7, 2.1, .6, 0x2a2e30, 1); bx(0, deep - .17, .25, w * 1.62, 1.7, .03, 0xffffff, 7); bx(0, deep - .2, 2.0, w * 1.6, .06, .06, 0xcfeaff, 3); loot(0, deep - .5, 1, 'Search cooler'); }
    } else if (use === 13 || use === 16 || use === 17) {
      const s = w > 2 ? w - .9 : w - .5; S(s, dep * .55, 0, .6, 1.08, dep * .6, 0x4a2c1a, 5); bx(s, dep * .55, 1.08, .75, .05, dep * .62, 0x1c1410, 1); bx(w - .14, dep * .55, .9, .25, 1.7, dep * .55, 0xffffff, 7); loot(s - .4, dep * .5, 1.1, 'Search behind the counter');
      for (let o = dep * .3; o < dep * .8; o += .85) { bx(s - .75, o, .72, .34, .07, .34, 0x5b1a16, 6); bx(s - .75, o, 0, .05, .72, .05, 0x777777, 1); }
      for (let o = 2; o < dep - 1; o += 1.9) for (let a = -w + .9; a < s - 1.9; a += 1.9) { table(a, o); chair(a, o + .62); bx(a, o, .77, .1, .14, .1, 0xc9b27a); } loot(-w + .5, deep, .8, 'Search kitchen door');
    } else if (use === 15) {
      for (let o = 2.2; o < dep - 1; o += 1.6) for (let a = -w + 1.2; a < w - .8; a += 2) { bx(a, o, 1.35, 1.3, .03, .03, 0x888888, 1); bx(a - .6, o, 0, .03, 1.35, .03, 0x888888, 1); bx(a + .6, o, 0, .03, 1.35, .03, 0x888888, 1); for (let i = 0; i < 9; i++) bx(a - .5 + i * .125, o, .5, .07, .82, .42, pick(r, [0x26303d, 0x6b2020, 0x8a8478, 0x2f4a3a, 0x111111, 0xa58a5a, 0x4a5a78]), 6); solid(a, o, 1.3, .5, 1.4); } counter(0, deep - .4, 1.8); loot(0, deep - .9, 1, 'Search register'); loot(-w + .6, dep * .5, 1, 'Search racks');
    } else if (use === 3) {
      counter(0, 2.6, Math.min(3, w)); for (let o = 5; o < dep - 1; o += 2.4) for (const s of w > 2.6 ? [-1, 1] : [1]) { const a = s * (w - 1.15); bx(a, o, .45, 2, .18, .9, 0xdfe6e8, 6); bx(a, o, .12, 1.9, .06, .8, 0x8a9296, 1); bx(a + s * .75, o, .63, .4, .1, .6, 0xffffff, 6); bx(a + s * .98, o, .3, .05, .8, .9, 0x9aa3a6, 1); bx(a - s * .2, o + 1.05, 0, 2.2, 2.1, .03, 0x7fb0a8, 6); solid(a, o, 2, .9, .7); bx(a + s * .85, o - .7, .9, .3, .25, .1, 0x35d07a, 3); } loot(-w + .7, 3.6, 1, 'Search cabinet'); loot(w - .7, 3.6, 1, 'Search cabinet'); R.spots.push(W(0, 3.6));
    } else if (use === 4) {
      counter(0, 3, Math.min(4, w * 1.2), 0x2f3b4a); for (let o = 5; o < dep - 2; o += 2.1) for (let a = -w + 1.3; a < w - 1; a += 2.4) { table(a, o, 1.4, .75, 0x6a6a68); bx(a, o + .1, .77, .45, .32, .05, 0x1a2a3a, 3); chair(a, o + .7); } for (let a = -w + .4; a < w; a += .42) bx(a, deep + .2, 0, .4, 1.95, .45, 0x47535c, 1); loot(-w + 1, deep - .4, 1, 'Search locker'); loot(0, deep - .4, 1, 'Search locker'); loot(w - 1, deep - .4, 1, 'Search locker');
    } else if (use === 10) {
      for (let o = 2.6; o < dep - 3.2; o += 1.05) for (const s of [-1, 1]) { const pw = w - 1; S(s * (pw / 2 + .6), o, .42, pw, .06, .4, 0x4a2f1c, 5); bx(s * (pw / 2 + .6), o - .2, 0, pw, .95, .05, 0x4a2f1c, 5); } bx(0, deep - .8, 0, w * 1.6, .2, 2, 0x5a4a3c, 5); S(0, deep - .6, .2, 1.8, .85, .7, 0xe6e1d3, 6); for (const s of [-.6, .6]) { bx(s, deep - .6, 1.05, .05, .3, .05, 0xf5efdc); bx(s, deep - .6, 1.35, .04, .08, .04, 0xffb040, 3); } loot(-w + .7, deep, .8, 'Search donation box');
    } else if (use === 12) { S(0, dep * .55, 0, w * 1.7, 1.05, .5, 0x3c3a44, 5); bx(0, dep * .55, 1.05, w * 1.7, .9, .03, 0xbfd8dc, 4); loot(-w * .5, dep * .55 - .6, 1, 'Search teller drawer'); loot(w * .5, dep * .55 - .6, 1, 'Search teller drawer'); for (let o = 2; o < dep * .4; o += 1.2) for (const s of [-.7, .7]) bx(s, o, 0, .05, .95, .05, 0xb08d3a, 1); }
    else if (use === 19) { for (let o = 2.5; o < dep - 1; o += 1.7) { S(-w + 1, o, 0, .8, .25, 1.4, 0x222222, 1); bx(-w + 1, o + .6, .25, .7, 1.1, .06, 0x333333, 1); S(w - 1.1, o, .4, .4, .1, 1.2, 0x7a1515, 6); bx(w - 1.1, o + .5, .9, 1.6, .05, .05, 0xaaaaaa, 1); for (const s of [-.7, .7]) bx(w - 1.1 + s, o + .5, .72, .08, .42, .42, 0x111111); } loot(0, deep, 1, 'Search locker'); }
    else if (use === 20) { for (let o = 3.6; o < dep - 1; o += 1.5) for (let a = -w + 1; a < w - .6; a += 1.5) { table(a, o, .7, .5, 0x9a7a4a); chair(a, o + .5, 0x2b4a6a); } bx(0, .16, 1, Math.min(1, w), 0, .01, 0x1f3a2c); S(0, 2, 0, 1.4, .8, .7, 0x5a3d28, 5); loot(0, 1.4, .8, 'Search desk'); }
    else if (use === 18) { for (let o = 2; o < dep - .8; o += .85) for (const s of [-1, 1]) { S(s * (w - .4), o, 0, .7, 1.05, .78, 0xd3d7d8, 1); bx(s * (w - .76), o, .35, .03, .42, .42, 0x223038, 4); } S(0, dep * .55, 0, .8, .85, dep * .4, 0x9aa3a6); loot(0, dep * .3, .9, 'Search change box'); }
    else if (use < 0) { // flat
      sofa(-w + 1.2, dep * .45, Math.min(1.9, w), pick(r, [0x4d5b52, 0x5a3c34, 0x3b4658])); bx(-w + 1.2, dep * .45 - 1.9, 0, 1.3, .45, .4, 0x3a2a1e, 5); solid(-w + 1.2, dep * .45 - 1.9, 1.3, .4, .5); bx(-w + 1.2, dep * .45 - 1.85, .45, 1.15, .68, .06, 0x0c0c0e); bx(-w + 1.2, dep * .45 - 1.81, .49, 1.08, .6, .01, 0x3a78c8, 3); R.tv = W(-w + 1.2, dep * .45 - 1.8);
      const bO = Math.max(2.2, dep - 1.4); bx(w - 1.0, bO, .15, 1.6, .3, 2.05, 0xb9b0a0, 6); bx(w - 1.0, bO - .25, .42, 1.62, .1, 1.5, pick(r, [0x7a3b3b, 0x39506b, 0x6d6a45]), 6); bx(w - 1, bO + .75, .45, 1.2, .14, .4, 0xe8e4da, 6); bx(w - 1, bO + 1.02, 0, 1.65, 1, .06, 0x3a2a1e, 5); solid(w - 1, bO, 1.6, 2.05, .6);
      S(-w + 1.1, deep + .12, 0, 1.9, .9, .55, 0xd9d5c9); bx(-w + 1.1, deep + .1, .9, 1.95, .04, .6, 0x3a3a3a, 1); S(-w + 2.4, deep + .1, 0, .65, 1.7, .6, 0xe5e7e6, 1); for (let i = 0; i < 3; i++) { pic(-1, dep * (.2 + i * .27)); pic(1, dep * (.16 + i * .2), 1.4, .5, .7); } const cy = Math.min(1.1, w * .3); bx(w - .28, dep * .5, 0, .45, 1.9, 1.0, 0x4a3222, 5); for (let i = 0; i < 4; i++) bx(w - .5, dep * .5, .3 + i * .42, .03, .3, .9, 0xffffff, 7); solid(w - .28, dep * .5, .45, 1, 1.9); bx(-w + .35, dep * .45 + 1.3, 0, .06, 1.5, .06, 0x222222, 1); bx(-w + .35, dep * .45 + 1.3, 1.45, .34, .28, .34, 0xffc27a, 3); bx(cy, dep * .72, .005, 1.4, .01, 2, 0x39454f, 6); bx(-w + .3, 1.2, 0, .35, .9, .35, 0x5a4030, 5); bx(-w + .3, 1.2, .9, .5, .7, .5, 0x3a5a30, 6); table(w - 1.2, 1.7, .9, .9); chair(w - 1.2, 2.3); bx(0, dep * .4, .005, 2, .01, 1.6, 0x6b2f2a, 6); loot(-w + 1.1, deep - .4, 1, 'Search kitchen'); loot(w - 2.05, bO, .6, 'Search nightstand'); loot(w - 1.2, 1.2, .8, 'Search table'); R.bed = W(w - 2.2, bO);
    } else { // lobby, hotel, museum, office
      S(-w * .45, Math.min(dep - 1.2, 4.2), 0, Math.min(2.4, w), 1.05, .6, 0x3c2c20, 5); bx(-w * .45, Math.min(dep - 1.2, 4.2), 1.05, Math.min(2.5, w + .1), .05, .7, 0xcfcac0, 1); if (w > 2.4 && dep > 5) { sofa(w - 1.2, 3, 1.8, 0x5c4a3a); bx(w - .4, 1.4, 0, .4, .5, .4, 0x8a8578); bx(w - .4, 1.4, .5, .6, .9, .6, 0x2c4a28, 6); } for (let o = .8; o < dep - .5; o += .6) for (const s of [-1, 1]) if (w < 2.4) bx(s * (w - .1), o, 1.0, .12, .3, .5, 0xa79a7a, 1);
      loot(-w * .45, Math.min(dep - 1.2, 4.2) + .6, 1, 'Search desk');
    }
    // stair door at the back
    if (b.h > 8 || floor) { const a = floor ? 0 : clamp(w * .5, 0, w - .6); bx(a, dep - .04, 0, 1.0, 2.1, .06, 0x5a2a22); bx(a, dep - .03, 2.15, .55, .2, .05, 0xff3a20, 3); bx(a + .36, dep - .1, 1, .06, .06, .06, 0xbbbbbb, 1); const q = W(a, dep - .7); R.stair = { x: q[0], z: q[1] }; }
    if (!floor) { const q = W(0, -.4), t = W(0, .9); R.exit = { x: q[0], z: q[1] }; R.inn = { x: t[0], z: t[1] }; } else { const q = W(0, dep - 1.1); R.inn = { x: q[0], z: q[1] }; }
    const m = R.mesh = new THREE.Mesh(M.build(), propMat); m.receiveShadow = true; m.frustumCulled = false; this.scene.add(m);
    const l = W(0, dep * .3), l2 = W(0, dep * .75); this.light.position.set(l[0], y0 + H - .55, l[1]); this.light2.position.set(l2[0], y0 + H - .55, l2[1]); this.setLight();
    U.uActive.value = floor ? -1 : b.id; U.uDoor.value.set(d.x, d.z, d.nx, d.nz); U.uDoorOpen.value = w; return R;
  }
  setLight() { const on = U.uPower.value > .3 ? 1 : .06, k = this.room ? 9 * on : 0; this.light.intensity = this.light2.intensity = k; }
  close() { if (!this.room) return; this.scene.remove(this.room.mesh); this.room.mesh.geometry.dispose(); this.room = null; U.uActive.value = -1; this.setLight(); }
  local(x, z) { const d = this.room.d, dx = x - d.x, dz = z - d.z; return [dx * d.tx + dz * d.tz, -(dx * d.nx + dz * d.nz)]; }
  contains(x, z) { if (!this.room) return false; const [a, o] = this.local(x, z); return Math.abs(a) < this.room.w + .1 && o > -.05 && o < this.room.dep + .1; }
  // Keep a person inside the walls and out of the furniture.
  collide(p, r) {
    const R = this.room; let [a, o] = this.local(p.x, p.z); const door = !R.floor && Math.abs(a) < .62 - r * .4;
    for (const s of R.solids) if (s[4] > .3) { const x = clamp(a, s[0], s[1]), y = clamp(o, s[2], s[3]), dx = a - x, dy = o - y, d = hyp(dx, dy); if (d < r) { if (d > 1e-4) { a = x + dx / d * r; o = y + dy / d * r; } else { const e = [a - s[0], s[1] - a, o - s[2], s[3] - o], m = Math.min(...e), i = e.indexOf(m); if (i === 0) a = s[0] - r; else if (i === 1) a = s[1] + r; else if (i === 2) o = s[2] - r; else o = s[3] + r; } } }
    a = clamp(a, -R.w + r, R.w - r); o = Math.min(o, R.dep - r); if (door) a = o < .35 ? clamp(a, -.62 + r * .8, .62 - r * .8) : a; else o = Math.max(o, r + .08);
    const q = R.W(a, o); p.x = q[0]; p.z = q[1];
  }
}
