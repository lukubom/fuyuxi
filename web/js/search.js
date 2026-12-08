/* fuyuxi/web/js/search.js
   浮层与搜索: 只管 Index / Search / Bag / Quick View 浮层的开关,
   以及搜索框的过滤. 搜索结果的点击行为由调用方以回调注入. */

"use strict";

import { $, $all } from "./dom.js";

export function openOverlay(id) { $(id).hidden = false; }
export function closeOverlay(id) { $(id).hidden = true; }

export function bindCloseButtons() {
  $all("[data-close]").forEach(function (btn) {
    btn.addEventListener("click", function () { closeOverlay(btn.dataset.close); });
  });
}

export function bindIndexNav() {
  $all(".index-nav a").forEach(function (a) {
    a.addEventListener("click", function () { closeOverlay("indexOverlay"); });
  });
}

/* 搜索框: 回调 onSelectLook(look) / onSelectMaterial() 由调用方注入. */
export function bindSearch(getLooks, getMaterials, onSelectLook, onSelectMaterial) {
  $("searchInput").addEventListener("input", function () {
    var q = $("searchInput").value.trim().toLowerCase();
    var box = $("searchResults"); box.innerHTML = "";
    if (!q) { return; }
    getLooks().filter(function (l) {
      return (l.name + " " + l.material + " " + l.description).toLowerCase().includes(q);
    }).forEach(function (l) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = l.name + " — $" + l.price_usd;
      btn.addEventListener("click", function () {
        closeOverlay("searchOverlay");
        if (onSelectLook) { onSelectLook(l); }
      });
      box.appendChild(btn);
    });
    getMaterials().filter(function (m) { return m.name.toLowerCase().includes(q); }).forEach(function (m) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "Material: " + m.name;
      btn.addEventListener("click", function () {
        closeOverlay("searchOverlay");
        if (onSelectMaterial) { onSelectMaterial(m); }
      });
      box.appendChild(btn);
    });
  });
}
