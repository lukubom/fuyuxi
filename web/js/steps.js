/* fuyuxi/web/js/steps.js
   6 步影片导航: 只管步骤切换与 1x 播放时序.
   每步时长与 backend/seed/common.py 的 STEP_DURATIONS_SECONDS 一致.
   播放时序: 每步一个定时器, 用 1-based 步号取 0-based 时长数组
   (STEP_DURATIONS[currentStep - 1]); 每次进入一步都把视频 seek 到
   该步起点再播放, 视频不会在 seek 之下继续走而往回跳.
   回到 01 用 0.8 秒 ease-out 把 currentTime 倒回 0 (requestAnimationFrame),
   其余步骤按 1x 实际时长播放. */

"use strict";

import { $, $all } from "./dom.js";
import { stepText } from "./i18n.js";

/* ---------- 命名常量 (无魔法数字) ---------- */
export var STEP_DURATIONS = [3, 4, 3, 3, 4, 3]; // 每步秒数, 共 20 秒
var TOTAL_DURATION = 20;
var FAST_RETURN_MS = 800; // 回到 01 的快速返回时长

var currentStep = 1;
/* 自动播放只有一个待处理的定时器; 手动切步 / 切语言 / 点 pill 都会清掉它. */
var playTimer = null;

export function getCurrentStep() {
  return currentStep;
}

function stepStartSeconds(step) {
  var total = 0;
  for (var i = 0; i < step - 1; i++) { total += STEP_DURATIONS[i]; }
  return total;
}

function clearPlayTimer() {
  if (playTimer !== null) { clearTimeout(playTimer); playTimer = null; }
}

/* 到点前进一格并为下一步重新计时; 到第 6 步停. */
function scheduleAdvance() {
  clearPlayTimer();
  if (currentStep >= 6) { return; }
  playTimer = setTimeout(function () {
    playTimer = null;
    if (currentStep < 6) {
      goToStep(currentStep + 1, false);
      scheduleAdvance();
    }
  }, STEP_DURATIONS[currentStep - 1] * 1000);
}

/* 把视频 seek 到指定秒数再播: 元数据未到时等 loadedmetadata, 避免
   seek 被忽略或在旧位置继续播放. */
function seekAndPlay(video, seconds) {
  video.pause();
  if (video.readyState === 0) {
    var onMeta = function () {
      video.removeEventListener("loadedmetadata", onMeta);
      video.currentTime = seconds;
      video.play().catch(function () {});
    };
    video.addEventListener("loadedmetadata", onMeta);
  } else {
    video.currentTime = seconds;
    video.play().catch(function () {});
  }
}

/* 0.8 秒把 currentTime 倒回 0 (ease-out), 播完调 done; 已在开头则直接调 done. */
function fastReturnToStart(video, done) {
  video.pause();
  var start = video.currentTime || 0;
  if (video.readyState === 0 || start <= 0.05) {
    video.currentTime = 0;
    done();
    return;
  }
  var t0 = null;
  var tick = function (ts) {
    if (t0 === null) { t0 = ts; }
    var p = Math.min(1, (ts - t0) / FAST_RETURN_MS);
    var eased = 1 - Math.pow(1 - p, 3); // ease-out cubic
    video.currentTime = Math.max(0, start * (1 - eased));
    if (p < 1) { requestAnimationFrame(tick); }
    else { video.currentTime = 0; done(); }
  };
  requestAnimationFrame(tick);
}

function renderCaption(step) {
  var text = stepText(step);
  $("stepNum").textContent = ("0" + step).slice(-2);
  $("stepTitle").textContent = text.title;
  $("stepDesc").textContent = text.desc;
}

export function goToStep(step, fast, after) {
  if (step < 1) { step = 1; }
  if (step > 6) { step = 6; }
  clearPlayTimer();
  var seg1 = $("filmSeg1"), seg2 = $("filmSeg2");
  currentStep = step;
  // 回到 01: 0.8 秒快速返回; 其余步骤按 1x 实际时长播放.
  var to = stepStartSeconds(step);
  var seg1Total = STEP_DURATIONS[0] + STEP_DURATIONS[1] + STEP_DURATIONS[2];
  var target = (step <= 3) ? seg1 : seg2;
  var other = (step <= 3) ? seg2 : seg1;
  var offset = step <= 3 ? to : to - seg1Total; // 该步在所属分段内的起点
  other.pause(); other.hidden = true;
  target.hidden = false;
  renderCaption(step);
  $("filmProgress").style.width = ((to + STEP_DURATIONS[step - 1]) / TOTAL_DURATION * 100) + "%";
  $all(".step-pills button").forEach(function (b) {
    b.classList.toggle("active", Number(b.dataset.step) === step);
  });
  // 顶栏: 只有第 1 步 + 顶部时全屏隐藏.
  document.body.classList.toggle("home-fs", step === 1 && window.scrollY <= 2);
  if (fast && step === 1) {
    fastReturnToStart(target, function () {
      target.play().catch(function () {});
      if (after) { after(); }
    });
  } else {
    seekAndPlay(target, offset);
    if (after) { after(); }
  }
}

/* 一次滚轮/滑动/按键 = 一步; 第 6 步后再滑进入 Made by Hand */
function onStepForward() {
  if (currentStep < 6) { goToStep(currentStep + 1, false); }
  else { $("madeByHand").scrollIntoView({ behavior: "smooth" }); }
}
function onStepBack() {
  if (currentStep > 1) { goToStep(currentStep - 1, currentStep - 1 === 1); }
}

/* 浮层打开时不抢滚轮/方向键 (让浮层自己滚动). */
function isOverlayOpen() {
  var overlays = document.querySelectorAll(".overlay");
  for (var i = 0; i < overlays.length; i++) {
    if (!overlays[i].hidden) { return true; }
  }
  return false;
}

export function bindFilm() {
  $all(".step-pills button").forEach(function (b) {
    b.addEventListener("click", function () {
      var s = Number(b.dataset.step);
      goToStep(s, s === 1);
    });
  });
  $("playFilmBtn").addEventListener("click", function () {
    goToStep(1, true, function () { scheduleAdvance(); });
  });
  /* 语言切换后重画当前步的字幕. */
  document.addEventListener("obverse:lang", function () { renderCaption(currentStep); });
  window.addEventListener("keydown", function (e) {
    if (window.scrollY > 10 || isOverlayOpen()) { return; } // 已离开影片区, 交给正常滚动
    var target = e.target;
    if (target && /^(INPUT|TEXTAREA|SELECT)$/.test(target.tagName)) { return; }
    if (e.key === "ArrowDown" || e.key === "ArrowRight") {
      e.preventDefault();
      onStepForward();
    }
    if (e.key === "ArrowUp" || e.key === "ArrowLeft") {
      e.preventDefault();
      onStepBack();
    }
  });
  var wheelLock = false;
  window.addEventListener("wheel", function (e) {
    if (window.scrollY > 10 || isOverlayOpen()) { return; } // 已离开影片区, 交给正常滚动
    e.preventDefault();
    if (wheelLock) { return; }
    wheelLock = true;
    setTimeout(function () { wheelLock = false; }, 600);
    if (e.deltaY > 0) { onStepForward(); } else { onStepBack(); }
  }, { passive: false });
  var touchY = null;
  window.addEventListener("touchstart", function (e) { touchY = e.touches[0].clientY; }, { passive: true });
  window.addEventListener("touchend", function (e) {
    if (touchY === null || window.scrollY > 10 || isOverlayOpen()) { return; }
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
