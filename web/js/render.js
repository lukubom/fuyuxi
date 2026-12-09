/* fuyuxi/web/js/render.js
   列表渲染: 只管把接口返回的数据画进页面, 本身不持有任何写死数据.
   数据一致性: 造型 / 面料 / 染料 / 工艺只存在于本次接口返回的快照里,
   不缓存在 localStorage, 也不长期复用旧变量 —— 每次渲染 (打开页面、
   切回、调用 refreshAll / refreshLooks) 都重新请求 /api/*.
   计数、Index、搜索、场景图全部从同一次返回的 looks 数组派生, 不会
   一边新、一边旧. 加载中 / 加载失败 / 空数组都有明确状态, 绝不静默
   显示空白或旧写死数据.
   造型卡片点击打开快速查看 (回调由 main.js 注入, 避免循环依赖). */

"use strict";

import { $, $all } from "./dom.js";
import { I18N, getLang } from "./i18n.js";
import { fetchCraft, fetchDyes, fetchLooks, fetchMaterials } from "./api.js";

/* 当前快照: null = 尚未成功取到 (加载中或加载失败, 见各 error 标志). */
var looks = null, looksError = false;
var materials = null, materialsError = false;
var dyes = null, dyesError = false;
var craft = null, craftError = false;
var onOpenQuickView = null;
var onLooksChanged = null; /* 造型快照更新后通知 (如购物袋按新价重算). */

function t(key) {
  var dict = I18N[getLang()] || I18N.en;
  return dict[key] || I18N.en[key] || key;
}

export function getLooks() {
  return looks || [];
}

export function getMaterials() {
  return materials || [];
}

export function getDyes() {
  return dyes || [];
}

export function getCraft() {
  return craft || [];
}

/* 接口数据是否已成功取到 (null = 加载中或加载失败, 与空数组区分). */
export function looksReady() {
  return looks !== null;
}

export function materialsReady() {
  return materials !== null;
}

