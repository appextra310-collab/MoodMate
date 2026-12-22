/* MoodMate — нийтлэг UI туслахууд (Flask апп ба демо хоёуланд). */

function mmIcon(name) {
  return '<svg class="ic" aria-hidden="true"><use href="#i-' + name + '"></use></svg>';
}
function mmEsc(s) {
  return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
    return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
  });
}

/* ---------- Шөнийн горимын товч ---------- */
function mmSyncToggleIcon() {
  var dark = document.documentElement.dataset.theme === "dark";
  var tt = document.getElementById("theme-toggle");
  if (tt) { tt.setAttribute("aria-pressed", String(dark)); tt.innerHTML = mmIcon(dark ? "sun" : "moon"); }
  var row = document.getElementById("mm-sheet-theme-state");
  if (row) row.textContent = dark ? "Асаалттай" : "Унтраалттай";
}
function mmToggleTheme() {
  var next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  try { localStorage.setItem("moodmate-theme", next); } catch (e) {}
  document.documentElement.dataset.theme = next;
  mmSyncToggleIcon();
}
function mmPlaceToggle() {
  var tt = document.getElementById("theme-toggle"); if (!tt) return;
  var nav = document.querySelector(".app-nav");
  document.body.classList.toggle("mm-has-nav", !!nav);
  if (nav && window.matchMedia("(min-width: 701px)").matches) {
    tt.className = "theme-toggle tt-nav"; nav.insertBefore(tt, nav.querySelector(".logout"));
  } else { tt.className = "theme-toggle tt-flow"; document.body.insertBefore(tt, document.body.firstChild); }
  mmSyncToggleIcon();
}

/* ---------- Утасны "Цааш" доод хуудас ---------- */
function mmInitNav() {
  var nav = document.querySelector(".mm-nav"); if (!nav) return;
  var more = nav.querySelector(".nav-more");
  var extras = Array.prototype.filter.call(nav.querySelectorAll(".nav-link"), function (a) {
    return !a.hasAttribute("data-primary") && !a.classList.contains("nav-more");
  });
  if (more && extras.some(function (a) { return a.classList.contains("active"); })) more.classList.add("active");
  var old = document.getElementById("mm-sheet"); if (old) old.remove();
  var sheet = document.createElement("div");
  sheet.className = "mm-sheet"; sheet.id = "mm-sheet"; sheet.hidden = true;
  var items = extras.map(function (a) {
    var label = a.getAttribute("data-sheet-label") || (a.querySelector(".nav-label") || a).textContent.trim();
    var icon = a.getAttribute("data-icon") || "more";
    return '<a class="mm-sheet-item' + (a.classList.contains("active") ? " active" : "") + (a.classList.contains("logout") ? " logout" : "") +
      '" href="' + mmEsc(a.getAttribute("href")) + '">' + mmIcon(icon) + "<span>" + mmEsc(label) + "</span></a>";
  });
  var logoutIdx = extras.findIndex(function (a) { return a.classList.contains("logout"); });
  var themeRow = '<button type="button" class="mm-sheet-item" id="mm-sheet-theme">' + mmIcon("moon") +
    '<span>Шөнийн горим</span><span class="mm-sheet-end" id="mm-sheet-theme-state"></span></button>';
  var tourRow = '<button type="button" class="mm-sheet-item" id="mm-sheet-tour" hidden>' + mmIcon("question") + "<span>Заавар үзэх</span></button>";
  if (logoutIdx >= 0) items.splice(logoutIdx, 0, themeRow, tourRow, '<div class="mm-sheet-sep"></div>'); else items.push(themeRow, tourRow);
  sheet.innerHTML = '<div class="mm-sheet-backdrop" data-close></div><div class="mm-sheet-panel" role="dialog" aria-modal="true" aria-label="Цааш">' +
    '<div class="mm-sheet-grip"></div><p class="mm-sheet-title">Цааш</p>' + items.join("") + "</div>";
  document.body.appendChild(sheet);
  function open() { sheet.hidden = false; mmSyncToggleIcon(); var f = sheet.querySelector(".mm-sheet-item"); if (f) f.focus({ preventScroll: true }); }
  function close() { sheet.hidden = true; if (more) more.focus({ preventScroll: true }); }
  if (more) { more.onclick = function (e) { e.preventDefault(); open(); }; }
  sheet.addEventListener("click", function (e) {
    if (e.target.closest("[data-close]")) close();
    if (e.target.closest("#mm-sheet-theme")) mmToggleTheme();
    if (e.target.closest("#mm-sheet-tour") && window.MM_TOUR) { sheet.hidden = true; mmTour(window.MM_TOUR.steps, window.MM_TOUR.key, true); }
    if (e.target.closest("a.mm-sheet-item")) sheet.hidden = true;
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !sheet.hidden) close(); });
  mmSyncToggleIcon();
}

