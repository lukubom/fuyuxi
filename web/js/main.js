/* fuyuxi/web/js/main.js
   启动引导: 只做模块组装与事件接线, 不含业务逻辑.
   依赖方向: main -> {api, i18n, steps, render, bag, search, dom},
   各模块之间只通过显式回调协作, 无循环依赖. */

"use strict";

import { $ } from "./dom.js";
import { applyLang, bindLang, getLang } from "./i18n.js";
import { bindFilm, goToStep } from "./steps.js";
import { getLooks, getMaterials, initRender } from "./render.js";
import { bindBag, openQuickView, saveBag } from "./bag.js";
import { bindCloseButtons, bindIndexNav, bindSearch, closeOverlay, openOverlay } from "./search.js";

document.addEventListener("DOMContentLoaded", function () {
  applyLang(getLang());
  bindFilm();
  bindLang();
  bindBag();
  bindCloseButtons();
  bindIndexNav();
  bindSearch(getLooks, getMaterials, openQuickView, function () {
    $("materials").scrollIntoView({ behavior: "smooth" });
  });
  initRender(openQuickView);
  saveBag();

  /* 顶栏按钮接线 */
  $("indexBtn").addEventListener("click", function () { openOverlay("indexOverlay"); });
  $("searchBtn").addEventListener("click", function () { openOverlay("searchOverlay"); $("searchInput").focus(); });
  $("bagBtn").addEventListener("click", function () { saveBag(); openOverlay("bagOverlay"); });
  $("lampBtn").addEventListener("click", function () { document.body.classList.toggle("lights-off"); });

  goToStep(1, true); // 打开即 Home 第 1 步, 全屏, 无顶栏
});
