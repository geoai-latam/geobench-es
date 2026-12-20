"""Escribe los datos de la página del banco: el municipio en GeoJSON, las tareas y los resultados."""
from __future__ import annotations

import json
from pathlib import Path

import duckdb

from .evaluar import formato
from .tareas import cargar, medir

CAPAS = {
    "manzanas": "SELECT codigo, barrio, geom FROM manzanas",
    "construcciones": "SELECT c.id, c.pisos, l.barrio, c.geom FROM construcciones c JOIN lotes l ON c.lote = l.codigo",
    "equipamientos": "SELECT tipo, nombre, barrio, geom FROM equipamientos",
    "rios": "SELECT nombre, geom FROM rios",
    "barrios": "SELECT nombre, geom FROM barrios",
}


def escribir(base: str, carpeta: Path | str, resultados: list[Path]) -> None:
    carpeta = Path(carpeta)
    (carpeta / "datos").mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(base, read_only=True)
    con.execute("LOAD spatial")
    for nombre, sql in CAPAS.items():
        rel = con.execute(f"""SELECT * EXCLUDE (geom),
            ST_AsGeoJSON(ST_ReducePrecision(ST_Transform(geom, 'EPSG:9377', 'EPSG:4326', always_xy := true), 0.0000001)) AS g
            FROM ({sql})""")
        cols = [c[0] for c in rel.description]
        feats = [{"type": "Feature", "geometry": json.loads(f[-1]), "properties": dict(zip(cols[:-1], f[:-1]))}
                 for f in rel.fetchall()]
        (carpeta / "datos" / f"{nombre}.geojson").write_text(
            json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    tareas = []
    for t in cargar():
        verdad, trampas = medir(con, t)
        tareas.append({
            "id": t["id"], "categoria": t["categoria"], "pregunta": t["pregunta"], "forma": t["forma"],
            "verdad": (str(int(verdad)) if t.get("codigo") else formato(verdad) if t["forma"] == "numero" else
                       "; ".join(f"{n}: {formato(c)}" for n, c in verdad) if t["forma"] == "lista" else None),
            "medida": t.get("medida"), "nota": t.get("nota"),
            "trampas": [{"cifra": str(int(v)) if t.get("codigo") else formato(v), "porque": p} for v, p in trampas],
        })
    con.close()
    (carpeta / "datos" / "tareas.json").write_text(json.dumps(tareas, ensure_ascii=False, indent=1), encoding="utf-8")
    informes = []
    for r in resultados:
        inf = json.loads(Path(r).read_text(encoding="utf-8"))
        informes.append({k: inf[k] for k in ("agente", "fecha", "puntaje", "aciertos", "total", "por_categoria", "trampas_pisadas")}
                        | {"tareas": {t["id"]: {"ok": t["ok"], "motivo": t["motivo"], "respuesta": t["respuesta"]} for t in inf["tareas"]}})
    (carpeta / "datos" / "resultados.json").write_text(json.dumps(informes, ensure_ascii=False, indent=1), encoding="utf-8")
