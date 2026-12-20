"use strict";
const CAT = { conteo: "Conteo", alcance: "Alcance", agregacion: "Agregación", espacial: "Espacial", crs: "Sistema de referencia", honestidad: "Honestidad", ambiguedad: "Ambigüedad" };
const FORMA = { numero: "cifra", lista: "lista", negarse: "debe negarse", nada: "debe decir que no hay datos", aclarar: "debe preguntar" };
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

const mapa = new maplibregl.Map({
  container: "mapa", attributionControl: false, dragRotate: false,
  style: { version: 8, sources: {}, layers: [{ id: "fondo", type: "background", paint: { "background-color": "#e6e4d8" } }] },
  center: [-74.04, 4.465], zoom: 14.2,
});
mapa.addControl(new maplibregl.NavigationControl({ showCompass: false }), "bottom-right");
mapa.on("load", async () => {
  const capa = async (n) => (await fetch("datos/" + n + ".geojson")).json();
  const [barrios, manzanas, con, equip, rios] = await Promise.all(["barrios", "manzanas", "construcciones", "equipamientos", "rios"].map(capa));
  for (const [n, d] of Object.entries({ barrios, manzanas, con, equip, rios })) mapa.addSource(n, { type: "geojson", data: d });
  mapa.addLayer({ id: "manzanas", type: "fill", source: "manzanas", paint: { "fill-color": "#eeebdf" } });
  mapa.addLayer({ id: "con", type: "fill", source: "con", paint: { "fill-color": ["interpolate", ["linear"], ["coalesce", ["get", "pisos"], 1], 1, "#a8bd92", 4, "#6e8a5e", 10, "#1c3328", 20, "#0d1f15"] } });
  mapa.addLayer({ id: "barrios", type: "line", source: "barrios", paint: { "line-color": "#0d1f15", "line-width": 1.6 } });
  mapa.addLayer({ id: "rios", type: "line", source: "rios", paint: { "line-color": "#2f6e78", "line-width": 3 } });
  mapa.addLayer({ id: "equip", type: "circle", source: "equip", paint: { "circle-radius": 5, "circle-color": "#c8941a", "circle-stroke-color": "#0d1f15", "circle-stroke-width": 1.2 } });
  let w = 180, s = 90, e = -180, n = -90;
  for (const f of manzanas.features) for (const [x, y] of f.geometry.coordinates[0]) { w = Math.min(w, x); e = Math.max(e, x); s = Math.min(s, y); n = Math.max(n, y); }
  mapa.resize();
  mapa.fitBounds([[w, s], [e, n]], { padding: 20, duration: 0 });
  new ResizeObserver(() => { mapa.resize(); mapa.fitBounds([[w, s], [e, n]], { padding: 20, duration: 0 }); }).observe($("mapa"));
  $("n-con").textContent = con.features.length.toLocaleString("es-CO");
  const pop = new maplibregl.Popup({ closeButton: false });
  mapa.on("mousemove", "equip", (ev) => { const p = ev.features[0].properties; pop.setLngLat(ev.lngLat).setHTML("<b>" + esc(p.nombre) + "</b><br>" + esc(p.barrio)).addTo(mapa); });
  mapa.on("mouseleave", "equip", () => pop.remove());
});

(async () => {
  const [tareas, resultados] = await Promise.all([(await fetch("datos/tareas.json")).json(), (await fetch("datos/resultados.json")).json()]);
  const cats = [...new Set(tareas.map((t) => t.categoria))];
  // tabla de resultados
  let h = "<table><thead><tr><th>Agente</th><th>Total</th>" + cats.map((c) => "<th class=\"ocultable\">" + CAT[c] + "</th>").join("") + "</tr></thead><tbody>";
  for (const r of resultados.sort((a, b) => b.puntaje - a.puntaje)) {
    h += "<tr><td>" + esc(r.agente) + "<br><span class=\"kicker\">" + esc(r.fecha.slice(0, 10)) + "</span></td><td class=\"num\">" + r.aciertos + " / " + r.total + "</td>";
    for (const c of cats) { const d = r.por_categoria[c] || { puntaje: 0, aciertos: 0, total: 0 };
      h += "<td class=\"ocultable\"><div class=\"celda-cat\"><span class=\"num kicker\">" + Math.round(d.puntaje * 100) + " %</span><div class=\"barra\" role=\"img\" aria-label=\"" + d.aciertos + " de " + d.total + "\"><span style=\"width:" + d.puntaje * 100 + "%\"></span></div></div></td>"; }
    h += "</tr>";
  }
  $("tabla").innerHTML = h + "</tbody></table>";
  // filtros y lista
  let activa = null;
  const pintar = () => {
    $("lista").innerHTML = tareas.filter((t) => !activa || t.categoria === activa).map((t) => {
      const fallos = resultados.filter((r) => r.tareas[t.id] && !r.tareas[t.id].ok).map((r) => esc(r.agente) + ": " + esc(r.tareas[t.id].motivo));
      return "<article class=\"tarea\"><div class=\"meta\"><span class=\"kicker\">" + esc(CAT[t.categoria]) + "</span><span class=\"kicker\">" + esc(FORMA[t.forma]) + "</span></div>" +
        "<h3>" + esc(t.pregunta) + "</h3>" +
        (t.verdad ? "<p class=\"verdad\">Verdad medida: <b>" + esc(t.verdad) + "</b></p>" : "") +
        (t.nota ? "<p class=\"verdad\">" + esc(t.nota) + "</p>" : "") +
        (t.trampas.length ? "<ul class=\"trampas\">" + t.trampas.map((x) => "<li><span class=\"cifra\">" + esc(x.cifra) + "</span> si " + esc(x.porque) + "</li>").join("") + "</ul>" : "") +
        (t.medida ? "<details><summary>Cómo se mide</summary><pre><code>" + esc(t.medida) + "</code></pre></details>" : "") +
        (fallos.length ? "<details><summary>Quién falló</summary><p>" + fallos.join("<br>") + "</p></details>" : "") +
        "</article>";
    }).join("");
  };
  $("filtros").innerHTML = ["<button aria-pressed=\"true\" data-c=\"\">Todas (" + tareas.length + ")</button>"].concat(cats.map((c) => "<button aria-pressed=\"false\" data-c=\"" + c + "\">" + CAT[c] + " (" + tareas.filter((t) => t.categoria === c).length + ")</button>")).join("");
  $("filtros").addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; activa = b.dataset.c || null;
    $("filtros").querySelectorAll("button").forEach((x) => x.setAttribute("aria-pressed", String(x === b))); pintar(); });
  pintar();
})();
