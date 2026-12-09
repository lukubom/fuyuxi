/* fuyuxi/web/js/api.js
   后端请求客户端: 只负责 fetch /api/*, 不持有任何造型数据.
   造型、面料、染料、工艺、购物袋全部以数据库为准: 每次渲染都重新
   请求接口, 不缓存、不回落到写死的旧数据. 后端不可用时 fetchJson
   抛错, 由调用方显示明确的加载失败状态 (页面永不静默显示旧数据).
   后端信封: {code: 0, message: "ok", data: ...}. */

"use strict";

/* GET /api/*: 成功返回 data; HTTP 失败或 code 非 0 时抛错. */
export function fetchJson(path) {
  return fetch(path).then(function (r) {
    if (!r.ok) { throw new Error("HTTP " + r.status); }
    return r.json();
  }).then(function (body) {
    if (!body || body.code !== 0 || !("data" in body)) {
      throw new Error("Bad API response: " + path);
    }
    return body.data;
  });
}

export function fetchLooks() {
  return fetchJson("/api/looks");
}

export function fetchMaterials() {
  return fetchJson("/api/materials");
}

export function fetchDyes() {
  return fetchJson("/api/dyes");
}

export function fetchCraft() {
  return fetchJson("/api/craft");
}

/* GET /api/bag: 数据库中的购物袋内容. 失败返回 null (调用方保留本地草稿). */
export function fetchBag() {
  return fetchJson("/api/bag").catch(function () { return null; });
}

/* GET /api/contact: WhatsApp 号码与 Telegram 用户名 (均来自后端环境变量).
   未配置或后端不可用时回落为空字符串, 图标仍显示, 链接为占位 "#". */
export function fetchContact() {
  return fetchJson("/api/contact").catch(function () {
    return { whatsapp_number: "", telegram_username: "" };
  });
}

/* POST /api/bag: 加入购物袋. 成功返回后端最新的购物袋列表,
   失败抛 Error(后端 message, 如 "Invalid size: XXL."), 调用方展示
   错误并不改本地草稿. */
export function postBag(item) {
  return fetch("/api/bag", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(item),
  }).then(function (r) {
    return r.text().then(function (text) {
      var body = null;
      try { body = text ? JSON.parse(text) : null; } catch (e) { body = null; }
      if (!r.ok) { throw new Error((body && body.message) || ("HTTP " + r.status)); }
      if (!body || body.code !== 0 || !Array.isArray(body.data)) {
        throw new Error((body && body.message) || "Bad API response: /api/bag");
      }
      return body.data;
    });
  });
}

/* DELETE /api/bag/<id>: 删除购物袋里的一行, 返回更新后的购物袋列表.
   后端未提供该接口时 (404/405) 抛错, 调用方展示错误并不改本地草稿. */
export function deleteBagItem(itemId) {
  return fetch("/api/bag/" + encodeURIComponent(itemId), {
    method: "DELETE",
  }).then(function (r) {
    return r.text().then(function (text) {
      var body = null;
      try { body = text ? JSON.parse(text) : null; } catch (e) { body = null; }
      if (!r.ok) { throw new Error((body && body.message) || ("HTTP " + r.status)); }
      if (!body || body.code !== 0 || !Array.isArray(body.data)) {
        throw new Error((body && body.message) || "Bad API response: /api/bag");
      }
      return body.data;
    });
  });
}

/* DELETE /api/bag: 清空购物袋, 返回 [].
   后端未提供该接口时 (404/405) 抛错, 调用方展示错误并不改本地草稿. */
export function clearBagApi() {
  return fetch("/api/bag", {
    method: "DELETE",
  }).then(function (r) {
    return r.text().then(function (text) {
      var body = null;
      try { body = text ? JSON.parse(text) : null; } catch (e) { body = null; }
      if (!r.ok) { throw new Error((body && body.message) || ("HTTP " + r.status)); }
      if (!body || body.code !== 0 || !Array.isArray(body.data)) {
        throw new Error((body && body.message) || "Bad API response: /api/bag");
      }
      return body.data;
    });
  });
}