/* ---------- Уриа солигдоход хуудас үсрэхгүй ---------- */
function mmLockSlogan(el, list) {
  if (!el) return;
  var keep = el.textContent, max = 0; el.style.minHeight = "";
  list.forEach(function (t) { el.textContent = t; max = Math.max(max, el.offsetHeight); });
  el.textContent = keep; el.style.minHeight = max + "px";
}

/* ---------- Чат: мессенжер маягийн бөмбөлөг ----------
   msgs: [{id, role: "student"|"psychologist"|"system", body, at (ISO), urgent}]
   opts: {me, flagUrgent, readUpto, peerAvatar (HTML), newIds (Set)}            */
function mmChatHTML(msgs, opts) {
  var pad = function (n) { return String(n).padStart(2, "0"); };
  var dayKey = function (d) { return d.getFullYear() + "-" + d.getMonth() + "-" + d.getDate(); };
  var today = new Date(), yest = new Date(); yest.setDate(today.getDate() - 1);
  var dayLabel = function (d) {
    if (dayKey(d) === dayKey(today)) return "Өнөөдөр";
    if (dayKey(d) === dayKey(yest)) return "Өчигдөр";
    return d.getFullYear() + "." + pad(d.getMonth() + 1) + "." + pad(d.getDate());
  };
  var kindOf = function (m) { return m.role === "system" ? "system" : (m.role === opts.me ? "mine" : "theirs"); };
  var lastMine = null;
  msgs.forEach(function (m) { if (kindOf(m) === "mine") lastMine = m; });
  var out = [], lastDay = "";
  msgs.forEach(function (m, i) {
    var d = new Date(m.at), k = kindOf(m), dk = dayKey(d);
    if (dk !== lastDay) { out.push('<div class="chat-day">' + dayLabel(d) + "</div>"); lastDay = dk; }
    var prev = msgs[i - 1], next = msgs[i + 1];
    var same = function (a) {
      return a && kindOf(a) === k && k !== "system" && dayKey(new Date(a.at)) === dk &&
        Math.abs(new Date(a.at) - d) < 5 * 60 * 1000;
    };
    var start = !same(prev), end = !same(next);
    var urgent = opts.flagUrgent && m.urgent;
    var cls = "chat-row " + k + (start ? " grp-start" : "") + (end ? " grp-end" : "") + (urgent ? " urgent" : "") +
      (opts.newIds && opts.newIds.has(m.id) ? " is-new" : "");
    var time = pad(d.getHours()) + ":" + pad(d.getMinutes());
    var foot = "";
    if (k !== "system" && (end || urgent)) {
      foot = '<span class="chat-time">' + (urgent ? '<span class="flag">⚠ Яаралтай дохио</span> · ' : "") + time + "</span>";
    }
    if (lastMine && m.id === lastMine.id) {
      var read = opts.readUpto != null && opts.readUpto >= m.id;
      foot = '<span class="chat-receipt' + (read ? " read" : "") + '">' + mmIcon(read ? "ticks" : "tick") +
        (read ? "Уншсан" : "Илгээгдсэн") + " · " + time + "</span>";
    }
    var avatar = k === "theirs" ? (opts.peerAvatar || "") : "";
    out.push('<div class="' + cls + '">' + avatar + '<div class="chat-stack"><div class="chat-bubble"><p>' +
      mmEsc(m.body) + "</p></div>" + foot + "</div></div>");
  });
  return out.join("");
}

