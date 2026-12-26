/* douyin-video-studio · 确定性时间轴布局模板 + 影视级运镜/转场/质感层
 * 画幅由 window.PROFILE 驱动；内容由 window.TIMELINE / window.CAPTIONS 驱动；
 * 自动导演由 window.DIRECTION（plan_direction.py 生成）驱动：
 *   - 每个节拍(beat)的运镜 preset（hook_punch / dolly_in / snap_zoom / pull_out / pan_right / orbit / rack_focus …）
 *   - 入场转场（push_up / zoom_punch / whip_left / whip_right / flash / blur_dissolve）
 *   - 字幕入场动画（fade_up / pop / slide）、冲击震动、入场扫光
 * 全部在 window.setTime(t) 纯函数式计算；禁用 CSS transition/animation、随机数、当前时钟。
 * window.auditLayout() 供 qa_layout.py 自动验收（布局/字幕/溢出口径不变）。
 */
(function () {
  'use strict';
  var P = window.PROFILE, TL = window.TIMELINE, CAP = window.CAPTIONS || { pages: [] }, D = window.DIRECTION || null;
  var $ = function (id) { return document.getElementById(id); };
  var W = P.width, H = P.height, Z = P.zones, T = P.type, C = P.caption;
  var R = document.documentElement.style;
  R.setProperty('--W', W + 'px'); R.setProperty('--H', H + 'px');
  R.setProperty('--u', String(Math.min(W, H) / 1080));
  R.setProperty('--chrome-h', (Z.stage.chrome_h || 34) + 'px');
  ['header', 'stage', 'rail', 'caption'].forEach(function (k) {
    var z = Z[k], pre = { header: 'h', stage: 's', rail: 'r', caption: 'c' }[k];
    R.setProperty('--' + pre + 'x', z.x + 'px'); R.setProperty('--' + pre + 'y', z.y + 'px');
    R.setProperty('--' + pre + 'w', z.w + 'px'); R.setProperty('--' + pre + 'h', z.h + 'px');
  });
  ['eyebrow_px:--eb-px', 'title_px:--title-px', 'sub_px:--sub-px', 'rail_title_px:--rail-title-px', 'rail_sub_px:--rail-sub-px', 'chip_px:--chip-px'].forEach(function (kv) {
    var a = kv.split(':'); R.setProperty(a[1], T[a[0]] + 'px');
  });
  R.setProperty('--cap-px', C.font_px + 'px'); R.setProperty('--cap-lh', String(C.line_height));

  var clamp = function (x) { return Math.max(0, Math.min(1, x)); };
  var lerp = function (a, b, p) { return a + (b - a) * p; };
  var out3 = function (p) { p = clamp(p); return 1 - Math.pow(1 - p, 3); };
  var out5 = function (p) { p = clamp(p); return 1 - Math.pow(1 - p, 5); };
  var outExpo = function (p) { p = clamp(p); return p >= 1 ? 1 : 1 - Math.pow(2, -10 * p); };
  var inOut = function (p) { p = clamp(p); return p < 0.5 ? 4 * p * p * p : 1 - Math.pow(-2 * p + 2, 3) / 2; };

  /* ---------- 文本 ---------- */
  var meta = TL.meta || {};
  $('eb-text').textContent = ((meta.chapter || '') + ' / ' + (meta.chapterName || '')).replace(/^ \/ $/, '');
  $('title').textContent = meta.title || '';
  $('sub').textContent = meta.sub || '';
  if (!meta.sub) $('sub').style.display = 'none';

  /* ---------- 标注卡 ---------- */
  var railBox = $('rail'), rows = Z.rail.rows, railItems = TL.rail || [], rowEls = [];
  for (var i = 0; i < rows; i++) {
    var it = railItems[i % Math.max(1, railItems.length)] || { chip: '要点', head: '标注标题', sub: '标注说明' };
    var d = document.createElement('div'); d.className = 'ritem';
    d.style.top = (i * (Z.rail.row_h + Z.rail.gap)) + 'px';
    d.style.setProperty('--row-h', Z.rail.row_h + 'px');
    d.innerHTML = '<div class="chip"></div><div class="rt"><div class="rh"></div><div class="rs"></div></div>';
    d.querySelector('.chip').textContent = it.chip || '要点';
    d.querySelector('.rh').textContent = it.head || '';
    d.querySelector('.rs').textContent = it.sub || '';
    railBox.appendChild(d); rowEls.push(d);
  }

  /* ---------- 时间轴 / 自动导演数据 ---------- */
  var total = TL.total || 1;
  var DBEATS = (D && D.beats && D.beats.length) ? D.beats.slice().sort(function (a, b) { return a.t0 - b.t0; }) : [];
  // 标注卡激活时刻：rail[j].t 优先，否则均匀分布（与 plan_direction.py 音效表一致）
  var railSched = [];
  for (var j = 0; j < rows; j++) {
    var base = railItems[j % Math.max(1, railItems.length)];
    railSched.push((base && typeof base.t === 'number') ? base.t : (j * total / rows));
  }
  function findBeat(t) {
    if (!DBEATS.length) return null;
    for (var k = DBEATS.length - 1; k >= 0; k--) if (t >= DBEATS[k].t0 - 0.0005) return DBEATS[k];
    return DBEATS[0];
  }

  /* ---------- 影视级运镜：按 preset 在 setTime 内计算（无 CSS 动画） ---------- */
  function evalCamera(cam, p) {
    var pr = cam && cam.preset || 'breathe', k = cam && cam.k ? cam.k : 1;
    var z = 1, x = 0, y = 0, rot = 0, blur = 0, biasX = 0, q;
    switch (pr) {
      case 'hook_punch':
        q = outExpo(clamp(p / 0.24)); z = lerp(1.16, 1.02, q) + 0.012 * clamp(p); break;
      case 'snap_zoom':
        q = outExpo(clamp(p / 0.30)); z = 1 + 0.14 * k * q + 0.02 * k * p; break;
      case 'dolly_in':
        z = 1 + 0.16 * k * inOut(p); break;
      case 'push_in':
        z = 1 + 0.08 * k * out3(p); y = -0.008 * k * p; break;
      case 'pull_out':
        z = 1 + 0.10 * k * (1 - out3(p)); break;
      case 'pan_right':
        z = 1 + 0.07 * k; x = lerp(-0.03 * k, 0.03 * k, inOut(p)); biasX = x; break;
      case 'pan_left':
        z = 1 + 0.07 * k; x = lerp(0.03 * k, -0.03 * k, inOut(p)); biasX = x; break;
      case 'tilt_up':
        z = 1 + 0.06 * k; y = lerp(0.032 * k, -0.032 * k, inOut(p)); break;
      case 'orbit':
        z = 1 + 0.05 * k + 0.04 * k * p; rot = lerp(-0.8 * k, 0.8 * k, inOut(p)); x = lerp(-0.01, 0.01, p) * k; break;
      case 'parallax':
        z = 1 + 0.04 * k + 0.04 * k * p; x = Math.sin(p * Math.PI) * 0.016 * k; biasX = x * 2; break;
      case 'rack_focus':
        z = 1 + 0.06 * k * out3(p); blur = Math.max(0, 7 * k * (1 - out3(clamp(p / 0.22)))); break;
      case 'float':
        z = 1 + 0.03 * k; y = Math.sin(p * Math.PI * 2) * 0.01 * k; break;
      case 'breathe':
        z = 1 + 0.018 * k * Math.sin(p * Math.PI); break;
      default:
        z = 1 + 0.03 * Math.sin(p * Math.PI);
    }
    return { z: z, x: x, y: y, rot: rot, blur: blur, biasX: biasX };
  }

  function evalEnter(tr, u) {
    // u: 0→1 转场进度；返回叠加在镜头上的入场变换
    if (!tr || tr === 'cut' || u >= 1) return { sc: 1, op: 1, blur: 0, x: 0, y: 0 };
    var q = out3(u), r = { sc: 1, op: 1, blur: 0, x: 0, y: 0 };
    switch (tr) {
      case 'zoom_punch': r.sc = lerp(1.10, 1, q); r.op = lerp(0.55, 1, q); break;
      case 'whip_left': r.sc = lerp(1.04, 1, q); r.op = lerp(0.72, 1, q); r.blur = (1 - q) * 12; r.x = lerp(0.14, 0, q); break;
      case 'whip_right': r.sc = lerp(1.04, 1, q); r.op = lerp(0.72, 1, q); r.blur = (1 - q) * 12; r.x = lerp(-0.14, 0, q); break;
      case 'blur_dissolve': r.sc = lerp(1.02, 1, q); r.op = q; r.blur = (1 - q) * 16; break;
      case 'push_up': r.op = lerp(0.30, 1, q); r.y = (1 - q) * 32; break;
      case 'flash': r.sc = lerp(1.04, 1, q); break;
    }
    return r;
  }

  /* ---------- 字幕 ---------- */
  var pages = (CAP.pages || []).slice().sort(function (a, b) { return a.start - b.start; });
  var capEl = $('caption'), curPage = null, curPageAnim = 'fade_up';
  function marked(s) { return s.replace(/\[\[/g, '<span class="kw">').replace(/\]\]/g, '</span>'); }
  function findPage(t) {
    for (var i = 0; i < pages.length; i++) if (t >= pages[i].start - 0.04 && t <= pages[i].end + 0.16) return pages[i];
    return null;
  }

  var camEl = $('cam'), sheenEl = $('sheen'), sheenIn = sheenEl ? sheenEl.querySelector('i') : null, flashEl = $('flash'), grainEl = $('grain');

  /* ---------- 时间轴渲染 ---------- */
  function setTime(t) {
    t = Math.max(0, Math.min(total, t));
    $('pbar').style.width = (W * clamp(t / total)).toFixed(1) + 'px';

    /* 当前节拍与运镜/转场（无 direction.js 时退化为模板原动效） */
    var beat = findBeat(t), cam = { z: 1, x: 0, y: 0, rot: 0, blur: 0, biasX: 0 }, flashOp = 0, sheenOp = 0, sheenX = 0;
    if (beat) {
      var bp = clamp((t - beat.t0) / Math.max(0.001, beat.t1 - beat.t0));
      var c = beat.camera || { preset: 'breathe', k: 1, fx: 0.5, fy: 0.5 };
      cam = evalCamera(c, bp);
      var dtr = beat.transition_dur || 0.3;
      var u = dtr > 0 ? clamp((t - beat.t0) / dtr) : 1;
      var en = evalEnter(beat.transition_in, u);
      var winW = Z.stage.w, winH = Z.stage.h - (Z.stage.chrome_h || 34);
      var tx = cam.x * winW + en.x * winW, ty = cam.y * winH + en.y, tsec = t - beat.t0;
      if (beat.shake && tsec < 0.42) {
        var sq = 1 - clamp(tsec / 0.42), amp = beat.shake * sq * sq * 3.4;
        tx += Math.sin(t * 97) * amp; ty += Math.cos(t * 83) * amp;
      }
      if (camEl) {
        camEl.style.transformOrigin = ((c.fx != null ? c.fx : 0.5) * 100) + '% ' + ((c.fy != null ? c.fy : 0.5) * 100) + '%';
        camEl.style.transform = 'translate3d(' + tx.toFixed(2) + 'px,' + ty.toFixed(2) + 'px,0) scale(' + (cam.z * en.sc).toFixed(4) + ') rotate(' + cam.rot.toFixed(3) + 'deg)';
        var bl = cam.blur + en.blur;
        camEl.style.filter = bl > 0.05 ? 'blur(' + bl.toFixed(2) + 'px)' : 'none';
        camEl.style.opacity = en.op.toFixed(3);
      }
      if (flashEl) {
        if (beat.transition_in === 'flash' && dtr > 0 && tsec < dtr) flashOp = Math.sin(Math.PI * clamp(tsec / dtr)) * 0.55;
        flashEl.style.opacity = flashOp.toFixed(3);
      }
      if (sheenEl && sheenIn) {
        var su = clamp(tsec / 0.78);
        if (su < 1) { sheenOp = Math.sin(Math.PI * su) * 0.95; sheenX = lerp(-0.40, 1.45, out3(su)) * winW; }
        sheenEl.style.opacity = sheenOp.toFixed(3);
        sheenIn.style.transform = 'translate3d(' + sheenX.toFixed(1) + 'px,0,0) skewX(-16deg)';
      }
    } else if (camEl) {
      camEl.style.transform = ''; camEl.style.filter = 'none'; camEl.style.opacity = '1';
      if (flashEl) flashEl.style.opacity = '0';
      if (sheenEl) sheenEl.style.opacity = '0';
    }
    var bias = cam.biasX || 0;

    // 背景光斑（确定性漂移 + 随镜头横移产生视差）
    $('orb1').style.transform = 'translate3d(' + (Math.sin(t * 0.23) * 34 - bias * 110).toFixed(1) + 'px,' + (Math.cos(t * 0.19) * 26).toFixed(1) + 'px,0) scale(' + (1 + 0.03 * Math.sin(t * 0.31)).toFixed(3) + ')';
    $('orb2').style.transform = 'translate3d(' + (Math.cos(t * 0.21) * 30 + bias * 70).toFixed(1) + 'px,' + (Math.sin(t * 0.17) * 34).toFixed(1) + 'px,0)';
    $('orb3').style.transform = 'translate3d(' + (Math.sin(t * 0.16 + 1.2) * 26 - bias * 90).toFixed(1) + 'px,' + (Math.cos(t * 0.24) * 22).toFixed(1) + 'px,0)';
    $('dots').style.backgroundPosition = (t * 5 - bias * 30).toFixed(1) + 'px ' + (t * 2.2).toFixed(1) + 'px';
    if (grainEl) grainEl.style.backgroundPosition = (Math.floor(t * 24) * 37 % 220) + 'px ' + (Math.floor(t * 24) * 53 % 220) + 'px';

    // 标题区入场
    var ph = out3((t - 0.12) / 0.7);
    var hd = $('header');
    hd.style.opacity = ph.toFixed(3);
    hd.style.transform = 'translate3d(0,' + ((1 - ph) * 24).toFixed(2) + 'px,0)';
    // 演示窗口入场
    var pw = out5((t - 0.05) / 0.9);
    var win = $('win');
    win.style.opacity = pw.toFixed(3);
    win.style.transform = 'translate3d(0,' + ((1 - pw) * 30).toFixed(2) + 'px,0) scale(' + (0.985 + 0.015 * pw).toFixed(4) + ')';
    // 演示内容动态
    var cyc = (t % 4.2) / 3.6;
    $('demo-kpi').textContent = String(Math.round(38 + 44 * out3(cyc)));
    $('bar1').style.transform = 'scaleX(' + (0.28 + 0.62 * out3(clamp((t % 4.2) / 2.4))).toFixed(3) + ')';
    $('bar2').style.transform = 'scaleX(' + (0.22 + 0.56 * out3(clamp(((t + 0.9) % 4.2) / 2.6))).toFixed(3) + ')';
    $('bar3').style.transform = 'scaleX(' + (0.34 + 0.50 * out3(clamp(((t + 1.7) % 4.2) / 2.8))).toFixed(3) + ')';
    // 标注卡高亮（按计划时刻激活，进入时轻微上浮）
    var act = 0;
    for (var r = 0; r < rows; r++) if (t >= railSched[r] - 0.02) act = r;
    rowEls.forEach(function (el, j) {
      var on = j === act;
      el.classList.toggle('on', on);
      var lt = t - railSched[j];
      el.style.opacity = lt >= 0 ? (0.55 + 0.45 * out3(lt / 0.3)).toFixed(3) : '0.55';
      el.style.transform = lt >= 0 ? 'translate3d(0,' + ((1 - out3(lt / 0.3)) * 8).toFixed(2) + 'px,0)' : 'translate3d(0,8px,0)';
    });
    // 字幕（入场动画由 direction 的 caption_anim 决定：fade_up / pop / slide）
    var pg = findPage(t);
    if (!pg) { capEl.style.opacity = '0'; }
    else {
      if (pg !== curPage) {
        curPage = pg;
        var pb = findBeat(pg.start + 0.01);
        curPageAnim = (pb && pb.caption_anim) || 'fade_up';
        capEl.innerHTML = pg.lines.map(function (ln) { return '<div class="cap-line">' + marked(ln) + '</div>'; }).join('');
      }
      var pi = out3((t - pg.start + 0.04) / 0.18);
      var po = clamp((pg.end + 0.16 - t) / 0.16);
      var op = Math.min(pi, po);
      capEl.style.opacity = op.toFixed(3);
      if (curPageAnim === 'pop') {
        capEl.style.transformOrigin = '50% 50%';
        capEl.style.transform = 'translate3d(0,' + ((1 - pi) * 12).toFixed(2) + 'px,0) scale(' + (0.90 + 0.10 * pi).toFixed(3) + ')';
      } else if (curPageAnim === 'slide') {
        capEl.style.transform = 'translate3d(' + ((1 - pi) * 26).toFixed(2) + 'px,0,0)';
      } else {
        capEl.style.transform = 'translate3d(0,' + ((1 - pi) * 12).toFixed(2) + 'px,0)';
      }
    }
    return true;
  }

  /* ---------- 布局自动验收（供 qa_layout.py 调用） ---------- */
  function inter(a, b) {
    var w = Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x);
    var h = Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y);
    return (w > 0.5 && h > 0.5) ? w * h : 0;
  }
  function inside(r, box, tol) {
    return r.x >= box.x - tol && r.y >= box.y - tol && r.x + r.w <= box.x + box.w + tol && r.y + r.h <= box.y + box.h + tol;
  }
  function rz(r) { return { x: Math.round(r.x * 10) / 10, y: Math.round(r.y * 10) / 10, w: Math.round(r.w * 10) / 10, h: Math.round(r.h * 10) / 10 }; }
  function auditLayout() {
    var stageR = $('stage').getBoundingClientRect();
    var ui = P.platform_ui;
    var safe = { x: ui.left, y: ui.top, w: W - ui.left - ui.right, h: H - ui.top - ui.bottom };
    var shelf = { x: Z.caption.x, y: Z.caption.y, w: Z.caption.w, h: Z.caption.h };
    var zones = ['header', 'stage', 'rail'].map(function (k) { return { id: k, x: Z[k].x, y: Z[k].y, w: Z[k].w, h: Z[k].h }; });
    var v = [];
    zones.forEach(function (z) {
      if (!inside(z, safe, 1)) v.push({ type: 'content_outside_safe', id: z.id, rect: rz(z), safe: safe });
      if (inter(z, shelf) > 0.5) v.push({ type: 'content_overlaps_caption_shelf', id: z.id, overlap_px2: Math.round(inter(z, shelf)) });
    });
    if (!inside(shelf, safe, 1)) v.push({ type: 'caption_shelf_outside_safe', rect: rz(shelf), safe: safe });
    var op = parseFloat(capEl.style.opacity || '0') || 0;
    var lines = Array.prototype.slice.call(capEl.querySelectorAll('.cap-line'));
    var actual = null, lineRects = [];
    if (op > 0.05 && lines.length) {
      var x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9;
      lineRects = lines.map(function (el) {
        var r = el.getBoundingClientRect();
        var q = { x: r.left - stageR.left, y: r.top - stageR.top, w: r.width, h: r.height };
        x0 = Math.min(x0, q.x); y0 = Math.min(y0, q.y); x1 = Math.max(x1, q.x + q.w); y1 = Math.max(y1, q.y + q.h);
        return rz(q);
      });
      actual = { x: x0, y: y0, w: x1 - x0, h: y1 - y0 };
      if (!inside(actual, shelf, 3)) v.push({ type: 'caption_outside_shelf', rect: rz(actual), shelf: shelf });
      if (!inside(actual, safe, 1)) v.push({ type: 'caption_outside_safe', rect: rz(actual), safe: safe });
      if (lines.length > C.max_lines) v.push({ type: 'caption_too_many_lines', lines: lines.length, max: C.max_lines });
      lineRects.forEach(function (r, i) { if (r.w > shelf.w + 1) v.push({ type: 'caption_line_too_wide', line: i + 1, w: r.w, max: shelf.w }); });
      var fs = parseFloat(getComputedStyle(capEl).fontSize) || 0;
      if (fs < C.min_font_px - 0.1) v.push({ type: 'caption_font_too_small', font_px: fs, min: C.min_font_px });
      zones.forEach(function (z) { if (inter(actual, z) > 0.5) v.push({ type: 'caption_overlaps_content', id: z.id }); });
    } else if (op > 0.05 && !lines.length) {
      v.push({ type: 'caption_visible_but_empty' });
    }
    ['title', 'sub'].forEach(function (id) {
      var el = $(id);
      if (el && el.style.display !== 'none' && el.scrollWidth > el.clientWidth + 1) v.push({ type: 'text_overflow', id: id, scroll_w: el.scrollWidth, client_w: el.clientWidth });
    });
    rowEls.forEach(function (el, i) {
      ['.rh', '.rs'].forEach(function (sel) {
        var t = el.querySelector(sel);
        if (t && t.textContent && t.scrollWidth > t.clientWidth + 1) v.push({ type: 'text_overflow', id: 'rail-' + i + sel, scroll_w: t.scrollWidth, client_w: t.clientWidth });
      });
    });
    return {
      t: Math.round(currentT * 1000) / 1000, W: W, H: H, profile: P.id,
      safe: safe, shelf: shelf, zones: zones,
      caption: { visible: op > 0.05, opacity: Math.round(op * 1000) / 1000, font_px: parseFloat(getComputedStyle(capEl).fontSize), line_count: lines.length, rect: actual, lines: lineRects },
      violations: v
    };
  }

  /* ---------- 调试叠层（?debug=1） ---------- */
  function buildDebug() {
    var dbg = $('debug'); if (!dbg) return;
    var ui = P.platform_ui;
    function box(cls, x, y, w, h, label) {
      if (w <= 0 || h <= 0) return;
      var e = document.createElement('div'); e.className = cls;
      e.style.left = x + 'px'; e.style.top = y + 'px'; e.style.width = w + 'px'; e.style.height = h + 'px';
      e.textContent = label || ''; dbg.appendChild(e);
    }
    box('dbg-block', 0, 0, W, ui.top, '平台顶部 UI');
    box('dbg-block', 0, H - ui.bottom, W, ui.bottom, '平台底部 UI 遮挡区（文案 / 音乐 / 导航）');
    box('dbg-block', 0, ui.top, ui.left, H - ui.top - ui.bottom, '');
    box('dbg-block', W - ui.right, ui.top, ui.right, H - ui.top - ui.bottom, '右侧按钮列');
    box('dbg-safe', ui.left, ui.top, W - ui.left - ui.right, H - ui.top - ui.bottom, '安全区');
    ['header', 'stage', 'rail'].forEach(function (k) { var z = Z[k]; box('dbg-zone', z.x, z.y, z.w, z.h, k); });
    var c = Z.caption; box('dbg-zone dbg-shelf', c.x, c.y, c.w, c.h, '专属字幕带 · 内容不得进入');
  }
  if (/[?&]debug=1/.test(location.search)) buildDebug();

  var currentT = 0;
  var rawSetTime = setTime;
  window.setTime = function (t) { currentT = t; return rawSetTime(t); };
  window.auditLayout = auditLayout;
  window.TL_READY = false;
  window.setTime(0);
  window.TL_READY = true;
})();