/* API 来的值进 innerHTML 前必须转义 (名字/描述/图片都可能含 HTML). */
function esc(value) {
  return String(value == null ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
}

/* ---------- 状态行: 加载中 / 失败 (带重试) / 空 ---------- */
function statusHtml(kind) {
  if (kind === "loading") { return '<p class="status-note">' + t("loading") + "</p>"; }
  if (kind === "error") {
    return '<p class="status-note">' + t("loadError") +
      ' <button type="button" data-retry="1">' + t("retry") + "</button></p>";
  }
  return "";
}

function bindRetry(container) {
  var btn = container.querySelector("[data-retry]");
  if (btn) { btn.addEventListener("click", function () { refreshAll(); }); }
}

/* ---------- Looks 派生视图: 卡片、计数、Index、场景 (同一快照) ---------- */
export function renderLooks() {
  var grid = $("lookGrid");
  grid.innerHTML = "";
  if (looks === null) {
    grid.innerHTML = statusHtml(looksError ? "error" : "loading");
    bindRetry(grid);
  } else if (looks.length === 0) {
    grid.innerHTML = '<p class="status-note">' + t("emptyLooks") + "</p>";
  } else {
    looks.forEach(function (look) {
      var card = document.createElement("article");
      card.className = "look-card";
      card.innerHTML =
        '<img src="' + esc(look.image) + '" alt="' + esc(look.name) + ' gown">' +
        "<h3>" + esc(look.name) + "</h3>" +
        "<p>" + esc(look.description) + "</p>" +
        '<p class="price">$' + esc(look.price_usd) + " · " + esc(look.season) + " · " + (look.sizes || []).map(esc).join("-") + "</p>";
      var sw = document.createElement("div");
      sw.className = "swatches";
      (look.colourways || []).forEach(function (cw, idx) {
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
      grid.appendChild(card);
    });
  }
  renderLookCount();
  renderIndexLooks();
  renderScenes();
}

/* 计数: 只从 looks 数组长度派生, 不写死数字. */
export function renderLookCount() {
  var el = $("lookCount");
  if (!el) { return; }
  el.textContent = (looks === null) ? "" : t("looksCount").replace("{n}", String(looks.length));
}

/* Index 里的造型列表: 与卡片同一快照, 增删自动联动. */
export function renderIndexLooks() {
  var box = $("indexLooks");
  if (!box) { return; }
  box.innerHTML = "";
  if (looks === null || looks.length === 0) { return; }
  looks.forEach(function (look) {
    var btn = document.createElement("button");
    btn.type = "button";
    btn.textContent = look.name;
    btn.addEventListener("click", function () {
      document.getElementById("indexOverlay").hidden = true;
      if (onOpenQuickView) { onOpenQuickView(look); }
    });
    box.appendChild(btn);
  });
}

/* 场景图: 用当前快照的前两个造型图片, 不写死造型名/图片. */
export function renderScenes() {
  var box = $("sceneCards");
  if (!box) { return; }
  box.innerHTML = "";
  if (looks === null || looks.length === 0) { return; }
  var labels = ["inMotion", "portrait"];
  looks.slice(0, 2).forEach(function (look, i) {
    var card = document.createElement("article");
    card.className = "scene-card";
    card.innerHTML = '<img src="' + esc(look.image) + '" alt="' + t(labels[i]) + " — " + esc(look.name) + ' gown">' +
      "<h3>" + t(labels[i]) + "</h3>";
    box.appendChild(card);
  });
}

export function renderMaterials() {
  var grid = $("materialGrid");
  grid.innerHTML = "";
  if (materials === null) {
    grid.innerHTML = statusHtml(materialsError ? "error" : "loading");
    bindRetry(grid);
  } else if (materials.length === 0) {
    grid.innerHTML = '<p class="status-note">' + t("emptyMaterials") + "</p>";
  } else {
    materials.forEach(function (m) {
      var card = document.createElement("article");
      card.className = "material-card";
      /* 每种面料画自己的 m.image; 无图时只画文字, 不套静态占位图. */
      var html = m.image
        ? '<img src="' + esc(m.image) + '" alt="' + esc(m.name) + '">'
        : "";
      html += "<h3>" + esc(m.name) + "</h3><p>" + esc(m.description) + "</p>";
      card.innerHTML = html;
      grid.appendChild(card);
    });
  }
}

function renderRing(el, items, error, emptyKey) {
  if (!el) { return; }
  el.innerHTML = "";
  if (items === null) {
    if (error) {
      el.innerHTML = statusHtml("error");
      bindRetry(el);
    } else {
      el.innerHTML = '<p class="status-note">' + t("loading") + "</p>";
    }
  } else if (items.length === 0) {
    el.innerHTML = '<p class="status-note">' + t(emptyKey) + "</p>";
  } else {
    items.forEach(function (item) {
      var chip = document.createElement("div");
      chip.className = "chip";
      chip.innerHTML = "<i>" + esc((item.name || "").slice(0, 2)) + "</i>" + esc(item.name);
      el.appendChild(chip);
    });
  }
}

export function renderRings() {
  renderRing($("dyeRing"), dyes, dyesError, "emptyDyes");
  renderRing($("craftRing"), craft, craftError, "emptyCraft");
}

function renderAllViews() {
  renderLooks();
  renderMaterials();
  renderRings();
}

/* ---------- 刷新入口 ----------
   renderAll(snapshot): 用一次给定的快照重渲染全部视图 (管理后台发布后
   可直接调用, 如 OBVERSE.renderAll({looks: [...]})). 只渲染传入的键,
   未传入的键保持当前快照不变.
   refreshLooks(): 重新请求 /api/looks, 从该次返回重渲染全部造型派生视图.
   refreshAll(): 并行重请求 looks / materials / dyes / craft, 一次快照
   渲染全部, 计数 / 索引 / 搜索 / 场景同一次数据, 不出现新旧混用. */
export function renderAll(snapshot) {
  if (!snapshot || typeof snapshot !== "object") { return; }
  var looksChanged = false;
  if (Array.isArray(snapshot.looks)) { looks = snapshot.looks; looksError = false; looksChanged = true; }
  if (Array.isArray(snapshot.materials)) { materials = snapshot.materials; materialsError = false; }
  if (Array.isArray(snapshot.dyes)) { dyes = snapshot.dyes; dyesError = false; }
  if (Array.isArray(snapshot.craft)) { craft = snapshot.craft; craftError = false; }
  renderAllViews();
  if (looksChanged && onLooksChanged) { onLooksChanged(); }
}

export function refreshLooks() {
  return fetchLooks().then(function (data) {
    /* 非数组的返回当作加载失败, 不让旧快照被奇怪形状覆盖. */
    if (!Array.isArray(data)) {
      looks = null; looksError = true;
    } else {
      looks = data; looksError = false;
    }
    renderLooks();
    if (onLooksChanged) { onLooksChanged(); }
    return looks;
  }).catch(function () {
    looks = null; looksError = true;
    renderLooks();
    return null;
  });
}

export function refreshAll() {
  return Promise.all([
    fetchLooks().then(function (d) { return { ok: true, data: d }; },
      function () { return { ok: false }; }),
    fetchMaterials().then(function (d) { return { ok: true, data: d }; },
      function () { return { ok: false }; }),
    fetchDyes().then(function (d) { return { ok: true, data: d }; },
      function () { return { ok: false }; }),
    fetchCraft().then(function (d) { return { ok: true, data: d }; },
      function () { return { ok: false }; }),
  ]).then(function (res) {
    if (res[0].ok && Array.isArray(res[0].data)) { looks = res[0].data; looksError = false; }
    else { looks = null; looksError = true; }
    if (res[1].ok && Array.isArray(res[1].data)) { materials = res[1].data; materialsError = false; }
    else { materials = null; materialsError = true; }
    if (res[2].ok && Array.isArray(res[2].data)) { dyes = res[2].data; dyesError = false; }
    else { dyes = null; dyesError = true; }
    if (res[3].ok && Array.isArray(res[3].data)) { craft = res[3].data; craftError = false; }
    else { craft = null; craftError = true; }
    renderAllViews();
    if (onLooksChanged) { onLooksChanged(); }
  });
}

/* 初始化渲染: 先画加载状态, 再从后端拉最新数据重画 (无内置回落数据). */
export function initRender(openQuickViewFn, onLooksChangedFn) {
  onOpenQuickView = openQuickViewFn || null;
  onLooksChanged = onLooksChangedFn || null;
  renderAllViews();
  /* 语言切换后重画动态文案 (加载/失败/空状态与计数), 数据本身不动. */
  document.addEventListener("obverse:lang", renderAllViews);
  return refreshAll();
}
