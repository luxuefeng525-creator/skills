/* v2.18 场景模板确定性运行时：包装 window.setTime(t)，不使用随机数/CSS 动画/当前时钟 */
(function () {
  if (window.__TPL_RUNTIME__) return;
  window.__TPL_RUNTIME__ = true;
  var baseSetTime = window.setTime;
  if (typeof baseSetTime !== "function") return;

  function clamp01(x) { return x < 0 ? 0 : (x > 1 ? 1 : x); }
  function outCubic(x) { x = clamp01(x); var u = 1 - x; return 1 - u * u * u; }
  function num(el, name, dflt) {
    var v = parseFloat(el.getAttribute(name));
    return isFinite(v) ? v : dflt;
  }

  function update(t) {
    var tt = typeof t === "number" ? t : 0;
    var root = document.querySelector(".tpl");
    if (!root) return;
    var fades = root.querySelectorAll(".tpl-fade");
    for (var i = 0; i < fades.length; i++) {
      var el = fades[i];
      var delay = num(el, "data-delay", 0);
      var dur = num(el, "data-dur", 0.55);
      var e = outCubic((tt - delay) / dur);
      el.style.opacity = String(0.28 + 0.72 * e);
      el.style.transform = "translateY(" + ((1 - e) * 14).toFixed(2) + "px)";
    }
    var counts = root.querySelectorAll(".tpl-count");
    for (var j = 0; j < counts.length; j++) {
      var c = counts[j];
      var cd = num(c, "data-delay", 0.05);
      var ce = outCubic((tt - cd) / num(c, "data-dur", 0.9));
      var target = num(c, "data-val", 0);
      c.textContent = String(Math.round(target * ce));
    }
    var hbars = root.querySelectorAll(".tpl-bar > i");
    for (var k = 0; k < hbars.length; k++) {
      var hb = hbars[k];
      var hbar = hb.parentNode;
      var he = outCubic((tt - num(hbar, "data-delay", 0.1)) / num(hbar, "data-dur", 0.85));
      hb.style.transform = "scaleX(" + (he * clamp01(num(hbar, "data-val", 0.5))).toFixed(4) + ")";
    }
    var vbars = root.querySelectorAll(".tpl-vbar > i");
    for (var m = 0; m < vbars.length; m++) {
      var vb = vbars[m];
      var vbar = vb.parentNode;
      var ve = outCubic((tt - num(vbar, "data-delay", 0.1)) / num(vbar, "data-dur", 0.85));
      vb.style.transform = "scaleY(" + (ve * clamp01(num(vbar, "data-val", 0.5))).toFixed(4) + ")";
    }
  }

  window.setTime = function (t) {
    var r = baseSetTime.apply(this, arguments);
    update(t);
    return r;
  };
  window.setTime(0);
})();