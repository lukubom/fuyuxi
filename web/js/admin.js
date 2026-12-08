/* OBVERSE 管理后台前端 (单页应用, 无构建, 纯原生 JS).
   三个视图按路径切换: /admin 列表, /admin/products/new 新建,
   /admin/products/<id>/edit 编辑. 所有数据走 /api/admin/*,
   数据库是唯一事实来源. */
(function () {
  "use strict";

  var noticeEl = document.getElementById("notice");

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

  /* 后台接口调用: 未登录 (401) 时回登录页; 业务错误抛 Error(message). */
  function api(method, path, body) {
    var options = { method: method, credentials: "same-origin" };
    if (body !== undefined) {
      options.headers = { "Content-Type": "application/json" };
      options.body = JSON.stringify(body);
    }
    return fetch(path, options).then(function (response) {
      if (response.status === 401) {
        location.href = "/admin/login";
        throw new Error("Login required.");
      }
      return response.json().then(function (payload) {
        if (!payload || payload.code !== 0) {
          throw new Error((payload && payload.message) || ("Request failed: " + response.status));
        }
        return payload.data;
      });
    });
  }

  /* 上传图片: 返回数据库用的相对路径 assets/uploads/<文件名>. */
  function uploadImage(file) {
    var form = new FormData();
    form.append("file", file);
    return fetch("/api/admin/upload", { method: "POST", body: form, credentials: "same-origin" })
      .then(function (response) {
        if (response.status === 401) {
          location.href = "/admin/login";
          throw new Error("Login required.");
        }
        return response.json();
      })
      .then(function (payload) {
        if (!payload || payload.code !== 0) {
          throw new Error((payload && payload.message) || "Upload failed.");
        }
        return payload.data.path;
      });
  }

  /* 文件选择框 + 路径输入框联动: 选文件即上传, 路径写回输入框. */
  function bindUpload(fileInput, pathInput, onPath) {
    if (!fileInput || !pathInput) { return; }
    fileInput.addEventListener("change", function () {
      var file = fileInput.files && fileInput.files[0];
      if (!file) { return; }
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

  /* ---- 圈选区域: canvas 盖在照片上, 拖动框选, 点框选中 ---- */
  function RegionTagger(container, imageUrl, initialRegions) {
    this.regions = (initialRegions || []).map(function (r) {
      return { x: +r.x, y: +r.y, w: +r.w, h: +r.h,
               part: r.part || "", fabric: r.fabric || "",
               color: r.color || "", note: r.note || "",
               colourway_id: r.colourway_id || null, id: r.id || null };
    });
    this.selected = -1;
    this.imageUrl = imageUrl || "";
    this.drag = null;
    this.build(container);
    if (this.imageUrl) { this.setImage(this.imageUrl); }
  }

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
      '<p class="tagger-empty">在照片上拖动鼠标画框, 画好后在右侧填信息。</p>' +
      '<div class="tagger-form" hidden>' +
      '<h3>选中区域</h3>' +
      '<label>部位 (part)<input data-field="part" maxlength="64" placeholder="如 袖口"></label>' +
      '<label>面料 (fabric)<input data-field="fabric" maxlength="255" placeholder="如 香云纱"></label>' +
      '<label>颜色 (color)<input data-field="color" maxlength="64" placeholder="如 靛蓝"></label>' +
      '<label>备注 (note, 可选)<textarea data-field="note" rows="2"></textarea></label>' +
      '<button type="button" class="admin-btn admin-btn-danger" data-action="delete-region">删除该区域</button>' +
      '</div>';
    this.listEl = side.querySelector(".tagger-regions");
    this.emptyEl = side.querySelector(".tagger-empty");
    this.formEl = side.querySelector(".tagger-form");
    wrap.appendChild(stage);
    wrap.appendChild(side);
    container.appendChild(wrap);

    this.img.addEventListener("load", function () { self.sizeCanvas(); self.draw(); });
    window.addEventListener("resize", function () { self.sizeCanvas(); self.draw(); });
    this.canvas.addEventListener("mousedown", function (e) { self.onDown(e); });
    this.canvas.addEventListener("mousemove", function (e) { self.onMove(e); });
    window.addEventListener("mouseup", function () { self.onUp(); });
    this.listEl.addEventListener("click", function (e) {
      var li = e.target.closest("li[data-index]");
      if (li) { self.select(+li.getAttribute("data-index")); }
    });
    this.formEl.addEventListener("input", function (e) {
      var field = e.target.getAttribute("data-field");
      if (field && self.selected >= 0) {
        self.regions[self.selected][field] = e.target.value;
        self.renderList();
      }
    });
    this.formEl.querySelector('[data-action="delete-region"]').addEventListener("click", function () {
      if (self.selected >= 0) {
        self.regions.splice(self.selected, 1);
        self.select(-1);
      }
    });
    this.renderList();
  };

  RegionTagger.prototype.setImage = function (url) {
    this.imageUrl = url;
    this.img.src = "/" + url.replace(/^\//, "");
  };

  RegionTagger.prototype.sizeCanvas = function () {
    var w = this.img.clientWidth, h = this.img.clientHeight;
    if (!w || !h) { return; }
    this.canvas.width = w;
    this.canvas.height = h;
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
                            colourway_id: null, id: null });
        this.select(this.regions.length - 1);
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
    var r = this.regions[index];
    ["part", "fabric", "color", "note"].forEach(function (field) {
      form.querySelector('[data-field="' + field + '"]').value = r[field] || "";
    });
    this.draw();
  };

  RegionTagger.prototype.renderList = function () {
    var self = this;
    this.emptyEl.hidden = this.regions.length > 0;
    this.listEl.innerHTML = this.regions.map(function (r, i) {
      var label = r.part || ("区域 " + (i + 1));
      var extra = [r.fabric, r.color].filter(Boolean).join(" · ");
      return '<li data-index="' + i + '" aria-selected="' + (i === self.selected) + '">' +
        esc(label) + (extra ? " — " + esc(extra) : "") +
        ' <span class="admin-muted">(' + r.x + "%, " + r.y + "%, " + r.w + "×" + r.h + ")</span></li>";
    }).join("");
    if (this.selected >= this.regions.length) { this.select(-1); }
    this.draw();
  };

  RegionTagger.prototype.draw = function () {
    var ctx = this.ctx;
    if (!ctx || !this.canvas.width) { return; }
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    var self = this;
    this.regions.forEach(function (r, i) {
      var px = r.x / 100 * self.canvas.width, py = r.y / 100 * self.canvas.height;
      var pw = r.w / 100 * self.canvas.width, ph = r.h / 100 * self.canvas.height;
      ctx.fillStyle = i === self.selected ? "rgba(160,44,34,.18)" : "rgba(20,82,74,.15)";
      ctx.fillRect(px, py, pw, ph);
      ctx.strokeStyle = i === self.selected ? "#a02c22" : "#14524a";
      ctx.lineWidth = i === self.selected ? 3 : 2;
      ctx.strokeRect(px, py, pw, ph);
      if (r.part) {
        ctx.font = "13px sans-serif";
        var label = r.part;
        var tw = ctx.measureText(label).width;
        ctx.fillStyle = i === self.selected ? "#a02c22" : "#14524a";
        ctx.fillRect(px, py - 20, tw + 10, 20);
        ctx.fillStyle = "#fff";
        ctx.fillText(label, px + 5, py - 6);
      }
    });
    if (this.drag && this.drag.mode === "draw") {
      var x = Math.min(this.drag.startX, this.drag.curX) / 100 * this.canvas.width;
      var y = Math.min(this.drag.startY, this.drag.curY) / 100 * this.canvas.height;
      var w = Math.abs(this.drag.curX - this.drag.startX) / 100 * this.canvas.width;
      var h = Math.abs(this.drag.curY - this.drag.startY) / 100 * this.canvas.height;
      ctx.strokeStyle = "#14524a";
      ctx.setLineDash([5, 4]);
      ctx.strokeRect(x, y, w, h);
      ctx.setLineDash([]);
    }
  };

  RegionTagger.prototype.getRegions = function () {
    return this.regions.map(function (r) {
      return { x: r.x, y: r.y, w: r.w, h: r.h, part: r.part,
               fabric: r.fabric, color: r.color, note: r.note || null,
               colourway_id: r.colourway_id };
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
    api("GET", "/api/admin/looks").then(function (looks) {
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
          '<a href="/admin/products/' + encodeURIComponent(look.id) + '/edit">编辑</a>' +
          toggle +
          '<button type="button" data-action="delete" class="admin-link-danger">删除</button>' +
          "</div></td></tr>";
      }).join("");
      body.querySelectorAll("tr").forEach(function (row, i) {
        var look = looks[i];
        row.querySelector('[data-action="publish"], [data-action="unpublish"]')
          .addEventListener("click", function () {
            var next = look.status === "published" ? "draft" : "published";
            api("POST", "/api/admin/looks/" + encodeURIComponent(look.id) + "/status",
              { status: next }).then(function () {
              showNotice(next === "published" ? "已发布, 网站 Looks 里可见。" : "已下架, 网站 Looks 里不再显示。");
              initList();
            }).catch(function (err) { showNotice(err.message, true); });
          });
        row.querySelector('[data-action="delete"]').addEventListener("click", function () {
          if (!confirm("确定删除造型「" + look.name + "」吗? 它的配色、圈选区域与购物袋条目会一起删除, 不可恢复。")) { return; }
          api("DELETE", "/api/admin/looks/" + encodeURIComponent(look.id)).then(function () {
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

    /* 新配色: 造型下拉框来自数据库. */
    api("GET", "/api/admin/looks").then(function (looks) {
      var select = document.getElementById("colourway-look");
      select.innerHTML = looks.map(function (look) {
        return '<option value="' + esc(look.id) + '">' +
          esc(look.name) + " (" + esc(look.id) + ")</option>";
      }).join("");
    }).catch(function (err) { showNotice(err.message, true); });

    /* 全新款型: 主图定下来后, 圈选器就可用, 区域随造型一次提交. */
    var tagger = new RegionTagger(document.getElementById("new-look-tagger"), "", []);
    var lookImageInput = document.getElementById("new-look-image");
    bindUpload(document.getElementById("new-look-file"), lookImageInput,
      function (path) { tagger.setImage(path); });
    lookImageInput.addEventListener("change", function () {
      if (lookImageInput.value.trim()) { tagger.setImage(lookImageInput.value.trim()); }
    });

    lookForm.addEventListener("submit", function (event) {
      event.preventDefault();
      hideNotice();
      var data = new FormData(lookForm);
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
        colourways: [],
        regions: tagger.getRegions()
      };
      api("POST", "/api/admin/looks", payload).then(function (created) {
        location.href = "/admin/products/" + encodeURIComponent(created.id) + "/edit";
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
      api("POST", "/api/admin/looks/" + encodeURIComponent(lookId) + "/colourways",
        { name: data.get("name").trim(), image: data.get("image").trim() }
      ).then(function () {
        location.href = "/admin/products/" + encodeURIComponent(lookId) + "/edit";
      }).catch(function (err) { showNotice(err.message, true); });
    });
  }

  /* ---- 编辑视图 ---- */
  function initEdit(lookId) {
    showView("view-edit");
    var tagger = null;
    api("GET", "/api/admin/looks/" + encodeURIComponent(lookId)).then(function (look) {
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
        api("POST", "/api/admin/looks/" + encodeURIComponent(look.id) + "/status",
          { status: next }).then(function (updated) {
          look.status = updated.status;
          renderStatus();
          showNotice(next === "published" ? "已发布, 网站 Looks 里可见。" : "已下架, 网站 Looks 里不再显示。");
        }).catch(function (err) { showNotice(err.message, true); });
      });

      document.getElementById("edit-delete-btn").addEventListener("click", function () {
        if (!confirm("确定删除造型「" + look.name + "」吗? 它的配色、圈选区域与购物袋条目会一起删除, 不可恢复。")) { return; }
        api("DELETE", "/api/admin/looks/" + encodeURIComponent(look.id)).then(function () {
          location.href = "/admin";
        }).catch(function (err) { showNotice(err.message, true); });
      });

      form.addEventListener("submit", function (event) {
        event.preventDefault();
        hideNotice();
        var data = new FormData(form);
        api("PATCH", "/api/admin/looks/" + encodeURIComponent(look.id), {
          name: data.get("name").trim(),
          material: data.get("material").trim(),
          season: data.get("season").trim(),
          price_usd: parseInt(data.get("price_usd"), 10),
          sort_order: parseInt(data.get("sort_order"), 10) || 0,
          description: data.get("description").trim(),
          image: data.get("image").trim()
        }).then(function (updated) {
          look.image = updated.image;
          tagger.setImage(updated.image);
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
          return '<li><img src="/' + esc(item.image) + '" alt="">' +
            '<span><span class="admin-list-name">' + esc(item.name) + "</span><br>" +
            '<span class="admin-list-path">' + esc(item.image) + "</span></span>" +
            '<button type="button" class="admin-btn" data-id="' + item.id + '">删除</button></li>';
        }).join("") || '<li class="admin-muted">暂无配色。</li>';
        listEl.querySelectorAll("button[data-id]").forEach(function (btn) {
          btn.addEventListener("click", function () {
            api("DELETE", "/api/admin/colourways/" + btn.getAttribute("data-id"))
              .then(function () { return api("GET", "/api/admin/looks/" + encodeURIComponent(look.id) + "/colourways"); })
              .then(renderColourways)
              .catch(function (err) { showNotice(err.message, true); });
          });
        });
      }
      renderColourways(look.colourways);
      bindUpload(document.getElementById("edit-colourway-file"),
        document.getElementById("edit-colourway-image"));
      document.getElementById("form-add-colourway").addEventListener("submit", function (event) {
        event.preventDefault();
        var data = new FormData(event.target);
        api("POST", "/api/admin/looks/" + encodeURIComponent(look.id) + "/colourways",
          { name: data.get("name").trim(), image: data.get("image").trim() }
        ).then(function () {
          event.target.reset();
          return api("GET", "/api/admin/looks/" + encodeURIComponent(look.id) + "/colourways");
        }).then(renderColourways)
          .catch(function (err) { showNotice(err.message, true); });
      });

      /* 圈选区域: 在主图上画框, 一次保存全部. */
      tagger = new RegionTagger(document.getElementById("edit-tagger"), look.image, look.regions);
      document.getElementById("regions-save-btn").addEventListener("click", function () {
        api("POST", "/api/admin/looks/" + encodeURIComponent(look.id) + "/regions",
          { regions: tagger.getRegions() }
        ).then(function () {
          showNotice("区域已保存。");
        }).catch(function (err) { showNotice(err.message, true); });
      });
    }).catch(function (err) { showNotice(err.message, true); });
  }

  /* ---- 入口: 按路径选视图 ---- */
  var path = location.pathname;
  var editMatch = path.match(/^\/admin\/products\/([^/]+)\/edit$/);
  if (path === "/admin" || path === "/admin/") {
    initList();
  } else if (path === "/admin/products/new") {
    initNew();
  } else if (editMatch) {
    initEdit(decodeURIComponent(editMatch[1]));
  } else {
    location.href = "/admin";
  }
})();
