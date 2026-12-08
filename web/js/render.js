/* fuyuxi/web/js/render.js
   列表渲染: 只管把造型 / 面料 / 染料 / 工艺画进页面.
   持有 looks 与 materials 的当前数据 (后端优先, 失败用内置回落).
   造型卡片点击打开快速查看 (回调由 main.js 注入, 避免循环依赖). */

"use strict";

import { $, $all } from "./dom.js";
import { CRAFT, DYES, FALLBACK_LOOKS, FALLBACK_MATERIALS, fetchLooks, fetchMaterials } from "./api.js";

var looks = FALLBACK_LOOKS;
var materials = FALLBACK_MATERIALS;
var onOpenQuickView = null;

export function getLooks() {
  return looks;
}

export function getMaterials() {
  return materials;
}

export function renderLooks() {
  $("lookGrid").innerHTML = "";
  looks.forEach(function (look) {
    var card = document.createElement("article");
    card.className = "look-card";
    card.innerHTML =
      '<img src="' + look.image + '" alt="' + look.name + ' gown">' +
      "<h3>" + look.name + "</h3>" +
      "<p>" + look.description + "</p>" +
      '<p class="price">$' + look.price_usd + " · " + look.season + " · " + look.sizes.join("-") + "</p>";
    var sw = document.createElement("div");
    sw.className = "swatches";
    look.colourways.forEach(function (cw, idx) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = cw.name;
      if (idx === 0) { btn.classList.add("active"); }
      btn.addEventListener("click", function (e) {
        e.stopPropagation();
        sw.querySelectorAll("button").forEach(function (x) { x.classList.remove("active"); });
        btn.classList.add("active");
        card.querySelector("img").src = cw.image; // 换整张图, 不用滤镜变色
      });
      sw.appendChild(btn);
    });
    card.appendChild(sw);
    card.addEventListener("click", function () {
      if (onOpenQuickView) { onOpenQuickView(look); }
    });
    $("lookGrid").appendChild(card);
  });
}

export function renderMaterials() {
  $("materialGrid").innerHTML = "";
  materials.forEach(function (m) {
    var card = document.createElement("article");
    card.className = "material-card";
    card.innerHTML = "<h3>" + m.name + "</h3><p>" + m.description + "</p>";
    $("materialGrid").appendChild(card);
  });
}

export function renderRings() {
  var dyeRing = $("dyeRing"), craftRing = $("craftRing");
  DYES.forEach(function (name) {
    var chip = document.createElement("div");
    chip.className = "chip";
    chip.innerHTML = "<i>" + name.slice(0, 2) + "</i>" + name;
    dyeRing.appendChild(chip);
  });
  CRAFT.forEach(function (name) {
    var chip = document.createElement("div");
    chip.className = "chip";
    chip.innerHTML = "<i>" + name.slice(0, 2) + "</i>" + name;
    craftRing.appendChild(chip);
  });
}

/* 初始化渲染: 先用回落数据画一遍, 再从后端拉最新数据重画. */
export function initRender(openQuickViewFn) {
  onOpenQuickView = openQuickViewFn || null;
  renderRings();
  renderLooks();
  renderMaterials();
  fetchLooks().then(function (data) { looks = data; renderLooks(); });
  fetchMaterials().then(function (data) { materials = data; renderMaterials(); });
}
