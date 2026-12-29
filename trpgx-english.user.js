// ==UserScript==
// @name         Taimanin RPGX English story text
// @namespace    local.trpgx
// @version      0.15
// @description  Shows the game in English using text packs. No other program has to run.
// @match        https://taimanin-rpg.com/*
// @match        https://*.taimanin-rpg.com/*
// @match        https://play.games.dmm.com/game/taimanin_rpg*
// @match        https://play.games.dmm.co.jp/game/taimanin_rpgx*
// @match        https://*.dmm.com/gadgets/*
// @match        https://*.dmm.co.jp/gadgets/*
// @run-at       document-start
// @grant        GM_xmlhttpRequest
// @grant        GM_getValue
// @grant        GM_setValue
// @grant        GM_deleteValue
// @grant        GM_registerMenuCommand
// @grant        unsafeWindow
// @connect      127.0.0.1
// @connect      github.com
// @connect      objects.githubusercontent.com
// @connect      release-assets.githubusercontent.com
// @connect      *
// @updateURL    https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js
// @downloadURL  https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/trpgx-english.user.js
// ==/UserScript==
(function () {
  'use strict';
  const VERSION = '0.15', APP = 'http://127.0.0.1:8765/';
  // Lite mode: packs downloaded by themselves only when no pack is installed yet (none added from a file, a link or the
  // translator app), and kept up to date. Adding a pack by hand later switches the downloaded one off. The address below always
  // gives the newest release. Once a day the script reads the small pack.json next to the pack and downloads the pack
  // again only when its "rev" changed. Players can still add or remove packs in the "English text packs" menu.
  const DEFAULT_PACKS = ['https://github.com/abrxs-dmrg/TRPGX/releases/latest/download/pack.trpgx'];
  // Links a pack may come from: https, a file on this computer (Tampermonkey needs "Allow access to file URLs"),
  // or a server on this computer.
  const LINK = /^(https:\/\/|file:\/\/\/|http:\/\/(127\.0\.0\.1|localhost)[:/])/i;
  // Game files that contain text (see SYSTEM.md). Everything else is left alone.
  const FILES = /\/((?:adv_assets_all|r18_adv_assets_adv_scenario_r18|table_assets_all|localbundle_assets_ui|battle_assets_battle_prefabs|demo_assets_all)_[0-9a-f]{32}\.bundle)(?:\?|$)/;
  const IMAGES = /\/(image_[a-z_]+)_assets_all_[0-9a-f]{32}\.bundle(?:\?|$)/;     // only if a pack names them
  // When the game renames a file, the translator app finds it by its contents and packs list the new names
  // ("bundles" for text, "files" for pictures). They are kept here so the next start knows them at once.
  const ANY = /\/(([a-z0-9_]+)_[0-9a-f]{32}\.bundle)(?:\?|$)/, KNOWN = GM_getValue('families', { text: [], pictures: [] });
  /** {name, family, picture} for a game file the packs may change, or null. */
  function wanted(url) {
    let m = FILES.exec(url);
    if (m) return { name: m[1], family: '', picture: false };
    if ((m = IMAGES.exec(url))) return { name: m[1], family: m[1], picture: true };
    if (!(m = ANY.exec(url))) return null;
    if (KNOWN.text.includes(m[2])) return { name: m[1], family: '', picture: false };
    if (KNOWN.pictures.includes(m[2])) return { name: m[1], family: m[2], picture: true };
    return null;
  }
  // Tell the translator app where the game takes its files from, so it finds them if the game moves them.
  const told = new Set();
  function tell(url) {
    const where = url.split('?')[0];
    if (told.has(where) || !/^https:\/\//.test(where)) return;
    told.add(where);
    GM_xmlhttpRequest({ method: 'POST', url: APP + 'api/seen', headers: { 'X-TRPGX': '1', 'Content-Type': 'application/json' },
      data: JSON.stringify({ url: where }), timeout: 1500, onerror() {}, ontimeout() {} });
  }
  const log = (...a) => console.log('[TRPGX English]', ...a);

  /* GAME WINDOW: show only the game, as large as the window allows, and make the window the game's shape.
     On the DMM / FANZA page (top), it is on when the address ends in #trpgx-window (the launcher and the menu add it) or
     after "Only the game in this tab". The top page then tells the frames below it; each frame lays out its largest frame
     or the game picture over everything else. Nothing is removed, so sign-in and payment windows keep working.
     The frame with the game picture tells the top page the game's shape; in a window of its own (the launcher's app
     window or the menu's popup) the top page then fits the window to it after every resize, so the game fills the
     window and resizing the window resizes the game. A browser tab, a maximized or a full-screen window cannot be
     resized by a page and keeps black bars. */
  (function gameWindow() {
    const KEY = 'trpgx-window', TOP = window === window.top, DMM = /(^|\.)dmm\.(com|co\.jp)$/.test(location.hostname);
    let on = false, ratio = 0, told = 0, shape = 0, last = [0, 0], timer = 0;
    /** Top page: make the window the game's shape. The side the player changed is kept, the other one follows. */
    function snap() {
      if (!shape || document.fullscreenElement || (outerWidth >= screen.availWidth && outerHeight >= screen.availHeight)) return;
      const W = innerWidth, H = innerHeight, byWidth = Math.abs(W - last[0]) >= Math.abs(H - last[1]);
      let dw = 0, dh = 0;
      if (byWidth) dh = Math.round(W / shape) - H; else dw = Math.round(H * shape) - W;
      if (outerHeight + dh > screen.availHeight) { dh = screen.availHeight - outerHeight; dw = Math.round((H + dh) * shape) - W; }
      if (outerWidth + dw > screen.availWidth) { dw = screen.availWidth - outerWidth; dh = Math.round((W + dw) / shape) - H; }
      last = [W + dw, H + dh];
      if (Math.abs(dw) > 1 || Math.abs(dh) > 1) { try { resizeBy(dw, dh); } catch (_) { /* a tab: cannot */ } }
    }
    const css = (e, props) => { for (const k in props) if (e.style.getPropertyValue(k) !== props[k] || e.style.getPropertyPriority(k) !== 'important') e.style.setProperty(k, props[k], 'important'); };
    function pick() {
      if (TOP) return document.getElementById('game_frame');
      // the game picture if this frame has it, else the largest frame that is not news, notices or banners
      let best = null, area = 0;
      for (const e of document.querySelectorAll('canvas, iframe')) {
        if (e.tagName === 'IFRAME' && /info|news|notice|banner|twitter|help|ad[s_-]/i.test(e.id + ' ' + e.name + ' ' + e.className)) continue;
        const r = e.getBoundingClientRect(), a = (r.width * r.height) * (e.tagName === 'CANVAS' ? 100 : 1);
        if (r.width > 200 && r.height > 150 && a > area) { best = e; area = a; }
      }
      return best;
    }
    function fit() {
      const e = document.body && pick();
      if (!e) {
        const big = [...document.querySelectorAll('body *')].map((x) => [x, x.getBoundingClientRect()]).filter(([, b]) => b.width * b.height > 200000)
          .slice(-4).map(([x, b]) => `${x.tagName.toLowerCase()}#${x.id}.${String(x.className).slice(0, 20)} ${Math.round(b.width)}x${Math.round(b.height)}`).join(', ');
        say(`${location.host}${location.pathname.slice(0, 24)} nothing to show yet; canvas ${document.querySelectorAll('canvas').length}, shadow ${document.querySelectorAll('*').length}; large: ${big}`);
        return;
      }
      css(document.documentElement, { overflow: 'hidden', background: '#000' });
      css(document.body, { overflow: 'hidden', background: '#000' });
      const W = innerWidth, H = innerHeight;
      let w = W, h = H;
      if (e.tagName === 'CANVAS') {             // keep the game's own shape
        if (!ratio) { const r = e.getBoundingClientRect(); ratio = r.width / r.height; }
        if (W / H > ratio) w = Math.round(H * ratio); else h = Math.round(W / ratio);
        if (ratio > .5 && ratio < 4 && ratio !== told) { told = ratio; window.top.postMessage({ trpgx: KEY + '-shape', ratio }, '*'); }
      }
      for (let a = e.parentElement; a && a !== document.documentElement; a = a.parentElement) {   // these would pin the game to a parent instead of the window
        const st = getComputedStyle(a);
        if (st.transform !== 'none' || st.filter !== 'none' || st.perspective !== 'none' || /paint|layout|strict|content/.test(st.contain) || /transform|filter|perspective/.test(st.willChange) || st.backdropFilter && st.backdropFilter !== 'none')
          css(a, { transform: 'none', filter: 'none', perspective: 'none', contain: 'none', 'will-change': 'auto', 'backdrop-filter': 'none' });
      }
      if (scrollX || scrollY) scrollTo(0, 0);
      css(e, { position: 'fixed', left: (W - w >> 1) + 'px', top: (H - h >> 1) + 'px', width: w + 'px', height: h + 'px', margin: '0', padding: '0',
        border: '0', 'max-width': 'none', 'max-height': 'none', transform: 'none', display: 'block', visibility: 'visible',
        'z-index': TOP ? '1000' : '2147483000' });     // low on the DMM page, so its own sign-in and payment windows stay above
      if (!TOP) {                               // cover the rest of the frame (the page's own borders and trim) behind the game
        let back = document.getElementById('trpgx-backdrop');
        if (!back) { back = document.createElement('div'); back.id = 'trpgx-backdrop'; document.body.appendChild(back); }
        css(back, { position: 'fixed', left: '0', top: '0', width: '100vw', height: '100vh', background: '#000', 'z-index': '2147482999', 'pointer-events': 'none', display: 'block' });
      }
      const r = e.getBoundingClientRect(), frames = [...document.querySelectorAll('iframe')].map((f) => f.id || f.name || '?').join(',');
      const now = `${location.host}${location.pathname.slice(0, 24)} ${e.tagName.toLowerCase()}#${e.id} ${Math.round(r.left)},${Math.round(r.top)} ${Math.round(r.width)}x${Math.round(r.height)} of ${W}x${H} [frames: ${frames}]`;
      say(now);
    }
    function say(now) { now = `v${VERSION} ` + now; if (now !== shown) { shown = now; if (TOP) report(now); else window.top.postMessage({ trpgx: KEY + '-report', text: now }, '*'); } }
    let shown = '';
    const reports = {};
    function report(text) {                    // what each frame did, readable in the page: document.documentElement.dataset.trpgxWindow
      reports[text.split(' ')[1]] = text;
      document.documentElement.dataset.trpgxWindow = Object.values(reports).join(' | ');
    }
    const tell = (w) => { for (let i = 0; i < w.length; i++) { try { w[i].postMessage({ trpgx: KEY }, '*'); tell(w[i]); } catch (_) { /* gone */ } } };
    function start() {
      if (on) return;
      on = true;
      setInterval(() => { addEventListener('resize', fit); fit(); if (TOP) tell(window); }, 600);     // the page may resize or rewrite itself
      fit();
    }
    if (TOP && DMM) {
      try { if (location.hash.includes(KEY)) sessionStorage.setItem(KEY, '1'); } catch (_) { /* storage off */ }
      let asked = false;
      try { asked = sessionStorage.getItem(KEY) === '1'; } catch (_) { /* storage off */ }
      if (asked) start();
      addEventListener('message', (e) => {
        if (e.data && e.data.trpgx === KEY + '-report' && typeof e.data.text === 'string') report(e.data.text.slice(0, 200));
        if (e.data && e.data.trpgx === KEY + '-shape' && typeof e.data.ratio === 'number' && asked) {
          const first = !shape;
          shape = e.data.ratio;
          if (first) { last = [innerWidth, innerHeight]; snap(); addEventListener('resize', () => { clearTimeout(timer); timer = setTimeout(snap, 250); }); }
        }
      });
      document.addEventListener('DOMContentLoaded', () => {
        GM_registerMenuCommand('Open the game in its own window', () => {
          window.open(location.origin + location.pathname + '#' + KEY, 'trpgx-game', `popup,width=${screen.availWidth > 1400 ? 1280 : 960},height=${screen.availWidth > 1400 ? 760 : 580}`);
        });
        GM_registerMenuCommand(asked ? 'Show the whole page again' : 'Only the game in this tab', () => {
          try { if (asked) sessionStorage.removeItem(KEY); else sessionStorage.setItem(KEY, '1'); } catch (_) { /* storage off */ }
          location.replace(location.origin + location.pathname + (asked ? '' : '#' + KEY));
        });
      });
    } else if (!TOP) {
      const hear = (e) => {
        if (!e.data || e.data.trpgx !== KEY) return;
        if (e.source === window.top || e.source === unsafeWindow.top) start();
        else say(`${location.host} message from a frame that is not the top page`);
      };
      // The game's frame starts as /game/empty and the DMM frame writes the game into it, which removes every listener;
      // timers survive, so listen again now and then (adding the same listener twice does nothing).
      addEventListener('message', hear);
      setInterval(() => addEventListener('message', hear), 500);
      window.top.postMessage({ trpgx: KEY + '-report', text: `v${VERSION} ${location.host}${location.pathname.slice(0, 24)} script loaded` }, '*');
    }
  })();
  if (!/(^|\.)taimanin-rpg\.com$/.test(location.hostname)) return;     // the rest works on the game's own files

  const page = unsafeWindow, realFetch = page.fetch;

  /* PATCHER: self-contained, also runs inside a worker and in tests (node). */
  function patcher() {
    const JP = /[\u3040-\u30fa\u30fc-\u30ff\u3400-\u9fff]/, TAG = '<NAME_PLATE>', BLOCK = 131072;
    const enc = new TextEncoder(), dec = new TextDecoder(), strict = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true });
    const need = (ok, why) => { if (!ok) throw new Error(why); };

    // ---- checksums
    const T = [new Uint32Array(256)], R = new Uint32Array(256);
    for (let i = 0; i < 256; i++) { let c = i; for (let k = 0; k < 8; k++) c = c & 1 ? c >>> 1 ^ 0xedb88320 : c >>> 1; T[0][i] = c; }
    for (let i = 0; i < 256; i++) R[T[0][i] >>> 24] = (T[0][i] << 8 | i) >>> 0;   // table index is found from the top byte
    for (let t = 1; t < 8; t++) { T[t] = new Uint32Array(256); for (let i = 0; i < 256; i++) T[t][i] = T[t - 1][i] >>> 8 ^ T[0][T[t - 1][i] & 255]; }
    function crc(b, c, from, to) {           // raw register, no final inversion
      const [t0, t1, t2, t3, t4, t5, t6, t7] = T;
      let i = from;
      for (; i + 8 <= to; i += 8) {
        c ^= b[i] | b[i + 1] << 8 | b[i + 2] << 16 | b[i + 3] << 24;
        c = t7[c & 255] ^ t6[c >>> 8 & 255] ^ t5[c >>> 16 & 255] ^ t4[c >>> 24] ^ t3[b[i + 4]] ^ t2[b[i + 5]] ^ t1[b[i + 6]] ^ t0[b[i + 7]];
      }
      for (; i < to; i++) c = c >>> 8 ^ t0[(c ^ b[i]) & 255];
      return c >>> 0;
    }
    const back = (c, byte) => { const r = R[c >>> 24]; return ((c ^ T[0][r & 255]) << 8 | (r & 255) ^ byte) >>> 0; };
    function sha1(m) {
      const n = m.length, w = new Int32Array(80), words = new Int32Array(((n + 8 >> 6) + 1) * 16);
      for (let i = 0; i < n; i++) words[i >> 2] |= m[i] << 24 - (i & 3) * 8;
      words[n >> 2] |= 128 << 24 - (n & 3) * 8;
      words[words.length - 1] = n << 3; words[words.length - 2] = n >>> 29;
      let a = 0x67452301, b = 0xefcdab89 | 0, c = 0x98badcfe | 0, d = 0x10325476, e = 0xc3d2e1f0 | 0;
      for (let p = 0; p < words.length; p += 16) {
        const [A, B, C, D, E] = [a, b, c, d, e];
        for (let i = 0; i < 80; i++) {
          if (i < 16) w[i] = words[p + i];
          else { const x = w[i - 3] ^ w[i - 8] ^ w[i - 14] ^ w[i - 16]; w[i] = x << 1 | x >>> 31; }
          const f = i < 20 ? (b & c | ~b & d) + 0x5a827999 : i < 40 ? (b ^ c ^ d) + 0x6ed9eba1 : i < 60 ? (b & c | b & d | c & d) + 0x8f1bbcdc : (b ^ c ^ d) + 0xca62c1d6;
          const t = (a << 5 | a >>> 27) + f + e + w[i] | 0;
          e = d; d = c; c = b << 30 | b >>> 2; b = a; a = t;
        }
        a = a + A | 0; b = b + B | 0; c = c + C | 0; d = d + D | 0; e = e + E | 0;
      }
      return (a >>> 0).toString(16).padStart(8, '0') + (b >>> 0).toString(16).padStart(8, '0');
    }
    const mark = (s) => sha1(enc.encode(s));

    // ---- UnityFS container
    function lz4(src, s, end, out, o) {
      while (s < end) {
        const t = src[s++];
        let n = t >> 4, x;
        if (n === 15) do { x = src[s++]; n += x; } while (x === 255);
        if (n) { out.set(src.subarray(s, s + n), o); s += n; o += n; }
        if (s >= end) break;
        const m = o - (src[s] | src[s + 1] << 8);
        s += 2;
        need(m >= 0, 'damaged game file');
        n = (t & 15) + 4;
        if (n === 19) do { x = src[s++]; n += x; } while (x === 255);
        if (m + n <= o) out.copyWithin(o, m, m + n); else for (let i = 0; i < n; i++) out[o + i] = out[m + i];
        o += n;
      }
      return o;
    }
    const cstr = (b, p) => { let e = p; while (b[e]) e++; return [dec.decode(b.subarray(p, e)), e + 1]; };
    function open(raw) {
      const v = new DataView(raw.buffer, raw.byteOffset, raw.byteLength);
      let [sig, p] = cstr(raw, 0);
      need(sig === 'UnityFS', 'not a game file');
      const ver = v.getUint32(p); p = cstr(raw, cstr(raw, p + 4)[1])[1];
      const size = p, csize = v.getUint32(p + 8), usize = v.getUint32(p + 12), flags = v.getUint32(p + 16);
      p += 20;
      if (ver >= 7) p = p + 15 & ~15;
      const head = p;
      need(!(flags & 0x80) && flags & 0x40, 'unknown file layout');
      let info = raw.subarray(p, p + csize); p += csize;
      if (flags & 63) { need((flags & 63) === 2 || (flags & 63) === 3, 'unknown compression'); const u = new Uint8Array(usize); lz4(info, 0, csize, u, 0); info = u; }
      if (flags & 0x200) p = p + 15 & ~15;
      const w = new DataView(info.buffer, info.byteOffset, info.byteLength), blocks = [], nodes = [];
      let q = 20, total = 0;
      for (let i = w.getUint32(16); i > 0; i--, q += 10) {
        const b = { at: p, to: total, u: w.getUint32(q), c: w.getUint32(q + 4), f: w.getUint16(q + 8) };
        blocks.push(b); p += b.c; total += b.u;
      }
      let n = w.getUint32(q); q += 4;
      while (n--) {
        const o = Number(w.getBigUint64(q)), s = Number(w.getBigUint64(q + 8)), f = w.getUint32(q + 16), [name, e] = cstr(info, q + 20);
        nodes.push({ o, s, f, name }); q = e;
      }
      const data = new Uint8Array(total);
      for (const b of blocks) {
        const k = b.f & 63;
        need(k === 0 || k === 2 || k === 3, 'unknown compression');
        if (k) need(lz4(raw, b.at, b.at + b.c, data, b.to) === b.to + b.u, 'damaged game file');
        else data.set(raw.subarray(b.at, b.at + b.u), b.to);
      }
      return { raw, size, head, flags, blocks, nodes, data, hash: info.slice(0, 16) };
    }
    /** Write the file again: untouched blocks are copied still compressed, the rest is stored plain. */
    function close(f, data, dirty) {
      const parts = [], list = [];
      for (let i = 0, p = 0; p < data.length; i++, p += BLOCK) {
        const b = f.blocks[i], u = Math.min(BLOCK, data.length - p);
        if (b && b.to === p && b.u === u && !dirty.has(i)) { parts.push(f.raw.subarray(b.at, b.at + b.c)); list.push([u, b.c, b.f]); }
        else { parts.push(data.subarray(p, p + u)); list.push([u, u, 0]); }
      }
      const names = f.nodes.map((n) => enc.encode(n.name + '\0'));
      const info = new Uint8Array(24 + 10 * list.length + names.reduce((s, n) => s + 20 + n.length, 0)), w = new DataView(info.buffer);
      info.set(f.hash); w.setUint32(16, list.length);
      let q = 20;
      for (const [u, c, k] of list) { w.setUint32(q, u); w.setUint32(q + 4, c); w.setUint16(q + 8, k); q += 10; }
      w.setUint32(q, f.nodes.length); q += 4;
      f.nodes.forEach((n, i) => { w.setBigUint64(q, BigInt(n.o)); w.setBigUint64(q + 8, BigInt(n.s)); w.setUint32(q + 16, n.f); info.set(names[i], q + 20); q += 20 + names[i].length; });
      let at = f.head + info.length;
      if (f.flags & 0x200) at = at + 15 & ~15;
      const size = parts.reduce((s, p) => s + p.length, at), out = new Uint8Array(size), v = new DataView(out.buffer);
      out.set(f.raw.subarray(0, f.head)); out.set(info, f.head);
      v.setBigUint64(f.size, BigInt(size)); v.setUint32(f.size + 8, info.length); v.setUint32(f.size + 12, info.length); v.setUint32(f.size + 16, f.flags & ~63);
      for (const p of parts) { out.set(p, at); at += p.length; }
      return out;
    }

    // ---- objects inside the main data file
    function objects(d) {
      const v = new DataView(d.buffer, d.byteOffset, d.byteLength), i32 = (p) => v.getInt32(p, true);
      need(v.getUint32(8) === 22 && d[16] === 0, 'the game uses a newer file format');
      const start = Number(v.getBigInt64(32));
      let p = cstr(d, 48)[1] + 4;
      const tree = d[p++], types = [];
      let n = i32(p); p += 4;
      while (n--) {
        const cls = i32(p); p += 7;
        if (cls === 114) p += 16;
        p += 16;
        if (tree) { const c = i32(p), s = i32(p + 4); p += 8 + c * 32 + s; p += 4 + 4 * i32(p); }
        types.push(cls);
      }
      const out = [];
      n = i32(p); p += 4;
      need(n >= 0 && n < 5e6, 'unknown object list');
      while (n--) {
        p = p + 3 & ~3;
        const o = { entry: p, at: start + Number(v.getBigInt64(p + 8, true)), size: v.getUint32(p + 16, true), cls: types[i32(p + 20)] };
        need(o.at + o.size <= d.length && o.cls !== undefined, 'unknown object list');
        out.push(o); p += 24;
      }
      return { list: out, start, v };
    }
    /** Copy of b with [from, to, bytes] replacements applied; they must be in order. */
    function edit(b, edits) {
      const out = new Uint8Array(edits.reduce((s, [x, y, n]) => s + n.length - (y - x), b.length));
      let p = 0, o = 0;
      for (const [x, y, n] of edits) { out.set(b.subarray(p, x), o); o += x - p; out.set(n, o); o += n.length; p = y; }
      out.set(b.subarray(p), o);
      return out;
    }
    const field = (bytes) => { const o = new Uint8Array(4 + bytes.length + 3 & ~3); new DataView(o.buffer).setUint32(0, bytes.length, true); o.set(bytes, 4); return o; };

    // ---- story scripts
    function story(text, pack, count) {
      const lines = text.split('\n'), blocks = [];
      let cur = null, hit = false;
      lines.forEach((raw, i) => {
        const l = raw.replace(/\r+$/, '');
        if (l.startsWith(TAG)) blocks.push(cur = { i, who: l.slice(TAG.length).trim(), at: [] });
        else if (l.startsWith('<PAUSE>')) cur = null;
        else if (cur && l.trim() && l[0] !== '<' && !l.startsWith('//')) cur.at.push(i);
      });
      for (const b of blocks) {
        if (!b.at.length) continue;
        const ja = b.at.map((i) => lines[i].replace(/\r+$/, '')).join('\n'), eol = lines[b.i].endsWith('\r') ? '\r' : '';
        const en = pack.story[mark(b.who + '\0' + ja)] || pack.story[mark(ja)], who = b.who && pack.names[mark(b.who)];
        if (who) { lines[b.i] = TAG + who + eol; hit = true; }
        if (en) { lines[b.at[0]] = en.split('\n').join(eol + '\n') + eol; b.at.slice(1).forEach((i) => { lines[i] = null; }); hit = true; count.story++; }
      }
      return hit ? lines.filter((l) => l !== null).join('\n') : null;
    }

    // ---- MessagePack tables: strings are replaced in place, nothing else is touched
    function table(b, want) {
      const v = new DataView(b.buffer, b.byteOffset, b.byteLength), edits = [];
      let p = 0;
      const pack = (s) => {
        const t = enc.encode(s), n = t.length, h = n < 32 ? [0xa0 | n] : n < 256 ? [0xd9, n] : n < 65536 ? [0xda, n >> 8, n & 255] : [0xdb, n >>> 24, n >> 16 & 255, n >> 8 & 255, n & 255];
        const o = new Uint8Array(h.length + n); o.set(h); o.set(t, h.length); return o;
      };
      function walk(path) {
        const at = p, c = b[p++];
        let n = 0, kind = '';
        if (c < 0x80 || c >= 0xe0 || c === 0xc0 || c === 0xc2 || c === 0xc3) return;
        if (c < 0x90) { n = c & 15; kind = 'map'; } else if (c < 0xa0) { n = c & 15; kind = 'array'; } else if (c < 0xc0) { n = c & 31; kind = 'str'; }
        else if (c === 0xc4 || c === 0xd9) { n = b[p]; p += 1; kind = c === 0xd9 ? 'str' : ''; }
        else if (c === 0xc5 || c === 0xda) { n = v.getUint16(p); p += 2; kind = c === 0xda ? 'str' : ''; }
        else if (c === 0xc6 || c === 0xdb) { n = v.getUint32(p); p += 4; kind = c === 0xdb ? 'str' : ''; }
        else if (c >= 0xc7 && c <= 0xc9) { n = c === 0xc7 ? b[p] : c === 0xc8 ? v.getUint16(p) : v.getUint32(p); p += [2, 3, 5][c - 0xc7]; }
        else if (c >= 0xca && c <= 0xd3) n = [4, 8, 1, 2, 4, 8, 1, 2, 4, 8][c - 0xca];
        else if (c >= 0xd4 && c <= 0xd8) n = [2, 3, 5, 9, 17][c - 0xd4];
        else if (c === 0xdc || c === 0xde) { n = v.getUint16(p); p += 2; kind = c === 0xdc ? 'array' : 'map'; }
        else if (c === 0xdd || c === 0xdf) { n = v.getUint32(p); p += 4; kind = c === 0xdd ? 'array' : 'map'; }
        else need(false, 'unknown table format');
        if (kind === 'array') { for (let i = 0; i < n; i++) walk([...path, i]); return; }
        if (kind === 'map') { for (let i = 0; i < 2 * n; i++) walk([...path, -1]); return; }
        const from = p; p += n;
        need(p <= b.length, 'damaged table');
        if (kind === 'str') { const en = want(path, () => dec.decode(b.subarray(from, p))); if (en) edits.push([at, p, pack(en)]); }
      }
      walk([]);
      need(p === b.length, 'damaged table');
      return edits.length ? edit(b, edits) : null;
    }
    // Battle tables: table number -> columns shown to the player (same list as BATTLE in bundle.py)
    const BATTLE = { GameBT: { 6: 1, 20: 1 }, GameBTArchive: { 6: 1, 20: 1, 37: 1 }, GameBTDaily: { 19: 1 }, GameBTEvent: { 15: 2, 43: 1 } };
    function strings(name, b, pack, count) {
      let key = '';
      const say = (ja) => JP.test(ja) && pack.text[mark(ja)];
      return table(b, (path, get) => {
        let en;
        if (name === 'String') {
          if (path[0] !== 0 || path.length !== 3) return;
          if (path[2] === 0) key = get();
          if (path[2] === 2) en = pack.keys[key] || say(get());
        } else {
          const how = BATTLE[name][path[0]];
          if (path.length === 3 && how && (how === 2 ? path[2] === 2 : path[2] >= 13 && path[2] <= 15)) en = say(get());
        }
        if (en) count.text++;
        return en;
      });
    }

    // ---- labels stored inside screen objects
    function labels(b, pack, count) {
      const v = new DataView(b.buffer, b.byteOffset, b.byteLength), edits = [];
      for (let p = 0; p + 7 <= b.length;) {
        const n = v.getUint32(p, true);
        if (n >= 3 && n <= 6000 && p + 4 + n <= b.length) {
          let i = p + 4;
          const e = i + n;
          while (i < e && b[i] < 0xe3 && b[i] !== 0) i++;
          if (i < e && b[i] !== 0) {
            let t = '';
            try { t = strict.decode(b.subarray(p + 4, e)); } catch (_) { /* not text */ }
            if (JP.test(t) && !/[\x00-\x08\x0e-\x1f\ufffd]/.test(t)) {
              const en = pack.text[mark(t)], next = Math.min(b.length, p + n + 7 & ~3);
              if (en) { edits.push([p, next, field(enc.encode(en))]); count.labels++; }
              p = next;
              continue;
            }
          }
        }
        p += 4;
      }
      return edits.length ? edit(b, edits) : null;
    }

    // ---- pictures: add the stored difference to the game's own pixels
    function picture(f, list, o, name, pics, touch, count) {
      const d = f.data, v = new DataView(d.buffer), end = o.at + o.size, need4 = name.length + 7 & ~3;
      const w = [0, 4, 8, 12, 16].map((k) => o.at + need4 + k).find((p) => [v.getInt32(p, true), v.getInt32(p + 4, true)].every((x) => x >= 16 && x <= 8192));
      if (!w) return;
      const W = v.getInt32(w, true), H = v.getInt32(w + 4, true);
      for (const x of pics) {
        const total = W / x.unit * (H / x.unit) * x.size;
        let at = 0;                             // pixels follow their own length
        for (let p = w; p < w + 200 && p + 4 + total <= end; p += 4) if (v.getUint32(p, true) === total) at = p + 4;
        if (!at) continue;
        const key = field(enc.encode(x.sprite));
        const paint = (sx, sy, sw, sh) => {
          if (sw !== x.sw || sh !== x.sh) return false;
          const left = (sx + x.dx) / x.unit, top = (H - sy - sh - x.dy) / x.unit, row = W / x.unit * x.size, cols = x.cols * x.size;
          if (left % 1 || top % 1 || left < 0 || top < 0 || left + x.cols > W / x.unit || top + x.rows > H / x.unit) return false;
          const old = new Uint8Array(cols * x.rows), from = (r) => at + (top + r) * row + left * x.size;
          if (x.pixels.length !== old.length) return false;
          for (let r = 0; r < x.rows; r++) old.set(d.subarray(from(r), from(r) + cols), r * cols);
          if (sha1(old) !== x.was) return false;
          for (let r = 0; r < x.rows; r++) {
            for (let i = 0, q = from(r); i < cols; i++) d[q + i] = d[q + i] + x.pixels[r * cols + i];
            touch(from(r), cols);
          }
          count.pictures++;
          return true;
        };
        if (!x.sprite) { paint(0, 0, W, H); continue; }
        search: for (const s of list) {         // the sprite may sit elsewhere after a game update
          if (s.cls !== 114 || s.size < 600) continue;
          const e = s.at + s.size - 24;
          for (let p = s.at + 28; p < e; p += 4) {
            if (d[p + 4] !== key[4] || d[p] !== key[0] || !key.every((c, i) => d[p + i] === c)) continue;
            if (paint(...[0, 4, 8, 12].map((k) => v.getInt32(p + key.length + k, true)))) break search;
          }
        }
      }
    }

    /** raw: the game's file, pack: merged text pack. Returns {out, count}; out is null when nothing matched. */
    return function patch(raw, pack) {
      const f = open(raw), d = f.data, main = f.nodes[0], count = { text: 0, labels: 0, story: 0, pictures: 0 };
      need(main.o === 0 && f.nodes.slice(1).every((n, i) => n.o === f.nodes[i].o + f.nodes[i].s), 'unknown file layout');
      const { list, start, v } = objects(d.subarray(0, main.s)), target = crc(d, 0xffffffff, 0, d.length);
      const dirty = new Set(), touch = (at, n) => { for (let i = Math.floor(at / BLOCK); i * BLOCK < at + n; i++) dirty.add(i); };
      const extra = [], sheets = {};
      let end = main.s + 15 & ~15;
      for (const x of pack.pictures) (sheets[x.sheet] = sheets[x.sheet] || []).push(x);
      const nameOf = (o) => { const n = v.getUint32(o.at, true); return n < 200 && n < o.size ? dec.decode(d.subarray(o.at + 4, o.at + 4 + n)) : ''; };
      for (const o of list) if (o.cls === 28 && o.size > 1000) { const n = nameOf(o); if (sheets[n]) picture(f, list, o, n, sheets[n], touch, count); }
      for (const o of list) {
        let now = null;
        const b = d.subarray(o.at, o.at + o.size);
        if (o.cls === 114) now = labels(b, pack, count);
        else if (o.cls === 49) {
          const name = nameOf(o), p = 4 + enc.encode(name).length + 3 & ~3, n = v.getUint32(o.at + p, true), body = b.subarray(p + 4, p + 4 + n);
          need(body.length === n, 'unknown text layout');
          let r = null;
          if (name === 'String' || BATTLE[name]) r = strings(name, body, pack, count);
          else {
            let t = '';
            try { t = strict.decode(body); } catch (_) { /* not a script */ }
            if (t.includes(TAG)) { t = story(t, pack, count); r = t === null ? null : enc.encode(t); }
          }
          if (r) now = edit(b, [[p, Math.min(b.length, p + n + 7 & ~3), field(r)]]);
        }
        if (!now) continue;
        // changed objects go to the end of the file; the list points to their new place
        v.setBigInt64(o.entry + 8, BigInt(end - start), true); v.setUint32(o.entry + 16, now.length, true);
        touch(o.entry + 8, 12);
        extra.push([end, now]); end = end + now.length + 15 & ~15;
      }
      if (!extra.length && !count.pictures) return { out: null, count };
      // last 16 bytes of the main file are ours: 4 of them make the checksum equal to the original
      const free = end, size = end + 16, tail = d.length - main.s, data = new Uint8Array(size + tail);
      v.setBigInt64(24, BigInt(size)); touch(24, 8);
      data.set(d.subarray(0, main.s)); data.set(d.subarray(main.s), size);
      for (const [at, b] of extra) data.set(b, at);
      const add = size - main.s;
      main.s = size; f.nodes.slice(1).forEach((n) => { n.o += add; });
      const first = Math.floor((size - add) / BLOCK);
      for (let i = first; i * BLOCK < data.length; i++) dirty.add(i);
      const a = crc(data, 0xffffffff, 0, free);
      let z = target;
      for (let i = data.length - 1; i >= free + 4; i--) z = back(z, data[i]);
      for (let i = 0; i < 4; i++) z = back(z, 0);
      new DataView(data.buffer).setUint32(free, (z ^ a) >>> 0, true);
      need(crc(data, 0xffffffff, 0, data.length) === target, 'checksum mismatch');
      return { out: close(f, data, dirty), count };
    };
  }
  /* END PATCHER */

  // ---------- packs ----------
  const PARTS = ['text', 'keys', 'names', 'story'];
  const b64 = (u8) => { let s = ''; for (let i = 0; i < u8.length; i += 32768) s += String.fromCharCode.apply(null, u8.subarray(i, i + 32768)); return btoa(s); };
  const un64 = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const pipe = async (u8, how) => new Uint8Array(await new Response(new Blob([u8]).stream().pipeThrough(how)).arrayBuffer());
  const list = () => GM_getValue('packs', []);           // [{id, name, author, notes, rev, date, lines, on, from}], first one wins
  const save = (l) => GM_setValue('packs', l);

  function get(url, timeout, progress) {
    return new Promise((resolve, reject) => GM_xmlhttpRequest({
      method: 'GET', url, responseType: 'arraybuffer', timeout, onprogress: progress,
      onload: (r) => r.status === 200 ? resolve(new Uint8Array(r.response)) : reject(new Error('answer ' + r.status)),
      onerror: () => reject(new Error('no connection')), ontimeout: () => reject(new Error('no answer')),
    }));
  }
  async function unpack(bytes) {
    const text = new TextDecoder().decode(bytes[0] === 0x1f && bytes[1] === 0x8b ? await pipe(bytes, new DecompressionStream('gzip')) : bytes);
    let p;
    try { p = JSON.parse(text); } catch (_) { throw new Error('This file is not a text pack.'); }
    if (!p || p.format !== 'trpgx-pack') throw new Error('This file is not a text pack.');
    if (p.version !== 1) throw new Error('This pack needs a newer version of the script.');
    for (const k of PARTS) {
      p[k] = p[k] || {};
      if (typeof p[k] !== 'object' || !Object.values(p[k]).every((x) => typeof x === 'string' && x.length < 5000)) throw new Error('This pack is damaged.');
    }
    p.pictures = Array.isArray(p.pictures) ? p.pictures : [];
    return p;
  }
  async function install(bytes, from) {
    const p = await unpack(bytes), l = list(), s = (x) => String(x || '').slice(0, 300);
    const old = l.find((x) => from ? x.from === from : !x.from && x.name === s(p.name) && x.author === s(p.author));
    if (old && from && p.rev && old.rev === s(p.rev)) { old.checked = Date.now(); save(l); return old; }   // unchanged: keep the stored copy
    const zipped = bytes[0] === 0x1f ? bytes : await pipe(bytes, new CompressionStream('gzip'));
    const e = { id: old ? old.id : 'p' + Date.now(), name: s(p.name) || 'Unnamed pack', author: s(p.author), notes: s(p.notes), date: s(p.date),
      rev: s(p.rev) || String(Date.now()), lines: PARTS.reduce((n, k) => n + Object.keys(p[k]).length, 0), on: old ? old.on : true, from: from || '', checked: Date.now() };
    GM_setValue('pack:' + e.id, b64(zipped));
    // A pack set up by hand (a file, a link, the app) replaces the downloaded default one: that one is switched off.
    if (!old && !DEFAULT_PACKS.includes(from)) for (const y of l) if (DEFAULT_PACKS.includes(y.from)) y.on = false;
    if (old) l[l.indexOf(old)] = e; else l.unshift(e);
    save(l);
    log('saved pack', e.name, e.lines, 'lines');
    return e;
  }
  /** Take a newer pack from the translator app, if it happens to run, and refresh packs added by link once a day. */
  async function refresh() {
    try {
      const info = JSON.parse(new TextDecoder().decode(await get(APP + 'pack.json', 1500))), mine = list().find((x) => x.from === APP + 'pack.trpgx');
      if (info.rev && (!mine || mine.rev !== info.rev)) await install(await get(APP + 'pack.trpgx', 20000), APP + 'pack.trpgx');
    } catch (e) { log('translator app not used:', e.message); }
    if (!list().length) {
      for (const link of DEFAULT_PACKS) {
        const shown = notice(/^file:/i.test(link) ? 'Reading the English text from your computer. This happens once.' : 'Downloading the English text. This happens once and takes a minute or two.');
        try {
          await install(await get(link, 600000, (r) => r.total && shown('Downloading the English text: ' + Math.round(100 * r.loaded / r.total) + '% of ' + Math.round(r.total / 1e6) + ' MB. This happens once.')), link);
          shown('');
        } catch (e) { log('could not get', link, e.message); shown('The English text could not be downloaded (' + e.message + '). Open "English text packs" in the Tampermonkey menu to try again.', 15000); }
      }
    }
    for (const x of list()) {
      // links are checked once a day, files on this computer at every start (the new copy is used from the next start)
      if (!x.on || !x.from || x.from.startsWith(APP) || (!/^file:/i.test(x.from) && Date.now() - x.checked < 864e5)) continue;
      newer(x).then((yes) => yes ? get(x.from, 600000).then((b) => install(b, x.from)) : touch(x))
        .catch((e) => log('could not refresh', x.name, e.message));   // used from the next start
    }
  }
  /** False when the pack.json beside a downloaded pack says it has not changed; true when it changed or cannot be read. */
  async function newer(x) {
    if (!/^https:.*\.trpgx$/i.test(x.from)) return true;
    try { const info = JSON.parse(new TextDecoder().decode(await get(x.from.replace(/\.trpgx$/i, '.json'), 20000))); return !info.rev || info.rev !== x.rev; }
    catch (_) { return true; }
  }
  function touch(x) { const l = list(), o = l.find((y) => y.id === x.id); if (o) { o.checked = Date.now(); save(l); } }
  /** A line of text over the game; returns a function that changes it ('' removes it). */
  function notice(text) {
    let box = null, timer = 0;
    const show = (t, ms) => {
      clearTimeout(timer);
      if (!t) { if (box) box.remove(); box = null; return; }
      if (!box) {
        box = document.createElement('div');
        box.setAttribute('role', 'status');
        box.style.cssText = 'position:fixed;left:50%;top:12px;transform:translateX(-50%);z-index:2147483647;max-width:90vw;padding:8px 14px;border-radius:8px;background:#16191dee;color:#e9edf1;border:1px solid #3a424b;font:14px/1.4 system-ui,sans-serif;pointer-events:none';
        (document.body || document.documentElement).append(box);
      }
      box.textContent = t;
      if (ms) timer = setTimeout(() => show(''), ms);
    };
    show(text);
    return show;
  }
  /** All packs that are switched on, merged. */
  async function merged() {
    await refresh();
    const on = list().filter((x) => x.on), all = { text: {}, keys: {}, names: {}, story: {}, pictures: [], files: new Set(), bundles: new Set() };
    for (const x of [...on].reverse()) {
      try {
        const p = await unpack(un64(GM_getValue('pack:' + x.id, '')));
        for (const k of PARTS) Object.assign(all[k], p[k]);
        if (Array.isArray(p.files)) p.files.forEach((f) => all.files.add(f));
        if (Array.isArray(p.bundles)) p.bundles.forEach((f) => all.bundles.add(f));
        for (const q of p.pictures) {
          const pixels = await pipe(un64(q.diff), new DecompressionStream('deflate'));
          all.pictures = all.pictures.filter((o) => o.sheet !== q.sheet || o.sprite !== q.sprite).concat({ ...q, diff: '', pixels });
        }
      } catch (e) { log('skipping pack', x.name + ':', e.message); }
    }
    const safe = (set, builtin) => [...set].filter((f) => /^[a-z0-9_]{3,80}$/.test(f) && !builtin.test('/' + f + '_' + '0'.repeat(32) + '.bundle'));
    const families = { text: safe(all.bundles, FILES), pictures: safe(all.files, IMAGES) };
    if (JSON.stringify(families) !== JSON.stringify(KNOWN)) { GM_setValue('families', families); Object.assign(KNOWN, families); }
    const tag = on.length ? 'en-' + VERSION + '-' + on.map((x) => x.rev).join('-') : '';
    log(on.length ? 'using ' + on.map((x) => x.name).join(', ') : 'no text pack switched on, playing in Japanese');
    return { all, tag };
  }
  let ready = null;

  function run(buffer, pack) {
    const direct = () => patcher()(new Uint8Array(buffer), pack);
    return new Promise((resolve, reject) => {
      let w;
      try { w = new Worker(URL.createObjectURL(new Blob(['const patch=(' + patcher + ')();onmessage=(e)=>{try{const r=patch(new Uint8Array(e.data[0]),e.data[1]);postMessage(r,r.out?[r.out.buffer]:[])}catch(x){postMessage({error:x.message})}}']))); } catch (e) { return resolve(direct()); }
      w.onmessage = (e) => { w.terminate(); if (e.data.error) reject(new Error(e.data.error)); else resolve(e.data); };
      w.onerror = (e) => { e.preventDefault(); w.terminate(); try { resolve(direct()); } catch (x) { reject(x); } };
      w.postMessage([buffer, pack]);
    });
  }

  page.fetch = async function (input, init) {
    const url = typeof input === 'string' ? input : (input && (input.url || input.href)) || '', w = wanted(url), m = w && [null, w.name];
    const method = ((init && init.method) || (input && input.method) || 'GET').toUpperCase();
    if (!m || (method !== 'GET' && method !== 'HEAD')) return realFetch.call(page, input, init);
    tell(url);
    let pack = null;
    try { pack = await (ready = ready || merged()); } catch (e) { log('packs could not be read:', e.message); }
    if (!pack || !pack.tag || (w.picture && !pack.all.files.has(w.family))) return realFetch.call(page, input, init);
    // The ETag names the packs in use, so Unity keeps the finished English file in its own cache until they change.
    const etag = '"' + pack.tag + '"', asked = new Headers((init && init.headers) || (input && input.headers) || {});
    const answer = (body, status) => {
      const r = new page.Response(body, { status, headers: { 'Content-Type': 'application/octet-stream', ETag: etag, ...(body ? { 'Content-Length': String(body.byteLength) } : {}) } });
      Object.defineProperty(r, 'url', { value: url });
      return r;
    };
    if (method === 'HEAD') return answer(null, 200);
    if (asked.get('If-None-Match') === etag) { log(m[1], 'English copy is up to date'); return answer(null, 304); }
    const res = await realFetch.call(page, url, { credentials: (init && init.credentials) || 'same-origin' });
    if (!res.ok) return res;
    const original = await res.arrayBuffer(), t0 = performance.now();
    try {
      const r = await run(original, pack.all);
      log(m[1], JSON.stringify(r.count), Math.round(performance.now() - t0) + ' ms');
      return answer(r.out || new Uint8Array(original), 200);
    } catch (e) {
      log(m[1], 'left in Japanese:', e.message);
      const r = new page.Response(original, { status: 200, headers: { 'Content-Type': 'application/octet-stream', 'Content-Length': String(original.byteLength) } });
      Object.defineProperty(r, 'url', { value: url });
      return r;
    }
  };

  // ---------- pack window ----------
  function panel() {
    const old = document.getElementById('trpgx-packs');
    if (old) return old.remove();
    const host = document.createElement('div'), root = host.attachShadow({ mode: 'closed' });
    const el = (t, p, ...kids) => { const e = Object.assign(document.createElement(t), p); e.append(...kids); return e; };
    host.id = 'trpgx-packs';
    const body = el('div', {}), note = el('p', { role: 'status' });
    const file = el('input', { type: 'file', accept: '.trpgx,.json,.gz', ariaLabel: 'Pack file' }), link = el('input', { type: 'url', placeholder: 'https://.../pack.trpgx or file:///C:/.../pack.trpgx', ariaLabel: 'Pack link' });
    const act = (fn) => async () => { note.textContent = 'Working'; try { note.textContent = await fn(); draw(); } catch (e) { note.textContent = e.message; } };
    const change = (fn) => act(async () => { const l = list(); fn(l); save(l); return 'Saved. Reload the game to see it.'; });
    function draw() {
      const l = list();
      body.replaceChildren(...(l.length ? l.map((x, i) => el('div', { className: 'pack' },
        el('label', {}, el('input', { type: 'checkbox', checked: x.on, onchange: change((a) => { a[i].on = !a[i].on; }) }), ' ', el('strong', { textContent: x.name }), x.author ? ' by ' + x.author : ''),
        el('small', { textContent: `${x.lines.toLocaleString()} lines, ${x.date || 'no date'}${x.from ? ', updates by itself' : ''}${x.notes ? '. ' + x.notes : ''}` }),
        el('span', {}, el('button', { textContent: 'Move up', disabled: !i, onclick: change((a) => { a.splice(i - 1, 0, a.splice(i, 1)[0]); }) }),
          el('button', { textContent: 'Remove', onclick: change((a) => { GM_deleteValue('pack:' + a.splice(i, 1)[0].id); }) })))) : [el('p', { textContent: 'No text pack yet. Choose a pack file, paste a link, or start the translator app and reload the game.' })]));
    }
    file.onchange = () => file.files[0] && act(async () => { const e = await install(new Uint8Array(await file.files[0].arrayBuffer()), ''); file.value = ''; return `Added ${e.name}. Reload the game to see it.`; })();
    root.append(el('style', { textContent: `:host{position:fixed;inset:0;z-index:2147483647;display:grid;place-items:center;background:#000a;font:15px/1.5 system-ui,sans-serif}
      main{width:min(560px,92vw);max-height:86vh;overflow:auto;background:#16191d;color:#e9edf1;border:1px solid #3a424b;border-radius:10px;padding:20px;box-sizing:border-box}
      h2{margin:0 0 4px;font-size:19px}p{margin:6px 0}.pack{border-top:1px solid #333b43;padding:10px 0;display:grid;gap:4px}small{color:#a9b4bf}
      button,input[type=url]{font:inherit;color:inherit;background:#262c33;border:1px solid #48525d;border-radius:6px;padding:5px 11px;margin-right:6px}button{cursor:pointer}button:disabled{opacity:.45;cursor:default}
      :focus-visible{outline:2px solid #6cb6ff}.row{display:flex;gap:6px;margin:10px 0;align-items:center;flex-wrap:wrap}input[type=url]{flex:1;min-width:0}` }),
      el('main', {}, el('h2', { textContent: 'English text packs' }), el('p', { textContent: 'If two packs translate the same line, the upper one is used.' }), body,
        el('div', { className: 'row' }, 'Add from file: ', file),
        el('div', { className: 'row' }, link, el('button', { textContent: 'Add from link', onclick: act(async () => { if (!LINK.test(link.value)) throw new Error('Enter a link that starts with https:// or file:///'); const e = await install(await get(link.value, 30000), link.value); return `Added ${e.name}. Reload the game to see it.`; }) })),
        note, el('div', { className: 'row' }, el('button', { textContent: 'Reload the game', onclick: () => location.reload() }), el('button', { textContent: 'Close', onclick: () => host.remove() }))));
    draw();
    document.documentElement.append(host);
  }
  document.addEventListener('DOMContentLoaded', () => {
    if (!document.querySelector('canvas')) return;           // only in the frame that holds the game
    GM_registerMenuCommand('English text packs', panel);
    (ready = ready || merged()).then(() => { if (!list().length) panel(); });
  });
  log('ready in', location.host);
})();
