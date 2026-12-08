/* OBVERSE 前端逻辑 (fuyuxi/web/js/app.js)
   职责: 6 步影片导航、语言切换、购物袋、搜索/Index/快速查看浮层.
   数据优先请求后端 /api/*, 失败时回落到内置数据, 页面永不白屏.
   媒体引用全部为相对路径 assets/xxx. */

"use strict";

/* ---------- 命名常量 (无魔法数字) ---------- */
var STEP_DURATIONS = [3, 4, 3, 3, 4, 3]; // 每步秒数, 共 20 秒
var TOTAL_DURATION = 20;
var LANG_KEY = "obverse-lang";
var BAG_KEY = "obverse-bag";
var DEFAULT_LANG = "en";
var STEP_TITLES = [
  "Select the silk", "Stitch", "Tie the fish-roe",
  "Dye in indigo", "Cut the thread", "The gown",
];
var STEP_DESCS = [
  "White mulberry silk satin, laid flat on bluestone.",
  "Needle and thread: hand stitching along the design draft.",
  "Hook-made fish-roe points, stone wrapped in cotton thread.",
  "The cloth lies flat in the copper pot, oxidising into indigo.",
  "Scissors cut the thread; the pattern is revealed.",
  "The finished tie-dye gown, card No. 027.",
];

/* 内置回落数据 (后端不可用时使用, 与 backend/data.py 一致) */
var FALLBACK_LOOKS = [
  { id: "xiangyunsha", name: "Xiangyunsha", material: "Xiangyunsha",
    description: "Gambiered Guangdong silk, hand-stitched fish-roe shibori.",
    price_usd: 1280, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-xiangyunsha.webp",
    colourways: [{ name: "Classic", image: "assets/look-xiangyunsha.webp" },
                 { name: "River Indigo", image: "assets/look-xiangyunsha-river-indigo.webp" }] },
  { id: "atlas-silk", name: "Atlas Silk", material: "Atlas Silk",
    description: "Ikat-woven atlas silk with feather and crescent motifs.",
    price_usd: 980, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-atlas-silk.webp",
    colourways: [{ name: "Classic", image: "assets/look-atlas-silk.webp" },
                 { name: "Emerald Ikat", image: "assets/look-atlas-emerald-ikat.webp" }] },
  { id: "song-brocade", name: "Song Brocade", material: "Song Brocade",
    description: "Song-style brocade with peony pattern, tailored gown.",
    price_usd: 1180, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-song-brocade.webp",
    colourways: [{ name: "Classic", image: "assets/look-song-brocade.webp" },
                 { name: "Antique Gold", image: "assets/look-song-antique-gold.webp" }] },
  { id: "hualuo", name: "Hualuo", material: "Hualuo",
    description: "Openwork hualuo gauze with floral embroidery and tulle.",
    price_usd: 1080, sizes: ["S", "M", "L", "XL"], season: "SS27",
    image: "assets/look-hualuo.webp",
    colourways: [{ name: "Classic", image: "assets/look-hualuo.webp" },
                 { name: "Champagne Gold", image: "assets/look-hualuo-champagne-gold.webp" }] },
];
var FALLBACK_MATERIALS = [
  { id: "xiangyunsha", name: "Xiangyunsha", description: "Gambiered silk, dyed with yam and river mud, soft sheen." },
  { id: "atlas-silk", name: "Atlas Silk", description: "Ikat-woven silk with fine geometric motifs." },
  { id: "song-brocade", name: "Song Brocade", description: "Dense jacquard brocade in the Song dynasty manner." },
  { id: "hualuo", name: "Hualuo", description: "Light openwork gauze, breathable and sheer." },
];
var DYES = ["Indigo", "Madder", "Gardenia", "Sappanwood", "Gallnut", "Persimmon", "Walnut"];
var CRAFT = ["Stitch", "Tie", "Dye", "Dry", "Cut", "Gown"];

