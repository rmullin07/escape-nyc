// All sound is synthesised, so nothing has to download.
import { clamp, hyp } from './util.js';
export class Sound {
  constructor() { this.me = { x: 0, z: 0 }; this.vol = .7; }
  start() {
    if (this.c) { this.c.resume(); return; } const C = window.AudioContext || window.webkitAudioContext; if (!C) return; const c = this.c = new C(); this.out = c.createGain(); this.out.gain.value = this.vol; const lim = c.createDynamicsCompressor(); this.out.connect(lim).connect(c.destination);
    const n = this.nb = c.createBuffer(1, c.sampleRate * 2, c.sampleRate), d = n.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const loop = (f, t, q = .7) => { const s = c.createBufferSource(); s.buffer = n; s.loop = true; const b = c.createBiquadFilter(); b.type = t; b.frequency.value = f; b.Q.value = q; const g = c.createGain(); g.gain.value = 0; s.connect(b).connect(g).connect(this.out); s.start(); return { g, b }; };
    this.city = loop(190, 'lowpass'); this.wind = loop(620, 'bandpass', .4); this.tyre = loop(1500, 'bandpass', 3); this.eng = c.createOscillator(); this.eng.type = 'sawtooth'; this.eng2 = c.createOscillator(); this.eng2.type = 'square'; const ef = this.ef = c.createBiquadFilter(); ef.type = 'lowpass'; ef.frequency.value = 400; this.eg = c.createGain(); this.eg.gain.value = 0; this.eng.connect(ef); this.eng2.connect(ef); ef.connect(this.eg).connect(this.out); this.eng.start(); this.eng2.start();
    this.sir = c.createOscillator(); this.sir.type = 'triangle'; this.sg = c.createGain(); this.sg.gain.value = 0; const sf = c.createBiquadFilter(); sf.type = 'bandpass'; sf.frequency.value = 900; this.sir.connect(sf).connect(this.sg).connect(this.out); this.sir.start();
  }
  noise(dur, f, g, type = 'lowpass', f2 = f * .3) { const c = this.c, s = c.createBufferSource(); s.buffer = this.nb; s.loop = true; const b = c.createBiquadFilter(), a = c.createGain(), t = c.currentTime; b.type = type; b.frequency.setValueAtTime(f, t); b.frequency.exponentialRampToValueAtTime(Math.max(30, f2), t + dur); a.gain.setValueAtTime(g, t); a.gain.exponentialRampToValueAtTime(.0008, t + dur); s.connect(b).connect(a).connect(this.out); s.start(t, Math.random()); s.stop(t + dur); }
  tone(f, dur, g, type = 'sine', f2 = f, at = 0) { const c = this.c, o = c.createOscillator(), a = c.createGain(), t = c.currentTime + at; o.type = type; o.frequency.setValueAtTime(f, t); o.frequency.exponentialRampToValueAtTime(f2, t + dur); a.gain.setValueAtTime(.0001, t); a.gain.linearRampToValueAtTime(g, t + .01); a.gain.exponentialRampToValueAtTime(.0008, t + dur); o.connect(a).connect(this.out); o.start(t); o.stop(t + dur + .02); }
  at(n, x, z, k = 1) { this.play(n, k / (1 + (hyp(x - this.me.x, z - this.me.z) / 22) ** 1.5)); }
  play(n, g = 1) {
    if (!this.c || g < .01) return; ({
      shot: () => { this.noise(.28, 5200, .85 * g, 'lowpass', 240); this.tone(170, .13, .5 * g, 'square', 45); }, thud: () => { this.tone(110, .14, .6 * g, 'sine', 45); this.noise(.08, 900, .3 * g); }, crash: () => { this.noise(.5, 3400, .75 * g, 'lowpass', 160); this.noise(.35, 5200, .3 * g, 'highpass', 3000); this.tone(90, .25, .5 * g, 'square', 35); }, swing: () => this.noise(.16, 700, .18 * g, 'bandpass', 1900),
      step: () => this.noise(.055, 750, .07 * g, 'bandpass', 380), horn: () => { this.tone(392, .5, .1 * g, 'square'); this.tone(494, .5, .1 * g, 'square'); }, pick: () => { this.tone(520, .07, .16, 'triangle'); this.tone(780, .1, .16, 'triangle', 780, .07); }, door: () => { this.noise(.18, 420, .35 * g, 'lowpass', 120); this.tone(210, .1, .08, 'square', 120); }, click: () => this.tone(1500, .03, .12, 'square'), reload: () => { this.noise(.05, 2600, .3, 'highpass'); setTimeout(() => this.c && this.noise(.05, 1900, .35, 'highpass'), 420); },
      scream: () => this.tone(900, .55, .1 * g, 'sawtooth', 560), alert: () => { for (let i = 0; i < 3; i++) { this.tone(587, .32, .15, 'triangle', 587, i * .75); this.tone(440, .32, .15, 'triangle', 440, i * .75 + .34); } }, radio: () => this.noise(.22, 2400, .12, 'bandpass', 1700), done: () => [392, 523, 659].forEach((f, i) => this.tone(f, .35, .13, 'triangle', f, i * .12)), boom: () => { this.noise(2.2, 700, 1.1 * g, 'lowpass', 35); this.tone(60, 1.6, .9 * g, 'sine', 22); }, hurt: () => this.tone(180, .16, .22, 'sawtooth', 90), die: () => this.tone(220, 1.6, .25, 'triangle', 50),
    })[n]?.();
  }
  update(p) { // p: inside, car, speed, slip, traffic, siren, t, water
    if (!this.c) return; const t = this.c.currentTime, s = (a, v) => a.setTargetAtTime(v, t, .12), q = p.inside ? .25 : 1; s(this.city.g.gain, (.05 + p.traffic * .16) * q); s(this.wind.g.gain, (.012 + (p.car ? clamp(p.speed / 40, 0, 1) * .09 : 0)) * q); s(this.tyre.g.gain, p.car && p.slip > 1.5 ? clamp(p.slip / 9, 0, .28) : 0);
    const v = Math.abs(p.speed), gear = Math.floor(v / 9), rpm = p.car ? 42 + (v % 9) * 7 + gear * 9 + (p.gas ? 12 : 0) : 40; s(this.eng.frequency, rpm); s(this.eng2.frequency, rpm * .5); s(this.ef.frequency, 230 + v * 14 + (p.gas ? 300 : 0)); s(this.eg.gain, p.car && p.on ? .12 + (p.gas ? .07 : 0) : 0); s(this.sg.gain, p.siren * .05); this.sir.frequency.setTargetAtTime(760 + Math.sin(p.t * 1.9) * 290, t, .05);
  }
  setVol(v) { this.vol = v; if (this.out) this.out.gain.value = v; }
}
