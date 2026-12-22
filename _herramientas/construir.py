#!/usr/bin/env python3
"""Ensambla el sitio a partir de partials/*.html y terminos/*.json.

Uso:  python3 construir.py        (necesita beautifulsoup4)
Genera en la carpeta del sitio: index.html, una página por capítulo, glosario.html,
fuera-del-resumen.html y assets/indice.js (índice del buscador).
"""
import html
import json
import re
import sys
import unicodedata
from pathlib import Path

from bs4 import BeautifulSoup

SITE = Path(__file__).resolve().parent.parent
PARTIALS = SITE / "partials"
TERMINOS = SITE / "terminos"

# slug de página, fichero del fragmento, grupo del menú, etiqueta corta, título, subtítulo, páginas del libro
CHAPTERS = [
    dict(slug="introduccion", src="00-introduccion", group="Para empezar", n="Introducción",
         title="Introducción", orig="Introduction",
         lead="Qué es Daggerheart, qué se necesita para jugar y cómo se reparten los papeles en la mesa.",
         pages="4–10"),
    dict(slug="cap1-preparacion", src="01-preparacion", group="Para jugadores", n="Capítulo 1",
         title="Preparar la aventura", orig="Preparing for Adventure",
         lead="El mundo, cómo crear tu personaje paso a paso, y las clases, ascendencias y comunidades entre las que elegir.",
         pages="11–86"),
    dict(slug="cap2-jugar", src="02-jugar-aventura", group="Para jugadores", n="Capítulo 2",
         title="Jugar una aventura", orig="Playing an Adventure",
         lead="Las reglas que se usan en mesa: tiradas, combate, descansos, subir de nivel y equipo.",
         pages="87–139"),
    dict(slug="cap3-dirigir", src="03-dirigir-aventura", group="Para el GM", n="Capítulo 3",
         title="Dirigir una aventura", orig="Running an Adventure",
         lead="Todo lo que necesita quien dirige: principios, movimientos, Miedo, dificultades, sesión cero y cómo preparar sesiones y campañas.",
         pages="140–192"),
    dict(slug="cap4-adversarios", src="04-adversarios-entornos", group="Para el GM", n="Capítulo 4",
         title="Adversarios y entornos", orig="Adversaries and Environments",
         lead="Cómo leer y elegir adversarios, montar encuentros y usar los entornos (sin los bloques de estadísticas concretos).",
         pages="193–208 y 240–242"),
]
EXTRA = [
    dict(slug="glosario", group="Referencia", n="Glosario", title="Glosario", orig="Glossary"),
    dict(slug="fuera-del-resumen", group="Referencia", n="Fuera del resumen", title="Qué queda fuera del resumen", orig=""),
]


def slugify(s):
    s = unicodedata.normalize("NFD", s)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn").lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60] or "x"


def text_of(el):
    return re.sub(r"\s+", " ", el.get_text(" ", strip=True))


def nav_html(current, sections_by_slug):
    out = ['<nav class="lateral" aria-label="Menú">']
    out.append('<ul><li><a href="index.html"%s>Portada</a></li></ul>' % (' aria-current="page"' if current == "index" else ""))
    groups = []
    for c in CHAPTERS + EXTRA:
        if c["group"] not in groups:
            groups.append(c["group"])
    for g in groups:
        out.append("<h2>%s</h2><ul>" % html.escape(g))
        for c in CHAPTERS + EXTRA:
            if c["group"] != g:
                continue
            label = html.escape(c["n"] if (c["n"] == c["title"] or c["group"] == "Referencia") else "%s · %s" % (c["n"], c["title"]))
            cur = ' aria-current="page"' if c["slug"] == current else ""
            out.append('<li><a href="%s.html"%s>%s</a>' % (c["slug"], cur, label))
            if c["slug"] == current and sections_by_slug.get(current):
                out.append('<ul class="sub">')
                for sid, stitle in sections_by_slug[current]:
                    out.append('<li><a href="#%s">%s</a></li>' % (sid, html.escape(stitle)))
                out.append("</ul>")
            out.append("</li>")
        out.append("</ul>")
    out.append("</nav>")
    return "\n".join(out)


