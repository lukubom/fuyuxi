/* fuyuxi/web/js/steps.js
   6 步影片导航: 只管步骤切换与 1x 播放时序.
   每步时长与 backend/seed/common.py 的 STEP_DURATIONS_SECONDS 一致. */

"use strict";

import { $, $all } from "./dom.js";

/* ---------- 命名常量 (无魔法数字) ---------- */
export var STEP_DURATIONS = [3, 4, 3, 3, 4, 3]; // 每步秒数, 共 20 秒
var TOTAL_DURATION = 20;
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

var currentStep = 1;

export function getCurrentStep() {
  return currentStep;
}

function stepStartSeconds(step) {
  var total = 0;
  for (var i = 0; i < step - 1; i++) { total += STEP_DURATIONS[i]; }
  return total;
}

export function goToStep(step, fast) {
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
  $all(".step-pills button").forEach(function (b) {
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

export function bindFilm() {
  $all(".step-pills button").forEach(function (b) {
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
