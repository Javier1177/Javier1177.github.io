(function () {
  "use strict";
  var doc = document, root = doc.documentElement;

  /* ---------- tema ---------- */
  var themeBtn = doc.querySelector(".tema-btn");
  function safeGet(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  function safeSet(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* sin almacenamiento */ } }
  var saved = safeGet("dh-tema");
  if (saved) root.setAttribute("data-theme", saved);
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var cur = root.getAttribute("data-theme");
      if (!cur) cur = window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
      var next = cur === "dark" ? "light" : "dark";
      root.setAttribute("data-theme", next);
      safeSet("dh-tema", next);
    });
  }

  /* ---------- menú móvil ---------- */
  var menuBtn = doc.querySelector(".menu-btn");
  if (menuBtn) {
    menuBtn.addEventListener("click", function () {
      var open = doc.body.classList.toggle("menu-abierto");
      menuBtn.setAttribute("aria-expanded", open ? "true" : "false");
    });
    doc.addEventListener("click", function (e) {
      if (!doc.body.classList.contains("menu-abierto")) return;
      if (e.target.closest(".lateral a") || (!e.target.closest(".lateral") && !e.target.closest(".menu-btn"))) {
        doc.body.classList.remove("menu-abierto");
        menuBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  /* ---------- abrir <details> al llegar por ancla ---------- */
  function openForHash() {
    var id = decodeURIComponent(location.hash.slice(1));
    if (!id) return;
    var el = doc.getElementById(id);
    if (!el) return;
    var p = el;
    while (p) {
      if (p.tagName === "DETAILS") p.open = true;
      p = p.parentElement;
    }
    setTimeout(function () { el.scrollIntoView({ block: "start" }); }, 30);
  }
  window.addEventListener("hashchange", openForHash);
  openForHash();

  /* ---------- expandir / contraer fichas ---------- */
  doc.querySelectorAll("[data-fichas]").forEach(function (b) {
    b.addEventListener("click", function () {
      var open = b.getAttribute("data-fichas") === "abrir";
      doc.querySelectorAll("details.ficha").forEach(function (d) { d.open = open; });
    });
  });
  window.addEventListener("beforeprint", function () {
    doc.querySelectorAll("details").forEach(function (d) { d.setAttribute("data-estaba", d.open ? "1" : "0"); d.open = true; });
  });
  window.addEventListener("afterprint", function () {
    doc.querySelectorAll("details[data-estaba]").forEach(function (d) { d.open = d.getAttribute("data-estaba") === "1"; });
  });

  /* ---------- resaltar sección visible en el menú lateral ---------- */
  var subLinks = doc.querySelectorAll(".lateral .sub a");
  if (subLinks.length && "IntersectionObserver" in window) {
    var map = {};
    subLinks.forEach(function (a) { map[a.getAttribute("href").split("#")[1]] = a; });
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) {
          subLinks.forEach(function (a) { a.classList.remove("visto"); });
          var a = map[en.target.id];
          if (a) a.classList.add("visto");
        }
      });
    }, { rootMargin: "-80px 0px -70% 0px" });
    doc.querySelectorAll("main section.seccion[id]").forEach(function (s) { io.observe(s); });
  }

  /* ---------- glosario: filtro ---------- */
  var filtro = doc.querySelector("#filtro-glosario");
  if (filtro) {
    filtro.addEventListener("input", function () {
      var q = norm(filtro.value);
      doc.querySelectorAll("#tabla-glosario tbody tr").forEach(function (tr) {
        tr.style.display = !q || norm(tr.textContent).indexOf(q) !== -1 ? "" : "none";
      });
    });
  }

  /* ---------- buscador ---------- */
  function norm(s) {
    return (s || "").toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g, "");
  }
  var input = doc.querySelector(".buscador input");
  var box = doc.querySelector(".resultados");
  var index = window.INDICE || [];
  var sel = -1;
  if (index.length) index.forEach(function (e) { e._t = norm(e.t); e._x = norm(e.x); });

  function esc(s) { return s.replace(/[&<>"]/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]; }); }

  function snippet(e, terms) {
    var low = e._x, pos = -1;
    for (var i = 0; i < terms.length; i++) {
      var p = low.indexOf(terms[i]);
      if (p !== -1 && (pos === -1 || p < pos)) pos = p;
    }
    if (pos === -1) return esc(e.x.slice(0, 130));
    var start = Math.max(0, pos - 50);
    var txt = e.x.slice(start, start + 150);
    return (start > 0 ? "…" : "") + highlight(txt, terms) + (start + 150 < e.x.length ? "…" : "");
  }
  function highlight(txt, terms) {
    var n = norm(txt), marks = [];
    terms.forEach(function (t) {
      if (!t) return;
      var from = 0, p;
      while ((p = n.indexOf(t, from)) !== -1) { marks.push([p, p + t.length]); from = p + t.length; }
    });
    if (!marks.length || n.length !== txt.length) return esc(txt);
    marks.sort(function (a, b) { return a[0] - b[0]; });
    var out = "", last = 0;
    marks.forEach(function (m) {
      if (m[0] < last) return;
      out += esc(txt.slice(last, m[0])) + "<mark>" + esc(txt.slice(m[0], m[1])) + "</mark>";
      last = m[1];
    });
    return out + esc(txt.slice(last));
  }

  function search(q) {
    var terms = norm(q).split(/\s+/).filter(Boolean);
    if (!terms.length) return [];
    var res = [];
    index.forEach(function (e) {
      var score = 0, ok = true;
      for (var i = 0; i < terms.length; i++) {
        var inT = e._t.indexOf(terms[i]) !== -1, inX = e._x.indexOf(terms[i]) !== -1;
        if (!inT && !inX) { ok = false; break; }
        score += inT ? 10 : 1;
      }
      if (ok) res.push({ e: e, s: score + (e.l === 2 ? 2 : 0) });
    });
    res.sort(function (a, b) { return b.s - a.s; });
    return { items: res.slice(0, 30), terms: terms };
  }

  function render(q) {
    var r = search(q);
    if (!r.items) { box.classList.remove("abierto"); box.innerHTML = ""; return; }
    sel = -1;
    if (!r.items.length) {
      box.innerHTML = '<div class="vacio">Sin resultados para «' + esc(q) + '».</div>';
    } else {
      box.innerHTML = r.items.map(function (it) {
        var e = it.e;
        return '<a href="' + e.u + '"><div class="r-t">' + highlight(e.t, r.terms) + '</div><div class="r-p">' + esc(e.p) + '</div><div class="r-x">' + snippet(e, r.terms) + '</div></a>';
      }).join("");
    }
    box.classList.add("abierto");
  }

  if (input && box) {
    input.addEventListener("input", function () { render(input.value.trim()); });
    input.addEventListener("focus", function () { if (input.value.trim()) render(input.value.trim()); });
    input.addEventListener("keydown", function (e) {
      var links = box.querySelectorAll("a");
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        if (!links.length) return;
        e.preventDefault();
        sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + links.length) % links.length;
        links.forEach(function (l, i) { l.classList.toggle("activo", i === sel); });
        links[sel].scrollIntoView({ block: "nearest" });
      } else if (e.key === "Enter" && links.length) {
        e.preventDefault();
        (links[sel >= 0 ? sel : 0]).click();
      } else if (e.key === "Escape") {
        box.classList.remove("abierto"); input.blur();
      }
    });
    doc.addEventListener("click", function (e) {
      if (!e.target.closest(".buscador")) box.classList.remove("abierto");
      else if (e.target.closest(".resultados a")) { box.classList.remove("abierto"); }
    });
    doc.addEventListener("keydown", function (e) {
      if (e.key === "/" && doc.activeElement !== input && !/INPUT|TEXTAREA/.test(doc.activeElement.tagName)) {
        e.preventDefault(); input.focus();
      }
    });
  }
})();
