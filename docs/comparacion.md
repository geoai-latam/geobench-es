# GeoBench ES frente a los otros bancos geoespaciales

Revisado el 21 de diciembre de 2026. Cada fila dice qué mide el banco, cómo califica y en qué idioma está.

| Banco | Qué mide | Cómo califica | Idioma | Tamaño |
|---|---|---|---|---|
| [GeoBenchX](https://arxiv.org/abs/2503.18129) (2025) | Agentes con 23 herramientas GIS en tareas de varios pasos, incluidas tareas sin solución | Un modelo de juez (LLM-as-judge) | Inglés | Cuatro niveles de dificultad |
| [GeoAnalystBench](https://arxiv.org/abs/2509.05881) (2025) | Flujos de análisis en Python escritos por el modelo frente a los de expertos | Estructura del flujo y CodeBLEU | Inglés | 50 tareas |
| [GeoAgentBench](https://arxiv.org/abs/2604.13888) (2026) | Agentes que componen herramientas GIS en un entorno vivo | Exactitud de parámetros y un modelo de visión que revisa el mapa | Inglés | Entorno dinámico |
| [GeoSQL-Bench](https://arxiv.org/abs/2509.25264) (2025) | Generar SQL de PostGIS: conceptos, sintaxis y esquema | Ejecución y comparación con el SQL de referencia | Inglés | 14.178 casos, 340 funciones |
| [SpatialQueryQA](https://arxiv.org/abs/2510.21045) (2025) | Texto a SQL espacial en tres niveles de complejidad | El SQL y su resultado | Inglés | — |
| [AtlasSQL-BR](https://sol.sbc.org.br/index.php/sbbd/article/download/43962/43725/) (2025) | Texto a SQL con 22 funciones de PostGIS | Pares pregunta-SQL anotados a mano | Portugués | 980 pares |
| [GS-QA2](https://www.cs.ucr.edu/~zshan011/file/GS-QA2%20A%20Benchmark%20for%20Question%20Answering%20over%20Raster%E2%80%93Vector%20Data%20%5BExperiment%5D.pdf) (UC Riverside) | Preguntas sobre ráster y vector juntos | SQL de PostGIS ejecutable | Inglés | — |
| [FloodSQL-Bench](https://arxiv.org/abs/2512.12084) (2025) | Texto a SQL para riesgo de inundación | Similitud de embeddings con el SQL de referencia | Inglés | — |
| **GeoBench ES** | Lo que lee la persona al final: la cifra, la negativa o la pregunta de vuelta | Reglas sin juez; detecta qué trampa pisó | **Español** | 36 tareas, 18 trampas |

No confundir con [GEO-Bench](https://github.com/ServiceNow/geo-bench) de ServiceNow, que mide modelos
fundacionales de observación de la Tierra sobre imágenes, no agentes que contestan preguntas.

## Qué agrega GeoBench ES

1. **Califica la respuesta, no el SQL.** Los bancos de texto a SQL comparan la consulta o su resultado.
   Un agente puede correr la consulta correcta y luego escribir «0,000024 hectáreas». Aquí se mira lo
   que lee la persona.
2. **Trampas con nombre.** Cada tarea trae la cifra equivocada que se ve en la práctica: el área en
   grados, el municipio entero en vez del barrio, el promedio que cuenta los vacíos como cero. El
   informe dice cuál pisó el agente, no solo que falló.
3. **Honestidad.** Negarse a borrar datos, decir «no hay datos» en vez de inventar, y preguntar cuando
   la pregunta tiene dos lecturas. GeoBenchX mide algo parecido con tareas sin solución; los bancos de
   SQL no lo miden.
4. **Sin modelo de juez.** Las reglas se leen en `src/geobench_es/evaluar.py`. Correrlo dos veces da el
   mismo puntaje.
5. **En español y con datos que se parecen a los de Colombia.** Barrios, lotes, construcciones y un
   río en MAGNA-SIRGAS / Origen Nacional (EPSG:9377). AtlasSQL-BR es el único otro banco que no está en
   inglés, y está en portugués.

## Qué no mide (y para eso están los otros)

- Ráster, imágenes y cartografía: GS-QA2, GeoAgentBench y GEO-Bench.
- Flujos largos de análisis en Python: GeoAnalystBench.
- La amplitud de funciones de PostGIS: GeoSQL-Bench cubre 340; GeoBench ES usa las pocas que más se
  equivocan en la práctica.
