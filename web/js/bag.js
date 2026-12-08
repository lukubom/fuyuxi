/* fuyuxi/web/js/bag.js
   快速查看 + 购物袋: 只管选中造型、加袋与本地购物袋状态.
   购物袋存 localStorage, 同步后端失败也不影响本地购物袋. */

"use strict";

import { $ } from "./dom.js";
import { postBag } from "./api.js";
import { closeOverlay, openOverlay } from "./search.js";

var BAG_KEY = "obverse-bag";

var bag = JSON.parse(localStorage.getItem(BAG_KEY) || "[]");
var qvLook = null, qvColourway = 0, qvSize = "M";

export function getBag() {
  return bag;
}

export function openQuickView(look) {
  qvLook = look; qvColourway = 0; qvSize = "M";
  $("qvImage").src = look.image;
  $("qvName").textContent = look.name;
  $("qvDesc").textContent = look.description;
  $("qvPrice").textContent = "$" + look.price_usd + " · " + look.season;
  var sw = $("qvSwatches"); sw.innerHTML = "";
  look.colourways.forEach(function (cw, idx) {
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
  look.sizes.forEach(function (size) {
    var btn = document.createElement("button");
    btn.type = "button"; btn.textContent = size;
    if (size === "M") { btn.classList.add("active"); }
    btn.addEventListener("click", function () {
      qvSize = size;
      sizes.querySelectorAll("button").forEach(function (x) { x.classList.remove("active"); });
      btn.classList.add("active");
    });
    sizes.appendChild(btn);
  });
  openOverlay("quickView");
}

export function saveBag() {
  localStorage.setItem(BAG_KEY, JSON.stringify(bag));
  var count = bag.reduce(function (sum, item) { return sum + item.qty; }, 0);
  $("bagCount").textContent = String(count);
  var total = bag.reduce(function (sum, item) { return sum + item.qty * item.price_usd; }, 0);
  $("bagItems").innerHTML = bag.length ? "" : "<p>Bag is empty.</p>";
  bag.forEach(function (item) {
    var row = document.createElement("div");
    row.textContent = item.look_id + " · " + item.colourway + " · " + item.size + " × " + item.qty + " — $" + (item.qty * item.price_usd);
    $("bagItems").appendChild(row);
  });
  $("bagTotal").textContent = bag.length ? ("Total: $" + total + " USD") : "";
}

export function bindBag() {
  $("qvAddBtn").addEventListener("click", function () {
    if (!qvLook) { return; }
    var cw = qvLook.colourways[qvColourway].name;
    var found = bag.find(function (i) { return i.look_id === qvLook.id && i.colourway === cw && i.size === qvSize; });
    if (found) { found.qty += 1; } else {
      bag.push({ look_id: qvLook.id, colourway: cw, size: qvSize, qty: 1, price_usd: qvLook.price_usd });
    }
    // 同步后端 (失败也不影响本地购物袋)
    postBag({ look_id: qvLook.id, colourway: cw, size: qvSize, qty: 1 });
    saveBag();
    closeOverlay("quickView");
    openOverlay("bagOverlay");
  });
}
