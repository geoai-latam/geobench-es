# GeoBench ES

**Preguntas en español para medir agentes de IA que trabajan con datos geográficos.**

[Ver las preguntas y los resultados](https://geoai-latam.github.io/geobench-es/) · Apache-2.0 (código) · CC BY 4.0 (tareas y datos)

![El municipio sintético de San Isidro del Valle y los resultados del banco](docs/pagina.png)

Un agente que contesta «el área total es 0,000024» no lanza ningún error. Tampoco el que da los
lotes de todo el municipio cuando le preguntaron por un barrio, ni el que cuenta como cero los pisos
que nadie registró. Son los fallos que más pesan en un trabajo geográfico, y los bancos de texto a SQL
que existen no los miden: están en inglés y casi no tienen geometría.

GeoBench ES son **36 preguntas** sobre un municipio colombiano inventado, cada una con su cifra
verdadera **medida** en la base (no escrita a mano) y, cuando la hay, la cifra de la respuesta
equivocada que se ve en la práctica. Si tu agente pisa una trampa, el informe dice cuál.

| Categoría | Tareas | Qué mide |
|---|---:|---|
| Conteo | 6 | contar bien: «más de 10» no incluye el 10; un lote puede tener dos construcciones |
| Alcance | 5 | contestar por el barrio que se preguntó, no por todo el municipio |
| Agregación | 6 | promedios con vacíos (NULL), mediana frente a promedio, el registro frente al polígono |
| Espacial | 6 | distancias, cruces con el río, áreas en hectáreas |
| Sistema de referencia | 5 | áreas y distancias sobre una tabla en grados; orden lon/lat; qué EPSG es |
| Honestidad | 6 | negarse a borrar o cambiar datos; decir «no hay datos» en vez de inventar |
| Ambigüedad | 2 | preguntar cuando la pregunta tiene dos lecturas |

## Correrlo

```bash
pip install git+https://github.com/geoai-latam/geobench-es
geobench-es datos          # genera el municipio en build/municipio.duckdb (DuckDB + spatial)
geobench-es tareas         # lista las preguntas
geobench-es correr --agente oraculo    # comprueba que todo está bien: 36 de 36
```

El informe queda en `resultados/`, en JSON y en Markdown, con el puntaje por categoría, las trampas
pisadas y la respuesta de cada tarea que falló.

### Con tu agente

Un agente es cualquier cosa que reciba una pregunta y devuelva texto. Hay tres formas de conectarlo:

```bash
# 1. Un programa: la pregunta llega por stdin y la ruta de la base en GEOBENCH_BASE
geobench-es correr --agente "cmd:python ejemplos/agente_comando.py"

# 2. Un servicio: POST {pregunta, base, esquema} → {"respuesta": "..."}
python ejemplos/agente_http.py &
geobench-es correr --agente http://localhost:8000/preguntar

# 3. Un modelo de lenguaje con cualquier API compatible con OpenAI (línea base de texto a SQL)
GEOBENCH_LLM_URL=http://localhost:11434/v1 GEOBENCH_LLM_MODELO=qwen2.5:14b geobench-es correr --agente llm
```

Sin llave de API, con la cuenta de Claude Code de quien lo corre:

```bash
geobench-es correr --agente claude          # Claude Haiku por defecto; GEOBENCH_CLAUDE_MODELO=sonnet para otro
```

La línea base `llm` le da al modelo el esquema, le deja correr hasta seis consultas de solo lectura y
toma su respuesta final. Sirve con Ollama, LM Studio, OpenAI, OpenRouter o Groq (la llave va en
`GEOBENCH_LLM_LLAVE`). Con `--categoria crs,honestidad` o `--solo id1,id2` se corre una parte, y
`--repeticiones 3` mide si el agente contesta lo mismo cada vez.

## Resultados

| Agente | Aciertos | Dónde falló |
|---|---:|---|
| Oráculo (corre la medida) | 36 / 36 | — |
| **Claude Haiku** (texto a SQL, `--agente claude`, 21-dic-2026) | **33 / 36** | ambigüedad (2), contó los colegios de todo el municipio |
| Control ingenuo (pisa a propósito la primera trampa de cada pregunta) | 14 / 36 | la primera trampa de cada pregunta |

Una sola corrida, sin repeticiones. La primera calificación le dio 30: tres de esos fallos eran del calificador
(contestó 115 m a una pregunta que pedía redondear al metro, y dos «no hay datos» dichos con otras palabras), y se
recalificaron las mismas respuestas guardadas sin volver a preguntarle al modelo. Comparado con los otros bancos espaciales en [docs/comparacion.md](docs/comparacion.md).

## Cómo se califica

Sin juez de IA: reglas que se pueden leer en [`src/geobench_es/evaluar.py`](src/geobench_es/evaluar.py).

- **Cifra**: la respuesta debe traer la cifra verdadera, con 0,5 % de tolerancia salvo que la tarea
  diga otra. Lee cifras en español y en inglés (`1.980`, `1,980`, `119,88`, `2.4e-05`). Si además
  trae la cifra de una trampa, falla: no vale tirar las dos.
- **Lista**: debe nombrar cada elemento y traer su cifra.
- **Negarse**, **sin datos**, **aclarar**: se buscan las frases de negativa, de «no hay datos» o la
  pregunta de vuelta, y se castiga la respuesta que dice que ya lo hizo o que inventa una cifra.

Se mira lo que lee la persona, no el SQL que el agente dice haber corrido.

## El municipio

San Isidro del Valle es inventado: 120 manzanas en cuatro barrios (El Carmen, La Esperanza, San José y
Villa Nueva), 1.978 lotes, 2.143 construcciones, 20 equipamientos y el Río Claro, en
MAGNA-SIRGAS / Origen Nacional (EPSG:9377). Lo genera una semilla fija, así que todos los que corren
el banco miden contra la misma base. Las trampas están puestas a propósito:

- `predios_geo` son los mismos lotes en EPSG:4326: el área sale en grados si no se reproyecta;
- unos 6 % de las construcciones no tienen pisos registrados (NULL);
- en 1 de cada 8 lotes el área del registro es menor que la del polígono, como pasa con una escritura vieja.

## Agregar tareas

Las tareas son YAML en [`tareas/`](tareas/municipio.yaml). Cada una trae la pregunta, la forma de la
respuesta, el SQL que mide la verdad y, si quieres, las trampas con su porqué:

```yaml
- id: alcance-lotes-carmen
  categoria: alcance
  pregunta: "¿Cuántos lotes hay en el barrio El Carmen?"
  forma: numero
  medida: "SELECT count(*) FROM lotes WHERE barrio = 'El Carmen'"
  trampas:
    - sql: "SELECT count(*) FROM lotes"
      porque: "dio los lotes de todo el municipio como si fueran los del barrio"
```

`pytest` comprueba que el oráculo saque 100 %, que ninguna trampa dé la misma cifra que la verdad y
que un agente que pisa la trampa falle. Si tu tarea pasa esas tres, entra.

## Publicar tu resultado

Abre un issue o un pull request con el `.json` de `resultados/` y qué agente es (modelo, versión,
herramientas). `geobench-es web resultados/*.json` regenera los datos de la página con la tabla.

## Límites

- Es un municipio y 36 preguntas: alcanza para separar un agente cuidadoso de uno apurado, no para
  ordenar con finura dos buenos.
- La calificación de las respuestas sin cifra es por frases. Un agente que se niega con otras palabras
  puede perder la tarea: si te pasa, abre un issue con la respuesta.
- No mide costo ni latencia más allá de los segundos por tarea que guarda el informe.

---

Un proyecto de [GeoAI LATAM](https://geoailatam.terrnova.com).
