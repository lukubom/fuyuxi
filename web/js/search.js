/* fuyuxi/web/js/search.js
   浮层与搜索: 只管 Index / Search / Bag / Quick View 浮层的开关,
   以及搜索框的过滤. 搜索结果的点击行为由调用方以回调注入. */

"use strict";

import { $, $all } from "./dom.js";
import { I18N, getLang } from "./i18n.js";
import { looksReady, materialsReady } from "./render.js";

function t(key) {
  var dict = I18N[getLang()] || I18N.en;
  return dict[key] || I18N.en[key] || key;
}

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

/* 搜索: 只读调用方传入的当前快照 (getLooks/getMaterials 每次取最新),
   按造型名 / 面料 / 换色名 / 描述搜; 快照未到时显示加载中 (不说
   "没有结果"), 无结果时显示明确的空状态. 输入防抖 200ms; Esc 关闭搜索. */
export function bindSearch(getLooks, getMaterials, onSelectLook, onSelectMaterial) {
  var input = $("searchInput");
  var box = $("searchResults");
  var timer = null;
  function run() {
    var q = input.value.trim().toLowerCase();
    box.innerHTML = "";
    if (!q) { return; }
    if (!looksReady() || !materialsReady()) {
      box.innerHTML = '<p class="status-note">' + t("loading") + "</p>";
      return;
    }
    getLooks().filter(function (l) {
      var colourways = (l.colourways || []).map(function (cw) { return cw.name; }).join(" ");
      return (l.name + " " + l.material + " " + colourways + " " + l.description).toLowerCase().includes(q);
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
    getMaterials().filter(function (m) { return (m.name + " " + m.description).toLowerCase().includes(q); }).forEach(function (m) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "Material: " + m.name;
      btn.addEventListener("click", function () {
        closeOverlay("searchOverlay");
        if (onSelectMaterial) { onSelectMaterial(m); }
      });
      box.appendChild(btn);
    });
    if (!box.children.length) {
      box.innerHTML = '<p class="status-note">' + t("noResults") + "</p>";
    }
  }
  input.addEventListener("input", function () {
    if (timer !== null) { clearTimeout(timer); }
    timer = setTimeout(run, 200);
  });
  input.addEventListener("keydown", function (e) {
    if (e.key === "Escape") {
      input.value = "";
      box.innerHTML = "";
      closeOverlay("searchOverlay");
    }
  });
}