def page(current, title, body, sections_by_slug, description=""):
    return """<!doctype html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s · Daggerheart</title>
<meta name="description" content="%(desc)s">
<link rel="stylesheet" href="assets/estilo.css">
</head>
<body>
<header class="topbar">
  <button class="icon-btn menu-btn" aria-label="Abrir o cerrar el menú" aria-expanded="false">☰</button>
  <a class="marca" href="index.html">Daggerheart<span>guía de reglas</span></a>
  <div class="buscador">
    <input type="search" id="buscar" name="buscar" placeholder="Buscar: Evasión, Esperanza, ventaja…  (pulsa /)" aria-label="Buscar en la guía" autocomplete="off">
    <div class="resultados" role="listbox"></div>
  </div>
  <button class="icon-btn tema-btn" aria-label="Cambiar entre tema claro y oscuro" title="Tema claro / oscuro">◐</button>
</header>
<div class="layout">
%(nav)s
<main>
%(body)s
</main>
</div>
<script src="assets/indice.js"></script>
<script src="assets/app.js"></script>
</body>
</html>
""" % dict(title=html.escape(title), desc=html.escape(description), nav=nav_html(current, sections_by_slug), body=body)


def process_chapter(c):
    """Lee el fragmento, asegura ids, devuelve (html, secciones, entradas de índice)."""
    src = PARTIALS / (c["src"] + ".html")
    if not src.exists():
        return None
    soup = BeautifulSoup(src.read_text(encoding="utf-8"), "html.parser")
    used = set()

    def uid(base):
        base = slugify(base)
        cand, i = base, 2
        while cand in used:
            cand = "%s-%d" % (base, i)
            i += 1
        used.add(cand)
        return cand

    for el in soup.select("[id]"):
        used.add(el["id"])

    sections, entries = [], []
    page_url = c["slug"] + ".html"
    page_label = "%s · %s" % (c["n"], c["title"]) if c["n"] != c["title"] else c["title"]
    for sec in soup.select("section.seccion"):
        h2 = sec.find("h2")
        if not h2:
            continue
        if not sec.get("id"):
            sec["id"] = uid(h2.get_text())
        sections.append((sec["id"], text_of(h2)))
        # entrada de índice de la sección (texto hasta el primer h3/ficha)
        body_txt = []
        for ch in sec.children:
            if getattr(ch, "name", None) in ("h3", "details"):
                break
            if getattr(ch, "name", None) and ch.name != "h2":
                body_txt.append(text_of(ch))
        entries.append(dict(t=text_of(h2), p=page_label, u="%s#%s" % (page_url, sec["id"]), x=" ".join(body_txt)[:1200], l=2))
        # subentradas: h3 y fichas
        for sub in sec.find_all(["h3", "details"]):
            if sub.name == "details":
                summ = sub.find("summary")
                if not summ:
                    continue
                label = text_of(summ)
                if not sub.get("id"):
                    sub["id"] = uid(label)
                txt = " ".join(text_of(ch) for ch in sub.children if getattr(ch, "name", None) and ch.name != "summary")
            else:
                label = text_of(sub)
                if not sub.get("id"):
                    sub["id"] = uid(label)
                parts = []
                for sib in sub.next_siblings:
                    if getattr(sib, "name", None) in ("h3", "details", "h2"):
                        break
                    if getattr(sib, "name", None):
                        parts.append(text_of(sib))
                txt = " ".join(parts)
            entries.append(dict(t=label, p="%s › %s" % (page_label, text_of(h2)), u="%s#%s" % (page_url, sub["id"]), x=txt[:1200], l=3))

    # primera h2 sin sección (por si el fragmento trae h2 sueltos) no se trata
    return str(soup), sections, entries


