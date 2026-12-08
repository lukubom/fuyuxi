/* fuyuxi/web/js/i18n.js
   语言切换: 只管 en / zh / de 文案与 localStorage 记忆.
   不碰影片、购物袋与浮层. */

"use strict";

import { $, $all } from "./dom.js";

var LANG_KEY = "obverse-lang";
var DEFAULT_LANG = "en";

/* 界面文案 en / zh / de */
export var I18N = {
  en: { brand: "OBVERSE", search: "Search", index: "Index", bag: "Bag",
    playFilm: "▶ Play the film", madeByHand: "Made by Hand",
    madeByHandSub: "Fish-roe shibori stitched by hand, dyed in indigo, dried in open air.",
    handmadeToOrder: "Handmade to Order · One of One",
    stitchedByHand: "Stitched by hand. Dyed in indigo. Cut to you.",
    theLooks: "The Looks", looksSub: "One of one, handmade to order.",
    looksCount: "{n} looks",
    loading: "Loading…", loadError: "Couldn't load the latest data. Check your connection and try again.",
    retry: "Retry", emptyLooks: "No looks yet.", emptyMaterials: "No materials yet.",
    emptyDyes: "No dyes listed yet.", emptyCraft: "No craft steps listed yet.",
    bagEmpty: "Bag is empty.", bagUnavailable: "no longer available",
    noResults: "No results.", indexLooks: "Looks",
    materials: "Materials", scenes: "Scenes", aboutUs: "About Us",
    aboutText: "OBVERSE is a lookbook for intangible-heritage couture: fish-roe shibori and stitch shibori, stitched by hand from a design draft, dyed in indigo, dried in open air. Each gown is one of one.",
    inMotion: "In Motion", portrait: "Portrait", addToBag: "Add to Bag",
    footerNote: "Handmade to order. One of one.",
    whatsapp: "WhatsApp", telegram: "Telegram", comingSoon: "Coming soon" },
  zh: { brand: "OBVERSE", search: "搜索", index: "索引", bag: "购物袋",
    playFilm: "▶ 播放影片", madeByHand: "手工制作",
    madeByHandSub: "鱼子缬手工缝制, 靛蓝浸染, 露天晾干。",
    handmadeToOrder: "手工定制 · 独一无二",
    stitchedByHand: "手工缝制, 靛蓝浸染, 量身而裁。",
    theLooks: "造型", looksSub: "每一件都是独一无二的手工定制。",
    looksCount: "{n} 个造型",
    loading: "加载中…", loadError: "无法加载最新数据，请检查网络后重试。",
    retry: "重试", emptyLooks: "暂无造型。", emptyMaterials: "暂无面料。",
    emptyDyes: "暂无染料。", emptyCraft: "暂无工艺步骤。",
    bagEmpty: "购物袋是空的。", bagUnavailable: "已下架",
    noResults: "没有找到相关结果。", indexLooks: "造型",
    materials: "面料", scenes: "场景", aboutUs: "关于我们",
    aboutText: "OBVERSE 是非遗高级定制图鉴: 鱼子缬与缝绞, 按设计图手工缝制, 靛蓝浸染, 露天晾干, 每件仅此一件。",
    inMotion: "动态", portrait: "肖像", addToBag: "加入购物袋",
    footerNote: "手工定制, 独一无二。",
    whatsapp: "WhatsApp", telegram: "Telegram", comingSoon: "即将开通" },
  de: { brand: "OBVERSE", search: "Suche", index: "Index", bag: "Tasche",
    playFilm: "▶ Film abspielen", madeByHand: "Handgemacht",
    madeByHandSub: "Fischrogen-Shibori von Hand genäht, in Indigo gefärbt, an der Luft getrocknet.",
    handmadeToOrder: "Handgefertigt · Einzelstück",
    stitchedByHand: "Von Hand genäht. In Indigo gefärbt. Für dich geschnitten.",
    theLooks: "Die Looks", looksSub: "Jedes ein handgefertigtes Einzelstück.",
    looksCount: "{n} Looks",
    loading: "Wird geladen…", loadError: "Die neuesten Daten konnten nicht geladen werden. Bitte Verbindung prüfen und erneut versuchen.",
    retry: "Erneut versuchen", emptyLooks: "Noch keine Looks.", emptyMaterials: "Noch keine Materialien.",
    emptyDyes: "Noch keine Färbemittel.", emptyCraft: "Noch keine Arbeitsschritte.",
    bagEmpty: "Die Tasche ist leer.", bagUnavailable: "nicht mehr verfügbar",
    noResults: "Keine Ergebnisse.", indexLooks: "Looks",
    materials: "Materialien", scenes: "Szenen", aboutUs: "Über uns",
    aboutText: "OBVERSE ist ein Lookbook für Couture des immateriellen Kulturerbes: Fischrogen-Shibori und Näh-Shibori, von Hand nach Entwurf genäht, in Indigo gefärbt, an der Luft getrocknet. Jedes Kleid ein Einzelstück.",
    inMotion: "In Bewegung", portrait: "Porträt", addToBag: "In die Tasche",
    footerNote: "Handgefertigt, Einzelstück.",
    whatsapp: "WhatsApp", telegram: "Telegram", comingSoon: "Bald verfügbar" },
};

var currentLang = localStorage.getItem(LANG_KEY) || DEFAULT_LANG;

export function getLang() {
  return currentLang;
}

export function applyLang(lang) {
  currentLang = I18N[lang] ? lang : DEFAULT_LANG;
  localStorage.setItem(LANG_KEY, currentLang);
  document.documentElement.lang = currentLang;
  $("langBtn").textContent = currentLang.toUpperCase() + " ▾";
  var dict = I18N[currentLang];
  $all("[data-i18n]").forEach(function (el) {
    var key = el.dataset.i18n;
    if (dict[key]) { el.textContent = dict[key]; }
  });
  /* 通知联系图标等 JS 维护的文案刷新 (如未开通提示的当前语言标题). */
  document.dispatchEvent(new CustomEvent("obverse:lang", { detail: { lang: currentLang } }));
}

export function bindLang() {
  $("langBtn").addEventListener("click", function () {
    var menu = $("langMenu");
    menu.hidden = !menu.hidden;
    $("langBtn").setAttribute("aria-expanded", String(!menu.hidden));
  });
  $all("#langMenu button").forEach(function (b) {
    b.addEventListener("click", function () {
      applyLang(b.dataset.lang);
      $("langMenu").hidden = true;
    });
  });
}