/* ---------- Алхам алхмын заавар (тодруулга + "3/12" + Алгасах / Дараах) ----------
   steps: [{sel: "css|css2", text, icon}] — sel-ээс эхний харагдаж буй элементийг тодруулна.
   Элемент олдохгүй бол дэлгэцийн голд мэдээлэл болж гарна. */
function mmTourVisible(sel) {
  if (!sel) return null;
  var list = sel.split("|");
  for (var i = 0; i < list.length; i++) {
    var els = document.querySelectorAll(list[i]);
    for (var j = 0; j < els.length; j++) {
      var r = els[j].getBoundingClientRect();
      if (r.width > 0 && r.height > 0 && getComputedStyle(els[j]).visibility !== "hidden") return els[j];
    }
  }
  return null;
}
function mmTour(steps, key, force) {
  if (!steps || !steps.length) return;
  try { if (!force && localStorage.getItem(key)) return; } catch (e) {}
  var old = document.getElementById("mm-tour"); if (old) old.remove();
  var i = 0, root = document.createElement("div");
  root.id = "mm-tour"; root.className = "mm-tour";
  root.innerHTML = '<div class="mm-tour-shade"></div><div class="mm-tour-spot" aria-hidden="true"></div>' +
    '<div class="mm-tour-pop" role="dialog" aria-modal="true" aria-live="polite" tabindex="-1"><div class="mm-tour-head">' +
    '<span class="mm-tour-bulb">' + mmIcon("bulb") + '</span><span class="mm-tour-count"></span><span class="mm-tour-dots"></span></div>' +
    '<p class="mm-tour-text"></p><div class="mm-tour-actions"><button type="button" class="mm-tour-skip">Алгасах</button>' +
    '<button type="button" class="mm-tour-next">Дараах</button></div></div>';
  document.body.appendChild(root);
  var spot = root.querySelector(".mm-tour-spot"), pop = root.querySelector(".mm-tour-pop"), shade = root.querySelector(".mm-tour-shade");
  var lastFocus = document.activeElement;
  function done() {
    try { localStorage.setItem(key, "1"); } catch (e) {}
    root.classList.add("leaving");
    setTimeout(function () { root.remove(); }, 180);
    window.removeEventListener("resize", place); document.removeEventListener("keydown", onKey, true);
    if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
  }
  function place() {
    var st = steps[i], el = mmTourVisible(st.sel), vw = innerWidth, vh = innerHeight, gap = 12;
    root.classList.toggle("centered", !el);
    shade.style.display = el ? "none" : "";
    if (el) {
      var r = el.getBoundingClientRect(), pad = st.pad != null ? st.pad : 8;
      spot.style.display = "";
      spot.style.left = (r.left - pad) + "px"; spot.style.top = (r.top - pad) + "px";
      spot.style.width = (r.width + pad * 2) + "px"; spot.style.height = (r.height + pad * 2) + "px";
      spot.style.borderRadius = (st.round || 20) + "px";
      var pw = Math.min(420, vw - 24); pop.style.width = pw + "px";
      var ph = pop.offsetHeight, below = r.bottom + pad + gap, above = r.top - pad - gap - ph, top;
      if (below + ph <= vh - 8) top = below; else if (above >= 8) top = above;
      else {
        /* Элемент дэлгэцээс өндөр: харагдах хэсгийг нь тодруулж, тайлбарыг доор нь тавина */
        top = Math.max(8, vh - ph - 12);
        var st0 = Math.max(r.top - pad, 8), h = Math.max(60, top - gap - st0);
        spot.style.top = st0 + "px"; spot.style.height = h + "px";
      }
      var left = Math.min(Math.max(12, r.left + r.width / 2 - pw / 2), vw - pw - 12);
      pop.style.left = left + "px"; pop.style.top = top + "px";
    } else {
      spot.style.display = "none"; pop.style.width = Math.min(420, vw - 24) + "px";
      pop.style.left = (vw - pop.offsetWidth) / 2 + "px"; pop.style.top = Math.max(12, (vh - pop.offsetHeight) / 2) + "px";
    }
  }
  function show() {
    var st = steps[i], el = mmTourVisible(st.sel);
    root.querySelector(".mm-tour-count").textContent = (i + 1) + "/" + steps.length;
    root.querySelector(".mm-tour-dots").innerHTML = steps.map(function (_, k) { return '<i class="' + (k === i ? "on" : k < i ? "past" : "") + '"></i>'; }).join("");
    root.querySelector(".mm-tour-text").innerHTML = (st.icon ? '<span class="mm-tour-ic">' + mmIcon(st.icon) + "</span>" : "") + mmEsc(st.text);
    var last = i === steps.length - 1;
    root.querySelector(".mm-tour-next").textContent = last ? "Дуусгах" : "Дараах";
    root.querySelector(".mm-tour-skip").style.visibility = last ? "hidden" : "";
    pop.classList.remove("in"); void pop.offsetWidth; pop.classList.add("in");
    if (el) {
      var r = el.getBoundingClientRect();
      if (r.top < 70 || r.bottom > innerHeight - 90) {
        if (r.height > innerHeight * .55) window.scrollBy(0, r.top - 80); else el.scrollIntoView({ block: "center" });
      }
    }
    place(); pop.focus({ preventScroll: true });
  }
  function next() { if (i < steps.length - 1) { i++; show(); } else done(); }
  function onKey(e) {
    if (e.key === "Escape") { e.preventDefault(); done(); }
    else if (e.key === "ArrowRight") { e.preventDefault(); next(); }
    else if (e.key === "ArrowLeft" && i > 0) { e.preventDefault(); i--; show(); }
  }
  root.querySelector(".mm-tour-next").onclick = next;
  root.querySelector(".mm-tour-skip").onclick = done;
  window.addEventListener("resize", place); document.addEventListener("keydown", onKey, true);
  show();
}
/* Хуудас бүрийн зааврыг эхний удаа автоматаар, дараа нь "?" товчоор */
function mmTourInit(steps, key) {
  window.MM_TOUR = { steps: steps, key: key };
  var btn = document.getElementById("tour-btn");
  if (btn) { btn.hidden = !steps.length; btn.onclick = function () { mmTour(steps, key, true); }; }
  var row = document.getElementById("mm-sheet-tour");
  if (row) row.hidden = !steps.length;
  if (steps.length) setTimeout(function () { mmTour(steps, key, false); }, 500);
}

