/* fuyuxi/web/js/bag.js
   快速查看 + 购物袋: 只管选中造型、加袋与购物袋展示.
   数据一致性: 本地 localStorage 只存购物袋草稿的身份信息
   (look_id / colourway / size / qty), 不存名称、价格、图片等展示信息;
   展示信息每次都从当前 /api/looks 快照取 (造型改价/改名/下架后,
   购物袋立即跟着变, 不用本地旧快照). 购物袋内容以数据库为准:
   打开时 GET /api/bag 同步, 加入后用 POST 返回的最新列表更新.
   后端不可用时只用本地草稿身份 + 当前造型快照渲染, 绝不伪造价格. */

"use strict";

import { $ } from "./dom.js";
import { I18N, getLang } from "./i18n.js";
import { fetchBag, postBag } from "./api.js";
import { getLooks } from "./render.js";
import { closeOverlay, openOverlay } from "./search.js";

var BAG_KEY = "obverse-bag";

/* 草稿只含身份 + 数量, 无价格/名称/图片快照. */
var bag = JSON.parse(localStorage.getItem(BAG_KEY) || "[]");
var qvLook = null, qvColourway = 0, qvSize = "M";

function t(key) {
  var dict = I18N[getLang()] || I18N.en;
  return dict[key] || I18N.en[key] || key;
}

function readDraft() {
  try {
    var raw = JSON.parse(localStorage.getItem(BAG_KEY) || "[]");
    return Array.isArray(raw) ? raw : [];
  } catch (e) { return []; }
}

function setBag(items) {
  bag = (items || []).map(function (item) {
    return { look_id: item.look_id, colourway: item.colourway,
      size: item.size, qty: Number(item.qty) || 1 };
  });
  localStorage.setItem(BAG_KEY, JSON.stringify(bag));
}

export function getBag() {
  return bag;
}

export function openQuickView(look) {
  qvLook = look; qvColourway = 0;
  qvSize = (look.sizes && look.sizes.indexOf("M") !== -1) ? "M"
    : (look.sizes && look.sizes[0]) || "";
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
  openOverlay("quickView");
}

/* 购物袋展示: 名称与单价一律从当前造型快照取; 造型已下架 (快照中无此
   id) 的行标为已下架, 不计入总价. 数量与总价都从当前列表实时算. */
export function saveBag() {
  localStorage.setItem(BAG_KEY, JSON.stringify(bag));
  var count = bag.reduce(function (sum, item) { return sum + item.qty; }, 0);
  $("bagCount").textContent = String(count);
  var looksById = {};
  getLooks().forEach(function (l) { looksById[l.id] = l; });
  var total = 0;
  $("bagItems").innerHTML = bag.length ? "" : "<p>" + t("bagEmpty") + "</p>";
  bag.forEach(function (item) {
    var row = document.createElement("div");
    var look = looksById[item.look_id];
    if (!look) {
      row.className = "bag-row unavailable";
      row.textContent = item.look_id + " · " + item.colourway + " · " + item.size +
        " × " + item.qty + " — " + t("bagUnavailable");
    } else {
      total += item.qty * look.price_usd;
      row.textContent = look.name + " · " + item.colourway + " · " + item.size +
        " × " + item.qty + " — $" + (item.qty * look.price_usd);
    }
    $("bagItems").appendChild(row);
  });
  $("bagTotal").textContent = bag.length ? ("Total: $" + total + " USD") : "";
}

/* 从数据库同步购物袋 (GET /api/bag): 成功用库里列表替换本地草稿身份;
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
    var cw = (qvLook.colourways[qvColourway] || {}).name || "";
    /* 先同步后端: POST 成功用返回的最新库列表更新, 失败只改本地草稿. */
    postBag({ look_id: qvLook.id, colourway: cw, size: qvSize, qty: 1 }).then(function (list) {
      if (Array.isArray(list)) { setBag(list); }
      else {
        var draft = readDraft();
        var found = draft.find(function (i) { return i.look_id === qvLook.id && i.colourway === cw && i.size === qvSize; });
        if (found) { found.qty += 1; } else {
          draft.push({ look_id: qvLook.id, colourway: cw, size: qvSize, qty: 1 });
        }
        setBag(draft);
      }
      saveBag();
    });
    saveBag();
    closeOverlay("quickView");
    openOverlay("bagOverlay");
  });
  /* 语言切换后重画购物袋文案 (价格仍从当前造型快照取). */
  document.addEventListener("obverse:lang", saveBag);
}
