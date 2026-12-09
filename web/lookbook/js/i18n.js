
/* ——— language: English / Chinese / German ———
   LANG is read from the saved preference before anything renders,
   so the whole page — static HTML and every JS-rendered surface —
   is built in the chosen language from the first frame. S(k) reads
   the keyed UI dictionary below; tx(s) translates content strings
   (look names, descriptions, notes, chips) through TXM, keyed by
   their English source, so the catalogue data itself stays single-
   sourced in English and only display is ever translated. Proper
   names (Xiangyunsha, Atlas Silk, Song Brocade, Hualuo, 缬岚 XIELAN)
   are never passed through either dictionary. setLang() lives in
   the main script, where the re-render functions are. */
var LANG="en";
try{var _sl=localStorage.getItem("obverse-lang");if(_sl==="en"||_sl==="zh"||_sl==="de")LANG=_sl;}catch(e){}
var STR=window.LOOKBOOK_DATA.str;
var CLABM=window.LOOKBOOK_DATA.clabm;
var TXM=window.LOOKBOOK_DATA.txm;
function S(k){var t=STR[LANG];return (t&&t[k]!=null)?t[k]:(STR.en[k]!=null?STR.en[k]:k);}
function tx(s){if(s==null)return s;var t=TXM[LANG];return (t&&t[s]!=null)?t[s]:s;}
function tpl(s,m){if(s==null)return s;for(var k in m)s=s.split("{"+k+"}").join(m[k]);return s;}
function qa(s){return Array.prototype.slice.call(document.querySelectorAll(s));}
function applyStaticLang(){
 qa("[data-i18n]").forEach(function(el){el.innerHTML=S(el.getAttribute("data-i18n"));});
 qa("[data-i18n-ph]").forEach(function(el){el.setAttribute("placeholder",S(el.getAttribute("data-i18n-ph")));});
 qa("[data-clab]").forEach(function(el){if(!el.dataset.clabEn)el.dataset.clabEn=el.dataset.clab;var m=CLABM[LANG];el.dataset.clab=(m&&m[el.dataset.clabEn])||el.dataset.clabEn;});
 qa("[aria-label='Close']").forEach(function(el){el.setAttribute("aria-label",S("closeAria"));});
 var lc=document.getElementById("langCode");if(lc)lc.textContent=LANG;
 qa("#langMenu button").forEach(function(b){b.classList.toggle("sel",b.dataset.lang===LANG);});
 var bh=document.getElementById("bagHead");if(bh)bh.textContent=S("bag")+" (0)";
 var sa=document.getElementById("searchBtn");if(sa)sa.setAttribute("aria-label",S("searchAria"));
 var ib=document.getElementById("indexBtn");if(ib)ib.setAttribute("aria-label",S("indexAria"));
 var pb=document.getElementById("prevBtn");if(pb)pb.setAttribute("aria-label",S("prevAria"));
 var nb=document.getElementById("nextBtn");if(nb)nb.setAttribute("aria-label",S("nextAria"));
 var al=document.getElementById("addLook");if(al)al.setAttribute("aria-label",S("addLookAria"));
 var lb=document.getElementById("langBtn");if(lb)lb.setAttribute("aria-label",S("language"));
}
/* language menu — globe button in the slim header; opens a small
   en / zh / de menu, closes on any outside tap, mirrors the old
   currency menu's motion. Choosing a language calls setLang()
   from the main script, which re-renders every dynamic surface. */
(function(){
 var wrap=document.getElementById("langWrap"),btn=document.getElementById("langBtn"),menu=document.getElementById("langMenu"),hideT=null;
 var ni=wrap?wrap.closest(".ni"):null;
 function setOpen(open){if(!wrap||!menu||!btn)return;
  if(open){clearTimeout(hideT);menu.style.display="block";void menu.offsetWidth;wrap.classList.add("open");if(ni)ni.classList.add("lang-open");btn.setAttribute("aria-expanded","true");}
  else{wrap.classList.remove("open");if(ni)ni.classList.remove("lang-open");btn.setAttribute("aria-expanded","false");clearTimeout(hideT);hideT=setTimeout(function(){menu.style.display="none";},520);}}
 if(btn)btn.addEventListener("click",function(e){e.stopPropagation();setOpen(!wrap.classList.contains("open"));});
 document.addEventListener("click",function(e){if(!e.target.closest("#langWrap"))setOpen(false);});
 if(menu)menu.addEventListener("click",function(e){var b=e.target.closest("button[data-lang]");if(!b)return;setOpen(false);if(typeof setLang==="function")setLang(b.dataset.lang);});
 document.documentElement.lang=(LANG==="zh"?"zh-CN":LANG);
 applyStaticLang();
})();
