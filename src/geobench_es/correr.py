"""Corre un agente sobre las tareas y escribe el informe."""
from __future__ import annotations

import json
import time
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import duckdb

from . import __version__
from .agentes import Agente
from .evaluar import Veredicto, evaluar, formato
from .tareas import medir


def correr(agente: Agente, tareas: list[dict], base: str, repeticiones: int = 1, avisar=print) -> dict:
    con = duckdb.connect(base, read_only=True)
    con.execute("LOAD spatial")
    medidas = {t["id"]: medir(con, t) for t in tareas}
    con.close()
    veredictos: list[Veredicto] = []
    for t in tareas:
        verdad, trampas = medidas[t["id"]]
        for r in range(repeticiones):
            t0 = time.perf_counter()
            try:
                texto, extra = agente.responder(t["pregunta"], t, base)
            except Exception as e:  # noqa: BLE001 — un agente que revienta pierde la tarea, no la corrida
                texto, extra = "", {"error": f"{type(e).__name__}: {e}"[:300]}
            v = evaluar(t, texto, verdad, trampas)
            v.segundos = round(time.perf_counter() - t0, 2)
            v.extra = {**extra, "repeticion": r + 1}
            if extra.get("error") and not v.ok:
                v.motivo = extra["error"]
            veredictos.append(v)
            avisar(f"{'OK ' if v.ok else 'NO '} {t['id']:<34} {v.motivo}")
    return resumen(agente.nombre, veredictos)


def resumen(agente: str, veredictos: list[Veredicto]) -> dict:
    por_cat = defaultdict(lambda: [0, 0])
    trampas = defaultdict(int)
    for v in veredictos:
        por_cat[v.categoria][0] += v.ok
        por_cat[v.categoria][1] += 1
        if v.trampa:
            trampas[v.trampa] += 1
    total_ok = sum(v.ok for v in veredictos)
    return {
        "geobench_es": __version__,
        "agente": agente,
        "fecha": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "puntaje": round(total_ok / len(veredictos), 4) if veredictos else 0,
        "aciertos": total_ok,
        "total": len(veredictos),
        "por_categoria": {c: {"aciertos": a, "total": n, "puntaje": round(a / n, 4)} for c, (a, n) in sorted(por_cat.items())},
        "trampas_pisadas": dict(sorted(trampas.items(), key=lambda kv: -kv[1])),
        "tareas": [v.como_dict() for v in veredictos],
    }


def guardar(informe: dict, carpeta: Path | str) -> tuple[Path, Path]:
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = informe["fecha"].replace(":", "") + "_" + "".join(c if c.isalnum() else "-" for c in informe["agente"])
    j = carpeta / f"{nombre}.json"
    j.write_text(json.dumps(informe, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    m = carpeta / f"{nombre}.md"
    m.write_text(markdown(informe), encoding="utf-8")
    return j, m


def markdown(inf: dict) -> str:
    l = [f"# GeoBench ES · {inf['agente']}", "",
         f"**{inf['aciertos']} de {inf['total']}** ({inf['puntaje'] * 100:.1f} %) · {inf['fecha']} · v{inf['geobench_es']}", "",
         "| Categoría | Aciertos | Puntaje |", "|---|---:|---:|"]
    for c, d in inf["por_categoria"].items():
        l.append(f"| {c} | {d['aciertos']} / {d['total']} | {d['puntaje'] * 100:.0f} % |")
    if inf["trampas_pisadas"]:
        l += ["", "## Trampas pisadas", ""] + [f"- {n} × {t}" for t, n in inf["trampas_pisadas"].items()]
    fallas = [t for t in inf["tareas"] if not t["ok"]]
    if fallas:
        l += ["", "## Lo que falló", "", "| Tarea | Por qué | Respuesta |", "|---|---|---|"]
        for t in fallas:
            resp = (t["respuesta"] or "").replace("\n", " ").replace("|", "/")[:160]
            l.append(f"| {t['id']} | {t['motivo']} | {resp} |")
    return "\n".join(l) + "\n"


__all__ = ["correr", "guardar", "markdown", "formato"]
