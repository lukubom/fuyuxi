/* fuyuxi/web/js/bag.js
   快速查看 + 购物袋: 只管选中造型、加袋与购物袋展示.
   数据一致性: 本地 localStorage 只存购物袋草稿的身份信息
   (look_id / colourway / size / qty) 与数据库行价 price_usd,
   不存名称、图片等展示信息; 展示名称每次都从当前 /api/looks
   快照取, 单价以数据库行价为准 (造型改价后, 已在袋里的行不
   跟着变价; 只有行价缺失时才回落到当前造型快照).
   购物袋内容以数据库为准: 打开时 GET /api/bag 同步, 加入/
   删除/清空后用接口返回的最新列表更新. 加入失败时展示后端
   错误, 不改本地草稿. */

"use strict";

import { $ } from "./dom.js";
import { I18N, getLang } from "./i18n.js";
import { clearBagApi, deleteBagItem, fetchBag, postBag } from "./api.js";
import { getLooks } from "./render.js";
import { closeOverlay, openOverlay } from "./search.js";

var BAG_KEY = "obverse-bag";

/* 草稿只含身份 + 数量 + 数据库行价, 无名称/图片快照. */
var bag = readDraft();
var qvLook = null, qvColourway = 0, qvSize = "M";

function t(key) {
  var dict = I18N[getLang()] || I18N.en;
  return dict[key] || I18N.en[key] || key;
}

/* localStorage 在隐私模式等环境下 getItem 本身就可能抛错. */
function readDraft() {
  try {
    var raw = JSON.parse(localStorage.getItem(BAG_KEY) || "[]");
    return Array.isArray(raw) ? raw : [];
  } catch (e) { return []; }
}

function writeDraft() {
  try { localStorage.setItem(BAG_KEY, JSON.stringify(bag)); } catch (e) { /* 忽略写入失败 */ }
}

function setBag(items) {
  bag = (items || []).map(function (item) {
    var price = Number(item.price_usd);
    return { id: (item.id === undefined || item.id === null) ? null : item.id,
      look_id: item.look_id, colourway: item.colourway,
      size: item.size, qty: Number(item.qty) || 1,
      price_usd: isFinite(price) ? price : null };
  });
  writeDraft();
}

export function getBag() {
  return bag;
}

function showBagNotice(message) {
  var el = $("bagNotice");
  if (!el) { return; }
  el.textContent = message;
  el.hidden = false;
}

function hideBagNotice() {
  var el = $("bagNotice");
  if (el) { el.hidden = true; }
}

function showQvNotice(message) {
  var el = $("qvNotice");
  if (!el) { return; }
  el.textContent = message;
  el.hidden = false;
}

function hideQvNotice() {
  var el = $("qvNotice");
  if (el) { el.hidden = true; }
}

export function openQuickView(look) {
  qvLook = look; qvColourway = 0;
  qvSize = (look.sizes && look.sizes.indexOf("M") !== -1) ? "M"
    : (look.sizes && look.sizes[0]) || "";
  hideQvNotice();
  $("qvImage").src = look.image;
  $("qvName").textContent = look.name;
  $("qvDesc").textContent = look.description;
  $("qvPrice").textContent = "$" + look.price_usd + " · " + look.season;
  var sw = $("qvSwatches"); sw.innerHTML = "";
  (look.colourways || []).forEach(function (cw, idx) {
    var btn = document.createElement("button");
    btn.type = "button"; btn.textContent = cw.name;
    if (idx === 0) { btn.classList.add("active"); }
    btn.addEventListener("click", function () {
      qvColourway = idx;
      sw.querySelectorAll("button").forEach(function (x) { x.classList.remove("active"); });
      btn.classList.add("active");
      $("qvImage").src = cw.image;
    });
    sw.appendChild(btn);
  });
  var sizes = $("qvSizes"); sizes.innerHTML = "";
  (look.sizes || []).forEach(function (size) {
    var btn = document.createElement("button");
    btn.type = "button"; btn.textContent = size;
    if (size === qvSize) { btn.classList.add("active"); }
    btn.addEventListener("click", function () {
      qvSize = size;
      sizes.querySelectorAll("button").forEach(function (x) { x.classList.remove("active"); });
      btn.classList.add("active");
    });
    sizes.appendChild(btn);
  });
  /* 没有可选配色或尺码时无法提交合法的加袋请求: 禁用加入按钮,
     避免后端 400 后再静默写本地草稿. */
  var canAdd = (look.colourways && look.colourways.length > 0) &&
    (look.sizes && look.sizes.length > 0);
  $("qvAddBtn").disabled = !canAdd;
  openOverlay("quickView");
}

