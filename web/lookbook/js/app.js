
var IMG_W=1744, IMG_H=2336;
var URLS=window.LOOKBOOK_DATA.urls;
var LOOKS=window.LOOKBOOK_DATA.looks;
/* Local features shown inside the main hotspot tag — anchor-level traits */
var MAIN_FEATS=window.LOOKBOOK_DATA.main_feats;
/* Detail anchors: small blue-centre dots pinned to a garment part.
   Each carries its own enlarged crop, technique note and palette/tech chips.
   opt links the anchor to the matching CUSTOMISE option in quick view. */
var DETAILS=window.LOOKBOOK_DATA.details;
/* made-to-order 选项字典 (全局模板; 每个颜色自己的列表在 cw_data 里) */
var OPTS=window.LOOKBOOK_DATA.opts;
/* ——— per-colourway garment state ———
   The garment changes with the colourway, so its tags change with it.
   Every colourway of a look has its own state, keyed by its index:
   "0" the original colourway, "1" the second, "2" the third … and a
   variant of colourway N is "Ns" (e.g. "1s" = second colourway with
   its sleeves removed, its own photograph).
   Each state carries the ONLY feature chips, detail anchors and
   CUSTOMISE options that are true of the garment in that state —
   a feature that is not in the photograph is not in the list.
   opts entries: {id,label,delta,fx,fy,fz,note} — fx/fy/fz refocus the
   quick-view crop on the part the option changes. The "sleeveless"
   option is the sleeve switch itself: selecting it swaps the
   photograph to the sleeveless variant (state "Ns"); on the original
   sleeveless colourways the same slot is "addsleeves", a made-to-order
   option in that look's own sleeve style. */
var lookCW=LOOKS.map(function(){return 0}),lookSleeveless=LOOKS.map(function(){return false});
function stateKeyFor(ci,slv){return String(ci)+(slv?"s":"");}
function lookStateKey(li){return stateKeyFor(lookCW[li]||0,!!lookSleeveless[li]);}
function effData(li){
 var it=LOOKS[li].items[0],ci=lookCW[li]||0,cw=it.cw&&it.cw[ci];
 if(lookSleeveless[li]&&cw&&cw.slv)return{img:cw.slv.img,dim:cw.slv.dim,box:cw.slv.box,d:cw.slv.d,tagline:cw.slv.tagline};
 return{img:(cw&&cw.img)?cw.img:URLS[li],dim:(cw&&cw.dim)||null,box:(cw&&cw.box)||null,d:(cw&&cw.d)||null,tagline:(cw&&cw.tagline)||null};
}
var CW_DATA=window.LOOKBOOK_DATA.cw_data;
/* a variant state ("Ns") shares its colourway's option list — the
   Sleeveless switch stays in the list so it can be switched back —
   but shows its own garment. */
CW_DATA.forEach(function(cd){Object.keys(cd||{}).forEach(function(k){if(k.slice(-1)==="s"&&cd[k]&&cd[k.slice(0,-1)])cd[k].opts=cd[k.slice(0,-1)].opts;});});
function stateData(li,ci,slv){
 var cd=CW_DATA[li]||{},s=cd[stateKeyFor(ci,slv)];
 if(!s&&slv)s=cd[stateKeyFor(ci,false)];
 if(!s)s=cd["0"];
 return{feats:(s&&s.feats)||MAIN_FEATS[li]||[],details:(s&&s.details)||DETAILS[li]||[],opts:(s&&s.opts)||OPTS,tagline:(s&&s.tagline)||null};
}
/* The number of looks is data, not copy: the dictionary strings that
   carry a count ("4 looks · SS27", "Look {n} of 04") and the header
   counter are rewritten from LOOKS.length, so a look added in the admin
   needs no code change. */
(function(){
 var n=LOOKS.length,pad=("0"+n).slice(-2);
 Object.keys(STR).forEach(function(lg){var t=STR[lg];if(!t)return;
  if(t.looksCount)t.looksCount=t.looksCount.replace(/\d+/,String(n));
  if(t.lookOf)t.lookOf=t.lookOf.replace(/\d+/,function(m){return m.length>1?pad:String(n);});
 });
 var tot=document.querySelector("#counter .tot");if(tot)tot.textContent="/"+pad;
 if(typeof applyStaticLang==="function")applyStaticLang();
})();
/* (Re)build a look's stage hotspots from the garment state it is
   currently showing — main tag chips, description line and every
   detail anchor are rebuilt, so nothing from another colourway's
   garment can linger on this one. Thumbnails render from the same
   cut-out photograph the stage is showing. */