var WD_BGS = [
  ["Тоорын", "linear-gradient(150deg,#FFF0D9,#EAE3FF 60%,#DDF1FF)"],
  ["Гүзээлзгэнэ", "linear-gradient(150deg,#FFE3EC,#FFD1DC 55%,#FFF2E0)"],
  ["Ой", "linear-gradient(150deg,#E2F7E4,#C9EBD6 55%,#EAF6FF)"],
  ["Тэнгэр", "linear-gradient(150deg,#DDF0FF,#C8E1FF 55%,#EFE6FF)"],
  ["Нар жаргах", "linear-gradient(150deg,#FFE0B8,#FFC2C2 50%,#D9C8FF)"],
  ["Шөнө", "linear-gradient(150deg,#2B2850,#3A2E5E 55%,#1F3346)"]
];
/* ---------- Мүүдиг хувцаслах ----------
   data: {items:[{id,name,slot,layer,svg,vb,locked,remaining}], selected:[id], moods:[{name,src}], slots:[{id,label}]}
   onSave(ids): хадгалах үйлдэл (Flask: форм илгээнэ, демо: localStorage). */
function mmWardrobe(root, data, onSave) {
  var byId = {}; data.items.forEach(function (it) { byId[it.id] = it; });
  var saved = data.selected.filter(function (id) { return byId[id]; });
  var cur = saved.slice(), mood = 0, tab = "worn", bg = 0;
  try { bg = Math.min(WD_BGS.length - 1, +localStorage.getItem("mm-wd-bg") || 0); } catch (e) {}
  var slotOf = function (id) { return byId[id].slot; };
  function same(a, b) { return a.length === b.length && a.slice().sort().join() === b.slice().sort().join(); }
  function art() {
    return cur.map(function (id, k) { return [byId[id].layer, k, id]; }).sort(function (a, b) { return a[0] - b[0] || a[1] - b[1]; })
      .map(function (x) { return '<g class="wd-acc" data-id="' + x[2] + '">' + byId[x[2]].svg + "</g>"; }).join("");
  }
  var crop = {}, slotName = {}; data.slots.forEach(function (s) { slotName[s.id] = s.label; });
  function thumb(it) { return '<svg viewBox="' + (crop[it.id] || it.vb) + '" aria-hidden="true" data-id="' + it.id + '"><g>' + it.svg + "</g></svg>"; }
  /* Хэрэгсэл бүрийн зургийг өөрийнх нь хэмжээгээр тайрч томруулна */
  function fitThumbs() {
    Array.prototype.forEach.call(root.querySelectorAll(".wd-thumb svg"), function (sv) {
      var id = sv.getAttribute("data-id");
      if (!crop[id]) {
        try {
          var b = sv.firstChild.getBBox(); if (!b.width || !b.height) return;
          var side = Math.max(b.width, b.height) * 1.16, cx = b.x + b.width / 2, cy = b.y + b.height / 2;
          crop[id] = [cx - side / 2, cy - side / 2, side, side].map(function (v) { return Math.round(v * 10) / 10; }).join(" ");
        } catch (e) { return; }
      }
      sv.setAttribute("viewBox", crop[id]);
    });
  }
  function tile(it) {
    var on = cur.indexOf(it.id) >= 0;
    return '<button type="button" class="wd-item' + (on ? " on" : "") + (it.locked ? " locked" : "") + '" data-id="' + it.id + '" aria-pressed="' + on + '"' +
      (it.locked ? ' aria-disabled="true"' : "") + ">" + '<span class="wd-thumb">' + thumb(it) + "</span>" +
      '<span class="wd-name">' + mmEsc(it.name) + "</span>" + (tab === "worn" ? '<span class="wd-slot">' + mmEsc(slotName[it.slot] || "") + "</span>" : "") +
      (it.locked ? '<span class="wd-lock">' + mmIcon("lock") + it.remaining + " өдөр</span>" : '<span class="wd-check">' + mmIcon("tick") + "</span>") + "</button>";
  }
  function grid() {
    var list = tab === "worn" ? cur.map(function (id) { return byId[id]; }) : data.items.filter(function (it) { return it.slot === tab; });
    if (!list.length) return '<p class="wd-empty">' + (tab === "worn" ? "Мүүди одоогоор юу ч өмсөөгүй байна. Доорх ангиллаас сонгоорой." : "Энэ ангилалд хэрэгсэл алга.") + "</p>";
    return list.map(tile).join("");
  }
  function tabs() {
    var t = [{ id: "worn", label: "Өмссөн", n: cur.length }].concat(data.slots.map(function (s) {
      return { id: s.id, label: s.label, n: cur.filter(function (id) { return slotOf(id) === s.id; }).length };
    }));
    return t.map(function (x) {
      return '<button type="button" role="tab" class="wd-tab' + (tab === x.id ? " on" : "") + '" data-tab="' + x.id + '" aria-selected="' + (tab === x.id) + '">' +
        mmEsc(x.label) + (x.n ? '<span class="wd-n">' + x.n + "</span>" : "") + "</button>";
    }).join("");
  }
  var unlocked = data.items.filter(function (it) { return !it.locked; }).length;
  root.innerHTML = '<div class="wd">' +
    '<section class="wd-stage"><div class="wd-preview"><svg class="mm-mascot mm-float" viewBox="0 0 200 200" role="img" aria-label="Мүүди">' +
    '<image class="wd-base" x="0" y="0" width="200" height="200" href=""></image><g class="wd-art"></g></svg></div>' +
    '<div class="wd-moods" role="group" aria-label="Мүүдигийн төрх">' + data.moods.map(function (m, k) {
      return '<button type="button" class="wd-mood" data-mood="' + k + '" aria-label="' + mmEsc(m.name) + '" title="' + mmEsc(m.name) + '"><img src="' + m.src + '" alt=""></button>';
    }).join("") + "</div>" +
    '<div class="wd-bgs" role="group" aria-label="Дэвсгэр">' + WD_BGS.map(function (b, k) {
      return '<button type="button" class="wd-bg" data-bg="' + k + '" style="background:' + b[1] + '" aria-label="Дэвсгэр: ' + b[0] + '" title="' + b[0] + '"></button>';
    }).join("") + "</div>" +
    '<div class="wd-worn" aria-live="polite"></div>' +
    '<div class="wd-tools"><button type="button" class="wd-tool" data-act="random">' + mmIcon("shuffle") + "<span>Санамсаргүй</span></button>" +
    '<button type="button" class="wd-tool" data-act="clear">' + mmIcon("eraser") + "<span>Бүгдийг тайлах</span></button></div>" +
    '<p class="wd-stat">' + unlocked + "/" + data.items.length + " хэрэгсэл нээгдсэн</p></section>" +
    '<section class="wd-panel"><div class="wd-tabs" role="tablist" aria-label="Ангилал"></div><div class="wd-grid" role="tabpanel"></div>' +
    '<p class="wd-toast" role="status" aria-live="polite"></p></section>' +
    '<div class="wd-savebar"><span class="wd-dirty">Хадгалаагүй өөрчлөлт байна</span>' +
    '<button type="button" class="wd-reset">Буцаах</button><button type="button" class="wd-save">' + mmIcon("tick") + "<span>Хадгалах</span></button></div></div>";
  var q = function (s) { return root.querySelector(s); };
  var toastTimer;
  function toast(t) { var el = q(".wd-toast"); el.textContent = t; el.classList.add("show"); clearTimeout(toastTimer); toastTimer = setTimeout(function () { el.classList.remove("show"); }, 2600); }
  function draw(popId) {
    q(".wd-art").innerHTML = art();
    if (popId) { var g = q('.wd-acc[data-id="' + popId + '"]'); if (g) g.classList.add("pop"); }
    q(".wd-base").setAttribute("href", data.moods[mood] ? data.moods[mood].src : "");
    Array.prototype.forEach.call(root.querySelectorAll(".wd-mood"), function (b, k) { b.classList.toggle("on", k === mood); b.setAttribute("aria-pressed", k === mood); });
    q(".wd-tabs").innerHTML = tabs(); q(".wd-grid").innerHTML = grid(); fitThumbs();
    q(".wd-stage").style.background = WD_BGS[bg][1];
    q(".wd-stage").setAttribute("data-bg", String(bg));
    Array.prototype.forEach.call(root.querySelectorAll(".wd-bg"), function (b, k) { b.classList.toggle("on", k === bg); b.setAttribute("aria-pressed", k === bg); });
    q(".wd-worn").innerHTML = cur.length ? cur.map(function (id) {
      return '<button type="button" class="wd-chip" data-off="' + id + '" aria-label="' + mmEsc(byId[id].name) + ' тайлах">' + mmEsc(byId[id].name) + '<span aria-hidden="true">×</span></button>';
    }).join("") : '<span class="wd-worn-empty">Юу ч өмсөөгүй</span>';
    root.querySelector(".wd").classList.toggle("dirty", !same(cur, saved));
  }
  function wear(id) {
    var it = byId[id]; if (!it) return;
    if (it.locked) { toast("«" + it.name + "» нээгдэхэд дахиад " + it.remaining + " өдөр мэдрэмжээ бүртгээрэй."); return; }
    var k = cur.indexOf(id);
    if (k >= 0) { cur.splice(k, 1); draw(); return; }
    cur = cur.filter(function (x) { return slotOf(x) !== it.slot; }); cur.push(id); draw(id);
  }
  root.addEventListener("click", function (e) {
    var b;
    if ((b = e.target.closest(".wd-item"))) { wear(b.getAttribute("data-id")); var f = q('.wd-item[data-id="' + b.getAttribute("data-id") + '"]'); if (f) f.focus({ preventScroll: true }); }
    else if ((b = e.target.closest(".wd-tab"))) { tab = b.getAttribute("data-tab"); draw(); var t = q('.wd-tab[data-tab="' + tab + '"]'); if (t) t.focus({ preventScroll: true }); }
    else if ((b = e.target.closest(".wd-mood"))) { mood = +b.getAttribute("data-mood"); draw(); }
    else if ((b = e.target.closest(".wd-bg"))) { bg = +b.getAttribute("data-bg"); try { localStorage.setItem("mm-wd-bg", bg); } catch (x) {} draw(); }
    else if ((b = e.target.closest(".wd-chip"))) { var off = b.getAttribute("data-off"); cur = cur.filter(function (x) { return x !== off; }); draw(); }
    else if ((b = e.target.closest('[data-act="clear"]'))) { cur = []; draw(); }
    else if ((b = e.target.closest('[data-act="random"]'))) {
      var pool = {}; data.items.forEach(function (it) { if (!it.locked) (pool[it.slot] = pool[it.slot] || []).push(it.id); });
      cur = []; Object.keys(pool).forEach(function (s) { if (Math.random() < .55) cur.push(pool[s][Math.floor(Math.random() * pool[s].length)]); });
      if (!cur.length) { var all = Object.keys(pool); if (all.length) cur.push(pool[all[0]][0]); }
      draw(cur[cur.length - 1]);
    }
    else if (e.target.closest(".wd-reset")) { cur = saved.slice(); draw(); }
    else if (e.target.closest(".wd-save")) { saved = cur.slice(); draw(); onSave(cur.slice()); }
  });
  if (window.__mmWdUnload) window.removeEventListener("beforeunload", window.__mmWdUnload);
  window.__mmWdUnload = function (e) { if (document.body.contains(root) && !same(cur, saved)) { e.preventDefault(); e.returnValue = ""; } };
  window.addEventListener("beforeunload", window.__mmWdUnload);
  draw();
  return { get: function () { return cur.slice(); } };
}

