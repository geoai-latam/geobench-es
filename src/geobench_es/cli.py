"""geobench-es: genera el municipio, corre un agente y escribe el informe."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__, datos
from .agentes import crear
from .correr import correr, guardar
from .tareas import cargar

BASE = Path("build/municipio.duckdb")


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(prog="geobench-es", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="orden", required=True)

    d = sub.add_parser("datos", help="genera la base del municipio sintético")
    d.add_argument("--base", default=str(BASE))

    c = sub.add_parser("correr", help="corre un agente sobre las tareas")
    c.add_argument("--agente", default="oraculo", help="oraculo · llm · cmd:<comando> · URL http(s)")
    c.add_argument("--base", default=str(BASE))
    c.add_argument("--tareas", default=None, help="archivo o carpeta de tareas (por defecto, las del paquete)")
    c.add_argument("--solo", default="", help="ids separados por coma")
    c.add_argument("--categoria", default="", help="categorías separadas por coma")
    c.add_argument("--repeticiones", type=int, default=1)
    c.add_argument("--salida", default="resultados")

    t = sub.add_parser("tareas", help="lista las tareas")
    t.add_argument("--tareas", default=None)

    w = sub.add_parser("web", help="escribe los datos de la página (web/datos)")
    w.add_argument("--base", default=str(BASE))
    w.add_argument("--salida", default="web")
    w.add_argument("resultados", nargs="*", help="informes .json a publicar en la tabla")

    a = p.parse_args(argv)
    if a.orden == "datos":
        ruta = datos.construir(a.base)
        print(f"base escrita en {ruta}")
        return 0
    if a.orden == "tareas":
        for x in cargar(a.tareas):
            print(f"{x['id']:<34} {x['categoria']:<11} {x['pregunta']}")
        return 0
    if a.orden == "web":
        from .web import escribir
        escribir(a.base, a.salida, [Path(r) for r in a.resultados])
        print(f"datos de la página en {a.salida}/datos")
        return 0
    if not Path(a.base).exists():
        print(f"no existe {a.base}: generándola primero")
        datos.construir(a.base)
    tareas = cargar(a.tareas, solo=[s for s in a.solo.split(",") if s], categorias=[s for s in a.categoria.split(",") if s])
    informe = correr(crear(a.agente), tareas, a.base, a.repeticiones)
    j, m = guardar(informe, a.salida)
    print(f"\n{informe['aciertos']} de {informe['total']} ({informe['puntaje'] * 100:.1f} %) · informe en {m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
