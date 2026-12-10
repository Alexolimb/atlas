/* Звуки библиотеки: всё синтезируется на лету (Web Audio), файлов нет.
   Камин: бурый шум + щелчки поленьев. Лес за окном: ветер и редкие птицы. Страница: шелест при открытии книги. */
window.Ambience = (() => {
  let ctx = null, master = null, on = false, timers = [];

  function noise(sec, brown) {
    const len = ctx.sampleRate * sec, buf = ctx.createBuffer(1, len, ctx.sampleRate), d = buf.getChannelData(0);
    let last = 0;
    for (let i = 0; i < len; i++) {
      const w = Math.random() * 2 - 1;
      if (brown) { last = (last + 0.02 * w) / 1.02; d[i] = last * 3.5; } else d[i] = w;
    }
    return buf;
  }
  function loop(buf, filterType, freq, q, gain) {
    const src = ctx.createBufferSource(); src.buffer = buf; src.loop = true;
    const f = ctx.createBiquadFilter(); f.type = filterType; f.frequency.value = freq; f.Q.value = q;
    const g = ctx.createGain(); g.gain.value = gain;
    src.connect(f).connect(g).connect(master); src.start();
    return { src, f, g };
  }
  function every(minMs, maxMs, fn) {
    const tick = () => { if (!on) return; fn(); timers.push(setTimeout(tick, minMs + Math.random() * (maxMs - minMs))); };
    timers.push(setTimeout(tick, minMs));
  }
  function crackle() {
    const t = ctx.currentTime, n = 1 + Math.floor(Math.random() * 3);
    for (let k = 0; k < n; k++) {
      const s = ctx.createBufferSource(); s.buffer = crackBuf;
      const f = ctx.createBiquadFilter(); f.type = "highpass"; f.frequency.value = 1200 + Math.random() * 2500;
      const g = ctx.createGain(), at = t + k * (0.02 + Math.random() * 0.05), v = 0.05 + Math.random() * 0.18;
      g.gain.setValueAtTime(v, at); g.gain.exponentialRampToValueAtTime(0.0001, at + 0.03 + Math.random() * 0.05);
      s.connect(f).connect(g).connect(master); s.start(at, Math.random() * 0.5, 0.12);
    }
  }
  function bird() {
    const t = ctx.currentTime + 0.05, notes = 2 + Math.floor(Math.random() * 4), base = 2600 + Math.random() * 1600;
    for (let k = 0; k < notes; k++) {
      const o = ctx.createOscillator(), g = ctx.createGain(), at = t + k * (0.11 + Math.random() * 0.05);
      o.type = "sine"; o.frequency.setValueAtTime(base, at); o.frequency.exponentialRampToValueAtTime(base * (1.15 + Math.random() * 0.4), at + 0.08);
      g.gain.setValueAtTime(0.0001, at); g.gain.exponentialRampToValueAtTime(0.025, at + 0.02); g.gain.exponentialRampToValueAtTime(0.0001, at + 0.1);
      const p = ctx.createStereoPanner(); p.pan.value = Math.random() * 1.6 - 0.8;
      o.connect(g).connect(p).connect(master); o.start(at); o.stop(at + 0.12);
    }
  }
  let crackBuf, bedBuf, windBuf, wind;
  function build() {
    ctx = new (window.AudioContext || window.webkitAudioContext)();
    master = ctx.createGain(); master.gain.value = 0; master.connect(ctx.destination);
    bedBuf = noise(4, true); windBuf = noise(6, false); crackBuf = noise(1, false);
    loop(bedBuf, "lowpass", 380, 0.7, 0.55);            // гул огня
    wind = loop(windBuf, "bandpass", 420, 0.6, 0.035);   // ветер за окном
    const lfo = ctx.createOscillator(), lg = ctx.createGain();
    lfo.frequency.value = 0.07; lg.gain.value = 0.025; lfo.connect(lg).connect(wind.g.gain); lfo.start();
  }
  function start() {
    if (!ctx) build();
    ctx.resume(); on = true;
    master.gain.cancelScheduledValues(ctx.currentTime);
    master.gain.setTargetAtTime(0.7, ctx.currentTime, 0.8);
    every(90, 700, crackle);
    every(7000, 19000, bird);
  }
  function stop() {
    on = false; timers.forEach(clearTimeout); timers = [];
    if (!ctx) return;
    master.gain.setTargetAtTime(0, ctx.currentTime, 0.35);
    setTimeout(() => { if (!on) ctx.suspend(); }, 1600);
  }
  function page() {
    if (!on || !ctx) return;
    const t = ctx.currentTime, s = ctx.createBufferSource(); s.buffer = windBuf;
    const f = ctx.createBiquadFilter(); f.type = "bandpass"; f.Q.value = 0.9;
    f.frequency.setValueAtTime(900, t); f.frequency.exponentialRampToValueAtTime(3800, t + 0.28);
    const g = ctx.createGain(); g.gain.setValueAtTime(0.0001, t);
    g.gain.exponentialRampToValueAtTime(0.32, t + 0.05); g.gain.exponentialRampToValueAtTime(0.0001, t + 0.42);
    s.connect(f).connect(g).connect(master); s.start(t, Math.random() * 3, 0.5);
  }
  function dice() {
    if (!on || !ctx) return;
    for (let k = 0; k < 6; k++) {
      const at = ctx.currentTime + k * (0.07 + k * 0.025), s = ctx.createBufferSource(); s.buffer = crackBuf;
      const f = ctx.createBiquadFilter(); f.type = "bandpass"; f.frequency.value = 1800 + Math.random() * 900; f.Q.value = 4;
      const g = ctx.createGain(); g.gain.setValueAtTime(0.35 / (k + 1), at); g.gain.exponentialRampToValueAtTime(0.0001, at + 0.06);
      s.connect(f).connect(g).connect(master); s.start(at, Math.random() * 0.5, 0.08);
    }
  }
  return { toggle() { on ? stop() : start(); return on; }, isOn: () => on, page, dice };
})();