/* Утасны гарын товчлол нээгдэхэд чат дэлгэцээс гүйж алга болохгүй:
   iOS Safari хуудсыг өөрөө дээш түлхдэг тул чатыг яг харагдаж буй
   хэсэгт (visualViewport) тааруулж, мессежийн жагсаалтыг доод талд нь барина. */
(function () {
  var vv = window.visualViewport, root = document.documentElement, full = 0;
  function onChat() { return document.body && document.body.classList.contains("mm-chat-page"); }
  function stickLog() { var log = document.querySelector(".chat-log"); if (log) log.scrollTop = log.scrollHeight; }
  function update() {
    if (!vv) return;
    var h = Math.round(vv.height), top = Math.max(0, Math.round(vv.offsetTop));
    var a0 = document.activeElement, typing = !!(a0 && (a0.tagName === "TEXTAREA" || (a0.tagName === "INPUT" && !/^(checkbox|radio|button|submit|range|color)$/.test(a0.type))));
    full = typing ? Math.max(full, h) : h; // гар хаалттай үеийн өндрийг суурь болгоно
    root.style.setProperty("--mm-vvh", h + "px");
    root.style.setProperty("--mm-vvt", top + "px");
    var kb = typing && full - h > 120;
    root.classList.toggle("mm-kb-open", kb);
    if (onChat()) {
      if (window.scrollY) window.scrollTo(0, 0);
      var a = document.activeElement;
      if (a && a.closest && a.closest(".chat-form")) stickLog();
    }
  }
  if (vv) { vv.addEventListener("resize", update); vv.addEventListener("scroll", update); }
  window.addEventListener("orientationchange", function () { full = 0; setTimeout(update, 300); });
  document.addEventListener("focusin", function () { if (vv && !full) full = Math.round(vv.height); }, true);
  document.addEventListener("focusin", function (e) {
    if (onChat() && e.target.closest && e.target.closest(".chat-form")) { setTimeout(function () { update(); stickLog(); }, 60); setTimeout(function () { update(); stickLog(); }, 350); }
  });
  document.addEventListener("focusout", function () { if (onChat()) setTimeout(update, 120); });
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", update); else update();
})();