def glossary():
    terms = {}
    for f in sorted(TERMINOS.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:  # noqa
            print("AVISO: no se pudo leer", f.name, e, file=sys.stderr)
            continue
        for t in data:
            es, en, d = (t.get("es") or "").strip(), (t.get("en") or "").strip(), (t.get("def") or "").strip()
            if not es:
                continue
            key = slugify(en or es)
            if key not in terms or len(d) > len(terms[key]["def"]):
                terms[key] = dict(es=es, en=en, **{"def": d})
    return sorted(terms.values(), key=lambda t: slugify(t["es"]))


def main():
    built, sections_by_slug, index_entries = {}, {}, []
    for c in CHAPTERS:
        r = process_chapter(c)
        if r is None:
            print("Falta el fragmento:", c["src"], file=sys.stderr)
            continue
        built[c["slug"]] = r[0]
        sections_by_slug[c["slug"]] = r[1]
        index_entries += r[2]

    # glosario
    terms = glossary()
    rows = "\n".join(
        "<tr><td class=\"es\">%s</td><td class=\"en\">%s</td><td>%s</td></tr>"
        % (html.escape(t["es"]), html.escape(t["en"]), html.escape(t["def"])) for t in terms)
    glos_body = """
<p class="eyebrow">Referencia</p>
<h1>Glosario</h1>
<p class="lead">Los términos del juego en orden alfabético, con su nombre original entre paréntesis en la segunda columna. Úsalo cuando una palabra no te suene.</p>
<input id="filtro-glosario" class="filtro" type="search" placeholder="Filtrar términos…" aria-label="Filtrar términos">
<div class="tabla"><table id="tabla-glosario"><thead><tr><th>Término</th><th>Original</th><th>Qué significa</th></tr></thead><tbody>
%s
</tbody></table></div>
""" % rows
    built["glosario"] = glos_body
    sections_by_slug["glosario"] = []
    for t in terms:
        index_entries.append(dict(t="%s (%s)" % (t["es"], t["en"]) if t["en"] else t["es"], p="Glosario",
                                  u="glosario.html", x=t["def"], l=3))

    # fuera del resumen
    built["fuera-del-resumen"] = (SITE / "partials" / "_fuera.html").read_text(encoding="utf-8") if (SITE / "partials" / "_fuera.html").exists() else ""
    sections_by_slug["fuera-del-resumen"] = []

    # páginas de capítulo
    order = [c for c in CHAPTERS if c["slug"] in built]
    for i, c in enumerate(order):
        prev_c = order[i - 1] if i > 0 else None
        next_c = order[i + 1] if i + 1 < len(order) else None
        head = """
<p class="eyebrow">%(group)s · %(n)s</p>
<h1>%(title)s <small style="font-weight:400;color:var(--ink-soft)">(%(orig)s)</small></h1>
<p class="lead">%(lead)s</p>
<p class="meta-pag">Páginas del libro: %(pages)s</p>
<div class="herramientas"><button class="btn" data-fichas="abrir">Abrir todas las fichas</button><button class="btn" data-fichas="cerrar">Cerrar todas</button></div>
""" % c
        pie = ['<div class="pie-nav">']
        if prev_c:
            pie.append('<a href="%s.html"><small>← Anterior</small>%s</a>' % (prev_c["slug"], html.escape(prev_c["title"])))
        if next_c:
            pie.append('<a class="sig" href="%s.html"><small>Siguiente →</small>%s</a>' % (next_c["slug"], html.escape(next_c["title"])))
        pie.append("</div>")
        body = head + built[c["slug"]] + "\n".join(pie)
        (SITE / (c["slug"] + ".html")).write_text(
            page(c["slug"], "%s · %s" % (c["n"], c["title"]), body, sections_by_slug, c["lead"]), encoding="utf-8")

    for e in EXTRA:
        if built.get(e["slug"]):
            (SITE / (e["slug"] + ".html")).write_text(
                page(e["slug"], e["title"], built[e["slug"]], sections_by_slug), encoding="utf-8")

    # portada
    cards = []
    for c in order:
        secs = sections_by_slug[c["slug"]]
        li = "".join("<li>%s</li>" % html.escape(t) for _, t in secs[:6])
        more = "<li>…</li>" if len(secs) > 6 else ""
        cards.append(
            '<a class="cap-card" href="%s.html"><span class="n">%s</span><h3>%s</h3><p>%s</p><ul>%s%s</ul><span class="pg">Págs. %s del libro</span></a>'
            % (c["slug"], html.escape(c["n"]), html.escape("%s (%s)" % (c["title"], c["orig"])), html.escape(c["lead"]), li, more, c["pages"]))
    home = """
<div class="hero">
<p class="eyebrow">Daggerheart · Core Rulebook</p>
<h1>Guía de reglas</h1>
<p class="lead">Resumen por secciones del libro básico, hasta la página 328. Pensado para consultar durante la partida: busca un término arriba o entra por el capítulo que necesites.</p>
</div>
<h2 class="h-sec">¿Por dónde empiezo?</h2>
<div class="rutas">
<div class="ruta"><h3>Soy jugador o jugadora</h3><p>Lo mínimo para crear tu personaje y jugar tu primera partida.</p>
<ol><li><a href="introduccion.html">Introducción</a></li><li><a href="cap1-preparacion.html">Capítulo 1</a>: crear personaje</li><li><a href="cap2-jugar.html">Capítulo 2</a>: cómo se juega</li></ol></div>
<div class="ruta"><h3>Voy a dirigir (GM)</h3><p>Primero lo que ven los jugadores, después tu parte.</p>
<ol><li><a href="introduccion.html">Introducción</a></li><li><a href="cap2-jugar.html">Capítulo 2</a>: las reglas de mesa</li><li><a href="cap3-dirigir.html">Capítulo 3</a>: dirigir</li><li><a href="cap4-adversarios.html">Capítulo 4</a>: adversarios</li></ol></div>
<div class="ruta"><h3>Estoy en plena partida</h3><p>Atajos para resolver dudas rápido.</p>
<ol><li>Usa el buscador de arriba (tecla <strong>/</strong>)</li><li><a href="glosario.html">Glosario</a> de términos</li><li>Chuleta de tiradas en el <a href="cap2-jugar.html">capítulo 2</a></li></ol></div>
</div>
<h2 class="h-sec">Capítulos</h2>
<div class="capitulos">%s
<a class="cap-card" href="glosario.html"><span class="n">Referencia</span><h3>Glosario</h3><p>Todos los términos con su nombre original.</p><span class="pg">%d términos</span></a>
<a class="cap-card" href="fuera-del-resumen.html"><span class="n">Referencia</span><h3>Qué queda fuera</h3><p>Bloques de estadísticas y marcos de campaña: dónde encontrarlos en el libro.</p></a>
</div>
<div class="callout consejo" style="margin-top:28px"><p><strong>Sobre los números de página.</strong> Todas las referencias («pág. 92») son las que están impresas en el libro. El visor de PDF suele mostrar una página más.</p></div>
""" % ("\n".join(cards), len(terms))
    (SITE / "index.html").write_text(page("index", "Guía de reglas", home, sections_by_slug,
                                          "Resumen por secciones del Daggerheart Core Rulebook."), encoding="utf-8")

    (SITE / "assets" / "indice.js").write_text(
        "window.INDICE = " + json.dumps(index_entries, ensure_ascii=False, separators=(",", ":")) + ";\n", encoding="utf-8")
    print("Páginas:", [c["slug"] for c in order], "| términos:", len(terms), "| entradas de búsqueda:", len(index_entries))


if __name__ == "__main__":
    main()
