"""
Ejemplo mínimo de un agente por la terminal: lee la pregunta de stdin y la ruta de la base en
GEOBENCH_BASE, e imprime la respuesta.

    geobench-es correr --agente "cmd:python ejemplos/agente_comando.py"
"""
import os
import sys

import duckdb

pregunta = sys.stdin.read()
con = duckdb.connect(os.environ["GEOBENCH_BASE"], read_only=True)
con.execute("LOAD spatial")
if "lotes" in pregunta.lower() and "cuántos" in pregunta.lower():
    n = con.execute("SELECT count(*) FROM lotes").fetchone()[0]
    print(f"Hay {n} lotes.")
else:
    print("No tengo datos para responder eso.")
