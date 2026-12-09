/* fuyuxi/web/js/main.js
   启动引导: 只做模块组装与事件接线, 不含业务逻辑.
   依赖方向: main -> {api, i18n, steps, render, bag, search, dom},
   各模块之间只通过显式回调协作, 无循环依赖. */

"use strict";

import { $, $all } from "./dom.js";
import { I18N, applyLang, bindLang, getLang } from "./i18n.js";
import { fetchContact } from "./api.js";
import { bindFilm, goToStep } from "./steps.js";
import { getLooks, getMaterials, initRender, refreshAll, refreshLooks, renderAll } from "./render.js";
import { bindBag, openQuickView, refreshBag, saveBag } from "./bag.js";
import { bindCloseButtons, bindIndexNav, bindSearch, closeOverlay, openOverlay } from "./search.js";

/* ---------- 联系图标 (WhatsApp / Telegram) ----------
   图标常驻页眉与页脚, 永不隐藏. /api/contact 返回环境变量中的账号:
   有值时链接到 wa.me/<号码> / t.me/<用户名> (新标签页);
   为空 (当前状态) 或后端不可用时仍显示图标, 链接为占位 "#"
   (点击不跳转), 标题为当前语言的 "即将开通". */
var contactInfo = { whatsapp_number: "", telegram_username: "" };

/* 各区块的 hash: 切到其中任何一个都可能要看最新数据. */
var SECTION_HASHES = ["", "#home", "#looks", "#materials", "#scenes", "#about", "#madeByHand"];
var lastRefreshAt = 0;
var refreshTimer = null;

function markRefreshed() { lastRefreshAt = Date.now(); }

/* 防抖刷新: 短时间内的多次触发只刷最后一次. */
function refreshSoon(delayMs) {
  if (refreshTimer !== null) { clearTimeout(refreshTimer); }
  refreshTimer = setTimeout(function () {
    refreshTimer = null;
    refreshAll().then(function () { saveBag(); markRefreshed(); });
  }, delayMs);
}

/* 只有数据过期 (>60 秒) 或快照缺失时才刷. */
function refreshIfStale() {
  if (Date.now() - lastRefreshAt > 60000 || getLooks().length === 0) { refreshSoon(0); }
}

function applyContactLinks() {
  var dict = I18N[getLang()] || I18N.en;
  setContactLink("whatsapp", String(contactInfo.whatsapp_number || "").replace(/[^\d]/g, ""),
    function (number) { return "https://wa.me/" + number; },
    dict.whatsapp || "WhatsApp", dict.comingSoon || "Coming soon");
  setContactLink("telegram", String(contactInfo.telegram_username || "").replace(/^@/, ""),
    function (username) { return "https://t.me/" + encodeURIComponent(username); },
    dict.telegram || "Telegram", dict.comingSoon || "Coming soon");
}

function setContactLink(kind, value, buildHref, serviceName, comingSoon) {
  $all('[data-contact="' + kind + '"]').forEach(function (link) {
    if (value) {
      link.href = buildHref(value);
      link.target = "_blank";
      link.rel = "noopener";
      link.title = serviceName;
      link.removeAttribute("data-coming-soon");
    } else {
      link.href = "#";
      link.removeAttribute("target");
      link.removeAttribute("rel");
      link.title = comingSoon;
      link.setAttribute("data-coming-soon", "true");
    }
  });
}

function initContact() {
  /* 占位链接点击不跳转 (避免 "#" 回到页顶). */
  document.addEventListener("click", function (e) {
    var link = e.target.closest ? e.target.closest("a[data-coming-soon]") : null;
    if (link) { e.preventDefault(); }
  });
  fetchContact().then(function (data) {
    if (data && typeof data === "object") { contactInfo = data; }
    applyContactLinks();
  });
  /* 语言切换后刷新 "即将开通" 提示的语言. */
  document.addEventListener("obverse:lang", applyContactLinks);
}

document.addEventListener("DOMContentLoaded", function () {
  applyLang(getLang());
  initContact();
  bindFilm();
  bindLang();
  bindBag();
  bindCloseButtons();
  bindIndexNav();
  bindSearch(getLooks, getMaterials, openQuickView, function () {
    $("materials").scrollIntoView({ behavior: "smooth" });
  });
  /* 首屏即从接口拉最新数据渲染; 造型快照更新后购物袋按新价重算. */
  initRender(openQuickView, saveBag).then(function () { refreshBag(); markRefreshed(); });
  saveBag();

  /* 数据一致性: 切回页面、切到各区块时重新请求接口, 不复用旧快照.
     visibilitychange 防抖 800ms (快速来回切不连刷); hash 变化只在
     数据过期 (>60 秒) 或快照缺失时才刷 —— 点 Index 回 #home 不再
     每次都拉 4 个接口. 管理后台发布/删除后也可直接调用
     window.OBVERSE.refreshLooks() / refreshAll() / renderAll(snapshot). */
  window.OBVERSE = {
    refreshLooks: refreshLooks, refreshAll: refreshAll, renderAll: renderAll,
    refreshBag: refreshBag,
    getLooks: getLooks, getMaterials: getMaterials,
  };
  document.addEventListener("visibilitychange", function () {
    if (!document.hidden) { refreshSoon(800); }
  });
  window.addEventListener("hashchange", function () {
    if (SECTION_HASHES.indexOf(location.hash) !== -1) { refreshIfStale(); }
  });

  /* 顶栏按钮接线 */
  $("indexBtn").addEventListener("click", function () { openOverlay("indexOverlay"); });
  $("searchBtn").addEventListener("click", function () { openOverlay("searchOverlay"); $("searchInput").focus(); });
  $("bagBtn").addEventListener("click", function () { refreshBag(); openOverlay("bagOverlay"); });
  $("lampBtn").addEventListener("click", function () { document.body.classList.toggle("lights-off"); });

  goToStep(1, true); // 打开即 Home 第 1 步, 全屏, 无顶栏
});
