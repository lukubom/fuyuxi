/* 缬岚 XIELAN 管理后台前端 (单页应用, 无构建, 纯原生 JS).
   三个视图按路径切换: /admin 列表, /admin/products/new 新建,
   /admin/products/<id>/edit 编辑. 所有数据走 /api/admin/*,
   数据库是唯一事实来源. */
(function () {
  "use strict";

  var noticeEl = document.getElementById("notice");

  /* 站点根路径: location 里 /admin 之前的挂载前缀 (根挂载时为空).
     后台所有接口、跳转、图片路径都经 sitePath() 拼, 子路径挂载也不坏. */
  var APP_ROOT = (location.pathname.match(/^(.*)\/admin(\/|$)/) || ["", ""])[1];
  function sitePath(path) { return APP_ROOT + path; }

  /* CSRF: 后端在 GET /admin/login 与 GET /admin 时种非 HttpOnly 的
     csrf_token cookie; 写接口 (POST/PATCH/DELETE /api/admin/*) 要带
     X-CSRF-Token 请求头. 没种 cookie 时不带头 (兼容未上 CSRF 的后端). */
  function getCookie(name) {
    var prefix = name + "=";
    var parts = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < parts.length; i++) {
      var part = parts[i].trim();
      if (part.indexOf(prefix) === 0) { return decodeURIComponent(part.slice(prefix.length)); }
    }
    return "";
  }

  function esc(value) {
    return String(value == null ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }

  function showNotice(message, isError) {
    noticeEl.textContent = message;
    noticeEl.hidden = false;
    noticeEl.classList.toggle("admin-notice-error", !!isError);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function hideNotice() { noticeEl.hidden = true; }

  /* 后台接口调用: 未登录 (401) 时回登录页; 业务错误抛 Error(message).
     非 JSON / 非 2xx 的返回给友好提示, 不把原始 SyntaxError 抛给用户;
     错误上挂 .status, 供调用方按状态码做回落 (如 PATCH status 不支持时回落到 POST /status). */
  function api(method, path, body) {
    var options = { method: method, credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }
    if (method !== "GET") {
      var csrf = getCookie("csrf_token");
      if (csrf) { options.headers["X-CSRF-Token"] = csrf; }
    }
    return fetch(path, options).then(function (response) {
      if (response.status === 401) {
        location.href = sitePath("/admin/login");
        var loginErr = new Error("Login required.");
        loginErr.status = 401;
        throw loginErr;
      }
      return response.text().then(function (text) {
        var payload = null;
        try { payload = text ? JSON.parse(text) : null; } catch (e) { payload = null; }
        if (!response.ok) {
          var httpErr = new Error((payload && payload.message) ||
            ("Request failed: HTTP " + response.status));
          httpErr.status = response.status;
          throw httpErr;
        }
        if (!payload || payload.code !== 0) {
          var apiErr = new Error((payload && payload.message) ||
            ("Request failed: " + response.status));
          apiErr.status = response.status;
          throw apiErr;
        }
        return payload.data;
      });
    });
  }

  /* 上架/下架: 首选 PATCH /api/admin/looks/<id> {status}; 后端暂不
     支持时 (400/404/405, 如旧版只认 POST /status) 回落到旧接口. */
  function setLookStatus(lookId, next) {
    return api("PATCH", sitePath("/api/admin/looks/") + encodeURIComponent(lookId),
      { status: next }).then(function (updated) {
      if (updated && updated.status === next) { return updated; }
      return api("POST", sitePath("/api/admin/looks/") + encodeURIComponent(lookId) + "/status",
        { status: next });
    }).catch(function (err) {
      if (err && err.status === 401) { throw err; }
      return api("POST", sitePath("/api/admin/looks/") + encodeURIComponent(lookId) + "/status",
        { status: next });
    });
  }

  /* 上传图片: 返回数据库用的相对路径 assets/uploads/<文件名>. */
  function uploadImage(file) {
    var form = new FormData();
    form.append("file", file);
    var headers = {};
    var csrf = getCookie("csrf_token");
    if (csrf) { headers["X-CSRF-Token"] = csrf; }
    return fetch(sitePath("/api/admin/upload"), { method: "POST", body: form, headers: headers, credentials: "same-origin" })
      .then(function (response) {
        if (response.status === 401) {
          location.href = sitePath("/admin/login");
          var loginErr = new Error("Login required.");
          loginErr.status = 401;
          throw loginErr;
        }
        return response.text().then(function (text) {
          var payload = null;
          try { payload = text ? JSON.parse(text) : null; } catch (e) { payload = null; }
          if (!response.ok) {
            var httpErr = new Error((payload && payload.message) ||
              ("Upload failed: HTTP " + response.status));
            httpErr.status = response.status;
            throw httpErr;
          }
          if (!payload || payload.code !== 0) {
            throw new Error((payload && payload.message) || "Upload failed.");
          }
          return payload.data.path;
        });
      });
  }

  /* 后端上传限制 (见 backend/admin.py): 只收 webp/jpg/jpeg/png, 单文件上限 10 MB.
     accept 属性拦不住改后缀的文件, 上传前先在客户端验一遍. */
  var UPLOAD_EXTENSIONS = ["webp", "jpg", "jpeg", "png"];
  var UPLOAD_MAX_BYTES = 10 * 1024 * 1024;
  function checkUploadFile(file) {
    var ext = (file.name.split(".").pop() || "").toLowerCase();
    if (UPLOAD_EXTENSIONS.indexOf(ext) === -1) {
      return "只支持 webp / jpg / jpeg / png 图片。";
    }
    if (file.size > UPLOAD_MAX_BYTES) {
      return "图片太大, 单文件上限 10 MB。";
    }
    if (file.size === 0) {
      return "文件是空的, 请重新选择。";
    }
    return "";
  }

  /* 文件选择框 + 路径输入框联动: 选文件即上传, 路径写回输入框. */
  function bindUpload(fileInput, pathInput, onPath) {
    if (!fileInput || !pathInput) { return; }
    fileInput.addEventListener("change", function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) { return; }
      var problem = checkUploadFile(file);
      if (problem) {
        showNotice(problem, true);
        fileInput.value = "";
        return;
      }
      fileInput.disabled = true;
      uploadImage(file).then(function (path) {
        pathInput.value = path;
        if (onPath) { onPath(path); }
      }).catch(function (err) {
        showNotice(err.message, true);
      }).finally(function () {
        fileInput.disabled = false;
        fileInput.value = "";
      });
    });
  }

  /* ---- 圈选区域: canvas 盖在照片上, 拖动框选, 点框选中 ----
     Pointer Events (pointerdown/move/up) 同时覆盖鼠标与触屏;
     canvas 上 touch-action:none 只留在 canvas 上, 不扩到整页. */
  function RegionTagger(container, imageUrl, initialRegions, colourways) {
    this.regions = (initialRegions || []).map(function (r) {
      return { x: +r.x, y: +r.y, w: +r.w, h: +r.h,
               part: r.part || "", fabric: r.fabric || "",
               color: r.color || "", note: r.note || "",
               colourway_id: r.colourway_id || null,
               colourway_tmp_id: r.colourway_tmp_id || null, id: r.id || null };
    });
    this.selected = -1;
    this.imageUrl = imageUrl || "";
    this.colourways = colourways || []; // [{id, name}] 或 [{tmp_id, name}]
    this.drag = null;
    this.build(container);
    if (this.imageUrl) { this.setImage(this.imageUrl); }
  }

  /* 区域所属配色下拉框的选项值: "" = 整件; "id:<n>" = 已保存的配色;
     "tmp:<tmp_id>" = 新建流程里尚未保存的配色. */
  RegionTagger.prototype.colourwayOptionValue = function (r) {
    if (r.colourway_id !== null && r.colourway_id !== undefined) { return "id:" + r.colourway_id; }
    if (r.colourway_tmp_id) { return "tmp:" + r.colourway_tmp_id; }
    return "";
  };

  RegionTagger.prototype.colourwayLabel = function (r) {
    for (var i = 0; i < this.colourways.length; i++) {
      var cw = this.colourways[i];
      if ((cw.id !== undefined && r.colourway_id !== null && cw.id === r.colourway_id) ||
          (cw.tmp_id && r.colourway_tmp_id && cw.tmp_id === r.colourway_tmp_id)) {
        return cw.name;
      }
    }
    return "";
  };

  /* 新建流程里配色行增减时同步选项; 已指到被删配色的区域回到整件. */
  RegionTagger.prototype.setColourways = function (colourways) {
    this.colourways = colourways || [];
    var self = this;
    this.regions.forEach(function (r) {
      if (r.colourway_id !== null || r.colourway_tmp_id) {
        var value = self.colourwayOptionValue(r);
        var found = self.colourways.some(function (cw) {
          return (cw.id !== undefined && value === "id:" + cw.id) ||
            (cw.tmp_id && value === "tmp:" + cw.tmp_id);
        });
        if (!found) { r.colourway_id = null; r.colourway_tmp_id = null; }
      }
    });
    if (this.selected >= 0) { this.fillForm(this.regions[this.selected]); }
    this.renderList();
  };

  /* 服务端返回的区域列表 (含新 id) 替换本地列表, 避免旧 id 残留. */
  RegionTagger.prototype.setRegions = function (regions) {
    this.regions = (regions || []).map(function (r) {
      return { x: +r.x, y: +r.y, w: +r.w, h: +r.h,
               part: r.part || "", fabric: r.fabric || "",
               color: r.color || "", note: r.note || "",
               colourway_id: r.colourway_id || null,
               colourway_tmp_id: r.colourway_tmp_id || null, id: r.id || null };
    });
    this.select(-1);
  };

  RegionTagger.prototype.build = function (container) {
    var self = this;
    container.innerHTML = "";
    var wrap = document.createElement("div");
    wrap.className = "tagger";
    var stage = document.createElement("div");
    stage.className = "tagger-stage";
    this.img = document.createElement("img");
    this.img.alt = "造型主图 (圈选区域用)";
    this.canvas = document.createElement("canvas");
    stage.appendChild(this.img);
    stage.appendChild(this.canvas);
    this.ctx = this.canvas.getContext("2d");
    var side = document.createElement("div");
    side.className = "tagger-side";
    side.innerHTML =
      '<h3>区域列表</h3>' +
      '<ul class="tagger-regions"></ul>' +
      '<p class="tagger-empty">在照片上拖动 (鼠标或触屏) 画框, 画好后在右侧填信息。</p>' +
      '<p class="tagger-hint" hidden></p>' +
      '<div class="tagger-form" hidden>' +
      '<h3>选中区域</h3>' +
      '<label>部位 (part)<input data-field="part" maxlength="64" placeholder="如 袖口"></label>' +
      '<label>面料 (fabric)<input data-field="fabric" maxlength="255" placeholder="如 香云纱"></label>' +
      '<label>颜色 (color)<input data-field="color" maxlength="64" placeholder="如 靛蓝"></label>' +
      '<label>备注 (note, 可选)<textarea data-field="note" rows="2"></textarea></label>' +
      '<label>所属配色 (colourway, 不选则为整件)<select data-field="colourway"></select></label>' +
      '<button type="button" class="admin-btn admin-btn-danger" data-action="delete-region">删除该区域</button>' +
      '</div>';
    this.listEl = side.querySelector(".tagger-regions");
    this.emptyEl = side.querySelector(".tagger-empty");
    this.hintEl = side.querySelector(".tagger-hint");
    this.formEl = side.querySelector(".tagger-form");
    wrap.appendChild(stage);
    wrap.appendChild(side);
    container.appendChild(wrap);

    this.img.addEventListener("load", function () { self.sizeCanvas(); self.draw(); });
    this.img.addEventListener("error", function () {
      showNotice("主图加载失败, 请检查图片路径是否正确。", true);
    });
    window.addEventListener("resize", function () { self.sizeCanvas(); self.draw(); });
    this.canvas.addEventListener("pointerdown", function (e) { self.onDown(e); });
    this.canvas.addEventListener("pointermove", function (e) { self.onMove(e); });
    this.canvas.addEventListener("pointerup", function () { self.onUp(); });
    this.canvas.addEventListener("pointercancel", function () { self.onUp(); });
    this.listEl.addEventListener("click", function (e) {
      var li = e.target.closest("li[data-index]");
      if (li) { self.select(+li.getAttribute("data-index")); }
    });
    this.formEl.addEventListener("input", function (e) {
      var field = e.target.getAttribute("data-field");
      if (field && field !== "colourway" && self.selected >= 0) {
        self.regions[self.selected][field] = e.target.value;
        self.renderList();
      }
    });
    this.formEl.addEventListener("change", function (e) {
      var field = e.target.getAttribute("data-field");
      if (field === "colourway" && self.selected >= 0) {
        var value = e.target.value;
        var r = self.regions[self.selected];
        r.colourway_id = null; r.colourway_tmp_id = null;
        if (value.indexOf("id:") === 0) { r.colourway_id = parseInt(value.slice(3), 10); }
        else if (value.indexOf("tmp:") === 0) { r.colourway_tmp_id = value.slice(4); }
        self.renderList();
      }
    });
    this.formEl.querySelector('[data-action="delete-region"]').addEventListener("click", function () {
      if (self.selected >= 0) {
        self.regions.splice(self.selected, 1);
        self.select(-1);
      }
    });
    this.fillColourwayOptions();
    this.renderList();
  };

  RegionTagger.prototype.fillColourwayOptions = function () {
    var select = this.formEl.querySelector('[data-field="colourway"]');
    if (!select) { return; }
    var html = '<option value="">整件 (不指配色)</option>';
    this.colourways.forEach(function (cw) {
      var value = cw.id !== undefined ? "id:" + cw.id : "tmp:" + cw.tmp_id;
      html += '<option value="' + esc(value) + '">' + esc(cw.name) + "</option>";
    });
    select.innerHTML = html;
  };

  RegionTagger.prototype.fillForm = function (r) {
    var form = this.formEl;
    ["part", "fabric", "color", "note"].forEach(function (field) {
      form.querySelector('[data-field="' + field + '"]').value = r[field] || "";
    });
    this.fillColourwayOptions();
    form.querySelector('[data-field="colourway"]').value = this.colourwayOptionValue(r);
  };

  RegionTagger.prototype.setImage = function (url) {
    this.imageUrl = url;
    this.img.src = sitePath("/" + String(url).replace(/^\//, ""));
  };

  /* HiDPI: canvas 按 devicePixelRatio 放大 backing store, 绘制仍用
     CSS 像素坐标 (存在 this.viewW/viewH), 视网膜屏上框线不糊. */
  RegionTagger.prototype.sizeCanvas = function () {
    var w = this.img.clientWidth, h = this.img.clientHeight;
    if (!w || !h) { return; }
    var dpr = window.devicePixelRatio || 1;
    this.canvas.width = Math.round(w * dpr);
    this.canvas.height = Math.round(h * dpr);
    this.canvas.style.width = w + "px";
    this.canvas.style.height = h + "px";
    this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.viewW = w;
    this.viewH = h;
  };

  RegionTagger.prototype.toPercent = function (event) {
    var rect = this.canvas.getBoundingClientRect();
    return {
      x: (event.clientX - rect.left) / rect.width * 100,
      y: (event.clientY - rect.top) / rect.height * 100
    };
  };

  RegionTagger.prototype.hitTest = function (p) {
    for (var i = this.regions.length - 1; i >= 0; i--) {
      var r = this.regions[i];
      if (p.x >= r.x && p.x <= r.x + r.w && p.y >= r.y && p.y <= r.y + r.h) { return i; }
    }
    return -1;
  };

  RegionTagger.prototype.onDown = function (event) {
    if (!this.imageUrl) { return; }
    event.preventDefault();
    try { this.canvas.setPointerCapture(event.pointerId); } catch (e) { /* 旧浏览器没有也无妨 */ }
    var p = this.toPercent(event);
    var hit = this.hitTest(p);
    if (hit >= 0) {
      this.select(hit);
      this.drag = { mode: "move", index: hit, startX: p.x, startY: p.y,
                    orig: Object.assign({}, this.regions[hit]) };
    } else {
      this.drag = { mode: "draw", startX: p.x, startY: p.y, curX: p.x, curY: p.y };
    }
  };

  RegionTagger.prototype.onMove = function (event) {
    if (!this.drag) { return; }
    var p = this.toPercent(event);
    if (this.drag.mode === "draw") {
      this.drag.curX = p.x; this.drag.curY = p.y;
    } else {
      var r = this.regions[this.drag.index];
      var dx = p.x - this.drag.startX, dy = p.y - this.drag.startY;
      r.x = Math.min(100 - r.w, Math.max(0, this.drag.orig.x + dx));
      r.y = Math.min(100 - r.h, Math.max(0, this.drag.orig.y + dy));
    }
    this.draw();
  };

  RegionTagger.prototype.onUp = function () {
    if (!this.drag) { return; }
    if (this.drag.mode === "draw") {
      var x = Math.min(this.drag.startX, this.drag.curX);
      var y = Math.min(this.drag.startY, this.drag.curY);
      var w = Math.abs(this.drag.curX - this.drag.startX);
      var h = Math.abs(this.drag.curY - this.drag.startY);
      if (w > 1 && h > 1) {
        this.regions.push({ x: +x.toFixed(2), y: +y.toFixed(2),
                            w: +w.toFixed(2), h: +h.toFixed(2),
                            part: "", fabric: "", color: "", note: "",
                            colourway_id: null, colourway_tmp_id: null, id: null });
        this.hintEl.hidden = true;
        this.select(this.regions.length - 1);
      } else {
        /* 框太小会被丢掉不是 bug: 明确告诉用户, 别让它静默消失. */
        this.hintEl.textContent = "框太小了, 请拖一个更大的框 (宽、高都要超过图片的 1%)。";
        this.hintEl.hidden = false;
      }
    } else {
      var r = this.regions[this.drag.index];
      r.x = +r.x.toFixed(2); r.y = +r.y.toFixed(2);
    }
    this.drag = null;
    this.draw();
  };

  RegionTagger.prototype.select = function (index) {
    this.selected = index;
    this.renderList();
    var form = this.formEl;
    if (index < 0) { form.hidden = true; return; }
    form.hidden = false;
    this.fillForm(this.regions[index]);
    this.draw();
  };

  RegionTagger.prototype.renderList = function () {
    var self = this;
    this.emptyEl.hidden = this.regions.length > 0;
    this.listEl.innerHTML = this.regions.map(function (r, i) {
      var label = r.part || ("区域 " + (i + 1));
      var extra = [r.fabric, r.color, self.colourwayLabel(r)].filter(Boolean).join(" · ");
      return '<li data-index="' + i + '" aria-selected="' + (i === self.selected) + '">' +
        esc(label) + (extra ? " — " + esc(extra) : "") +
        ' <span class="admin-muted">(' + r.x + "%, " + r.y + "%, " + r.w + "×" + r.h + ")</span></li>";
    }).join("");
    if (this.selected >= this.regions.length) { this.select(-1); }
    this.draw();
  };

  RegionTagger.prototype.draw = function () {
    var ctx = this.ctx;
    if (!ctx || !this.viewW) { return; }
    ctx.clearRect(0, 0, this.viewW, this.viewH);
    var self = this;
    this.regions.forEach(function (r, i) {
      var px = r.x / 100 * self.viewW, py = r.y / 100 * self.viewH;
      var pw = r.w / 100 * self.viewW, ph = r.h / 100 * self.viewH;
      ctx.fillStyle = i === self.selected ? "rgba(160,44,34,.18)" : "rgba(20,82,74,.15)";
      ctx.fillRect(px, py, pw, ph);
      ctx.strokeStyle = i === self.selected ? "#a02c22" : "#14524a";
      ctx.lineWidth = i === self.selected ? 3 : 2;
      ctx.strokeRect(px, py, pw, ph);
      if (r.part) {
        ctx.font = "13px sans-serif";
        var label = r.part;
        var tw = ctx.measureText(label).width;
        /* 标签贴顶会 clip: 框顶不足 20px 时把标签画在框内顶部. */
        var labelY = Math.max(0, py - 20);
        ctx.fillStyle = i === self.selected ? "#a02c22" : "#14524a";
        ctx.fillRect(px, labelY, tw + 10, 20);
        ctx.fillStyle = "#fff";
        ctx.fillText(label, px + 5, labelY + 14);
      }
    });
    if (this.drag && this.drag.mode === "draw") {
      var x = Math.min(this.drag.startX, this.drag.curX) / 100 * this.viewW;
      var y = Math.min(this.drag.startY, this.drag.curY) / 100 * this.viewH;
      var w = Math.abs(this.drag.curX - this.drag.startX) / 100 * this.viewW;
      var h = Math.abs(this.drag.curY - this.drag.startY) / 100 * this.viewH;
      ctx.strokeStyle = "#14524a";
      ctx.setLineDash([5, 4]);
      ctx.strokeRect(x, y, w, h);
      ctx.setLineDash([]);
    }
  };

  RegionTagger.prototype.getRegions = function () {
    return this.regions.map(function (r) {
      var out = { x: r.x, y: r.y, w: r.w, h: r.h, part: r.part,
               fabric: r.fabric, color: r.color, note: r.note || null,
               colourway_id: r.colourway_id };
      /* 新建流程里配色还没有数据库 id: 用 colourway_tmp_id 与表单里
         同 tmp_id 的配色对应, 后端按 tmp_id 落库. */
      if (r.colourway_tmp_id) { out.colourway_tmp_id = r.colourway_tmp_id; }
      return out;
    });
  };

  function showView(id) {
    ["view-list", "view-new", "view-edit"].forEach(function (viewId) {
      document.getElementById(viewId).hidden = viewId !== id;
    });
  }

  /* ---- 列表视图 ---- */
  function initList() {
    showView("view-list");
    api("GET", sitePath("/api/admin/looks")).then(function (looks) {
      var body = document.getElementById("looks-body");
      document.getElementById("looks-empty").hidden = looks.length > 0;
      body.innerHTML = looks.map(function (look) {
        var statusClass = look.status === "published"
          ? "admin-status-published" : "admin-status-draft";
        var statusText = look.status === "published" ? "已发布" : "草稿";
        var toggle = look.status === "published"
          ? '<button type="button" data-action="unpublish">下架</button>'
          : '<button type="button" data-action="publish">发布</button>';
        return "<tr><td><strong>" + esc(look.name) + "</strong><br>" +
          '<span class="admin-muted">' + esc(look.id) + "</span></td>" +
          "<td>" + esc(look.season) + "</td>" +
          "<td>$" + esc(look.price_usd) + "</td>" +
          '<td><span class="admin-status ' + statusClass + '">' + statusText + "</span></td>" +
          "<td>" + esc(look.colourway_count) + "</td>" +
          "<td>" + esc(look.region_count) + "</td>" +
          '<td><div class="admin-row-actions">' +
          '<a href="' + sitePath("/admin/products/") + encodeURIComponent(look.id) + '/edit">编辑</a>' +
          toggle +
          '<button type="button" data-action="delete" class="admin-link-danger">删除</button>' +
          "</div></td></tr>";
      }).join("");
      body.querySelectorAll("tr").forEach(function (row, i) {
        var look = looks[i];
        row.querySelector('[data-action="publish"], [data-action="unpublish"]')
          .addEventListener("click", function () {
            var next = look.status === "published" ? "draft" : "published";
            setLookStatus(look.id, next).then(function () {
              showNotice(next === "published" ? "已发布, 网站 Looks 里可见。" : "已下架, 网站 Looks 里不再显示。");
              initList();
            }).catch(function (err) { showNotice(err.message, true); });
          });
        row.querySelector('[data-action="delete"]').addEventListener("click", function () {
          if (!confirm("确定删除造型「" + look.name + "」吗? 它的配色、圈选区域与购物袋条目会一起删除, 不可恢复。")) { return; }
          api("DELETE", sitePath("/api/admin/looks/") + encodeURIComponent(look.id)).then(function () {
            showNotice("已删除造型「" + look.name + "」。");
            initList();
          }).catch(function (err) { showNotice(err.message, true); });
        });
      });
    }).catch(function (err) { showNotice(err.message, true); });
  }

  /* ---- 新建视图 ---- */
  function initNew() {
    showView("view-new");
    var params = new URLSearchParams(location.search);
    var type = params.get("type") === "colourway" ? "colourway" : "look";
    var lookForm = document.getElementById("form-new-look");
    var colourwayForm = document.getElementById("form-new-colourway");
    var lookBtn = document.getElementById("type-look-btn");
    var colourwayBtn = document.getElementById("type-colourway-btn");

    function setType(next) {
      type = next;
      lookBtn.setAttribute("aria-pressed", String(next === "look"));
      colourwayBtn.setAttribute("aria-pressed", String(next === "colourway"));
      lookForm.hidden = next !== "look";
      colourwayForm.hidden = next !== "colourway";
      var url = new URL(location.href);
      url.searchParams.set("type", next);
      history.replaceState(null, "", url);
    }
    lookBtn.addEventListener("click", function () { setType("look"); });
    colourwayBtn.addEventListener("click", function () { setType("colourway"); });
    setType(type);

    /* 新配色: 造型下拉框来自数据库. 拉不到或一个造型都没有时禁用
       整个新配色表单, 别让提交发到 /api/admin/looks/null/colourways. */
    function disableColourwayForm(message) {
      colourwayForm.querySelectorAll("input, select, button").forEach(function (el) {
        el.disabled = true;
      });
      showNotice(message, true);
    }
    api("GET", sitePath("/api/admin/looks")).then(function (looks) {
      var select = document.getElementById("colourway-look");
      if (!looks.length) {
        disableColourwayForm("暂无造型, 请先新建一个款型, 再给它加配色。");
        return;
      }
      select.innerHTML = looks.map(function (look) {
        return '<option value="' + esc(look.id) + '">' +
          esc(look.name) + " (" + esc(look.id) + ")</option>";
      }).join("");
    }).catch(function (err) {
      disableColourwayForm("造型列表加载失败, 新配色暂不可用: " + err.message);
    });

    /* 全新款型: 主图定下来后, 圈选器就可用, 区域随造型一次提交. */
    var tagger = new RegionTagger(document.getElementById("new-look-tagger"), "", [], []);
    var lookImageInput = document.getElementById("new-look-image");
    bindUpload(document.getElementById("new-look-file"), lookImageInput,
      function (path) { tagger.setImage(path); });
    lookImageInput.addEventListener("change", function () {
      if (lookImageInput.value.trim()) { tagger.setImage(lookImageInput.value.trim()); }
    });

    /* 全新款型的配色行: 每行一个配色 (名称 + 图片), 各带一个客户端
       tmp_id; 圈选器的所属配色下拉框与这些行实时同步, 区域用
       colourway_tmp_id 指到行, 后端按 tmp_id 落库. */
    var colourwayRows = document.getElementById("new-look-colourways");
    var tmpCounter = 0;
    function syncTaggerColourways() {
      var list = [];
      colourwayRows.querySelectorAll(".new-colourway-row").forEach(function (row) {
        list.push({ tmp_id: row.getAttribute("data-tmp-id"),
                    name: row.querySelector('[data-cw="name"]').value.trim() || "配色" });
      });
      tagger.setColourways(list);
    }
    function addColourwayRow() {
      tmpCounter += 1;
      var tmpId = "tmp-" + tmpCounter;
      var row = document.createElement("div");
      row.className = "new-colourway-row";
      row.setAttribute("data-tmp-id", tmpId);
      row.innerHTML =
        '<input type="text" data-cw="name" maxlength="255" placeholder="配色名称" required>' +
        '<span class="admin-upload-row">' +
        '<input type="file" data-cw="file" accept=".webp,.jpg,.jpeg,.png">' +
        '<input type="text" data-cw="image" maxlength="512" placeholder="上传图片或填 assets/... 路径" required>' +
        "</span>" +
        '<button type="button" class="admin-btn">删除</button>';
      row.querySelector('[data-cw="name"]').addEventListener("input", syncTaggerColourways);
      bindUpload(row.querySelector('[data-cw="file"]'), row.querySelector('[data-cw="image"]'));
      row.querySelector("button").addEventListener("click", function () {
        row.remove();
        syncTaggerColourways();
      });
      colourwayRows.appendChild(row);
      syncTaggerColourways();
    }
    document.getElementById("new-look-add-colourway").addEventListener("click", addColourwayRow);

    lookForm.addEventListener("submit", function (event) {
      event.preventDefault();
      hideNotice();
      var data = new FormData(lookForm);
      var colourways = [];
      colourwayRows.querySelectorAll(".new-colourway-row").forEach(function (row) {
        colourways.push({
          tmp_id: row.getAttribute("data-tmp-id"),
          name: row.querySelector('[data-cw="name"]').value.trim(),
          image: row.querySelector('[data-cw="image"]').value.trim()
        });
      });
      var payload = {
        id: data.get("id").trim(),
        name: data.get("name").trim(),
        material: data.get("material").trim(),
        season: data.get("season").trim(),
        price_usd: parseInt(data.get("price_usd"), 10),
        sort_order: parseInt(data.get("sort_order"), 10) || 0,
        description: data.get("description").trim(),
        image: data.get("image").trim(),
        status: document.getElementById("new-look-publish").checked ? "published" : "draft",
        colourways: colourways,
        regions: tagger.getRegions()
      };
      api("POST", sitePath("/api/admin/looks"), payload).then(function (created) {
        location.href = sitePath("/admin/products/") + encodeURIComponent(created.id) + "/edit";
      }).catch(function (err) { showNotice(err.message, true); });
    });

    /* 新配色: 只写 colourways 表一行. */
    bindUpload(document.getElementById("new-colourway-file"),
      document.getElementById("new-colourway-image"));
    colourwayForm.addEventListener("submit", function (event) {
      event.preventDefault();
      hideNotice();
      var data = new FormData(colourwayForm);
      var lookId = data.get("look_id");
      if (!lookId) {
        showNotice("请先选择所属造型。", true);
        return;
      }
      api("POST", sitePath("/api/admin/looks/") + encodeURIComponent(lookId) + "/colourways",
        { name: data.get("name").trim(), image: data.get("image").trim() }
      ).then(function () {
        location.href = sitePath("/admin/products/") + encodeURIComponent(lookId) + "/edit";
      }).catch(function (err) { showNotice(err.message, true); });
    });
  }

  /* ---- 编辑视图 ---- */
  function initEdit(lookId) {
    showView("view-edit");
    var tagger = null;
    api("GET", sitePath("/api/admin/looks/") + encodeURIComponent(lookId)).then(function (look) {
      document.getElementById("edit-title").textContent = "编辑 · " + look.name;
      document.getElementById("edit-look-id").textContent = look.id;
      var form = document.getElementById("form-edit-look");
      /* 注意: form.name 是表单自身的 name 属性, 不能用它取输入框;
         一律用 [name=...] 取控件. */
      var field = function (name) { return form.querySelector('[name="' + name + '"]'); };
      field("name").value = look.name;
      field("material").value = look.material;
      field("season").value = look.season;
      field("price_usd").value = look.price_usd;
      field("sort_order").value = look.sort_order;
      field("description").value = look.description;
      field("image").value = look.image;
      var statusLine = document.getElementById("edit-status-line");
      var publishBtn = document.getElementById("edit-publish-btn");
      function renderStatus() {
        statusLine.textContent = look.status === "published"
          ? "当前状态: 已发布 (网站 Looks 里可见)"
          : "当前状态: 草稿 (网站 Looks 里不显示, 需发布后才可见)";
        publishBtn.textContent = look.status === "published" ? "下架" : "发布";
      }
      renderStatus();

      publishBtn.addEventListener("click", function () {
        var next = look.status === "published" ? "draft" : "published";
        setLookStatus(look.id, next).then(function (updated) {
          if (updated && updated.status) { look.status = updated.status; }
          else { look.status = next; }
          renderStatus();
          showNotice(next === "published" ? "已发布, 网站 Looks 里可见。" : "已下架, 网站 Looks 里不再显示。");
        }).catch(function (err) { showNotice(err.message, true); });
      });

      document.getElementById("edit-delete-btn").addEventListener("click", function () {
        if (!confirm("确定删除造型「" + look.name + "」吗? 它的配色、圈选区域与购物袋条目会一起删除, 不可恢复。")) { return; }
        api("DELETE", sitePath("/api/admin/looks/") + encodeURIComponent(look.id)).then(function () {
          location.href = sitePath("/admin");
        }).catch(function (err) { showNotice(err.message, true); });
      });

      form.addEventListener("submit", function (event) {
        event.preventDefault();
        hideNotice();
        var data = new FormData(form);
        api("PATCH", sitePath("/api/admin/looks/") + encodeURIComponent(look.id), {
          name: data.get("name").trim(),
          material: data.get("material").trim(),
          season: data.get("season").trim(),
          price_usd: parseInt(data.get("price_usd"), 10),
          sort_order: parseInt(data.get("sort_order"), 10) || 0,
          description: data.get("description").trim(),
          image: data.get("image").trim()
        }).then(function (updated) {
          /* 以服务端返回的最新造型为准同步本地状态, 别留旧名字/旧状态. */
          if (updated) {
            if (updated.name) {
              look.name = updated.name;
              document.getElementById("edit-title").textContent = "编辑 · " + updated.name;
            }
            if (updated.status) { look.status = updated.status; renderStatus(); }
            if (updated.image) {
              look.image = updated.image;
              tagger.setImage(updated.image);
            }
          }
          showNotice("已保存修改。");
        }).catch(function (err) { showNotice(err.message, true); });
      });

      bindUpload(document.getElementById("edit-look-file"),
        document.getElementById("edit-look-image"),
        function (path) { tagger.setImage(path); });

      /* 配色列表 + 添加 + 删除. */
      var listEl = document.getElementById("colourway-list");
      function renderColourways(colourways) {
        listEl.innerHTML = colourways.map(function (item) {
          return '<li><img src="' + sitePath("/" + String(item.image).replace(/^\//, "")) + '" alt="">' +
            '<span><span class="admin-list-name">' + esc(item.name) + "</span><br>" +
            '<span class="admin-list-path">' + esc(item.image) + "</span></span>" +
            '<button type="button" class="admin-btn" data-id="' + item.id + '">删除</button></li>';
        }).join("") || '<li class="admin-muted">暂无配色。</li>';
        listEl.querySelectorAll("button[data-id]").forEach(function (btn) {
          btn.addEventListener("click", function () {
            api("DELETE", sitePath("/api/admin/colourways/") + btn.getAttribute("data-id"))
              .then(function () { return api("GET", sitePath("/api/admin/looks/") + encodeURIComponent(look.id) + "/colourways"); })
              .then(function (cws) { renderColourways(cws); syncTaggerColourways(cws); })
              .catch(function (err) { showNotice(err.message, true); });
          });
        });
      }
      /* 配色增删后圈选器的所属配色下拉框也要同步, 否则新配色指不上去. */
      function syncTaggerColourways(cws) {
        if (tagger) { tagger.setColourways(cws || []); }
      }
      renderColourways(look.colourways);
      bindUpload(document.getElementById("edit-colourway-file"),
        document.getElementById("edit-colourway-image"));
      document.getElementById("form-add-colourway").addEventListener("submit", function (event) {
        event.preventDefault();
        var data = new FormData(event.target);
        api("POST", sitePath("/api/admin/looks/") + encodeURIComponent(look.id) + "/colourways",
          { name: data.get("name").trim(), image: data.get("image").trim() }
        ).then(function () {
          event.target.reset();
          return api("GET", sitePath("/api/admin/looks/") + encodeURIComponent(look.id) + "/colourways");
        }).then(function (cws) { renderColourways(cws); syncTaggerColourways(cws); })
          .catch(function (err) { showNotice(err.message, true); });
      });

      /* 圈选区域: 在主图上画框, 一次保存全部. 保存后用服务端返回的
         区域列表 (含新 id) 替换本地列表, 不留旧 id. */
      tagger = new RegionTagger(document.getElementById("edit-tagger"), look.image, look.regions, look.colourways);
      document.getElementById("regions-save-btn").addEventListener("click", function () {
        api("POST", sitePath("/api/admin/looks/") + encodeURIComponent(look.id) + "/regions",
          { regions: tagger.getRegions() }
        ).then(function (regions) {
          if (Array.isArray(regions)) { tagger.setRegions(regions); }
          showNotice("区域已保存。");
        }).catch(function (err) { showNotice(err.message, true); });
      });
    }).catch(function (err) { showNotice(err.message, true); });
  }

  /* ---- 退出: POST /admin/logout (GET 已废弃). 旧后端未切 POST 时
     (405/404) 回落到 GET 链接, 避免点退出没反应. ---- */
  function bindLogout() {
    var btn = document.getElementById("logoutBtn");
    if (!btn) { return; }
    btn.addEventListener("click", function () {
      var headers = {};
      var csrf = getCookie("csrf_token");
      if (csrf) { headers["X-CSRF-Token"] = csrf; }
      fetch(sitePath("/admin/logout"), { method: "POST", headers: headers, credentials: "same-origin" })
        .then(function (response) {
          if (response.ok || response.redirected || response.type === "opaqueredirect") {
            location.href = sitePath("/admin/login");
          } else {
            location.href = sitePath("/admin/logout");
          }
        })
        .catch(function () { location.href = sitePath("/admin/logout"); });
    });
  }

  /* ---- 入口: 按路径选视图 (先去掉挂载前缀, 再按 /admin... 匹配) ---- */
  bindLogout();
  var path = location.pathname;
  if (APP_ROOT && path.indexOf(APP_ROOT) === 0) {
    path = path.slice(APP_ROOT.length) || "/";
  }
  var editMatch = path.match(/^\/admin\/products\/([^/]+)\/edit$/);
  if (path === "/admin" || path === "/admin/") {
    initList();
  } else if (path === "/admin/products/new") {
    initNew();
  } else if (editMatch) {
    initEdit(decodeURIComponent(editMatch[1]));
  } else {
    location.href = sitePath("/admin");
  }
})();