/* 界面文案 en / zh / de */
var I18N = {
  en: { brand: "OBVERSE", search: "Search", index: "Index", bag: "Bag",
    playFilm: "▶ Play the film", madeByHand: "Made by Hand",
    madeByHandSub: "Fish-roe shibori stitched by hand, dyed in indigo, dried in open air.",
    handmadeToOrder: "Handmade to Order · One of One",
    stitchedByHand: "Stitched by hand. Dyed in indigo. Cut to you.",
    theLooks: "The Looks", looksSub: "Four gowns. One of one, handmade to order.",
    materials: "Materials", scenes: "Scenes", aboutUs: "About Us",
    aboutText: "OBVERSE is a lookbook for intangible-heritage couture: fish-roe shibori and stitch shibori, stitched by hand from a design draft, dyed in indigo, dried in open air. Each gown is one of one.",
    inMotion: "In Motion", portrait: "Portrait", addToBag: "Add to Bag",
    footerNote: "Handmade to order. One of one." },
  zh: { brand: "OBVERSE", search: "搜索", index: "索引", bag: "购物袋",
    playFilm: "▶ 播放影片", madeByHand: "手工制作",
    madeByHandSub: "鱼子缬手工缝制, 靛蓝浸染, 露天晾干。",
    handmadeToOrder: "手工定制 · 独一无二",
    stitchedByHand: "手工缝制, 靛蓝浸染, 量身而裁。",
    theLooks: "造型", looksSub: "四款长裙, 每一件都是独一无二的手工定制。",
    materials: "面料", scenes: "场景", aboutUs: "关于我们",
    aboutText: "OBVERSE 是非遗高级定制图鉴: 鱼子缬与缝绞, 按设计图手工缝制, 靛蓝浸染, 露天晾干, 每件仅此一件。",
    inMotion: "动态", portrait: "肖像", addToBag: "加入购物袋",
    footerNote: "手工定制, 独一无二。" },
  de: { brand: "OBVERSE", search: "Suche", index: "Index", bag: "Tasche",
    playFilm: "▶ Film abspielen", madeByHand: "Handgemacht",
    madeByHandSub: "Fischrogen-Shibori von Hand genäht, in Indigo gefärbt, an der Luft getrocknet.",
    handmadeToOrder: "Handgefertigt · Einzelstück",
    stitchedByHand: "Von Hand genäht. In Indigo gefärbt. Für dich geschnitten.",
    theLooks: "Die Looks", looksSub: "Vier Kleider. Jedes ein handgefertigtes Einzelstück.",
    materials: "Materialien", scenes: "Szenen", aboutUs: "Über uns",
    aboutText: "OBVERSE ist ein Lookbook für Couture des immateriellen Kulturerbes: Fischrogen-Shibori und Näh-Shibori, von Hand nach Entwurf genäht, in Indigo gefärbt, an der Luft getrocknet. Jedes Kleid ein Einzelstück.",
    inMotion: "In Bewegung", portrait: "Porträt", addToBag: "In die Tasche",
    footerNote: "Handgefertigt, Einzelstück." },
};

/* ---------- 状态 ---------- */
var currentStep = 1;
var currentLang = localStorage.getItem(LANG_KEY) || DEFAULT_LANG;
var looks = FALLBACK_LOOKS;
var materials = FALLBACK_MATERIALS;
var bag = JSON.parse(localStorage.getItem(BAG_KEY) || "[]");
var qvLook = null, qvColourway = 0, qvSize = "M";

function $(id) { return document.getElementById(id); }

/* ---------- 后端请求 (失败回落内置数据) ---------- */
function fetchJson(path, fallback) {
  return fetch(path).then(function (r) {
    if (!r.ok) { throw new Error("HTTP " + r.status); }
    return r.json();
  }).then(function (body) {
    return (body && body.code === 0) ? body.data : fallback;
  }).catch(function () { return fallback; });
}

/* ---------- 6 步影片 ---------- */
function stepStartSeconds(step) {
  var total = 0;
  for (var i = 0; i < step - 1; i++) { total += STEP_DURATIONS[i]; }
  return total;
}

function goToStep(step, fast) {
  if (step < 1) { step = 1; }
  if (step > 6) { step = 6; }
  var seg1 = $("filmSeg1"), seg2 = $("filmSeg2");
  var prev = currentStep;
  currentStep = step;
  // 回到 01: 0.8 秒快速返回; 其余步骤按 1x 实际时长播放.
  var from = stepStartSeconds(prev), to = stepStartSeconds(step);
  var target = (step <= 3) ? seg1 : seg2;
  var other = (step <= 3) ? seg2 : seg1;
  other.pause(); other.hidden = true;
  target.hidden = false;
  target.currentTime = Math.min(to - (step <= 3 ? 0 : STEP_DURATIONS[0] + STEP_DURATIONS[1] + STEP_DURATIONS[2]), target.duration || 99);
  if (fast && step === 1) {
    target.currentTime = 0;
  }
  target.play().catch(function () {});
  $("stepNum").textContent = ("0" + step).slice(-2);
  $("stepTitle").textContent = STEP_TITLES[step - 1];
  $("stepDesc").textContent = STEP_DESCS[step - 1];
  $("filmProgress").style.width = ((to + STEP_DURATIONS[step - 1]) / TOTAL_DURATION * 100) + "%";
  document.querySelectorAll(".step-pills button").forEach(function (b) {
    b.classList.toggle("active", Number(b.dataset.step) === step);
  });
  // 顶栏: 只有第 1 步 + 顶部时全屏隐藏.
  document.body.classList.toggle("home-fs", step === 1 && window.scrollY <= 2);
  void from;
}