/* Сэтгэл зүйчийн «Агуулга»: урьдчилан харах, тэмдэгт тоолох, шүүлтүүр, «Засах» нээх. Flask ба демо хоёулаа дуудна. */
function mmContentEditor(root) {
  if (!root) return;
  var WHERE = { all: "Сурагчийн нүүр болон нийтийн нүүр хуудасны «Өнөөдрийн зөвлөмж» хэсэгт ингэж харагдана.",
    students: "Зөвхөн манай сургуулийн сурагчдын нүүр хуудсанд ингэж харагдана.",
    parents: "Нийтийн нүүр хуудасны «Эцэг эхчүүдэд» хэсэг болон «Эцэг эхчүүдэд» хуудсанд ингэж харагдана." };
  root.querySelectorAll("[data-count-for]").forEach(function (c) {
    var el = document.getElementById(c.getAttribute("data-count-for")); if (!el) return;
    var max = el.maxLength, upd = function () { c.textContent = el.value.length + "/" + max; c.classList.toggle("near", el.value.length > max * 0.9); };
    el.addEventListener("input", upd); upd();
  });
  root.querySelectorAll("[data-preview-target]").forEach(function (form) {
    var card = document.getElementById(form.getAttribute("data-preview-target")), where = document.getElementById(form.getAttribute("data-preview-target") + "-where");
    if (!card) return;
    var val = function (n) { var r = form.querySelector('[name="' + n + '"]:checked') || form.querySelector('[name="' + n + '"]:not([type=radio])'); return r ? r.value.trim() : ""; };
    var upd = function () {
      card.querySelector('[data-p="kind"]').textContent = val("kind") || "Зөвлөгөө";
      card.querySelector('[data-p="title"]').textContent = val("title") || "Гарчиг энд харагдана";
      card.querySelector('[data-p="body"]').textContent = val("body") || "Агуулга энд харагдана.";
      card.classList.toggle("empty", !val("title") && !val("body"));
      if (where) where.textContent = WHERE[val("audience")] || WHERE.all;
    };
    form.addEventListener("input", upd); form.addEventListener("change", upd); upd();
  });
  var tabs = root.querySelectorAll("[data-filter]");
  tabs.forEach(function (t) { t.addEventListener("click", function () {
    var f = t.getAttribute("data-filter");
    tabs.forEach(function (x) { x.classList.toggle("on", x === t); x.setAttribute("aria-selected", x === t ? "true" : "false"); });
    root.querySelectorAll(".ce-item").forEach(function (it) { it.hidden = f !== "all" && it.getAttribute("data-status") !== f; });
  }); });
  root.querySelectorAll("[data-edit]").forEach(function (b) { b.addEventListener("click", function () {
    var form = document.getElementById(b.getAttribute("data-edit")); if (!form) return;
    form.hidden = !form.hidden; b.setAttribute("aria-expanded", form.hidden ? "false" : "true");
    b.querySelector("span").textContent = form.hidden ? "Засах" : "Хаах";
    if (!form.hidden) { var i = form.querySelector("input[name=title]"); if (i) i.focus({ preventScroll: true }); form.scrollIntoView({ behavior: "smooth", block: "nearest" }); }
  }); });
}
