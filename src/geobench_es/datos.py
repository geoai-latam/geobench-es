"""
El municipio sintético de San Isidro del Valle.

Todo sale de una semilla: mismos lotes, mismas construcciones y mismos colegios en cada computador.
Las coordenadas están en MAGNA-SIRGAS 2018 / Origen Nacional (EPSG:9377), en metros, como el
catastro colombiano. El municipio no existe: sus nombres son inventados y no hay datos de nadie.

Trae trampas a propósito, de las que no lanzan error:
- «predios_geo» repite los lotes en grados (EPSG:4326), como los publican muchos portales:
  un área calculada ahí sale en grados cuadrados.
- «construcciones.pisos» tiene vacíos (NULL): un promedio que los cuente como cero miente.
- «lotes.area_registrada» es la cifra del registro, no la del polígono: no siempre coinciden.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path

import duckdb

SEMILLA = 20260810
X0, Y0 = 4_883_000.0, 2_051_000.0        # esquina SO del casco urbano, EPSG:9377
MANZANA = 100.0                            # lado de la manzana, m
CALLE = 14.0                               # ancho de calle, m
COLUMNAS, FILAS = 12, 10

BARRIOS = ["El Carmen", "La Esperanza", "San José", "Villa Nueva"]
USOS = ["residencial", "residencial", "residencial", "residencial", "comercial", "comercial", "dotacional", "industrial"]


@dataclass
class Rect:
    x0: float
    y0: float
    x1: float
    y1: float

    def wkt(self) -> str:
        return (f"POLYGON(({self.x0:.2f} {self.y0:.2f}, {self.x1:.2f} {self.y0:.2f}, {self.x1:.2f} {self.y1:.2f}, "
                f"{self.x0:.2f} {self.y1:.2f}, {self.x0:.2f} {self.y0:.2f}))")

    @property
    def area(self) -> float:
        return (self.x1 - self.x0) * (self.y1 - self.y0)


def _barrio(col: int, fila: int) -> str:
    return BARRIOS[(1 if col >= COLUMNAS // 2 else 0) + (2 if fila >= FILAS // 2 else 0)]


def _centro(wkt: str) -> tuple[float, float]:
    pares = [tuple(map(float, p.split())) for p in wkt[wkt.index("((") + 2:wkt.index("))")].split(", ")]
    xs, ys = [p[0] for p in pares], [p[1] for p in pares]
    return (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2


def generar() -> dict[str, list[dict]]:
    """Las filas de cada tabla, deterministas."""
    rnd = random.Random(SEMILLA)
    paso = MANZANA + CALLE
    manzanas, lotes, construcciones = [], [], []
    n_lote = n_con = 0
    for fila in range(FILAS):
        for col in range(COLUMNAS):
            mx0, my0 = X0 + col * paso, Y0 + fila * paso
            cod_mz = f"76{fila:02d}{col:03d}"
            barrio = _barrio(col, fila)
            manzanas.append(dict(codigo=cod_mz, barrio=barrio, wkt=Rect(mx0, my0, mx0 + MANZANA, my0 + MANZANA).wkt()))
            for hilera in range(2):  # dos hileras de lotes, de frente variable
                x = mx0
                ly0 = my0 + hilera * MANZANA / 2
                while x < mx0 + MANZANA - 1:
                    frente = min(rnd.choice([8, 10, 12, 12, 15, 20]), mx0 + MANZANA - x)
                    r = Rect(x, ly0, x + frente, ly0 + MANZANA / 2)
                    x += frente
                    n_lote += 1
                    cod_lote = f"{cod_mz}{n_lote:05d}"
                    # el registro trae el área redondeada y, en 1 de cada 8, una cifra menor (la de una
                    # escritura vieja, antes de un englobe): sumar el registro subestima el área real
                    area_reg = round(r.area) if rnd.random() > 1 / 8 else round(r.area * rnd.uniform(0.6, 0.95))
                    uso = rnd.choice(USOS)
                    lotes.append(dict(codigo=cod_lote, manzana=cod_mz, barrio=barrio, uso=uso,
                                      area_registrada=area_reg, wkt=r.wkt()))
                    for k in range(rnd.choices([0, 1, 2], weights=[1, 7, 2])[0]):
                        ancho = (r.x1 - r.x0) / 2
                        cx0 = r.x0 + 1 + k * ancho
                        cx1 = cx0 + ancho - 2
                        cy0 = r.y0 + 3
                        cy1 = r.y1 - rnd.uniform(5, 20)
                        pisos = max(1, int(rnd.paretovariate(1.6)))
                        if uso == "comercial":
                            pisos += rnd.randint(0, 6)
                        pisos = min(pisos, 32)
                        n_con += 1
                        construcciones.append(dict(
                            id=n_con, lote=cod_lote,
                            pisos=None if rnd.random() < 0.06 else pisos,
                            altura_m=round(pisos * 2.8 + rnd.uniform(0, 1.5), 1),
                            sotanos=rnd.choices([0, 1, 2, 3], weights=[85, 10, 4, 1])[0] if pisos >= 4 else 0,
                            anio=rnd.randint(1955, 2025),
                            wkt=Rect(cx0, cy0, cx1, cy1).wkt()))
    dot = [l for l in lotes if l["uso"] == "dotacional"]
    rnd.shuffle(dot)
    equipamientos = []
    for tipo, n in [("colegio", 9), ("hospital", 2), ("centro de salud", 4), ("biblioteca", 3), ("estación de policía", 2)]:
        for j in range(n):
            l = dot.pop()
            cx, cy = _centro(l["wkt"])
            equipamientos.append(dict(id=len(equipamientos) + 1, tipo=tipo, nombre=f"{tipo.capitalize()} {j + 1}",
                                      barrio=l["barrio"], wkt=f"POINT({cx:.2f} {cy:.2f})"))
    rio = [(X0 - 200 + i * 80, Y0 - 150 + i * 62 + 25 * math.sin(i / 2.0)) for i in range(25)]
    rios = [dict(nombre="Río Claro", wkt="LINESTRING(" + ", ".join(f"{x:.2f} {y:.2f}" for x, y in rio) + ")")]
    return dict(manzanas=manzanas, lotes=lotes, construcciones=construcciones, equipamientos=equipamientos, rios=rios)


DESCRIPCION = {
    "manzanas": "Manzanas del casco urbano. codigo, barrio, geom (EPSG:9377, metros).",
    "lotes": "Lotes catastrales. codigo, manzana, barrio, uso, area_registrada (m², la cifra del registro), geom (EPSG:9377).",
    "construcciones": "Construcciones. id, lote (código del lote), pisos (puede ser NULL), altura_m, sotanos, anio, geom (EPSG:9377).",
    "equipamientos": "Equipamientos. id, tipo, nombre, barrio, geom (punto, EPSG:9377).",
    "rios": "Ríos. nombre, geom (línea, EPSG:9377).",
    "barrios": "Barrios. nombre, geom (EPSG:9377).",
    "predios_geo": "Los mismos lotes publicados en grados: codigo, barrio, geom (EPSG:4326, lon/lat).",
}


def _tipo(registros: list[dict], col: str) -> str:
    v = next((r[col] for r in registros if r[col] is not None), "")
    return "BIGINT" if isinstance(v, int) else "DOUBLE" if isinstance(v, float) else "VARCHAR"


def construir(ruta: Path | str) -> Path:
    """Escribe la base DuckDB del municipio en «ruta» (la sobrescribe)."""
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    for f in (ruta, ruta.with_suffix(ruta.suffix + ".wal")):
        if f.exists():
            f.unlink()
    filas = generar()
    con = duckdb.connect(str(ruta))
    con.execute("INSTALL spatial; LOAD spatial;")
    for tabla, registros in filas.items():
        cols = [c for c in registros[0] if c != "wkt"]
        defs = ", ".join(f"{c} {_tipo(registros, c)}" for c in cols)
        con.execute(f"CREATE TABLE _{tabla} ({defs}, wkt VARCHAR)")
        con.executemany(f"INSERT INTO _{tabla} VALUES ({', '.join('?' * (len(cols) + 1))})",
                        [[r[c] for c in cols] + [r["wkt"]] for r in registros])
        con.execute(f"CREATE TABLE {tabla} AS SELECT * EXCLUDE (wkt), ST_GeomFromText(wkt) AS geom FROM _{tabla}")
        con.execute(f"DROP TABLE _{tabla}")
    con.execute("CREATE TABLE barrios AS SELECT barrio AS nombre, ST_Union_Agg(geom) AS geom FROM manzanas GROUP BY barrio")
    con.execute("""CREATE TABLE predios_geo AS
        SELECT codigo, barrio, ST_Transform(geom, 'EPSG:9377', 'EPSG:4326', always_xy := true) AS geom FROM lotes""")
    con.execute("CREATE TABLE _descripcion (tabla VARCHAR, descripcion VARCHAR)")
    con.executemany("INSERT INTO _descripcion VALUES (?, ?)", list(DESCRIPCION.items()))
    con.close()
    return ruta


def esquema_texto(con: duckdb.DuckDBPyConnection) -> str:
    """El esquema en texto, para dárselo a un agente."""
    lineas = []
    for tabla, desc in con.execute("SELECT tabla, descripcion FROM _descripcion ORDER BY tabla").fetchall():
        cols = con.execute(f"DESCRIBE {tabla}").fetchall()
        lineas.append(f"- {tabla}: {desc}\n  columnas: " + ", ".join(f"{c[0]} {c[1]}" for c in cols))
    return "\n".join(lineas)