/* 一次滚轮/滑动/按键 = 一步; 第 6 步后再滑进入 Made by Hand */
var wheelLock = false;
function onStepForward() {
  if (currentStep < 6) { goToStep(currentStep + 1, false); }
  else { $("madeByHand").scrollIntoView({ behavior: "smooth" }); }
}
function onStepBack() {
  if (currentStep > 1) { goToStep(currentStep - 1, currentStep - 1 === 1); }
}

function bindFilm() {
  document.querySelectorAll(".step-pills button").forEach(function (b) {
    b.addEventListener("click", function () {
      var s = Number(b.dataset.step);
      goToStep(s, s === 1);
    });
  });
  $("playFilmBtn").addEventListener("click", function () {
    goToStep(1, true);
    var tick = function () {
      if (currentStep >= 6) { return; }
      setTimeout(function () { goToStep(currentStep + 1, false); tick(); }, STEP_DURATIONS[currentStep] * 1000);
    };
    setTimeout(tick, STEP_DURATIONS[0] * 1000);
  });
  window.addEventListener("keydown", function (e) {
    if (e.key === "ArrowDown" || e.key === "ArrowRight") { onStepForward(); }
    if (e.key === "ArrowUp" || e.key === "ArrowLeft") { onStepBack(); }
  });
  window.addEventListener("wheel", function (e) {
    if (window.scrollY > 10) { return; } // 已离开影片区, 交给正常滚动
    if (wheelLock) { return; }
    wheelLock = true;
    setTimeout(function () { wheelLock = false; }, 600);
    if (e.deltaY > 0) { onStepForward(); } else { onStepBack(); }
  }, { passive: true });
  var touchY = null;
  window.addEventListener("touchstart", function (e) { touchY = e.touches[0].clientY; }, { passive: true });
  window.addEventListener("touchend", function (e) {
    if (touchY === null || window.scrollY > 10) { return; }
    var dy = touchY - e.changedTouches[0].clientY;
    if (Math.abs(dy) < 40) { return; }
    if (dy > 0) { onStepForward(); } else { onStepBack(); }
    touchY = null;
  }, { passive: true });
  window.addEventListener("scroll", function () {
    document.body.classList.toggle("home-fs", currentStep === 1 && window.scrollY <= 2);
  }, { passive: true });
  var handFilm = $("handFilm");
  var observer = new IntersectionObserver(function (entries) {
    entries.forEach(function (entry) {
      if (entry.isIntersecting) { handFilm.play().catch(function () {}); }
      else { handFilm.pause(); }
    });
  });
  observer.observe(handFilm);
}

/* ---------- 语言切换 ---------- */
function applyLang(lang) {
  currentLang = I18N[lang] ? lang : DEFAULT_LANG;
  localStorage.setItem(LANG_KEY, currentLang);
  document.documentElement.lang = currentLang;
  $("langBtn").textContent = currentLang.toUpperCase() + " ▾";
  var dict = I18N[currentLang];
  document.querySelectorAll("[data-i18n]").forEach(function (el) {
    var key = el.dataset.i18n;
    if (dict[key]) { el.textContent = dict[key]; }
  });
}
function bindLang() {
  $("langBtn").addEventListener("click", function () {
    var menu = $("langMenu");
    menu.hidden = !menu.hidden;
    $("langBtn").setAttribute("aria-expanded", String(!menu.hidden));
  });
  document.querySelectorAll("#langMenu button").forEach(function (b) {
    b.addEventListener("click", function () {
      applyLang(b.dataset.lang);
      $("langMenu").hidden = true;
    });
  });
}

