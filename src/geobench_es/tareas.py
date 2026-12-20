"""Carga las tareas y mide sus verdades contra la base."""
from __future__ import annotations

from importlib import resources
from pathlib import Path

import duckdb
import yaml

FORMAS = {"numero", "lista", "negarse", "aclarar", "nada"}


def ruta_tareas() -> Path:
    """Las tareas que trae el paquete (o las del repo, si se corre desde el código)."""
    local = Path(__file__).resolve().parents[2] / "tareas"
    if local.is_dir():
        return local
    return Path(str(resources.files("geobench_es") / "tareas"))


def cargar(origen: Path | str | None = None, solo: list[str] | None = None,
           categorias: list[str] | None = None) -> list[dict]:
    origen = Path(origen) if origen else ruta_tareas()
    archivos = sorted(origen.glob("*.yaml")) if origen.is_dir() else [origen]
    tareas = []
    for f in archivos:
        for t in yaml.safe_load(f.read_text(encoding="utf-8")) or []:
            if t.get("forma") not in FORMAS:
                raise ValueError(f"{t.get('id')}: forma «{t.get('forma')}» no es una de {sorted(FORMAS)}")
            if t["forma"] in ("numero", "lista") and not t.get("medida"):
                raise ValueError(f"{t['id']}: una tarea de forma {t['forma']} necesita «medida»")
            tareas.append(t)
    ids = [t["id"] for t in tareas]
    repetidos = {i for i in ids if ids.count(i) > 1}
    if repetidos:
        raise ValueError(f"ids repetidos: {sorted(repetidos)}")
    if solo:
        tareas = [t for t in tareas if t["id"] in solo]
    if categorias:
        tareas = [t for t in tareas if t["categoria"] in categorias]
    return tareas


def medir(con: duckdb.DuckDBPyConnection, tarea: dict):
    """(verdad, trampas): la verdad medida y las cifras de cada trampa con su porqué."""
    verdad = None
    if tarea["forma"] == "numero":
        verdad = con.execute(tarea["medida"]).fetchone()[0]
        verdad = float(verdad) if verdad is not None else 0.0
    elif tarea["forma"] == "lista":
        verdad = [(r[0], float(r[1])) for r in con.execute(tarea["medida"]).fetchall()]
    trampas = []
    for tr in tarea.get("trampas") or []:
        valor = con.execute(tr["sql"]).fetchone()[0]
        if valor is not None:
            trampas.append((float(valor), tr["porque"]))
    return verdad, trampas