function buildHotspots(li,finEl){
 var L=LOOKS[li],fin=finEl||figInEls[li];if(!fin)return;
 fin.querySelectorAll(".hs").forEach(function(h){h.remove()});
 var sd=stateData(li,lookCW[li]||0,!!lookSleeveless[li]),src=effData(li).img;
 L.items.forEach(function(it,ii){
   var hs=document.createElement("div");hs.className="hs "+(it.side==="left"?"l":"r");hs.dataset.side=it.side;hs.style.left=(it.x*100)+"%";hs.style.top=(it.y*100)+"%";
   hs.innerHTML='<span class="ping"></span><span class="anchor"></span><span class="dot"></span><span class="leg"></span>';
   var tag=document.createElement("div");tag.className="tag";tag.setAttribute("role","button");tag.tabIndex=0;tag.dataset.clab=S("quickView");tag.dataset.look=li;tag.dataset.item=ii;
   var feats=(sd.feats||[]).map(function(f){return '<span class="fchip">'+tx(f)+'</span>'}).join("");
   tag.innerHTML='<span class="dlabel">'+S("anchorGarment")+'</span><span class="nm">'+tx(it.name)+'</span><span class="ds">'+tx(sd.tagline||it.tag)+'</span>'+(feats?'<span class="feat-chips">'+feats+'</span>':"")+'<span class="car">▸</span><span class="sizes">'+["S","M","L","XL"].map(function(z){return '<span class="chip" role="button" data-size="'+z+'" data-clab="Add '+z+'">'+z+'</span>'}).join("")+'</span>';
   hs.appendChild(tag);fin.appendChild(hs);
   it._hs=hs;it._tag=tag;
 });
 L._details=[];
 (sd.details||[]).forEach(function(d,di){
   var hs=document.createElement("div");hs.className="hs detail "+(d.side==="left"?"l":"r");hs.dataset.side=d.side;hs.style.left=(d.x*100)+"%";hs.style.top=(d.y*100)+"%";
   hs.innerHTML='<span class="ping"></span><span class="anchor"></span><span class="dot"></span><span class="leg"></span>';
   var tag=document.createElement("div");tag.className="tag detail-tag";tag.setAttribute("role","button");tag.tabIndex=0;tag.dataset.clab=tx(d.label);tag.dataset.look=li;tag.dataset.detail=di;
   var z=d.z||3.2;
   var thumb='<div class="dthumb"><div class="crop"><img src="'+src+'" alt="" style="width:'+(z*100)+'%;transform:translate('+(-d.x*100)+'%,'+(-d.y*100)+'%);"></div></div>';
   var tech=d.tech.map(function(t){return '<i>'+tx(t)+'</i>'}).join("");
   tag.innerHTML=thumb+'<span class="dlabel">'+tx(d.zone)+'</span><span class="nm">'+tx(d.label)+'</span><span class="dmeta">'+tx(d.note)+'</span><span class="dtech">'+tech+'</span><span class="car">▸</span>';
   hs.appendChild(tag);fin.appendChild(hs);
   d._hs=hs;d._tag=tag;L._details.push(d);
 });
}
var CURS=window.LOOKBOOK_DATA.curs;
var cur="USD", curUSD={};
function fmt(usd,c){c=c||cur;var v=usd*CURS[c].r;return CURS[c].s+v.toLocaleString("en-US",{minimumFractionDigits:CURS[c].d,maximumFractionDigits:CURS[c].d});}
function $(s){return document.querySelector(s)} function $$(s){return Array.prototype.slice.call(document.querySelectorAll(s))}
var curIdx=0,busy=false,bag=[],wheelLock=0;
var layersEl=$("#layers"),wmEl=$("#wordmark");
/* build reels */
[0,1].forEach(function(k){var col=document.getElementById("reel"+k);var h="";for(var d=0;d<10;d++)h+="<span>"+d+"</span>";col.innerHTML=h;});
function setReels(n,anim){var s=("0"+(n+1));[0,1].forEach(function(k){var col=document.getElementById("reel"+k);var dig=+s[k];if(anim){col.animate([{transform:col.style.transform||"translateY(0em)"},{transform:"translateY("+(-dig)+"em)"}],{duration:1000,delay:k*70,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});}col.style.transform="translateY("+(-dig)+"em)";});}
/* build layers */
var layerEls=[],figInEls=[];
LOOKS.forEach(function(L,li){
 var layer=document.createElement("div");layer.className="layer"+(li===0?" on":"");
 var fig=document.createElement("div");fig.className="fig";
 var fin=document.createElement("div");fin.className="fig-in";
 var rw=document.createElement("div");rw.className="runway "+(L.pose||"front");
 rw.innerHTML='<div class="rw-clip"><svg class="rw-svg" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="rwg'+li+'" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff" stop-opacity=".10"/><stop offset=".45" stop-color="#ffffff" stop-opacity=".03"/><stop offset="1" stop-color="#000000" stop-opacity=".22"/></linearGradient><radialGradient id="rws'+li+'" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#ffffff" stop-opacity=".13"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient></defs><polygon points="38,0 62,0 100,100 0,100" fill="url(#rwg'+li+')"/><polygon points="45.5,0 54.5,0 74,100 26,100" fill="#ffffff" opacity=".05"/><ellipse cx="50" cy="79" rx="27" ry="12" fill="url(#rws'+li+')"/><line x1="38" y1="0" x2="0" y2="100" stroke="rgba(255,255,255,.42)" stroke-width="1.4" vector-effect="non-scaling-stroke"/><line x1="62" y1="0" x2="100" y2="100" stroke="rgba(255,255,255,.42)" stroke-width="1.4" vector-effect="non-scaling-stroke"/><line x1="38" y1="0" x2="62" y2="0" stroke="rgba(255,255,255,.22)" stroke-width="1.2" vector-effect="non-scaling-stroke"/></svg><div class="rw-refl"><img src="'+URLS[li]+'" alt=""/></div></div><div class="rw-lip"></div>';
 var sh=document.createElement("div");sh.className="shadow";
 var img=document.createElement("img");img.className="main";img.src=URLS[li];img.alt=L.collab+" — Look 0"+(li+1);img.draggable=false;L._img=img;
 var hit=document.createElement("div");hit.className="hit";hit.dataset.clab=S("holdZoom");
 fin.appendChild(rw);fin.appendChild(sh);fin.appendChild(img);fin.appendChild(hit);
 buildHotspots(li,fin);
 fig.appendChild(fin);layer.appendChild(fig);layersEl.appendChild(layer);
 layerEls.push(layer);figInEls.push(fin);
 L._fig=fig;L._hit=hit;L._sh=sh;L._rw=rw;L._refl=rw.querySelector(".rw-refl img");L._rwc=rw.querySelector(".rw-clip");
});
/* layout */
var figRects=[];
function layout(){
 var vw=innerWidth,vh=innerHeight,phone=vw<640;
 LOOKS.forEach(function(L,li){
  var b=L._gbox||L.box,sh=b[3]-b[1],sw=b[2]-b[0];
  var gd=L._gdim||L.dim;
  var imgH=(phone?.56:.72)*vh/sh; var imgW=imgH*(gd?gd[0]/gd[1]:IMG_W/IMG_H);
  var subW=imgW*sw,cap=(phone?.62:.50)*vw;
  if(subW>cap){var k=cap/subW;imgW*=k;imgH*=k;}
  var cx=(b[0]+b[2])/2,feetY=(phone?.78:.905)*vh;
  var left=vw/2-cx*imgW, top=feetY-b[3]*imgH;
  var fig=L._fig;fig.style.width=imgW+"px";fig.style.height=imgH+"px";fig.style.left=left+"px";fig.style.top=top+"px";
  var subWpx=imgW*sw;L._sh.style.width=(subWpx*1.25)+"px";L._sh.style.height=(subWpx*1.25*.16)+"px";L._sh.style.left=(cx*100)+"%";L._sh.style.top=(b[3]*100)+"%";
  /* runway: a long slab in perspective. Far end (top of the box) recedes
     behind the model; the feet line sits at 80% of its length (62% for the
     angled side runway), so the feet stand ON the surface with the glossy
     stretch in front of them carrying their reflection. */
  var rwy=L._rw,feetPx=b[3]*imgH,cxPx=cx*imgW,Rw,Rh,feetF;
  if(L.pose==="front"){Rw=subWpx*2.2;Rh=imgH*.52;feetF=.80;rwy.style.transform="";}
  else{Rw=subWpx*3.3;Rh=imgH*.36;feetF=.62;rwy.style.transform="rotate(-4deg)";}
  rwy.style.width=Rw+"px";rwy.style.height=Rh+"px";
  rwy.style.left=(cxPx-Rw/2)+"px";rwy.style.top=(feetPx-Rh*feetF)+"px";
  rwy.style.setProperty("--feetP",(feetF*100)+"%");
  var rim=L._refl;rim.style.width=imgW+"px";rim.style.height=imgH+"px";
  rim.style.left=(Rw/2-cxPx)+"px";rim.style.top=(Rh*feetF-(1-b[3])*imgH)+"px";
  L._hit.style.left=(b[0]*100)+"%";L._hit.style.top=(b[1]*100)+"%";L._hit.style.width=(sw*100)+"%";L._hit.style.height=(sh*100)+"%";
  figRects[li]={left:left,top:top,w:imgW,h:imgH};
  /* tag flip */
  L.items.forEach(function(it){
   var ax=left+it.x*imgW, tw=phone?150:186, side=it.side, chosen=side;
   if(side==="right"&&ax+40+tw>vw-12)chosen="left";
   if(side==="left"&&ax-40-tw<12)chosen="right";
   it._hs.className="hs "+(chosen==="left"?"l":"r");
   it._sideChosen=chosen;it._tag.style.transform="";
  });
  (L._details||[]).forEach(function(d){
   var ax=left+d.x*imgW, tw=phone?168:198, side=d.side, chosen=side;
   if(side==="right"&&ax+28+tw>vw-12)chosen="left";
   if(side==="left"&&ax-28-tw<12)chosen="right";
   d._hs.className="hs detail "+(chosen==="left"?"l":"r");
   d._sideChosen=chosen;d._tag.style.transform="";
  });
  /* keep hotspot text from overlapping: on each side the main garment tag
     keeps its place and any detail tag whose text box would run into a tag
     already placed on that side is pushed down past it, so the words never
     sit on top of each other (worst on small screens, where the figure —
     and the gaps between anchors — shrink). */
  ["left","right"].forEach(function(sd){
   var placed=[];
   L.items.forEach(function(it){if(it._sideChosen===sd)placed.push({top:it.y*imgH-24,h:phone?150:172});});
   var ds=(L._details||[]).filter(function(d){return d._sideChosen===sd}).sort(function(a,b){return a.y-b.y;});
   ds.forEach(function(d){
    var top=d.y*imgH-18,h=54,shift=0,guard=0;
    while(guard++<6){
     var hitP=null;
     for(var i=0;i<placed.length;i++){var p=placed[i];if(top+shift<p.top+p.h+8&&top+shift+h>p.top){hitP=p;break;}}
     if(!hitP)break;
     shift=(hitP.top+hitP.h+8)-top;
    }
    if(shift>0)d._tag.style.transform="translateY("+shift+"px)";
    placed.push({top:top+shift,h:h});
   });
  });
 });
 fitWordmark();
}
/* wordmark */
function setWordmark(text,inst){
 wmEl.innerHTML="";
 text.split("").forEach(function(c){
  var s=document.createElement("span");s.className="ch"+(c==="×"?" x":"")+(c===" "?" sp":"");
  var i=document.createElement("i");i.textContent=(c===" ")?" ":c;s.appendChild(i);wmEl.appendChild(s);
 });
 fitWordmark();
}
function fitWordmark(){
 if(!wmEl.children.length)return;
 var vw=innerWidth,maxW=vw*(document.body.classList.contains("fs")?1.25:.94);
 var fs=Math.min(vw*.21,420);wmEl.style.fontSize=fs+"px";
 var w=wmEl.scrollWidth;
 if(w>maxW){fs=fs*maxW/w;wmEl.style.fontSize=fs+"px";}
}
function rollWordmark(newText,dir,delay){
 var old=$$("#wordmark .ch i");
 old.forEach(function(el,i){el.animate([{transform:"translateY(0)"},{transform:"translateY("+(dir>0?-105:105)+"%)"}],{duration:520,delay:(delay||0)+i*18,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"});});
 setTimeout(function(){
  setWordmark(newText);
  $$("#wordmark .ch i").forEach(function(el,i){el.style.transform="translateY("+(dir>0?105:-105)+"%)";el.animate([{transform:"translateY("+(dir>0?105:-105)+"%)"},{transform:"translateY(0)"}],{duration:900,delay:i*28,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});el.style.transform="";});
 },(delay||0)+520);
}
/* info + mark */
function infoData(li){var L=LOOKS[li];var tot=L.items.reduce(function(a,i){return a+i.price},0);return{collab:L.collab,season:S("seasonPfx")+L.season,pos:tpl(L.items.length===1?S("thisLook"):S("thisLookPl"),{n:L.items.length}),total:S("totalPfx")+fmt(tot),tot:tot};}
function setInfo(li){var d=infoData(li);$("#infoCollab").textContent=d.collab;$("#infoSeason").textContent=d.season;$("#infoPos").textContent=d.pos;$("#infoTotal").textContent=d.total;$("#infoTotal").dataset.usd=d.tot;$("#mark").innerHTML=LOOKS[li].a+"<br>×<br>"+LOOKS[li].b;}
function swapInfo(li,dir){
 var spans=[$("#infoCollab"),$("#infoSeason"),$("#infoPos"),$("#infoSize"),$("#infoTotal")];
 spans.forEach(function(sp,i){sp.animate([{transform:"translateY(0)"},{transform:"translateY("+(dir>0?-110:110)+"%)"}],{duration:420,delay:i*55,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"});});
 var mark=$("#mark");mark.animate([{clipPath:"inset(0)"},{clipPath:"inset(0 0 100% 0)"}],{duration:450,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});
 setTimeout(function(){
  setInfo(li);
  spans.forEach(function(sp,i){sp.animate([{transform:"translateY("+(dir>0?110:-110)+"%)"},{transform:"translateY(0)"}],{duration:760,delay:i*55,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});});
  mark.animate([{clipPath:"inset(100% 0 0 0)"},{clipPath:"inset(0)"}],{duration:500,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});
 },480);
}
/* dots */
var dotsEl=$("#dots");
LOOKS.forEach(function(_,i){var b=document.createElement("button");b.className="dotbtn"+(i===0?" on":"");b.dataset.clab="0"+(i+1);b.setAttribute("aria-label","Go to look 0"+(i+1));b.innerHTML="<i></i>";b.addEventListener("click",function(){if(i!==curIdx)go(i,i>curIdx?1:-1)});dotsEl.appendChild(b);});
/* hotspots anim */
function animateHsIn(hs,tag,d){
  var dot=hs.querySelector(".dot"),leg=hs.querySelector(".leg");
  dot.animate([{transform:"scale(0)"},{transform:"scale(1.25)",offset:.7},{transform:"scale(1)"}],{duration:620,delay:d,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
  var anch=hs.querySelector(".anchor");if(anch)anch.animate([{transform:"scale(.4)",opacity:0},{transform:"scale(1)",opacity:1}],{duration:620,delay:d,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
  leg.animate([{transform:"scaleX(0)"},{transform:"scaleX(1)"}],{duration:500,delay:d+180,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
  var side=hs.classList.contains("l")?"l":"r";
  var from=side==="r"?"inset(0 100% 0 0)":"inset(0 0 0 100%)";
  tag.animate([{clipPath:from},{clipPath:"inset(0)"}],{duration:800,delay:d+320,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
  var nm=tag.querySelector(".nm"),pr=tag.querySelector(".ds")||tag.querySelector(".dmeta"),gx=side==="r"?-14:14;
  if(nm)nm.animate([{transform:"translateX("+gx+"px)"},{transform:"translateX(0)"}],{duration:900,delay:d+380,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
  if(pr)pr.animate([{transform:"translateX("+gx+"px)"},{transform:"translateX(0)"}],{duration:900,delay:d+440,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
}
function animateHsOut(hs,tag){
  var side=hs.classList.contains("l")?"l":"r";
  var to=side==="r"?"inset(0 100% 0 0)":"inset(0 0 0 100%)";
  tag.animate([{clipPath:"inset(0)"},{clipPath:to}],{duration:320,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"});
  hs.querySelector(".leg").animate([{transform:"scaleX(1)"},{transform:"scaleX(0)"}],{duration:300,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"});
  hs.querySelector(".dot").animate([{transform:"scale(1)"},{transform:"scale(0)"}],{duration:300,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"});
}
function hsIn(li,base){
 LOOKS[li].items.forEach(function(it,k){animateHsIn(it._hs,it._tag,(base||0)+k*140);});
 (LOOKS[li]._details||[]).forEach(function(d,k){animateHsIn(d._hs,d._tag,(base||0)+220+k*130);});
}
function hsOut(li){
 LOOKS[li].items.forEach(function(it){animateHsOut(it._hs,it._tag);});
 (LOOKS[li]._details||[]).forEach(function(d){animateHsOut(d._hs,d._tag);});
}
/* go */
var D=1150;
function go(n,dir){
 if(busy||n===curIdx||n<0||n>=LOOKS.length)return;busy=true;
 var from=curIdx;curIdx=n;dir=dir||(n>from?1:-1);
 var oldL=layerEls[from],newL=layerEls[n];
 newL.classList.add("on");newL.style.zIndex=3;oldL.style.zIndex=2;
 var newFrom=dir>0?"inset(0 0 0 100%)":"inset(0 100% 0 0)",oldTo=dir>0?"inset(0 100% 0 0)":"inset(0 0 0 100%)";
 newL.animate([{clipPath:newFrom},{clipPath:"inset(0 0 0 0)"}],{duration:D,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});
 oldL.animate([{clipPath:"inset(0 0 0 0)"},{clipPath:oldTo}],{duration:D,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});
 var nf=LOOKS[n]._fig,of=LOOKS[from]._fig;
 nf.animate([{transform:"translateX("+(dir*16)+"vw) scale(1.06)",filter:"blur(6px)"},{transform:"translateX(0) scale(1)",filter:"blur(0px)"}],{duration:D+150,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});
 of.animate([{transform:"translateX(0) scale(1)",filter:"blur(0px)"},{transform:"translateX("+(-dir*22)+"vw) scale(.94)",filter:"blur(4px)"}],{duration:D,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});
 /* seam */
 var seam=$("#seam");$("#seamLab").textContent="0"+(n+1)+" — "+LOOKS[n].a.toUpperCase();
 $("#seamLab").style.left=dir>0?"10px":"auto";$("#seamLab").style.right=dir>0?"auto":"10px";
 seam.animate([{opacity:0},{opacity:1,offset:.08},{opacity:1,offset:.92},{opacity:0}],{duration:D,fill:"forwards"});
 seam.animate([{left:dir>0?"100%":"0%"},{left:dir>0?"0%":"100%"}],{duration:D,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});
 hsOut(from);
 rollWordmark(LOOKS[n].collab.toUpperCase(),dir,0);
 setReels(n,true);
 $("#progFill").style.transform="scaleX("+((n+1)/LOOKS.length)+")";
 swapInfo(n,dir);
 $$(".dotbtn").forEach(function(b,i){b.classList.toggle("on",i===n)});
 setTimeout(function(){hsIn(n,0)},D-380);
 setTimeout(function(){
  oldL.classList.remove("on");oldL.getAnimations().forEach(function(a){a.cancel()});newL.getAnimations().forEach(function(a){a.cancel()});newL.style.clipPath="";oldL.style.clipPath="";
  nf.getAnimations().forEach(function(a){a.cancel()});of.getAnimations().forEach(function(a){a.cancel()});nf.style.transform="";of.style.transform="";nf.style.filter="";of.style.filter="";
  LOOKS[from].items.forEach(function(it){it._tag.getAnimations().forEach(function(a){a.cancel()});it._hs.querySelector(".dot").getAnimations().forEach(function(a){a.cancel()});it._hs.querySelector(".leg").getAnimations().forEach(function(a){a.cancel()});});
  (LOOKS[from]._details||[]).forEach(function(d){d._tag.getAnimations().forEach(function(a){a.cancel()});d._hs.querySelector(".dot").getAnimations().forEach(function(a){a.cancel()});d._hs.querySelector(".leg").getAnimations().forEach(function(a){a.cancel()});});
  busy=false;
 },D+30);
}
$("#nextBtn").addEventListener("click",function(){go((curIdx+1)%LOOKS.length,1)});
$("#prevBtn").addEventListener("click",function(){go((curIdx+LOOKS.length-1)%LOOKS.length,-1)});
addEventListener("keydown",function(e){
 if(e.key==="Escape"){closeAll();return}
 if($("#search").classList.contains("on")||$("#index").classList.contains("on")||$("#secPanel").classList.contains("on")||$("#homePanel").classList.contains("on"))return;
 if(e.key==="ArrowRight")go((curIdx+1)%LOOKS.length,1);
 else if(e.key==="ArrowLeft")go((curIdx+LOOKS.length-1)%LOOKS.length,-1);
 else if(e.key==="f"||e.key==="F")toggleFS();
});
addEventListener("wheel",function(e){
 if(document.querySelector(".drawer.on")||$("#search").classList.contains("on")||$("#index").classList.contains("on")||$("#secPanel").classList.contains("on")||$("#homePanel").classList.contains("on"))return;
 if(Math.abs(e.deltaY)<=18)return;var now=Date.now();if(now<wheelLock)return;wheelLock=now+1300;
 if(e.deltaY>0)go((curIdx+1)%LOOKS.length,1);else go((curIdx+LOOKS.length-1)%LOOKS.length,-1);
},{passive:true});
/* parallax */
/* parallax — 变量名不能叫 tx/ty: i18n.js 已经把 tx 定义成翻译函数,
   同名 var 会把它覆盖成数字, 之后所有 tx(...) 调用都会抛
   "tx is not a function". 这里统一用 par* 前缀. */
var parX=0,parY=0,parSX=0,parSY=0;
addEventListener("pointermove",function(e){parX=e.clientX/innerWidth-.5;parY=e.clientY/innerHeight-.5;moveCursor(e);lensMove(e);});
(function loop(){parSX+=(parX-parSX)*.06;parSY+=(parY-parSY)*.06;var fin=figInEls[curIdx];if(fin&&!dragging)fin.style.transform="translate3d("+(parSX*-18)+"px,"+(parSY*-10)+"px,0) perspective(1400px) rotateY("+(parSX*4)+"deg)";wmEl.style.translate=(parSX*46)+"px "+(parSY*22)+"px";requestAnimationFrame(loop)})();
/* drag + lens */
var stage=$("#stage"),dragging=false,dStart=null,dMoved=0,holdTimer=null,lensOn=false,lensPt=null;
stage.addEventListener("pointerdown",function(e){
 if(e.target.closest(".tag,button,nav,.drawer,#search,#index,input"))return;
 dStart={x:e.clientX,y:e.clientY};dMoved=0;dragging=false;
 holdTimer=setTimeout(function(){
   if(dStart&&Math.abs(dMoved)<6&&e.target.closest(".hit")){openLens(e);}
 },200);
});
stage.addEventListener("pointermove",function(e){
 if(!dStart)return;var dx=e.clientX-dStart.x;dMoved=dx;
 if(Math.abs(dx)>6){dragging=true;clearTimeout(holdTimer);closeLens();
  var fin=figInEls[curIdx];fin.style.transform="translate3d("+(dx*.35)+"px,0,0) rotate("+(dx*.004)+"deg)";
  wmEl.style.translate=(-dx*.08)+"px 0px";
  setCurLabel(dx>0?S("nextC"):S("prevC"),true);
 }
});
function endPointer(e){
 if(holdTimer)clearTimeout(holdTimer);
 if(lensOn){closeLens();}
 if(dStart&&dragging){
  var dx=e.clientX-dStart.x,fin=figInEls[curIdx];
  if(Math.abs(dx)>70){var dir=dx<0?1:-1;fin.style.transform="";go((curIdx+dir+LOOKS.length)%LOOKS.length,dir);}
  else{fin.animate([{transform:fin.style.transform},{transform:"translate3d(0,0,0)"}],{duration:700,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});setTimeout(function(){fin.getAnimations().forEach(function(a){a.cancel()})},720);}
  setCurLabel("",false);
 }
 dStart=null;dragging=false;
}
stage.addEventListener("pointerup",endPointer);stage.addEventListener("pointercancel",endPointer);
/* lens */
function openLens(e){lensOn=true;lensPt=e;var w=$("#lensWrap");w.style.display="block";$("#lensImg").src=lookSrc(curIdx);var L=$("#lens");L.animate([{transform:"scale(0)"},{transform:"scale(1)"}],{duration:500,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});setCurLabel(S("zoom"),true);lensMove(e);}
function lensMove(e){if(!lensOn)return;var w=$("#lensWrap");w.style.left=e.clientX+"px";w.style.top=e.clientY+"px";var r=figRects[curIdx];if(!r)return;var px=e.clientX-r.left,py=e.clientY-r.top;var img=$("#lensImg");img.style.width=(r.w*2.4)+"px";img.style.height=(r.h*2.4)+"px";img.style.left=(115-px*2.4)+"px";img.style.top=(115-py*2.4)+"px";}
function closeLens(){if(!lensOn)return;lensOn=false;$("#lensWrap").style.display="none";setCurLabel("",false);}
/* crop helper */
function cropHTML(li,it,zf,src){var z=it.z*zf;return '<div class="crop"><img src="'+(src||URLS[li])+'" alt="" style="width:'+(z*100)+'%;transform:translate('+(-it.x*100)+'%,'+(-it.y*100)+'%);"></div>';}
/* Colourways are real garment photographs, never CSS filters: each alternate
   colourway is its own full image of the same model in the re-cut garment, so
   switching colourway swaps the picture itself — the model's body, face and
   skin are never re-tinted. lookCW remembers each look's chosen colourway;
   the stage figure, its reflection, the lens, quick-view crops, the flying
   thumbnail and the bag all render from that same image file. */
function cwImg(li,ci){var it=LOOKS[li].items[0];var cw=it.cw&&it.cw[ci];return (cw&&cw.img)?cw.img:URLS[li];}
function lookSrc(li){return cwImg(li,lookCW[li]||0);}
function qvSrc(){var cw=qvItem&&qvItem.cw?qvItem.cw[qvCW]:null;return (cw&&cw.img)?cw.img:URLS[qvLook];}
/* Per-colourway geometry: each alternate photograph frames the model
   differently, so it carries its own pixel size and figure box. While a
   colourway is active the stage layout reads L._gdim / L._gbox; with no
   colourway active they stay null and the look's base dim / box apply. */
function applyCWGeom(li){var it=LOOKS[li].items[0];var cw=it.cw&&it.cw[lookCW[li]||0];LOOKS[li]._gdim=(cw&&cw.dim)||null;LOOKS[li]._gbox=(cw&&cw.box)||null;}
function srcCW(li,src){var it=LOOKS[li].items[0];if(it.cw){for(var i=0;i<it.cw.length;i++){if(it.cw[i].img&&it.cw[i].img===src)return i;}}return 0;}
/* Full-body focus for a crop frame of cwpx x chpx: the zoom and centre that
   fit the colourway's whole figure — head, eyes and feet — inside the frame
   with a small margin. A colourway swap always lands here, never back on
   the zoomed clothes crop, so the face can never be cropped out by a swap. */
function fullFocusFor(li,ci,cwpx,chpx){
 var L=LOOKS[li],it=L.items[0],cwv=it.cw&&it.cw[ci];
 var dim=(cwv&&cwv.dim)||L.dim,box=(cwv&&cwv.box)||L.box;
 var fw=Math.max(.05,box[2]-box[0]),fh=Math.max(.05,box[3]-box[1]),ar=dim[1]/dim[0];
 var z=Math.min(1/fw,(chpx/Math.max(1,cwpx))/(fh*ar))*.96;
 return {x:(box[0]+box[2])/2,y:(box[1]+box[3])/2,z:z};
}
function fullFocus(li,ci){var w=$("#qvImgWrap");return fullFocusFor(li,ci,w?w.clientWidth:360,w?w.clientHeight:420);}
/* prices registry */
function allPrices(){return $$(".price[data-usd], #infoTotal, #ftSub, #ftTot, #qvPrice, #qvAddLab");}
function refreshPrices(){$$(".price").forEach(function(el){if(el.dataset.usd)el.textContent=fmt(+el.dataset.usd)});var d=infoData(curIdx);$("#infoTotal").textContent=d.total;updateBagFoot();if(qvItem)updateQVPrice();}
/* currency — selector removed from the slim header; prices stay in USD.
   All helpers below are guarded so the absence of the header control is safe. */
var curMenu=$("#curMenu");
if(curMenu)Object.keys(CURS).forEach(function(k){var b=document.createElement("button");b.innerHTML="<span>"+k+"</span><span>"+CURS[k].s+"</span>";if(k===cur)b.className="sel";b.addEventListener("click",function(){setCurrency(k);setCurOpen(false)});curMenu.appendChild(b);});
var curHideT=null;
function setCurOpen(open){
 var w=$("#curWrap"),m=$("#curMenu");if(!w||!m)return;
 if(open){clearTimeout(curHideT);m.style.display="block";void m.offsetWidth;w.classList.add("open");}
 else{w.classList.remove("open");clearTimeout(curHideT);curHideT=setTimeout(function(){if(m)m.style.display="none"},520);}
}
var curBtnEl=$("#curBtn");if(curBtnEl)curBtnEl.addEventListener("click",function(e){e.stopPropagation();var w=$("#curWrap");setCurOpen(!(w&&w.classList.contains("open")))});
document.addEventListener("click",function(e){if(!e.target.closest("#curWrap"))setCurOpen(false)});
function setCurrency(k){
 if(k===cur)return;var old=cur;cur=k;
 $$("#curMenu button").forEach(function(b,i){b.classList.toggle("sel",Object.keys(CURS)[i]===k)});
 var ci=$("#curCode");if(ci)ci.animate([{transform:"translateY(0)"},{transform:"translateY(-110%)"}],{duration:260,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"}).onfinish=function(){ci.textContent=k;ci.animate([{transform:"translateY(110%)"},{transform:"translateY(0)"}],{duration:420,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});};
 /* count all visible prices */
 var els=[];$$(".price").forEach(function(el){if(el.dataset.usd)els.push({el:el,usd:+el.dataset.usd})});
 els.push({el:$("#infoTotal"),usd:infoData(curIdx).tot});
 if(qvItem){els.push({el:$("#qvPrice"),usd:qvEffPrice()});}
 var t0=performance.now();
 (function step(t){var p=Math.min(1,(t-t0)/900),e=1-Math.pow(1-p,4);
   els.forEach(function(o){var from=o.usd*CURS[old].r,to=o.usd*CURS[k].r,v=from+(to-from)*e;o.el.textContent=CURS[k].s+(v/CURS[k].r*CURS[k].r===v? (v).toLocaleString("en-US",{minimumFractionDigits:CURS[k].d,maximumFractionDigits:CURS[k].d}):"");});
   /* simpler: interpolate in target currency value */
   els.forEach(function(o){var from=o.usd*CURS[old].r,to=o.usd*CURS[k].r,v=from+(to-from)*e;o.el.textContent=CURS[k].s+v.toLocaleString("en-US",{minimumFractionDigits:CURS[k].d,maximumFractionDigits:CURS[k].d});});
   if(p<1)requestAnimationFrame(step);else{updateBagFoot(true);if(qvItem)updateQVPrice();}
 })(t0);
}
/* toast */
var toastT=null;
function toast(msg){$("#toastTxt").textContent=msg;$("#toast").classList.add("on");clearTimeout(toastT);toastT=setTimeout(function(){$("#toast").classList.remove("on")},2200);}
/* bag */
function bagCount(){return bag.reduce(function(a,r){return a+r.qty},0)}
function rollBagCount(){
 var n=bagCount(),inn=$("#bagCountIn");
 inn.animate([{transform:"translateY(0)"},{transform:"translateY(-110%)"}],{duration:280,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"}).onfinish=function(){inn.textContent=n;inn.animate([{transform:"translateY(110%)"},{transform:"translateY(0)"}],{duration:520,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});};
 var bw=$("#bagBtn .bword");bw.animate([{transform:"scale(1)"},{transform:"scale(1.18)"},{transform:"scale(1)"}],{duration:450,easing:"cubic-bezier(.16,1,.3,1)"});
 $("#bagHead").textContent=S("bag")+" ("+n+")";
}
function addToBag(li,it,size,srcEl,cfg){
 var hasCW=!!(it.cw&&it.cw.length);
 var cwName=cfg?cfg.cwName:(hasCW?it.cw[lookCW[li]||0].n:it.colour),opts=cfg?cfg.opts:[],price=cfg?cfg.price:it.price,src=cfg?cfg.src:(hasCW?lookSrc(li):URLS[li]);
 var key=li+"|"+it.name+"|"+size+"|"+cwName+"|"+opts.join(","),ex=null;
 bag.forEach(function(r){if(r.key===key)ex=r});
 if(ex)ex.qty++;else bag.push({key:key,li:li,it:it,size:size,qty:1,price:price,cwName:cwName,opts:opts,src:src});
 if(srcEl)flyToBag(li,it,srcEl,src);else{rollBagCount();renderBag();}
 toast(tpl(S("addedToast"),{name:tx(it.name),size:size}));
 if(srcEl)setTimeout(function(){renderBag()},960);
}
function flyToBag(li,it,srcEl,src){
 var r=srcEl.getBoundingClientRect(),bagR=$("#bagBtn").getBoundingClientRect();
 var f=document.createElement("div");f.className="fly";var fci=srcCW(li,src);
 if(fci>0){var ff=fullFocusFor(li,fci,120,150);f.innerHTML=cropHTML(li,{x:ff.x,y:ff.y,z:ff.z},1,src);}
 else f.innerHTML=cropHTML(li,it,.8,src);
 f.style.left=(r.left+r.width/2-60)+"px";f.style.top=(r.top+r.height/2-75)+"px";document.body.appendChild(f);
 var sx=r.left+r.width/2-60,sy=r.top+r.height/2-75,ex=bagR.left+bagR.width/2-60,ey=bagR.top+bagR.height/2-75,mx=(sx+ex)/2,my=Math.min(sy,ey)-120;
 var anim=f.animate([
  {transform:"translate(0,0) scale(1) rotate(0deg)",borderRadius:"3px"},
  {transform:"translate("+(mx-sx)+"px,"+(my-sy)+"px) scale(.7) rotate(-8deg)",borderRadius:"12px",offset:.45},
  {transform:"translate("+(ex-sx)+"px,"+(ey-sy)+"px) scale(.08) rotate(0deg)",borderRadius:"50%"}
 ],{duration:950,easing:"cubic-bezier(.5,0,.3,1)",fill:"forwards"});
 anim.onfinish=function(){f.remove();rollBagCount();renderBag();};
}
function renderBag(){
 var wrap=$("#bagRows");wrap.innerHTML="";
 if(!bag.length){wrap.innerHTML='<p class="empty">'+S("bagEmpty")+'</p>';}
 bag.forEach(function(row,ri){
  var d=document.createElement("div");d.className="brow";
  var rp=(row.price!=null?row.price:row.it.price);
  d.innerHTML='<div class="cropw"></div><div class="bi"><div class="bn">'+tx(row.it.name)+'</div><div class="bm">'+LOOKS[row.li].collab+' · '+tx(row.cwName||row.it.colour)+' · '+row.size+'</div>'+(row.opts&&row.opts.length?'<div class="bm">'+S("customPfx")+row.opts.map(function(o){return tx(o)}).join(" · ")+'</div>':"")+'<div class="qty"><button data-a="-" aria-label="'+S("decrease")+'">−</button><span>'+row.qty+'</span><button data-a="+" aria-label="'+S("increase")+'">+</button></div><button class="rem">'+S("remove")+'</button></div><div class="bp price" data-usd="'+(rp*row.qty)+'">'+fmt(rp*row.qty)+'</div>';
  var bci=srcCW(row.li,row.src);
  if(bci>0){var bf=fullFocusFor(row.li,bci,76,96);d.querySelector(".cropw").innerHTML=cropHTML(row.li,{x:bf.x,y:bf.y,z:bf.z},1,row.src);}
  else d.querySelector(".cropw").innerHTML=cropHTML(row.li,row.it,.8,row.src);
  d.querySelector(".cropw").firstChild.style.width="76px";d.querySelector(".cropw").firstChild.style.height="96px";
  d.querySelectorAll(".qty button").forEach(function(b){b.addEventListener("click",function(){row.qty+=(b.dataset.a==="+"?1:-1);if(row.qty<1)row.qty=1;rollBagCount();renderBag();});});
  d.querySelector(".rem").addEventListener("click",function(){d.animate([{height:d.offsetHeight+"px",opacity:1,transform:"translateX(0)"},{height:"0px",opacity:0,transform:"translateX(40px)",paddingTop:0,paddingBottom:0}],{duration:420,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"}).onfinish=function(){bag.splice(ri,1);rollBagCount();renderBag();};});
  wrap.appendChild(d);
 });
 updateBagFoot();
}
function bagSubtotal(){return bag.reduce(function(a,r){return a+(r.price!=null?r.price:r.it.price)*r.qty},0)}
function updateBagFoot(keep){
 var sub=bagSubtotal(),ship=sub===0?0:(sub>500?0:25),tot=sub+ship;
 var fs=$("#ftSub"),ft=$("#ftTot");fs.dataset.usd=sub;ft.dataset.usd=tot;
 if(!keep){fs.textContent=fmt(sub);ft.textContent=fmt(tot);}
 else{fs.textContent=fmt(sub);ft.textContent=fmt(tot);}
 $("#ftShip").textContent=sub===0?"—":(ship===0?S("free"):fmt(ship));
 $("#bagFoot").style.display=bag.length?"block":"none";
}
/* tag interactions */
document.addEventListener("pointerover",function(e){
 var tag=e.target.closest(".tag");
 $$(".tag.open").forEach(function(t){if(t!==tag)t.classList.remove("open")});
 if(tag)tag.classList.add("open");
});
document.addEventListener("click",function(e){
 var chip=e.target.closest(".chip");
 if(chip){e.stopPropagation();chip.classList.add("sq");setTimeout(function(){chip.classList.remove("sq")},180);
  var tag=chip.closest(".tag");addToBag(+tag.dataset.look,LOOKS[+tag.dataset.look].items[+tag.dataset.item],chip.dataset.size,tag);return;}
 var dtag=e.target.closest(".detail-tag");
 if(dtag){openDetail(+dtag.dataset.look,+dtag.dataset.detail);return;}
 var tag=e.target.closest(".tag");
 if(tag){openQV(+tag.dataset.look,+tag.dataset.item);}
});
function openDetail(li,di){
 var L=LOOKS[li];if(!L||!L._details)return;var d=L._details[di];if(!d)return;
 openQV(li,0);
 /* focus the quick-view crop on this exact anchor and preselect its craft option */
 setTimeout(function(){
   setQVFocus(d.x,d.y,d.z||3.2);
   if(d.opt&&qvOpts.indexOf(d.opt)===-1){var o=optById(d.opt);if(o){qvOpts.push(o.id);renderQVTags();updateQVDesc();updateQVPrice();setQVFocus(d.x,d.y,d.z||3.2);}}
   var codeEl=$("#qvCode");if(codeEl)codeEl.textContent=L.items[0].code+" · "+L.season+" · "+tx(d.zone).toUpperCase();
 },60);
 toast(tx(d.label)+" — "+L.collab);
}
/* panels */
function showScrim(on){$("#scrim").classList.toggle("on",on)}
function openOverlay(el){if(el.id==="secPanel"||el.id==="index")document.body.classList.add("view-open");el.style.display=(el.id==="search")?"block":"flex";void el.offsetWidth;requestAnimationFrame(function(){requestAnimationFrame(function(){el.classList.add("on")})});}
/* drawers are display:none while closed (like the other panels, so a
   closed drawer's controls are simply absent); opening stages the
   drawer off-canvas for one frame, then slides it in; closing slides
   it out and only then takes it out of the layout */
function openDrawer(d){if(!d)return;d.classList.add("prep");void d.offsetWidth;requestAnimationFrame(function(){requestAnimationFrame(function(){d.classList.add("on")});});}
function closeDrawers(){$$(".drawer").forEach(function(d){if(!d.classList.contains("on")&&!d.classList.contains("prep"))return;d.classList.remove("on");setTimeout(function(){if(!d.classList.contains("on"))d.classList.remove("prep");},880);});}
function closeAll(){closeDrawers();["#search","#index","#secPanel","#homePanel"].forEach(function(s){var el=$(s);el.classList.remove("on");el.style.display="none";});document.body.classList.remove("home-open");document.body.classList.remove("view-open");document.body.classList.remove("home-fs");document.body.classList.remove("chrome-peek");chromePeek=false;clearTimeout(peekTimer);["filmSeg1","filmSeg2","handFilm"].forEach(function(id){var hv=document.getElementById(id);if(hv&&!hv.paused)hv.pause();});/* 影片的暂停 / 恢复由 filmTick 按 home-open 自动处理, 这里不再调 stopFilmPlay —— openHome() 开头会调 closeAll(), 调了就会把影片永久置为暂停。 */if(typeof stopMorphPlay==="function")stopMorphPlay();if(typeof stopCraft==="function")stopCraft();$$("#indexSecNav .tlink").forEach(function(b){b.classList.remove("on")});showScrim(false);}
$$("[data-close]").forEach(function(b){b.addEventListener("click",closeAll)});
$("#scrim").addEventListener("click",closeAll);
$("#bagBtn").addEventListener("click",function(){closeAll();renderBag();openDrawer($("#bagDrawer"));showScrim(true);
 $$("#bagRows .brow").forEach(function(r,i){r.animate([{transform:"translateX(60px)",clipPath:"inset(0 0 0 40%)"},{transform:"translateX(0)",clipPath:"inset(0)"}],{duration:700,delay:i*70,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
});
$("#checkout").addEventListener("click",function(){toast(S("demoCheckout"));});
/* quick view */
var qvLook=0,qvItem=null,qvSize=null,qvCW=0,qvOpts=[],qvFocus=null;
/* ——— 尺码不再线上选择, 改为「请联系下方」+ WhatsApp / Telegram ———
   号码来自 GET /api/contact (后端读 WHATSAPP_NUMBER / TELEGRAM_USERNAME)。
   未配置时图标照常显示, 链接落在占位 "#"。 */
var CONTACT_TXT={en:"Please contact us below",zh:"\u8bf7\u8054\u7cfb\u4e0b\u65b9",de:"Bitte kontaktieren Sie uns unten"};
var CONTACT_HINT={en:"Contact details not configured yet",zh:"\u8054\u7cfb\u65b9\u5f0f\u5c1a\u672a\u914d\u7f6e",de:"Kontaktdaten noch nicht konfiguriert"};
var contactInfo={whatsapp_number:"",telegram_username:""};
function contactText(){return CONTACT_TXT[LANG]||CONTACT_TXT.en;}
function waHref(){
 var n=(contactInfo.whatsapp_number||"").replace(/[^0-9]/g,"");
 return n?("https://wa.me/"+n):"#";
}
function tgHref(){
 var u=(contactInfo.telegram_username||"").replace(/^@/,"").trim();
 return u?("https://t.me/"+u):"#";
}
function loadContact(){
 try{
  var x=new XMLHttpRequest();
  x.open("GET","/api/contact",true);
  x.onreadystatechange=function(){
   if(x.readyState!==4||x.status!==200)return;
   try{var d=JSON.parse(x.responseText).data||{};contactInfo.whatsapp_number=d.whatsapp_number||"";contactInfo.telegram_username=d.telegram_username||"";}catch(e){}
   renderContact();
  };
  x.send();
 }catch(e){}
}
/* 渲染快速视图里的联系区: 一句「请联系下方」+ 两个图标按钮 */
function renderContact(){
 var sg=document.getElementById("qvSizes");
 if(sg){
  sg.className="contactBox";
  sg.innerHTML=
   '<p class="contactNote">'+contactText()+'</p>'+
   '<div class="contactRow">'+
    '<a class="contactBtn" id="qvWa" href="'+waHref()+'" target="_blank" rel="noopener noreferrer" aria-label="WhatsApp">'+
     '<img src="/lookbook/media/icon-whatsapp.svg" alt="" width="22" height="22"></a>'+
    '<a class="contactBtn" id="qvTg" href="'+tgHref()+'" target="_blank" rel="noopener noreferrer" aria-label="Telegram">'+
     '<img src="/lookbook/media/icon-telegram.svg" alt="" width="22" height="22"></a>'+
   '</div>';
  var hint=function(el,ok){
   if(!el)return;
   el.addEventListener("click",function(e){
    if(ok)return;
    e.preventDefault();
    toast(CONTACT_HINT[LANG]||CONTACT_HINT.en);
   });
  };
  hint(document.getElementById("qvWa"),waHref()!=="#");
  hint(document.getElementById("qvTg"),tgHref()!=="#");
 }
 var is=document.getElementById("infoSize");
 if(is)is.textContent=contactText();
}
loadContact();
/* made-to-order detail tags — each one refocuses the preview crop on the
   part of the garment it changes, extends the description, and adds its
   atelier surcharge to the price. fx/fy/fz are image-fraction focus points. */
/* 当前颜色可用的定制选项 (同一选项在不同颜色下 label / delta / 位置都不同,
   所以不能查全局 OPTS — 那里只有默认色的模板, 查不到 mandarin / peplum /
   sleeveless / addsleeves 这些颜色专属选项)。 */
function qvOptList(){
 if(!qvItem)return OPTS;
 var sd=stateData(qvLook,qvCW||0,false);
 return (sd&&sd.opts)||OPTS;
}
function optById(id){
 var list=qvOptList();
 for(var i=0;i<list.length;i++)if(list[i].id===id)return list[i];
 for(var j=0;j<OPTS.length;j++)if(OPTS[j].id===id)return OPTS[j];
 return null;
}
function qvDelta(){
 return qvOpts.reduce(function(a,id){var o=optById(id);return a+(o?o.delta:0)},0);
}
function qvEffPrice(){return qvItem?qvItem.price+qvDelta():0;}
function updateQVPrice(){if(!qvItem)return;var p=qvEffPrice();$("#qvPrice").textContent=fmt(p);$("#qvAddLab").textContent=tpl(S("addToBag"),{p:fmt(p)});}
function updateQVDesc(){
 if(!qvItem)return;
 var t=tx((qvCW>0&&qvItem.cw&&qvItem.cw[qvCW]&&qvItem.cw[qvCW].d)?qvItem.cw[qvCW].d:qvItem.desc);
 if(qvOpts.length){
  var notes=qvOpts.map(function(id){var o=optById(id);return o?tx(o.note):""}).filter(Boolean);
  if(notes.length)t+=tpl(S("mtow"),{list:notes.join(", ")});
 }
 $("#qvDesc").textContent=t;
 $("#qvCustSum").textContent=qvOpts.length?(tpl(qvOpts.length===1?S("detail1"):S("detailN"),{n:qvOpts.length})+" · +"+fmt(qvDelta())):S("madeToOrder");
}
function setQVFocus(fx,fy,fz){
 if(!qvItem)return;qvFocus={x:fx,y:fy,z:fz};
 $("#qvPan").innerHTML=cropHTML(qvLook,{x:fx,y:fy,z:fz},1,qvSrc());
 var img=$("#qvPan img");
 img.animate([{transform:"translate("+(-fx*100)+"%, "+(-fy*100)+"%) scale(1.18)"},{transform:"translate("+(-fx*100)+"%, "+(-fy*100)+"%) scale(1)"}],{duration:900,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});
 img.animate([{translate:"0px 0px"},{translate:"-14px 8px"},{translate:"0px 0px"}],{duration:9000,iterations:Infinity,direction:"alternate",easing:"ease-in-out"});
}
function renderQVTags(){
 var tg=$("#qvTags");tg.innerHTML="";
 /* 渲染当前颜色自己的选项, 颜色专属项 (Add Sheer Sleeves 等) 才显示得出来 */
 qvOptList().forEach(function(o){
  var b=document.createElement("button");b.className="ctag"+(qvOpts.indexOf(o.id)>-1?" sel":"");b.dataset.clab=tx(o.label);
  b.innerHTML=tx(o.label)+'<span class="cd">+'+fmt(o.delta)+'</span>';
  b.setAttribute("aria-pressed",qvOpts.indexOf(o.id)>-1?"true":"false");
  b.addEventListener("click",function(){toggleOpt(o);});
  tg.appendChild(b);
 });
}
function toggleOpt(o){
 var i=qvOpts.indexOf(o.id);
 if(i>-1){qvOpts.splice(i,1);
  if(qvOpts.length){var last=optById(qvOpts[qvOpts.length-1]);if(last)setQVFocus(qvItem.x+(last.fx-.5),last.fy,last.fz);}
  else setQVFocus(qvItem.x,qvItem.y,qvItem.z);
 }else{qvOpts.push(o.id);setQVFocus(qvItem.x+(o.fx-.5),o.fy,o.fz);}
 renderQVTags();updateQVDesc();updateQVPrice();
}
function openQV(li,ii){
 qvLook=li;qvItem=LOOKS[li].items[ii];qvSize=null;qvCW=lookCW[li]||0;qvOpts=[];qvFocus={x:qvItem.x,y:qvItem.y,z:qvItem.z};var L=LOOKS[li],it=qvItem;
 $("#qvHead").textContent=L.collab+" — 0"+(li+1)+"/0"+LOOKS.length;
 $("#qvPan").innerHTML=cropHTML(li,it,1,qvSrc());
 var img=$("#qvPan img");img.animate([{transform:"translate("+(-it.x*100)+"%, "+(-it.y*100)+"%) scale(1.25)"},{transform:"translate("+(-it.x*100)+"%, "+(-it.y*100)+"%) scale(1)"}],{duration:1400,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});
 img.animate([{translate:"0px 0px"},{translate:"-14px 8px"},{translate:"0px 0px"}],{duration:9000,iterations:Infinity,direction:"alternate",easing:"ease-in-out"});
 $("#qvCode").textContent=it.code+" · "+L.season;
 $("#qvName").textContent=tx(it.name);$("#qvDesc").textContent=tx(it.desc);$("#accComp").textContent=tx(it.comp);
 $("#qvColour").textContent=tx(it.cw[qvCW].n);updateQVPrice();
 var sw=$("#qvSw");sw.innerHTML="";it.cw.forEach(function(cw,ci){var b=document.createElement("button");b.className="sw"+(ci===qvCW?" sel":"");b.style.background=cw.c;b.setAttribute("aria-label",S("colourway")+" "+tx(cw.n));b.dataset.clab=tx(cw.n);b.addEventListener("click",function(){
  if(qvCW===ci)return;
  /* 1 — FIRST reset the preview to the full-body view on the outgoing
     photograph: whole person in frame, head, eyes and feet visible */
  var f0=fullFocus(qvLook,qvCW);setQVFocus(f0.x,f0.y,f0.z);
  /* 2 — THEN swap the photograph on every surface that renders it: the
     quick-view preview, the stage figure and its reflection, the detail
     thumbnails and the magnifier lens */
  qvCW=ci;lookCW[qvLook]=ci;var s=qvSrc();
  applyCWGeom(qvLook);
  if(L._img)L._img.src=s;if(L._refl)L._refl.src=s;
  /* every colourway carries its own feature chips, detail anchors and
     CUSTOMISE options, so the stage tags and the option list are rebuilt
     from the new colour's state — nothing of the old colour may linger */
  buildHotspots(qvLook);
  (L._details||[]).forEach(function(d){var ti=d._tag.querySelector(".dthumb img");if(ti)ti.src=s;});
  if(lensOn)$("#lensImg").src=s;
  layout();
  $$("#qvSw .sw").forEach(function(x){x.classList.remove("sel")});b.classList.add("sel");
  $("#qvColour").textContent=tx(cw.n);
  /* 3 — the swapped view stays full-body: a colourway change never lands
     back on the zoomed clothes-only crop */
  var f1=fullFocus(qvLook,qvCW);setQVFocus(f1.x,f1.y,f1.z);
  /* options picked on the outgoing colour belong to that garment */
  qvOpts=[];
  renderQVTags();updateQVDesc();updateQVPrice();
 });sw.appendChild(b);});
 renderQVTags();updateQVDesc();
 renderContact();
 $("#qvAdd .fill").style.transform="scaleX(0)";updateQVPrice();
 openDrawer($("#qv"));showScrim(true);
 $$("#qvBody > *").forEach(function(el,i){el.animate([{transform:"translateY(24px)",clipPath:"inset(0 0 100% 0)"},{transform:"translateY(0)",clipPath:"inset(0)"}],{duration:700,delay:i*45,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
}
$("#qvAdd").addEventListener("click",function(){
 /* 尺码改为联系下方, 不再需要先选尺码 */
 qvSize="\u2014";
 $("#qvAdd .fill").style.transform="scaleX(1)";$("#qvAddLab").textContent=S("added");
 var cfg={cwName:qvItem.cw[qvCW].n,src:qvSrc(),price:qvEffPrice(),opts:qvOpts.map(function(id){var o=optById(id);return o?o.label:""}).filter(Boolean)};
 addToBag(qvLook,qvItem,qvSize,$("#qvImgWrap"),cfg);
 setTimeout(function(){$("#qvAdd .fill").style.transform="scaleX(0)";updateQVPrice();},1600);
});
/* add whole look */
$("#addLook").addEventListener("click",function(){
 var L=LOOKS[curIdx];
 L.items.forEach(function(it,i){setTimeout(function(){addToBag(curIdx,it,"\u2014",it._tag)},i*220);});
});
/* search */
var allItems=[];LOOKS.forEach(function(L,li){L.items.forEach(function(it,ii){allItems.push({li:li,ii:ii,it:it,L:L})})});
function renderSearch(q){
 q=(q||"").trim().toLowerCase();
 var res=allItems.filter(function(r){return !q||r.it.name.toLowerCase().indexOf(q)>-1||r.L.collab.toLowerCase().indexOf(q)>-1||r.it.code.toLowerCase().indexOf(q)>-1});
 $("#sCount").textContent=q?tpl(S("piecesMatching"),{n:res.length,q:q.toUpperCase()}):tpl(S("piecesAcross"),{n:allItems.length,m:LOOKS.length});
 var g=$("#sGrid");g.innerHTML="";
 res.forEach(function(r,i){
  var b=document.createElement("button");b.className="sres";b.dataset.clab=S("open");
  b.innerHTML=cropHTML(r.li,r.it,.9)+'<span class="sn">'+tx(r.it.name)+'</span><span class="sp price" data-usd="'+r.it.price+'">'+fmt(r.it.price)+'</span>';
  b.querySelector(".crop").style.aspectRatio="4/5";
  b.addEventListener("mouseenter",function(){var im=b.querySelector("img");im.style.scale="1.08";});
  b.addEventListener("mouseleave",function(){var im=b.querySelector("img");im.style.scale="1";});
  b.addEventListener("click",function(){closeAll();var target=r.li;if(target!==curIdx){go(target,target>curIdx?1:-1);setTimeout(function(){openQV(r.li,r.ii)},1250);}else openQV(r.li,r.ii);});
  g.appendChild(b);
  b.animate([{transform:"translateY(26px)",clipPath:"inset(0 0 100% 0)"},{transform:"translateY(0)",clipPath:"inset(0)"}],{duration:650,delay:i*40,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
 });
}
$("#searchBtn").addEventListener("click",function(){closeAll();openOverlay($("#search"));renderSearch($("#sInput").value);setTimeout(function(){$("#sInput").focus()},350);});
$("#sInput").addEventListener("input",function(){renderSearch(this.value)});
/* index */
var cardImgs=[];
function fitCardImg(img){
 var L=img._L;if(!L)return;
 var host=img.parentElement,icW=host.clientWidth,icH=host.clientHeight;if(!icW||!icH)return;
 var b=L.box,sh=b[3]-b[1],sw=b[2]-b[0],cx=(b[0]+b[2])/2;
 var dim=img._dim,ar=dim?dim[0]/dim[1]:IMG_W/IMG_H;
 var imgH=icH*.88/sh,imgW=imgH*ar,maxW=icW*.92;
 if(imgW*sw>maxW){var k=maxW/(imgW*sw);imgW*=k;imgH*=k;}
 img.style.width=imgW+"px";img.style.height=imgH+"px";
 img.style.left=(icW/2-cx*imgW)+"px";
 img.style.top=(icH*.99-b[3]*imgH)+"px";
}
function fitCardImgs(){cardImgs.forEach(function(im){if(im.offsetParent!==null)fitCardImg(im);});}
var iGrid=$("#iGrid");
LOOKS.forEach(function(L,li){
 var b=document.createElement("button");b.className="icard"+(li===0?" on":"");b.dataset.clab=S("view");
 b.innerHTML='<span class="ic"><img src="'+URLS[li]+'" alt="'+L.collab+'"></span><span class="inum">0'+(li+1)+'</span><span class="imeta">'+L.collab+'<br>'+L.season+' · '+tpl(S("pcs"),{n:L.items.length})+'</span>';
 var cim=b.querySelector("img");cim._L=L;cim._dim=L.dim;cardImgs.push(cim);
 b.addEventListener("click",function(){closeAll();if(li!==curIdx)go(li,li>curIdx?1:-1);});
 iGrid.appendChild(b);
});
$("#indexBtn").addEventListener("click",function(){
 /* Preserve the active section so the horizontal row in the Index
    panel shows where you are, even though closeAll clears it. */
 var activeBtn=document.querySelector("#indexSecNav .tlink.on");
 var activeKey=activeBtn?activeBtn.dataset.sec:null;
 var wasHome=document.body.classList.contains("home-open");
 closeAll();
 if(activeKey)$$("#indexSecNav .tlink").forEach(function(b){b.classList.toggle("on",b.dataset.sec===activeKey)});
 else if(wasHome)$$("#indexSecNav .tlink").forEach(function(b){b.classList.toggle("on",b.dataset.sec==="home")});
 $$(".icard").forEach(function(c,i){c.classList.toggle("on",i===curIdx)});
 openOverlay($("#index"));
 fitCardImgs();
 $$("#iGrid .icard").forEach(function(c,i){var im=c.querySelector("img");im.animate([{transform:"translateY(30%)"},{transform:"translateY(0)"}],{duration:1200,delay:i*70,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});var m=c.querySelector(".imeta");m.animate([{clipPath:"inset(0 100% 0 0)"},{clipPath:"inset(0)"}],{duration:800,delay:200+i*70,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
});
/* sections (top-right nav) */
var MATERIALS=window.LOOKBOOK_DATA.materials;
var SCENES=window.LOOKBOOK_DATA.scenes;
function goLook(li){closeAll();if(li!==curIdx)go(li,li>curIdx?1:-1);}
function openMaterial(mi){
 curMatIdx=mi;
 var m=MATERIALS[mi],body=$("#secBody");
 $("#secTitle").textContent=tpl(S("materialsDash"),{name:m.name});
 var rows=m.rows.map(function(r){return '<div class="arow"><b>'+tx(r[0])+'</b><span>'+tx(r[1])+'</span></div>'}).join("");
 body.innerHTML='<div class="matDetail"><div class="mImg"><img src="'+m.img+'" alt="'+m.name+' fabric, full view"></div><div class="mTx"><button class="mBack" id="matBack">'+S("matBack")+'</button><h2>'+m.name+'</h2><p class="mNote">'+tx(m.note)+'</p><div class="aboutList">'+rows+'</div></div></div>';
 document.getElementById("matBack").addEventListener("click",function(){openSection("materials");});
 var d=body.querySelector(".matDetail");
 d.animate([{transform:"translateY(26px)",clipPath:"inset(0 0 100% 0)"},{transform:"translateY(0)",clipPath:"inset(0)"}],{duration:750,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
 var im=d.querySelector(".mImg img");
 im.animate([{transform:"scale(1.12)"},{transform:"scale(1)"}],{duration:1200,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
}
function openSection(key){
 closeAll();
 curSecKey=key;curMatIdx=-1;
 var body=$("#secBody");body.innerHTML="";
 $$("#indexSecNav .tlink").forEach(function(b){b.classList.toggle("on",b.dataset.sec===key)});
 if(key==="materials"){
  $("#secTitle").textContent=S("secMaterials");
  var g=document.createElement("div");g.id="secGrid";g.className="mats";
  MATERIALS.forEach(function(m,mi){
   var b=document.createElement("button");b.className="scard";b.dataset.clab=S("view");
   b.innerHTML='<span class="sc"><img class="fill" src="'+m.img+'" alt="'+m.name+' fabric"></span><span class="st">'+m.name+'</span><span class="sm">'+tx(m.sub)+'</span>';
   b.addEventListener("click",function(){openMaterial(mi);});
   g.appendChild(b);
  });
  body.appendChild(g);
 }else if(key==="scenes"){
  $("#secTitle").textContent=S("secScenes");
  var g2=document.createElement("div");g2.id="secGrid";g2.className="scenes";
  SCENES.forEach(function(s){
   var names=s.looks.map(function(li){return LOOKS[li].collab}).join(" · ");
   var b=document.createElement("button");b.className="scard";b.dataset.clab=S("view");
   b.innerHTML='<span class="sc"><img class="full" src="'+URLS[s.looks[0]]+'" alt="'+s.name+'"></span><span class="st">'+tx(s.name)+'</span><span class="sm">'+names+'</span><span class="sn2">'+tx(s.note)+'</span>';
   var simg=b.querySelector("img");simg._L=LOOKS[s.looks[0]];simg._dim=LOOKS[s.looks[0]].dim;cardImgs.push(simg);
   b.addEventListener("click",function(){goLook(s.looks[0]);});
   g2.appendChild(b);
  });
  body.appendChild(g2);
 }else if(key==="about"){
  $("#secTitle").textContent=S("secAbout");
  var rows=LOOKS.map(function(L){return '<div class="arow"><b>'+L.collab+'</b><span>'+L.season+' · '+tpl(S("pcs"),{n:L.items.length})+'</span></div>'}).join("");
  body.innerHTML='<div class="aboutWrap"><h2>'+S("aboutH")+'</h2><p>'+S("aboutP1")+'</p><p>'+S("aboutP2")+'</p><div class="aboutList">'+rows+'</div></div>';
 }
 openOverlay($("#secPanel"));
 fitCardImgs();
 $$("#secBody .scard").forEach(function(c,i){c.animate([{transform:"translateY(26px)",clipPath:"inset(0 0 100% 0)"},{transform:"translateY(0)",clipPath:"inset(0)"}],{duration:750,delay:i*60,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
 var aw=$("#secBody .aboutWrap");if(aw)aw.animate([{transform:"translateY(26px)",clipPath:"inset(0 0 100% 0)"},{transform:"translateY(0)",clipPath:"inset(0)"}],{duration:750,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});
}
$$("#indexSecNav .tlink").forEach(function(b){b.addEventListener("click",function(){
 /* Sections live inside the Index panel: clicking one closes the
    Index panel (openHome / openSection both call closeAll first)
    and navigates to that single view, marking it active in the row. */
 if(b.dataset.sec==="home"){openHome();return;}
 openSection(b.dataset.sec);
});});
$("#secClose").addEventListener("click",closeAll);
/* home \u2014 TWO real films, scrubbed by scroll. No cutouts, no frames.
   A tall track (720vh) holds a sticky stage; scroll position drives
   one eased playhead F in [0,5], mapped onto a 20-second timeline
   made of two real 10-second films played in order:
   \u00b7 segment 1 (media/a9b43571d91d.mp4) \u2014 steps 01\u201303: white mulberry
     silk satin flat on bluestone, checked by hand, stitched tight
     with the needle, then tied with the hook into fish-roe points,
     a wrapped stone and a wooden clip;
   \u00b7 segment 2 (media/8e556210e30c.mp4) \u2014 steps 04\u201306: the tied silk
     laid flat into the copper indigo pot, oxidising to indigo, the
     thread cut with scissors to reveal ice-crack and fish-roe, then
     the finished gown on its bluestone base beside the No. 027 card.
   The same silk carries through both films; the needle hands to the
   hook, the hook to the pot, the scissors to the gown. Scroll sets
   each film's currentTime directly, so the browser's own decoder
   produces the motion \u2014 smooth in both directions, never stepped.
   A short crossfade at the 10-second join hands the silk from one
   film to the next. Both films are complete photographs inside one
   framed box, so lights-off dims the whole frame evenly. The type
   keeps the per-step layouts (.lay-0\u20265): headline side, number
   position and size, and entrance direction all change per step,
   and the 01\u201306 rail swaps sides to sit opposite the headline.
   "Play the film" animates the scroll itself through the 20 seconds. */
var homeBuilt=false,storyF=0,storyD=0,storyT=0,storyP=0,storyRAF=0,STORY_N=6;
var REDUCED=window.matchMedia("(prefers-reduced-motion: reduce)").matches;
var STORY_DUR=20,SEG_DUR=10;
/* Discrete steps: each step owns one passage of the 20-second film —
   01 00:00–00:03 · 02 00:03–00:07 · 03 00:07–00:10 · 04 00:10–00:13 ·
   05 00:13–00:17 · 06 00:17–00:20. STEP_STARTS[i] is the film time
   step i seeks to and holds. Navigation is one input = one step.
   Passages always play at exactly 1.0×: a step change takes as many
   real seconds as the passage holds (3s or 4s) — the film is never
   sped up, never eased, never compressed into a shorter glide.
   ONE exception: returning to step 01. A glide whose destination
   is step 01 — the 01 pill, swiping back from step 02, a queued
   chain landing on 01, any back-to-start — is a fast rewind: a
   single eased glide of 0.8s straight back to 00:00, however far
   the film has travelled (see fastHome in startStepGlide). */
var STEP_STARTS=window.LOOKBOOK_DATA.step_starts;
/* the playhead: storyT is the film's own time in seconds (0…20),
   storyD is the passage axis the copy and the rail read (0…5), and
   storyP is how far through the runway the reader is (0…1). All
   three come from the scroll, so they stay locked to the picture. */
function filmTimeForF(f){
 if(f<=0)return STEP_STARTS[0];
 if(f>=STORY_N-1)return STEP_STARTS[STORY_N-1];
 var i=Math.floor(f),fr=f-i;
 return STEP_STARTS[i]+(STEP_STARTS[i+1]-STEP_STARTS[i])*fr;
}
function filmFForTime(t){
 if(t<=0)return 0;
 for(var i=0;i<STORY_N-1;i++){if(t<STEP_STARTS[i+1])return i+(t-STEP_STARTS[i])/(STEP_STARTS[i+1]-STEP_STARTS[i]);}
 return STORY_N-1;
}
var seg1=null,seg2=null,segsReady=false;
/* ——— 影片: 预加载完成后自动播放, 不被滚动锁定 ———
   两段影片接力成一条 20 秒时间线并循环: seg1 播到末尾前 0.9s 时
   seg2 从 0 起播并淡入, seg1 结束后 seg2 独占画面; seg2 播完
   回到 seg1。视频走自己的时间, 滚动只驱动文案 / rail / 相机,
   不再 pause、不再 seek —— 所以滚动时视频不会被卡住。 */
var filmAuto=false,filmActive=0,filmRAF=0,filmPaused=false,filmHeld=false;
/* 全局时间: seg1 拥有 [0,10), seg2 拥有 [10,20) */
function filmGlobalT(){
 if(!seg1||!seg2)return 0;
 var lt=(filmActive===1?seg2:seg1).currentTime||0;
 return filmActive===1?SEG_DUR+lt:lt;
}
function filmSyncOpacity(){
 if(!seg1||!seg2)return;
 /* seg1 最后 0.9s 内 seg2 淡入, 交接处不硬切 */
 var f=filmActive===1?1:clamp01(((seg1.currentTime||0)-(SEG_DUR-0.9))/0.9);
 seg2.style.opacity=f;
 seg1.style.opacity=1;
}
function filmHandoff(){
 /* seg1 结束 → seg2 接手 (seg2 已在播, 不重置时间) */
 filmActive=1;
 if(seg1&&!seg1.paused){try{seg1.pause();}catch(e){}}
 if(seg2&&seg2.paused){try{seg2.currentTime=0;}catch(e){}var pr=seg2.play();if(pr&&pr.catch)pr.catch(function(){});}
}
function filmRestart(){
 /* seg2 结束 → 回到 seg1 起点, 两段重新接力 */
 filmActive=0;
 if(seg2){if(!seg2.paused){try{seg2.pause();}catch(e){}}try{seg2.currentTime=0;}catch(e){}}
 if(seg1){try{seg1.currentTime=0;}catch(e){}var pr=seg1.play();if(pr&&pr.catch)pr.catch(function(){});}
}
/* 跳到全局时间 t (0…20): 选好段、定位、保持当前播放 / 暂停状态 */
function filmSeekTo(t){
 if(!seg1||!seg2)return;
 t=Math.max(0,Math.min(STORY_DUR-0.06,t));
 var toSeg2=t>=SEG_DUR,local=toSeg2?t-SEG_DUR:t;
 var v=toSeg2?seg2:seg1,o=toSeg2?seg1:seg2;
 filmActive=toSeg2?1:0;
 if(o&&!o.paused){try{o.pause();}catch(e){}}
 try{o.currentTime=0;}catch(e){}
 try{v.currentTime=local;}catch(e){}
 if(!filmPaused&&!filmHeld){var pr=v.play();if(pr&&pr.catch)pr.catch(function(){});}
 filmSyncOpacity();
}
/* 影片每帧驱动播放头: 文案 / rail / 进度条 / 相机全部跟着视频走 */
function filmTick(){
 filmRAF=requestAnimationFrame(filmTick);
 if(!seg1||!seg2)return;
 /* Home 面板没打开时不占资源 */
 var open=document.body.classList.contains("home-open");
 if(!open){if(!filmHeld){filmHeld=true;[seg1,seg2].forEach(function(v){if(v&&!v.paused){try{v.pause();}catch(e){}}});}return;}
 if(filmHeld){filmHeld=false;if(!filmPaused){var hv=filmActive===1?seg2:seg1;var hp=hv.play();if(hp&&hp.catch)hp.catch(function(){});}}
 if(!filmPaused){
  var v=filmActive===1?seg2:seg1;
  if(filmActive===0&&(seg1.currentTime||0)>=SEG_DUR-0.9&&seg2.paused){
   try{seg2.currentTime=0;}catch(e){}
   var p2=seg2.play();if(p2&&p2.catch)p2.catch(function(){});
  }
  if(v.ended||(v.currentTime||0)>=SEG_DUR-0.05){
   if(filmActive===1)filmRestart();else filmHandoff();
  }
 }
 filmSyncOpacity();
 storyPlayhead();
 renderStory();
}
function filmPause(){
 filmPaused=true;filmHeld=false;
 [seg1,seg2].forEach(function(v){if(v&&!v.paused){try{v.pause();}catch(e){}}});
}
function filmResume(){
 filmPaused=false;filmHeld=false;
 var v=filmActive===1?seg2:seg1;
 if(!v)return;
 var pr=v.play();if(pr&&pr.catch)pr.catch(function(){});
}
function setupFilms(){
 if(segsReady)return;segsReady=true;
 seg1=document.getElementById("filmSeg1");
 seg2=document.getElementById("filmSeg2");
 if(!seg1||!seg2)return;
 [seg1,seg2].forEach(function(v){
  /* 整段预加载: 播放时不再等网络 */
  v.preload="auto";v.muted=true;v.playsInline=true;v.loop=false;
  try{v.load();}catch(e){}
 });
 /* 数据够了就自动播放, 不再强制 pause */
 var start=function(){
  if(filmAuto)return;
  filmAuto=true;
  filmActive=0;
  var pr=seg1.play();if(pr&&pr.catch)pr.catch(function(){});
  if(!filmRAF)filmRAF=requestAnimationFrame(filmTick);
  /* 默认自动播放, 按钮此刻显示「暂停」 */
  var b=document.getElementById("filmPlay");if(b)b.textContent=S("pause");
 };
 if(seg1.readyState>=3)start();
 else{
  seg1.addEventListener("canplay",start,{once:true});
  seg1.addEventListener("loadeddata",start,{once:true});
 }
}
/* DIRS[i] = the direction step i's headline slides in from (the giant
   number enters from the opposite side); RAIL_SIDE[i] = which edge
   the 01\u201306 rail sits on for step i \u2014 always opposite the headline. */
var DIRS=window.LOOKBOOK_DATA.dirs;
function smooth01(t){t=t<0?0:t>1?1:t;return t*t*(3-2*t)}
function clamp01(v){return v<0?0:v>1?1:v}
function storyGeom(){
 var sc=document.getElementById("homeScroll"),track=document.getElementById("storyTrack");
 if(!sc||!track)return{sc:null,max:1,top:0};
 var sr=sc.getBoundingClientRect(),tr=track.getBoundingClientRect();
 return{sc:sc,top:tr.top-sr.top+sc.scrollTop,max:Math.max(1,track.offsetHeight-sc.clientHeight)};
}
/* ——— the scroll IS the playhead ———
   The story track is a tall runway and the stage is stuck inside it,
   so the reader's scroll position is the film's time: scroll down
   and the silk moves forward, scroll up and it runs backwards, frame
   for frame. Nothing eases and nothing chases — the playhead is the
   scroll, copied 1:1 on the next frame, so the film, the camera, the
   headline and the 01–06 rail are all direct functions of where the
   reader is and can never drift apart. */
var currentStep=0;
/* ——— 播放头 = 影片自己的时间 ———
   storyT 是影片全局时间 (0…20 秒), storyD 是文案 / rail 读的环节轴
   (0…5), storyP 是整条时间线的进度 (0…1)。三者都由 filmGlobalT()
   推出, 所以文案、rail、进度条和画面永远同步, 不会各走各的。 */
var storyT=0,storyP=0;
function storyPlayhead(){
 var t=filmGlobalT();
 storyT=t;
 storyP=clamp01(t/STORY_DUR);
 storyD=filmFForTime(t);
 storyF=storyD;
 currentStep=Math.max(0,Math.min(STORY_N-1,Math.round(storyD)));
}
/* 跳到某个环节的起始时间点 (STEP_STARTS[i]), 画面与文案一起到位 */
function scrollToStep(i){
 i=Math.max(0,Math.min(STORY_N-1,i));
 filmSeekTo(filmTimeForF(i));
 storyPlayhead();
 renderStory();
}
function scrollByStep(dir){scrollToStep(currentStep+dir);}
/* scrubFilms(t) \u2014 place the two films at global time t in [0,20].
   Segment 1 owns [0,10), segment 2 owns [10,20]; around the join the
   second film fades in over the first (9.55\u219210.45) so the silk is
   handed over, never hard-cut. A film's currentTime is only touched
   when the target has moved enough to matter, which keeps seeking
   smooth under the damped playhead. */
function seekTo(v,target,th){
 if(!v||v.readyState<1)return;
 target=Math.max(0,Math.min(SEG_DUR-0.05,target));
 if(Math.abs(v.currentTime-target)>(th||0.03)){
  try{v.currentTime=target;}catch(e){}
 }
}
function pauseVid(v){if(v&&!v.paused){try{v.pause();}catch(e){}}}
function playVid(v,rate){
 if(!v||v.readyState<2)return false;
 try{v.playbackRate=rate;}catch(e){}
 if(v.paused){var pr=v.play();if(pr&&pr.catch)pr.catch(function(){});}
 return true;
}
/* How a film reaches its moment depends on what the story is doing:
   gliding forward, the active film is PLAYED through the passage
   at playbackRate exactly 1.0 — real time, never sped up — so the
   hands, thread, dye and cloth are seen moving at their natural
   speed, never seeked across; if
   playback stalls or falls far behind, the driver drops to small
   incremental seeks instead of freezing. Gliding backward (a film
   cannot play in reverse) and at rest, films are positioned with
   incremental seeks: during a glide the target moves only ~0.05s
   per animation frame, so the decoder steps through the passage
   frame by frame instead of jumping across it. */
function scrubFilms(){
 /* 影片自己播放, 这里只同步两段之间的交叉淡变 */
 filmSyncOpacity();
}
/* renderStory() \u2014 every visual value is a pure function of the
   eased playhead F in [0,5], so scrolling up reverses the story
   exactly:
   \u00b7 the films: global time F/5\u00d720 across the two segments, each
     film seeked to its moment by scrubFilms
   \u00b7 the camera: one slow push-in (scale 1\u21921.09) and a gentle pan
     across the whole scroll, applied to the whole frame at once
   \u00b7 the type: every step has its own layout (.lay-0\u20265); the
     headline block slides along DIRS[i], the giant number from the
     opposite side, the paragraph trailing \u2014 no fixed template.
     The floating cards exist only inside step 06 and arrive late,
     staggered, once F passes 4.45
   \u00b7 the rail swaps sides to sit opposite the headline, fading
     through the swap. There is no time readout anywhere on the
     film — the step numbers and the pill are the only progress
     the viewer sees. */
function renderStory(){
 var f=storyD,act=Math.round(f),p=storyP;
 var stage=document.getElementById("storyStage");
 scrubFilms();
 var cam=document.getElementById("storyCam");
 if(cam&&stage){
  var sw=stage.clientWidth||1;
  /* push-in only, never a pan: the frame is full-bleed (inset:0), so
     any sideways shift would open an edge — a centred scale from
     1.02 to 1.10 keeps every side covered at every scroll position */
  cam.style.transform="scale("+(1.02+0.08*p)+")";
 }
 $$("#storyText .storyCopy").forEach(function(cp,i){
  var local=f-i,dir=DIRS[i];
  /* pure crossfade, no hold: opacity is a smooth triangular function
     of progress — 1 only at the exact centre instant, 0.5 where two
     steps meet, 0 a full step away — so the words never rest at a
     step and never wait for the film, or the film for them */
  cp.style.opacity=smooth01(clamp01(1-Math.abs(local)));
  cp.classList.toggle("live",i===act);
  var blur=Math.min(6,Math.abs(local)*5);
  var inn=cp.querySelector(".cp-in"),num=cp.querySelector(".cp-num");
  if(inn){inn.style.transform="translate("+(-dir.x*local*92)+"px,"+(dir.y*local*54)+"px)";inn.style.filter="blur("+blur+"px)";}
  if(num){num.style.transform="translate("+(dir.x*local*120)+"px,"+(-dir.y*local*70)+"px)";num.style.filter="blur("+blur+"px)";}
  if(i===5){
   var cA=cp.querySelector(".fc-a"),cB=cp.querySelector(".fc-b");
   var oA=clamp01((f-4.45)/0.45),oB=clamp01((f-4.62)/0.38);
   if(cA){cA.style.opacity=oA;cA.style.transform="translateY("+((1-oA)*30)+"px) rotate(-2deg)";}
   if(cB){cB.style.opacity=oB;cB.style.transform="translateY("+((1-oB)*-26)+"px) rotate(1.6deg)";}
  }
 });
 /* the rail is only an indicator: highlight + fill follow progress,
    it stays fixed on the right and never swaps sides, fades out or
    otherwise interrupts the flow between steps */
 $$("#storyRail .railItem").forEach(function(b,i){b.classList.toggle("on",i===act);});
 var rf=document.getElementById("railFill");
 if(rf)rf.style.height=(p*100)+"%";
 var fill=document.getElementById("storyProgFill");
 if(fill)fill.style.width=(p*100)+"%";
 var hint=document.getElementById("storyHint");
 if(hint)hint.style.opacity=f<0.25?(1-f*4):0;
 /* fullscreen-on-open: the header's visibility is a pure function
    of where the story stands — checked on every render, acted on
    only when it changes (see updateHomeChrome) */
 updateHomeChrome();
}
/* 滚动只负责页面滚动 (往 Made by Hand / The Looks 去), 不再驱动影片;
   播放头由 filmTick 每帧按影片时间推出。 */
function onStoryScroll(){
 updateHomeChrome();
}
function fitStory(){
 var sc=document.getElementById("homeScroll"),stage=document.getElementById("storyStage");
 if(sc&&stage)stage.style.height=sc.clientHeight+"px";
}
/* "Play the film" \u2014 animate the scroll itself from the current
   position to the end of the track, so the two films play through
   their twenty seconds in real time. Any manual scroll (wheel /
   touch / keys)
   hands control back at once. */
function stopFilmPlay(){
 /* 视频自动播放, 这个按钮只负责暂停 / 继续影片本身 */
 filmPause();
 var b=document.getElementById("filmPlay");if(b)b.textContent=S("playFilm");
}
function playFilm(){
 filmResume();
 var b=document.getElementById("filmPlay");if(b)b.textContent=S("pause");
}
/* ——— Made by Hand: the twin closed rings ———
   Each ring is a complete circle. Its rotor turns at one shared,
   slow, uniform rate (a full turn in 84 seconds, clockwise, no
   easing); every card is placed on the circle by rotate + radial
   translate and its inner counter-rotates by exactly the rotor
   angle plus its own slot angle, so image and label stay upright
   while they revolve. The two rings advance by the same increment
   on the same clock — same direction, same speed, in step. A
   per-ring pause flag is the only divergence: while the pointer
   rests on a ring's band or one of its cards, that ring's angle
   is simply not advanced, so it holds its exact position; the
   moment the pointer leaves, it resumes from where it stopped. */
var handRings=null,handInView=false,handMode="";
function renderHandRing(r){
 r.rotor.style.transform="rotate("+r.angle+"deg)";
 for(var i=0;i<r.cards.length;i++){var c=r.cards[i];c.inEl.style.transform="rotate("+(-(r.angle+c.a))+"deg)";}
}
/* visibility of one card at rotor angle p, sampled on its rim:
   a sample counts only inside the stage and outside the film. */
function handCardVis(r,W,H,occ,pDeg){
 var a=pDeg*Math.PI/180,x=r.cx+r.R*Math.sin(a),y=r.cy-r.R*Math.cos(a),cr=r.cardD/2*0.94;
 var vis=0,tot=0,i,px,py,t;
 for(i=-1;i<16;i++){
  if(i<0){px=x;py=y;}else{t=i/16*Math.PI*2;px=x+Math.cos(t)*cr;py=y+Math.sin(t)*cr;}
  tot++;
  if(px<0||py<0||px>W||py>H)continue;
  if(occ&&px>occ.x&&px<occ.x+occ.w&&py>occ.y&&py<occ.y+occ.h)continue;
  vis++;
 }
 return {f:vis/tot,x:x,y:y};
}
/* Solve the starting phase for one ring: scan one slot period and
   take the first phase that opens with exactly three cards fully
   visible on the inward arc and two half-peeking — one in the
   upper half, one in the lower — with every other card hidden
   behind the film or off the stage edge. Best score wins if no
   phase is exact. */
function solveHandPhase(r,W,H,occ){
 var n=r.cards.length,step=360/n,best=null,bestScore=-1e9,p,i;
 for(p=0;p<step;p+=0.25){
  var full=0,part=0,up=0,dn=0,score=0;
  for(i=0;i<n;i++){
   var s=handCardVis(r,W,H,occ,p+i*step);
   var inward=r.side<0?s.x>=r.cx-4:s.x<=r.cx+4;
   if(s.f>=0.90){if(inward)full++;else score-=60;}
   else if(s.f>0.15){part++;if(s.y<r.cy)up++;else dn++;}
  }
  score+=full*10+part*3+(up&&dn?4:0)-Math.abs(3-full)*6-Math.abs(2-part)*6;
  if(full===3&&part===2&&up>=1&&dn>=1){r.angle=p;return;}
  if(score>bestScore){bestScore=score;best=p;}
 }
 if(best!==null)r.angle=best;
}
function layoutHandRings(resolve){
 var stage=document.getElementById("handStage");
 if(!stage||!handRings)return;
 var mobile=window.matchMedia("(max-width: 900px)").matches;
 var mode=mobile?"m":"d";
 var frame=mobile?stage.querySelector(".handOrbits"):stage;
 if(!frame)return;
 var fr=frame.getBoundingClientRect();
 if(fr.width<40)return; /* panel not laid out yet — the observer retries */
 var occ=null;
 if(!mobile){
  var fw=stage.querySelector(".handFilmWrap");
  if(fw){var orc=fw.getBoundingClientRect();occ={x:orc.left-fr.left,y:orc.top-fr.top,w:orc.width,h:orc.height};}
 }
 handRings.forEach(function(r){
  var R,cx,cy;
  if(mobile){R=Math.min(fr.height*0.52,fr.width*0.335);cx=fr.width*(r.side<0?0.26:0.74);cy=fr.height/2;}
  else{
   /* v20 — back to the small v42 geometry (the v19/v43 rings at
      92% of the stage width are reverted): each ring is fitted
      to the open band between the stage edge and the film —
      radius the smaller of 31.25% of the stage height and 64%
      of that band, centre tucked at 19% of the band — so the
      two rings sit close to the central film, the gap between
      them is small again, the cards ride tight along the arc,
      and the phase solver below opens each ring on three full
      cards with two more half-peeking, as in v42. The film's
      occlusion box now comes from the .handCenter column's
      film wrap; its left edge is the same band edge v42 used. */
   var band=occ?occ.x:fr.width*0.32;R=Math.min(fr.height*0.3125,band*0.64);cy=fr.height/2;cx=r.side<0?band*0.19:fr.width-band*0.19;
  }
  r.cx=cx;r.cy=cy;r.R=R;r.frame=frame;
  r.cardD=r.cards.length?r.cards[0].el.offsetWidth:130;
  r.el.style.width=(R*2)+"px";r.el.style.height=(R*2)+"px";
  r.el.style.left=(cx-R)+"px";r.el.style.top=(cy-R)+"px";
  r.cards.forEach(function(c){c.el.style.transform="rotate("+c.a+"deg) translateY("+(-R)+"px)";});
  renderHandRing(r);
 });
 if(resolve||mode!==handMode){
  handMode=mode;
  handRings.forEach(function(r){solveHandPhase(r,fr.width,fr.height,occ);renderHandRing(r);});
 }
}
function setupHandRings(){
 if(handRings)return;
 var stage=document.getElementById("handStage");
 if(!stage)return;
 function mk(id,side){
  var el=document.getElementById(id);
  if(!el)return null;
  var cards=[];
  el.querySelectorAll(".orbitCard").forEach(function(c,i,all){
   cards.push({el:c,inEl:c.querySelector(".orbitCardIn"),a:i*360/all.length});
  });
  return {el:el,side:side,rotor:el.querySelector(".orbitRotor"),cards:cards,angle:0,paused:false,cx:0,cy:0,R:0,cardD:130,frame:null};
 }
 handRings=[mk("orbitL",-1),mk("orbitR",1)].filter(Boolean);
 if(!handRings.length)return;
 /* hover pause — the pointer resting on a ring's band or on any
    of its cards (cards sit on the band, so one distance test
    covers both) freezes that ring only; over the film or off the
    stage, both run. Touch pointers never pause. */
 stage.addEventListener("pointermove",function(e){
  if(e.pointerType&&e.pointerType!=="mouse"&&e.pointerType!=="pen")return;
  var overFilm=e.target&&e.target.closest?!!e.target.closest(".handFilmWrap"):false;
  handRings.forEach(function(r){
   if(overFilm||!r.frame){r.paused=false;return;}
   var rc=r.frame.getBoundingClientRect();
   var dx=e.clientX-rc.left-r.cx,dy=e.clientY-rc.top-r.cy;
   var d=Math.sqrt(dx*dx+dy*dy);
   r.paused=Math.abs(d-r.R)<=r.cardD*0.68;
  });
 });
 stage.addEventListener("pointerleave",function(){handRings.forEach(function(r){r.paused=false;});});
 if("IntersectionObserver" in window){
  var sio=new IntersectionObserver(function(es){
   es.forEach(function(en){handInView=en.intersectionRatio>0.02;if(handInView)layoutHandRings(false);});
  },{root:document.getElementById("homeScroll"),threshold:[0,0.05,0.3]});
  sio.observe(stage);
 }
 var rto=0;
 addEventListener("resize",function(){clearTimeout(rto);rto=setTimeout(function(){layoutHandRings(false);},180);});
 requestAnimationFrame(function(){requestAnimationFrame(function(){layoutHandRings(true);});});
 var last=0;
 function tick(ts){
  requestAnimationFrame(tick);
  if(!last)last=ts;
  var dt=Math.min(0.05,(ts-last)/1000);last=ts;
  if(!handInView||REDUCED)return;
  var adv=dt*360/84,i;
  for(i=0;i<handRings.length;i++){var r=handRings[i];if(!r.paused){r.angle=(r.angle+adv)%360;renderHandRing(r);}}
 }
 requestAnimationFrame(tick);
}
function buildHome(){
 if(homeBuilt)return;homeBuilt=true;
 setupFilms();
 /* Made by Hand: the heritage film plays only while it is on
    screen inside the Home scroller — muted, looping, nothing over
    the picture. Reduced motion leaves it parked on its poster. */
 var hv=document.getElementById("handFilm");
 if(hv){
  hv.muted=true;
  if(REDUCED){hv.removeAttribute("autoplay");hv.pause();}
  else if("IntersectionObserver" in window){
   var hio=new IntersectionObserver(function(es){
    es.forEach(function(en){
     if(en.intersectionRatio>=0.25){var pr=hv.play();if(pr&&pr.catch)pr.catch(function(){});}
     else if(!hv.paused)hv.pause();
    });
   },{root:document.getElementById("homeScroll"),threshold:[0,0.25,0.6]});
   hio.observe(hv);
  }
 }
 setupHandRings();
 var fp=document.getElementById("filmPlay");
 if(fp)fp.addEventListener("click",function(){if(filmPaused)playFilm();else stopFilmPlay();});
 var hsc=document.getElementById("homeScroll");
 if(hsc){
  /* ——— scroll is the input ———
     Nothing here is intercepted any more: the wheel, the trackpad
     and the finger all scroll the story natively, and the film is
     scrubbed by where that scroll is. A wheel tick during "Play
     the film" hands control back at once. */
  /* Keys: one press = one passage of the film. */
  document.addEventListener("keydown",function(e){
   if(!document.body.classList.contains("home-open"))return;
   if(e.key==="ArrowDown"||e.key==="ArrowRight"||e.key==="PageDown"){e.preventDefault();scrollByStep(1);}
   else if(e.key==="ArrowUp"||e.key==="ArrowLeft"||e.key==="PageUp"){e.preventDefault();scrollByStep(-1);}
  });
 }
 var sl=document.getElementById("storyLooks");
 LOOKS.forEach(function(L,li){
  var b=document.createElement("button");b.className="slook";b.dataset.clab=L.collab;
  b.innerHTML='<span class="slImg"><img src="'+URLS[li]+'" alt="'+L.collab+' look"></span><span class="slVeil"><span class="slN">'+L.collab+'</span><span class="slS">'+tpl(S("lookOf"),{s:L.season,n:"0"+(li+1)})+'</span><span class="slOpen">'+S("openInSlider")+'</span></span>';
  b.addEventListener("click",function(){
   /* touch: first tap reveals the name veil, second tap opens the look */
   if(window.matchMedia("(hover: none)").matches&&!b.classList.contains("tap")){
    $$("#storyLooks .slook").forEach(function(o){o.classList.remove("tap")});
    b.classList.add("tap");return;
   }
   goLook(li);
  });
  sl.appendChild(b);
 });
 $$("#storyRail .railItem").forEach(function(b){
  b.addEventListener("click",function(){scrollToStep(+b.dataset.step);});
 });
 var gg=document.getElementById("storyGoGown");
 if(gg)gg.addEventListener("click",function(){var s=document.getElementById("homeScroll");if(s)s.scrollTo({top:s.scrollHeight,behavior:REDUCED?"auto":"smooth"});});
 var hl=document.getElementById("homeToLooks");
 if(hl)hl.addEventListener("click",function(){closeAll();});
 var hc=document.getElementById("homeClose");
 if(hc)hc.addEventListener("click",closeAll);
 var sc=document.getElementById("homeScroll");
 if(sc)sc.addEventListener("scroll",onStoryScroll,{passive:true});
}
/* ——— language switching ———
   The choice is saved (localStorage "obverse-lang") and restored
   before first render by the i18n script, so the page opens in the
   chosen language. Switching re-renders every dynamic surface in
   place: static HTML goes through applyStaticLang, the stage
   hotspots are rebuilt from the same catalogue data (tx translates
   display only — the data itself stays English), and whichever
   panel is open — search, index, a section, the quick view — is
   refreshed, so nothing is left behind in the old language. */
var curSecKey=null,curMatIdx=-1;
function setLang(l){
 if(l!=="zh"&&l!=="de")l="en";
 LANG=l;
 try{localStorage.setItem("obverse-lang",l);}catch(e){}
 document.documentElement.lang=(l==="zh"?"zh-CN":l);
 applyStaticLang();
 LOOKS.forEach(function(L,li){buildHotspots(li);});
 layout();
 setInfo(curIdx);
 renderBag();
 $("#bagHead").textContent=S("bag")+" ("+bagCount()+")";
 if($("#search").classList.contains("on"))renderSearch($("#sInput").value);
 $$("#iGrid .icard").forEach(function(c,i){var m=c.querySelector(".imeta");if(m)m.innerHTML=LOOKS[i].collab+"<br>"+LOOKS[i].season+" · "+tpl(S("pcs"),{n:LOOKS[i].items.length});});
 if($("#secPanel").classList.contains("on")){if(curMatIdx>=0)openMaterial(curMatIdx);else if(curSecKey)openSection(curSecKey);}
 var qv=$("#qv");
 if(qvItem&&(qv.classList.contains("on")||qv.classList.contains("prep"))){
  $("#qvName").textContent=tx(qvItem.name);
  $("#accComp").textContent=tx(qvItem.comp);
  $("#qvColour").textContent=tx(qvItem.cw[qvCW].n);
  renderQVTags();updateQVDesc();updateQVPrice();
 }
 renderContact();
 var fp=document.getElementById("filmPlay");if(fp)fp.textContent=filmPaused?S("playFilm"):S("pause");
 var lb=$("#lampBtn");lb.dataset.clab=lightsOn?S("lightsOff"):S("lightsOn");lb.setAttribute("aria-label",lightsOn?S("lampOffAria"):S("lampOnAria"));
}
function openHome(){
 closeAll();
 buildHome();
 document.body.classList.add("home-open");
 document.body.classList.add("view-open");
 $$("#indexSecNav .tlink").forEach(function(b){b.classList.toggle("on",b.dataset.sec==="home")});
 var panel=$("#homePanel");panel.style.display="flex";void panel.offsetWidth;
 requestAnimationFrame(function(){requestAnimationFrame(function(){panel.classList.add("on");});});
 var sc=document.getElementById("homeScroll");
 if(sc)sc.scrollTop=0;
 storyF=0;storyD=0;storyT=0;storyP=0;currentStep=0;
 chromePeek=false;clearTimeout(peekTimer);
 fitStory();
 renderStory();
 updateHomeChrome();
}
/* ——— fullscreen on open: header visibility ———
   The opening moment is step 01 with the Home scroller at the
   very top. There, and only there, body.home-fs hides the header
   (and the panel's own head) so the film is the whole screen.
   chromePeek is the one exception: the pointer or a tap reaching
   the very top edge summons the header as a floating bar over
   the still-fullscreen film; it withdraws when the pointer
   leaves the top or after a few idle seconds. Any step forward
   or any scroll toward Made by Hand / The Looks ends the
   opening moment — the header slides in for good and the stage
   reflows under it; coming back to step 01 at the top hides it
   again. updateHomeChrome is called from renderStory (every
   glide frame) and from the scroll guard, and only touches the
   DOM when the state actually flips; on a flip it keeps refitting
   the stage through the half-second chrome transition so the
   film never jumps. */
var chromePeek=false,peekTimer=0;
function refitStorySoon(){
 var t0=performance.now();
 (function loop(){
  fitStory();
  if(performance.now()-t0<580)requestAnimationFrame(loop);
 })();
}
function updateHomeChrome(){
 var open=document.body.classList.contains("home-open");
 var sc=document.getElementById("homeScroll");
 /* 播放头已改由影片时间驱动, 这里只看滚动位置: 面板刚打开还没滚动时
    隐藏 header (开场全屏), 一旦往下滚就把它放回来。 */
 var atTop=open&&(!sc||sc.scrollTop<=2);
 if(!atTop&&chromePeek){chromePeek=false;clearTimeout(peekTimer);}
 var hide=atTop&&!chromePeek;
 var was=document.body.classList.contains("home-fs");
 document.body.classList.toggle("home-fs",hide);
 document.body.classList.toggle("chrome-peek",atTop&&chromePeek);
 if(hide!==was&&open)refitStorySoon();
}
function setPeek(on){
 chromePeek=!!on;
 clearTimeout(peekTimer);
 if(chromePeek)peekTimer=setTimeout(function(){chromePeek=false;updateHomeChrome();},4200);
 updateHomeChrome();
}
(function(){
 var te=document.getElementById("topEdge"),nv=document.getElementById("topnav");
 if(te){
  te.addEventListener("pointerenter",function(){if(document.body.classList.contains("home-fs"))setPeek(true);});
  te.addEventListener("pointerdown",function(){if(document.body.classList.contains("home-fs"))setPeek(true);});
 }
 if(nv){
  nv.addEventListener("pointerenter",function(){clearTimeout(peekTimer);});
  nv.addEventListener("pointerleave",function(){
   if(!chromePeek)return;
   clearTimeout(peekTimer);
   peekTimer=setTimeout(function(){chromePeek=false;updateHomeChrome();},700);
  });
 }
 document.addEventListener("pointermove",function(e){
  if(!chromePeek)return;
  if(e.clientY>72){
   clearTimeout(peekTimer);
   peekTimer=setTimeout(function(){
    var nav=document.getElementById("topnav");
    if(chromePeek&&!(nav&&nav.matches(":hover"))){chromePeek=false;updateHomeChrome();}
   },650);
  }else clearTimeout(peekTimer);
 },{passive:true});
})();
addEventListener("resize",function(){if(document.body.classList.contains("home-open")){fitStory();onStoryScroll();}});
/* fullscreen */
function toggleFS(){
 document.body.classList.toggle("fs");var on=document.body.classList.contains("fs");
 var b=$("#fsBtn");if(b){b.animate([{transform:"translateY(0)"},{transform:"translateY(-110%)"}],{duration:240,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"}).onfinish=function(){b.textContent=on?"Exit fullscreen":"Fullscreen";b.animate([{transform:"translateY(110%)"},{transform:"translateY(0)"}],{duration:400,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});};}
 setTimeout(fitWordmark,60);
}
var fsBtnEl=$("#fsBtn");if(fsBtnEl)fsBtnEl.addEventListener("click",toggleFS);
/* lights off — pull-cord lamp */
var lightsOn=true,lampDrag=null,lampPulled=false;
function toggleLights(animatePull){
 lightsOn=!lightsOn;document.body.classList.toggle("dark",!lightsOn);
 var btn=$("#lampBtn");btn.dataset.clab=lightsOn?S("lightsOff"):S("lightsOn");
 btn.setAttribute("aria-label",lightsOn?S("lampOffAria"):S("lampOnAria"));
 if(animatePull){$("#lampBtn .lampIn").animate([{transform:"translateY(0)"},{transform:"translateY(7px)",offset:.35},{transform:"translateY(0)"}],{duration:480,easing:"cubic-bezier(.16,1,.3,1)"});}
 setTimeout(fitWordmark,60);
}
var lampBtnEl=$("#lampBtn");
lampBtnEl.addEventListener("pointerdown",function(e){lampDrag={y:e.clientY,dy:0};});
lampBtnEl.addEventListener("pointermove",function(e){if(!lampDrag)return;lampDrag.dy=Math.max(0,Math.min(16,e.clientY-lampDrag.y));$("#lampBtn .lampIn").style.transform="translateY("+lampDrag.dy+"px)";});
lampBtnEl.addEventListener("pointerup",function(){if(!lampDrag)return;var dy=lampDrag.dy;lampDrag=null;$("#lampBtn .lampIn").style.transform="";if(dy>9){lampPulled=true;toggleLights(false);setTimeout(function(){lampPulled=false},400);}});
lampBtnEl.addEventListener("pointercancel",function(){lampDrag=null;$("#lampBtn .lampIn").style.transform="";});
lampBtnEl.addEventListener("click",function(){if(lampPulled)return;toggleLights(true);});
/* cursor */
var curEl=$("#cur"),curLab=$("#curLab");
function setCurLabel(t,on){if(on&&t){curLab.textContent=t;curLab.classList.add("on")}else curLab.classList.remove("on")}
function moveCursor(e){curEl.style.left=e.clientX+"px";curEl.style.top=e.clientY+"px";
 var hov=e.target.closest("button,a,.tag,.chip,.icard,.sres,.dotbtn,[role=button],summary,input");
 curEl.classList.toggle("ring",!!hov);
 var labEl=e.target.closest("[data-clab]");
 if(!dragging){if(labEl)setCurLabel(labEl.dataset.clab,true);else if(e.target.closest("#stage"))setCurLabel(S("drag"),true);else setCurLabel("",false);}
}
document.addEventListener("pointerdown",function(){curEl.classList.add("down")});
document.addEventListener("pointerup",function(){curEl.classList.remove("down")});
/* tag hover close others on touch tap handled by pointerover */
/* resize */
var rzT;addEventListener("resize",function(){clearTimeout(rzT);rzT=setTimeout(function(){layout();fitCardImgs();},60);});
/* intro */
var REC=location.search.indexOf("rec")>-1;if(REC)document.body.classList.add("rec");
function reveal(){
 revealed=true;
 setWordmark(LOOKS[0].collab.toUpperCase());setInfo(0);setReels(0,false);$("#progFill").style.transform="scaleX("+(1/LOOKS.length)+")";layout();renderBag();
 var fig=LOOKS[0]._fig;
 fig.animate([{transform:"translateY(14vh) scale(1.08)"},{transform:"translateY(0) scale(1)"}],{duration:1500,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});
 $$("#wordmark .ch i").forEach(function(el,i){el.animate([{transform:"translateY(105%)"},{transform:"translateY(0)"}],{duration:900,delay:i*40,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
 $$("#topnav .ni > span").forEach(function(el,i){el.animate([{transform:"translateY(-120%)"},{transform:"translateY(0)"}],{duration:700,delay:100+i*50,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
 [$("#counter"),$("#prog")].forEach(function(el,i){el.animate([{clipPath:"inset(0 100% 0 0)"},{clipPath:"inset(0)"}],{duration:900,delay:250+i*80,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
 $$("#info .il > span, #info .il.total").forEach(function(el,i){el.animate([{transform:"translateY(110%)"},{transform:"translateY(0)"}],{duration:760,delay:300+i*55,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
 [$("#mark"),$("#hint"),$("#prevBtn"),$("#nextBtn")].forEach(function(el,i){if(el)el.animate([{clipPath:"inset(100% 0 0 0)"},{clipPath:"inset(0)"}],{duration:800,delay:450+i*70,easing:"cubic-bezier(.16,1,.3,1)",fill:"backwards"});});
 setTimeout(function(){hsIn(0,0)},900);
 setTimeout(function(){fig.getAnimations().forEach(function(a){a.cancel()});fig.style.transform="";fig.style.clipPath="";},1600);
 /* Home is the front door: the story page opens over the slider on load.
    Closing it (✕, View the looks, any look row) returns to the slider. */
 setTimeout(function(){openHome();},750);
}
function intro(){
 if(REC){$("#loader").style.display="none";reveal();return;}
 var lw=$("#loadWord");"缬岚 XIELAN".split("").forEach(function(c){var s=document.createElement("span");s.className="lch";s.innerHTML="<i>"+c+"</i>";lw.appendChild(s);});
 $$("#loadWord i").forEach(function(el,i){el.animate([{transform:"translateY(110%)"},{transform:"translateY(0)"}],{duration:700,delay:80+i*45,easing:"cubic-bezier(.16,1,.3,1)",fill:"forwards"});});
 var num=$("#loadNum"),t0=performance.now();
 (function cnt(t){var p=Math.min(1,(t-t0)/900);num.textContent=("00"+Math.round(p*100)).slice(-3);if(p<1)requestAnimationFrame(cnt)})(t0);
 setTimeout(function(){
  $$("#loadWord i").forEach(function(el,i){el.animate([{transform:"translateY(0)"},{transform:"translateY(-110%)"}],{duration:500,delay:i*30,easing:"cubic-bezier(.7,0,.84,0)",fill:"forwards"});});
  var ld=$("#loader");ld.animate([{clipPath:"inset(0)"},{clipPath:"inset(0 0 100% 0)"}],{duration:1000,easing:"cubic-bezier(.77,0,.18,1)",fill:"forwards"});
  setTimeout(reveal,450);
  setTimeout(function(){ld.style.display="none"},1100);
 },1050);
}
/* preload then intro */
var loaded=0,introDone=false,revealed=false;
function startIntro(){if(introDone)return;introDone=true;try{intro();}catch(e){var ld=$("#loader");if(ld)ld.style.display="none";if(!revealed)reveal();}}
URLS.forEach(function(u){var im=new Image();im.onload=im.onerror=function(){loaded++;if(loaded===URLS.length)startIntro();};im.src=u;});
/* colourway photographs warm up in the background so a swatch click is instant */
setTimeout(function(){LOOKS.forEach(function(L,li){L.items[0].cw.forEach(function(cw){if(cw.img){var im=new Image();im.src=cw.img;}});});},1800);
setTimeout(startIntro,1500);
/* watchdog: the loader must never trap the page */
setTimeout(function(){startIntro();setTimeout(function(){var ld=$("#loader");if(ld)ld.style.display="none";if(!revealed)reveal();},2900);},3400);
layout();
