// Loads the map files and answers questions about them: what is here, what can I bump into, how do I drive there.
import { TILE, inRing, segClosest, hyp, clamp } from './util.js';

export const USE = ['Building', 'Pharmacy', 'Grocery', 'Hospital', 'Police station', 'Firehouse', 'Gas station', 'Hardware store', 'Sporting goods', 'Hotel', 'House of worship', 'Museum', 'Bank', 'Bar', 'Electronics', 'Clothing store', 'Cafe', 'Restaurant', 'Laundromat', 'Gym', 'School'];
export const RETAIL = new Set([1, 2, 6, 7, 8, 12, 13, 14, 15, 16, 17, 18, 19]);

export class MapData {
  async load(onProgress) {
    const get = async (f, size, k0, k1) => {
      const r = await fetch('data/' + f); if (!r.ok) throw new Error(f + ' ' + r.status);
      if (!r.body) return r.json();
      const rd = r.body.getReader(), parts = []; let n = 0;
      for (;;) { const { done, value } = await rd.read(); if (done) break; parts.push(value); n += value.length; onProgress(k0 + (k1 - k0) * Math.min(1, n / size)); }
      return JSON.parse(await new Blob(parts).text());
    };
    this.meta = await get('meta.json', 280e3, 0, .05);
    const roads = await get('roads.json', 9e5, .05, .15);
    const tiles = await get('tiles.json', 8.6e6, .15, 1);
    this.raw = new Map(); this.dec = new Map(); this.byUse = USE.map(() => []); this.named = [];
    let id = 1;
    for (const t of tiles) {
      const k = t[0] + ',' + t[1]; t.id0 = id; this.raw.set(k, t);
      t[2].forEach((b, i) => {
        if (b[3] && b[6] >= 0) this.byUse[b[3]].push([t[0] * TILE + b[11][0] / 10, t[1] * TILE + b[11][1] / 10, k, i]);
        if (b[7] >= 0) this.named.push([k, i]);
      });
      id += t[2].length;
    }
    this.nodes = roads[0]; this.sig = new Set(roads[1]);
    this.edges = roads.slice(2).map((e, i) => {
      const p = []; let x = 0, z = 0;
      for (let j = 8; j < e.length; j += 2) { x += e[j]; z += e[j + 1]; p.push(x / 10, z / 10); }
      const s = [0]; for (let j = 2; j < p.length; j += 2) s.push(s[s.length - 1] + hyp(p[j] - p[j - 2], p[j + 1] - p[j - 1]));
      return { i, name: e[0] < 0 ? '' : this.meta.names[e[0]], cls: e[1], w: e[2], ow: e[3], a: e[4], b: e[5], t0: e[6], t1: e[7], p, s, L: s[s.length - 1] };
    });
    this.adj = this.nodes.map(() => []);
    this.edgeTiles = new Map();
    for (const e of this.edges) {
      this.adj[e.a].push(e); this.adj[e.b].push(e);
      const m = (e.p.length >> 2) * 2, k = Math.floor(e.p[m] / TILE) + ',' + Math.floor(e.p[m + 1] / TILE);
      if (!this.edgeTiles.has(k)) this.edgeTiles.set(k, []); this.edgeTiles.get(k).push(e);
    }
    this.nodeTiles = new Map();
    this.nodes.forEach((n, i) => { const k = Math.floor(n[0] / TILE) + ',' + Math.floor(n[1] / TILE); if (!this.nodeTiles.has(k)) this.nodeTiles.set(k, []); this.nodeTiles.get(k).push(i); });
    // Bridges: a centre line, a deck height and how far along the ramp each point is.
    for (const c of this.meta.cross) {
      const s = [0], p = c.p; for (let j = 2; j < p.length; j += 2) s.push(s[s.length - 1] + hyp(p[j] - p[j - 2], p[j + 1] - p[j - 1]));
      c.s = s; c.L = s[s.length - 1]; c.x = p[0]; c.z = p[1];
      let sw = c.L; for (let d = 0; d < c.L; d += 10) { const q = this.bridgeAt(c, d); if (!this.onLand(q[0], q[1])) { sw = d; break; } }
      c.shore = sw; c.ramp = Math.max(40, Math.min(sw + 30, 420)); c.gate = Math.max(60, Math.min(c.L * .5, sw + 60));
    }
  }
  tile(k) {
    let d = this.dec.get(k); if (d) return d;
    const t = this.raw.get(k); if (!t) return null;
    const ox = t[0] * TILE, oz = t[1] * TILE;
    const ring = a => { const o = new Float32Array(a.length); let x = 0, z = 0; for (let i = 0; i < a.length; i += 2) { x += a[i]; z += a[i + 1]; o[i] = x / 10 + ox; o[i + 1] = z / 10 + oz; } return o; };
    const b = t[2].map((r, i) => {
      const rings = r.slice(11).map(ring), o = rings[0]; let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
      for (let j = 0; j < o.length; j += 2) { x0 = Math.min(x0, o[j]); x1 = Math.max(x1, o[j]); z0 = Math.min(z0, o[j + 1]); z1 = Math.max(z1, o[j + 1]); }
      const B = { id: t.id0 + i, k, h: r[0] / 10, base: r[1] / 10, style: r[2], use: r[3], col: r[4], ghost: r[5] === 1, part: r[5] === 2, dk: r[6], name: r[7] < 0 ? '' : this.meta.names[r[7]], rs: r[8], rh: r[9] / 10, ef: r[10], rings, x0, x1, z0, z1 };
      if (B.dk >= 0) {
        const n = o.length / 2, a = B.dk, c = (a + 1) % n, ax = o[a * 2], az = o[a * 2 + 1], bx = o[c * 2], bz = o[c * 2 + 1], L = hyp(bx - ax, bz - az) || 1;
        B.door = { x: (ax + bx) / 2, z: (az + bz) / 2, tx: (bx - ax) / L, tz: (bz - az) / L, nx: (bz - az) / L, nz: -(bx - ax) / L, L, b: B };
      }
      return B;
    });
    d = { k, ix: t[0], iz: t[1], b, props: t[3], ox, oz, ground: t[4].map(g => ({ kind: g[0], rings: g.slice(1).map(ring) })) };
    this.dec.set(k, d); return d;
  }
  *near(x, z, r) {
    const a = Math.floor((x - r - 60) / TILE), b = Math.floor((x + r + 60) / TILE), c = Math.floor((z - r - 60) / TILE), d = Math.floor((z + r + 60) / TILE);
    for (let i = a; i <= b; i++) for (let j = c; j <= d; j++) { const t = this.tile(i + ',' + j); if (t) yield t; }
  }
  *buildingsNear(x, z, r) {
    for (const t of this.near(x, z, r)) for (const b of t.b) if (!b.part && b.x0 < x + r && b.x1 > x - r && b.z0 < z + r && b.z1 > z - r) yield b;
  }
  buildingAt(x, z) { for (const b of this.buildingsNear(x, z, .1)) if (inRing(b.rings[0], x, z)) { let hole = false; for (let i = 1; i < b.rings.length; i++) if (inRing(b.rings[i], x, z)) hole = true; if (!hole) return b; } return null; }
  // Push a circle out of walls. gap = active room door that may be walked through.
  collide(p, r, y, gap) {
    let hit = 0;
    for (const b of this.buildingsNear(p.x, p.z, r + 1)) {
      if (y > b.h - 1.0) continue;
      const inside = inRing(b.rings[0], p.x, p.z);
      let hole = false;
      for (const R of b.rings) {
        for (let i = 0, j = R.length - 2; i < R.length; j = i, i += 2) {
          const c = segClosest(R[j], R[j + 1], R[i], R[i + 1], p.x, p.z), dx = p.x - c[0], dz = p.z - c[1], d = hyp(dx, dz);
          if (d >= r) continue;
          if (gap && gap.b === b && hyp(c[0] - gap.x, c[1] - gap.z) < .75) continue;
          const ex = R[i] - R[j], ez = R[i + 1] - R[j + 1], l = hyp(ex, ez) || 1, nx = ez / l, nz = -ex / l, side = dx * nx + dz * nz;
          if (side < -.6) continue;
          const push = side < 0 ? r + d : r - d;
          const ux = side < 0 || d < 1e-4 ? nx : dx / d, uz = side < 0 || d < 1e-4 ? nz : dz / d;
          p.x += ux * push; p.z += uz * push; hit = Math.max(hit, 1); p.hx = ux; p.hz = uz;
        }
      }
    }
    return hit;
  }
  // Highest standable surface at or below y+step.
  floorAt(x, z, y) {
    let g = 0; const b = this.buildingAt(x, z); if (b && y >= b.h - 2.1) g = Math.max(0, b.h - (b.h > 9 && !b.ghost ? .9 : 0));
    const d = this.deckAt(x, z); if (d && y > d.y - 4.5) g = Math.max(g, d.y);
    return g;
  }
  rayBuildings(x, y, z, dx, dy, dz, max) {
    let best = max;
    const mx = x + dx * max / 2, mz = z + dz * max / 2;
    for (const b of this.buildingsNear(mx, mz, max / 2 + 1)) for (const R of b.rings) for (let i = 0, j = R.length - 2; i < R.length; j = i, i += 2) {
      const ex = R[i] - R[j], ez = R[i + 1] - R[j + 1], den = dx * ez - dz * ex; if (Math.abs(den) < 1e-6) continue;
      const qx = R[j] - x, qz = R[j + 1] - z, t = (qx * ez - qz * ex) / den, u = (qx * dz - qz * dx) / den;
      if (t > .02 && t < best && u >= 0 && u <= 1 && y + dy * t < b.h && y + dy * t > b.base) best = t;
    }
    return best;
  }
  onLand(x, z) { for (const p of this.meta.land) if (inRing(p[0], x, z)) return true; return false; }
  onMainland(x, z) { if (x > 1500 && z > -4000) return false; for (const p of this.meta.other) if (inRing(p[0], x, z)) return x < 0 || z < -8000; return false; }
  onOther(x, z) { for (const p of this.meta.other) if (inRing(p[0], x, z)) return true; return false; }
  // ---- bridges
  bridgeAt(c, d) {
    let i = 1; while (i < c.s.length - 1 && c.s[i] < d) i++;
    const t = clamp((d - c.s[i - 1]) / (c.s[i] - c.s[i - 1] || 1), 0, 1), p = c.p, j = i * 2;
    const dx = p[j] - p[j - 2], dz = p[j + 1] - p[j - 1], l = hyp(dx, dz) || 1;
    return [p[j - 2] + dx * t, p[j - 1] + dz * t, dx / l, dz / l];
  }
  deckY(c, d) { const s = v => { v = clamp(v, 0, 1); return v * v * (3 - 2 * v); }; return c.h * Math.min(s(d / c.ramp), s((c.L - d) / c.ramp)) + .05; }
  deckAt(x, z) {
    for (const c of this.meta.cross) {
      const p = c.p; if (hyp(c.x - x, c.z - z) > c.L + 50) continue;
      for (let i = 1; i < c.s.length; i++) {
        const j = i * 2, q = segClosest(p[j - 2], p[j - 1], p[j], p[j + 1], x, z);
        if (hyp(q[0] - x, q[1] - z) < c.w + .3) { const d = c.s[i - 1] + (c.s[i] - c.s[i - 1]) * q[2]; if (d < .5) return null; return { c, d, y: this.deckY(c, d) }; }
      }
    }
    return null;
  }
  // ---- streets
  edgePoint(e, d) {
    let i = 1; while (i < e.s.length - 1 && e.s[i] < d) i++;
    const t = clamp((d - e.s[i - 1]) / (e.s[i] - e.s[i - 1] || 1), 0, 1), p = e.p, j = i * 2, dx = p[j] - p[j - 2], dz = p[j + 1] - p[j - 1], l = hyp(dx, dz) || 1;
    return [p[j - 2] + dx * t, p[j - 1] + dz * t, dx / l, dz / l];
  }
  *edgesNear(x, z, r) {
    const a = Math.floor((x - r) / TILE), b = Math.floor((x + r) / TILE), c = Math.floor((z - r) / TILE), d = Math.floor((z + r) / TILE);
    for (let i = a; i <= b; i++) for (let j = c; j <= d; j++) { const t = this.edgeTiles.get(i + ',' + j); if (t) yield* t; }
  }
  nearestEdge(x, z, filt, R = 150) {
    let best = null, bd = 1e9;
    for (const e of this.edgesNear(x, z, R)) { if (filt && !filt(e)) continue; for (let i = 2; i < e.p.length; i += 2) { const q = segClosest(e.p[i - 2], e.p[i - 1], e.p[i], e.p[i + 1], x, z), d = hyp(q[0] - x, q[1] - z); if (d < bd) { bd = d; best = { e, d, s: e.s[i / 2 - 1] + (e.s[i / 2] - e.s[i / 2 - 1]) * q[2], x: q[0], z: q[1] }; } } }
    return best;
  }
  hood(x, z) { let b = null, d = 1e18; for (const h of this.meta.hoods) { const q = (h[1] - x) ** 2 + (h[2] - z) ** 2; if (q < d) { d = q; b = h; } } return b; }
  nearestUse(u, x, z, skip = 0, minD = 0) {
    const l = this.byUse[u].map(q => [hyp(q[0] - x, q[1] - z), q]).filter(q => q[0] >= minD).sort((a, b) => a[0] - b[0]);
    const q = l[Math.min(skip, l.length - 1)]; return q ? this.tile(q[1][2]).b[q[1][3]] : null;
  }
  // Shortest drive between two points along real streets.
  route(x0, z0, x1, z1) {
    const f = e => e.cls < 6, s = this.nearestEdge(x0, z0, f, 300), g = this.nearestEdge(x1, z1, f, 400); if (!s || !g) return [];
    const N = this.nodes, D = new Map(), P = new Map(), h = [], goal = new Set([g.e.a, g.e.b]);
    const push = (c, n) => { h.push([c, n]); let i = h.length - 1; while (i) { const p = (i - 1) >> 1; if (h[p][0] <= h[i][0]) break;[h[p], h[i]] = [h[i], h[p]]; i = p; } };
    const pop = () => { const r = h[0], l = h.pop(); if (h.length) { h[0] = l; let i = 0; for (;;) { let c = i * 2 + 1; if (c >= h.length) break; if (c + 1 < h.length && h[c + 1][0] < h[c][0]) c++; if (h[i][0] <= h[c][0]) break;[h[c], h[i]] = [h[i], h[c]]; i = c; } } return r; };
    const H = n => hyp(N[n][0] - x1, N[n][1] - z1);
    for (const n of [s.e.a, s.e.b]) { const d = hyp(N[n][0] - x0, N[n][1] - z0); D.set(n, d); push(d + H(n), n); }
    let end = -1; const done = new Set();
    while (h.length) {
      const [, n] = pop(); if (done.has(n)) continue; done.add(n); if (goal.has(n)) { end = n; break; }
      for (const e of this.adj[n]) { if (e.cls > 5) continue; const m = e.a === n ? e.b : e.a, against = (e.ow === 1 && e.b === n) || (e.ow === -1 && e.a === n), d = D.get(n) + e.L * (against ? 2.5 : 1); if (d < (D.get(m) ?? 1e12)) { D.set(m, d); P.set(m, [n, e]); push(d + H(m), m); } }
    }
    const out = [x1, z1]; if (end < 0) return [x0, z0, x1, z1]; out.unshift(g.x, g.z);
    for (let n = end; P.has(n);) { const [q, e] = P.get(n); const p = e.b === n ? e.p : rev(e.p); out.unshift(...p); n = q; }
    out.unshift(s.x, s.z); return out;
  }
}
const rev = p => { const o = []; for (let i = p.length - 2; i >= 0; i -= 2) o.push(p[i], p[i + 1]); return o; };