/* 购物袋展示: 名称从当前造型快照取, 单价以数据库行价为准
   (缺失时才回落到快照); 造型已下架 (快照中无此 id) 的行标为
   已下架, 不计入数量与总价. 数量与总价都从当前列表实时算. */
export function saveBag() {
  writeDraft();
  var looksById = {};
  getLooks().forEach(function (l) { looksById[l.id] = l; });
  var count = 0, total = 0;
  var box = $("bagItems");
  box.innerHTML = bag.length ? "" : "<p>" + t("bagEmpty") + "</p>";
  bag.forEach(function (item) {
    var look = looksById[item.look_id];
    var row = document.createElement("div");
    var label = document.createElement("span");
    if (!look) {
      row.className = "bag-row unavailable";
      label.textContent = item.look_id + " · " + item.colourway + " · " + item.size +
        " × " + item.qty + " — " + t("bagUnavailable");
    } else {
      /* 行价优先用数据库的 price_usd, 只有缺失时用当前快照价. */
      var unit = (item.price_usd !== null && item.price_usd !== undefined)
        ? item.price_usd : look.price_usd;
      count += item.qty;
      total += item.qty * unit;
      row.className = "bag-row";
      label.textContent = look.name + " · " + item.colourway + " · " + item.size +
        " × " + item.qty + " — $" + (item.qty * unit);
    }
    row.appendChild(label);
    /* 有数据库行 id 才能调 DELETE /api/bag/<id>; 旧草稿无 id 时
       不画删除按钮 (清袋仍可用, 下次同步后行会有 id). */
    if (item.id !== null && item.id !== undefined) {
      var removeBtn = document.createElement("button");
      removeBtn.type = "button";
      removeBtn.className = "bag-remove";
      removeBtn.textContent = t("remove");
      removeBtn.addEventListener("click", function () {
        removeBtn.disabled = true;
        deleteBagItem(item.id).then(function (list) {
          setBag(list);
          saveBag();
        }).catch(function (err) {
          removeBtn.disabled = false;
          showBagNotice(err && err.message ? err.message : t("addToBagFailed"));
        });
      });
      row.appendChild(removeBtn);
    }
    box.appendChild(row);
  });
  $("bagCount").textContent = String(count);
  $("bagTotal").textContent = bag.length ? t("bagTotal").replace("{total}", String(total)) : "";
}

/* 从数据库同步购物袋 (GET /api/bag): 成功用库里列表替换本地草稿;
   失败保留本地草稿, 展示仍按当前造型快照渲染. */
export function refreshBag() {
  saveBag();
  return fetchBag().then(function (data) {
    if (Array.isArray(data)) { setBag(data); }
    saveBag();
  }).catch(function () { saveBag(); });
}

export function bindBag() {
  $("qvAddBtn").addEventListener("click", function () {
    if (!qvLook) { return; }
    var btn = $("qvAddBtn");
    if (btn.disabled) { return; }
    var cw = ((qvLook.colourways || [])[qvColourway] || {}).name || "";
    /* 先同步后端: POST 成功用返回的最新库列表更新并进袋;
       失败展示后端错误, 不改本地草稿, 停在快速查看里. */
    btn.disabled = true;
    hideQvNotice();
    postBag({ look_id: qvLook.id, colourway: cw, size: qvSize, qty: 1 }).then(function (list) {
      btn.disabled = false;
      setBag(list);
      saveBag();
      closeOverlay("quickView");
      openOverlay("bagOverlay");
    }).catch(function (err) {
      /* 恢复成 openQuickView 定下的可用状态 (无配色/尺码时保持禁用). */
      btn.disabled = !((qvLook.colourways && qvLook.colourways.length > 0) &&
        (qvLook.sizes && qvLook.sizes.length > 0));
      showQvNotice(err && err.message ? err.message : t("addToBagFailed"));
    });
  });
  $("bagClearBtn").addEventListener("click", function () {
    if (!bag.length) { return; }
    if (!confirm(t("clearBagConfirm"))) { return; }
    clearBagApi().then(function (list) {
      setBag(list);
      saveBag();
    }).catch(function (err) {
      showBagNotice(err && err.message ? err.message : t("addToBagFailed"));
    });
  });
  /* 语言切换后重画购物袋文案 (行价仍以数据库行价为准). */
  document.addEventListener("obverse:lang", saveBag);
}
