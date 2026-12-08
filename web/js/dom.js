/* fuyuxi/web/js/dom.js
   最小 DOM 工具: 只做元素查找, 不含任何业务逻辑. */

"use strict";

export function $(id) {
  return document.getElementById(id);
}

export function $all(selector) {
  return document.querySelectorAll(selector);
}