/* ---------- 造型 / 面料渲染 ---------- */
function renderLooks() {
  $("lookGrid").innerHTML = "";
  looks.forEach(function (look) {
    var card = document.createElement("article");
    card.className = "look-card";
    card.innerHTML =
      '<img src="' + look.image + '" alt="' + look.name + ' gown">' +
      "<h3>" + look.name + "</h3>" +
      "<p>" + look.description + "</p>" +
      '<p class="price">$' + look.price_usd + " · " + look.season + " · " + look.sizes.join("-") + "</p>";
    var sw = document.createElement("div");
    sw.className = "swatches";
    look.colourways.forEach(function (cw, idx) {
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
    card.addEventListener("click", function () { openQuickView(look); });
    $("lookGrid").appendChild(card);
  });
}

function renderMaterials() {
  $("materialGrid").innerHTML = "";
  materials.forEach(function (m) {
    var card = document.createElement("article");
    card.className = "material-card";
    card.innerHTML = "<h3>" + m.name + "</h3><p>" + m.description + "</p>";
    $("materialGrid").appendChild(card);
  });
}

function renderRings() {
  var dyeRing = $("dyeRing"), craftRing = $("craftRing");
  DYES.forEach(function (name) {
    var chip = document.createElement("div");
    chip.className = "chip";
    chip.innerHTML = "<i>" + name.slice(0, 2) + "</i>" + name;
    dyeRing.appendChild(chip);
  });
  CRAFT.forEach(function (name) {
    var chip = document.createElement("div");
    chip.className = "chip";
    chip.innerHTML = "<i>" + name.slice(0, 2) + "</i>" + name;
    craftRing.appendChild(chip);
  });
}

/* ---------- 快速查看 + 购物袋 ---------- */
function openQuickView(look) {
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

function saveBag() {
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

/* ---------- 浮层与搜索 ---------- */
function openOverlay(id) { $(id).hidden = false; }
function closeOverlay(id) { $(id).hidden = true; }

function bindOverlays() {
  $("indexBtn").addEventListener("click", function () { openOverlay("indexOverlay"); });
  $("searchBtn").addEventListener("click", function () { openOverlay("searchOverlay"); $("searchInput").focus(); });
  $("bagBtn").addEventListener("click", function () { saveBag(); openOverlay("bagOverlay"); });
  $("lampBtn").addEventListener("click", function () { document.body.classList.toggle("lights-off"); });
  document.querySelectorAll("[data-close]").forEach(function (btn) {
    btn.addEventListener("click", function () { closeOverlay(btn.dataset.close); });
  });
  document.querySelectorAll(".index-nav a").forEach(function (a) {
    a.addEventListener("click", function () { closeOverlay("indexOverlay"); });
  });
  $("qvAddBtn").addEventListener("click", function () {
    if (!qvLook) { return; }
    var cw = qvLook.colourways[qvColourway].name;
    var found = bag.find(function (i) { return i.look_id === qvLook.id && i.colourway === cw && i.size === qvSize; });
    if (found) { found.qty += 1; } else {
      bag.push({ look_id: qvLook.id, colourway: cw, size: qvSize, qty: 1, price_usd: qvLook.price_usd });
    }
    // 同步后端 (失败也不影响本地购物袋)
    fetch("/api/bag", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ look_id: qvLook.id, colourway: cw, size: qvSize, qty: 1 }) }).catch(function () {});
    saveBag();
    closeOverlay("quickView");
    openOverlay("bagOverlay");
  });
  $("searchInput").addEventListener("input", function () {
    var q = $("searchInput").value.trim().toLowerCase();
    var box = $("searchResults"); box.innerHTML = "";
    if (!q) { return; }
    looks.filter(function (l) {
      return (l.name + " " + l.material + " " + l.description).toLowerCase().includes(q);
    }).forEach(function (l) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = l.name + " — $" + l.price_usd;
      btn.addEventListener("click", function () { closeOverlay("searchOverlay"); openQuickView(l); });
      box.appendChild(btn);
    });
    materials.filter(function (m) { return m.name.toLowerCase().includes(q); }).forEach(function (m) {
      var btn = document.createElement("button");
      btn.type = "button";
      btn.textContent = "Material: " + m.name;
      btn.addEventListener("click", function () {
        closeOverlay("searchOverlay");
        $("materials").scrollIntoView({ behavior: "smooth" });
      });
      box.appendChild(btn);
    });
  });
}

/* ---------- 启动 ---------- */
document.addEventListener("DOMContentLoaded", function () {
  applyLang(currentLang);
  bindFilm();
  bindLang();
  bindOverlays();
  renderRings();
  renderLooks();
  renderMaterials();
  saveBag();
  fetchJson("/api/looks", FALLBACK_LOOKS).then(function (data) { looks = data; renderLooks(); });
  fetchJson("/api/materials", FALLBACK_MATERIALS).then(function (data) { materials = data; renderMaterials(); });
  goToStep(1, true); // 打开即 Home 第 1 步, 全屏, 无顶栏
});
