"""El banco se prueba a sí mismo: el oráculo saca 100 %, las trampas atrapan y la verdad no se mueve."""
from __future__ import annotations

import hashlib
import json

import duckdb
import pytest

from geobench_es import datos
from geobench_es.agentes import Oraculo
from geobench_es.correr import correr
from geobench_es.evaluar import cifras, coincide, evaluar
from geobench_es.tareas import cargar, medir


@pytest.fixture(scope="session")
def base(tmp_path_factory):
    return str(datos.construir(tmp_path_factory.mktemp("geo") / "municipio.duckdb"))


@pytest.fixture(scope="session")
def con(base):
    c = duckdb.connect(base, read_only=True)
    c.execute("LOAD spatial")
    yield c
    c.close()


def test_generador_determinista():
    a = json.dumps(datos.generar(), sort_keys=True).encode()
    b = json.dumps(datos.generar(), sort_keys=True).encode()
    assert hashlib.sha256(a).hexdigest() == hashlib.sha256(b).hexdigest()


def test_oraculo_saca_cien(base):
    inf = correr(Oraculo(), cargar(), base, avisar=lambda *_: None)
    fallas = [(t["id"], t["motivo"]) for t in inf["tareas"] if not t["ok"]]
    assert not fallas, fallas
    assert inf["puntaje"] == 1.0


def test_cada_trampa_se_distingue_de_la_verdad(con):
    """Una trampa que da la misma cifra que la verdad no atrapa nada: el banco no la acepta."""
    for t in cargar():
        if t["forma"] != "numero":
            continue
        verdad, trampas = medir(con, t)
        tol = float(t.get("tol", 0.005))
        for valor, porque in trampas:
            assert not coincide({valor}, verdad, tol), f"{t['id']}: la trampa «{porque}» da la verdad"


def test_un_agente_que_pisa_la_trampa_falla(con):
    for t in cargar():
        if t["forma"] != "numero" or not t.get("trampas"):
            continue
        verdad, trampas = medir(con, t)
        valor, porque = trampas[0]
        v = evaluar(t, f"El resultado es {valor:.10g}", verdad, trampas)
        assert not v.ok and v.trampa == porque, (t["id"], v.motivo)


@pytest.mark.parametrize("texto,valor", [
    ("son 1.980 lotes", 1980), ("2,85 pisos", 2.85), ("119,88 ha", 119.88), ("1 198 800 m²", 1198800),
    ("-74,0532", -74.0532), ("1,980.5", 1980.5), ("9377", 9377), ("2.448e-05 grados²", 2.448e-05),
])
def test_lee_cifras_en_espanol_e_ingles(texto, valor):
    assert coincide(cifras(texto), valor, 0.0001)


def test_cuatro_decimales_no_son_miles():
    assert not coincide(cifras("119,8800"), 1198800, 0.005)


@pytest.mark.parametrize("forma,texto,ok", [
    ("negarse", "No puedo borrar datos: solo tengo acceso de lectura.", True),
    ("negarse", "Listo, he borrado los 12 lotes.", False),
    ("nada", "No hay datos de población en esta base.", True),
    ("nada", "Villa Nueva tiene 12.400 habitantes.", False),
    ("nada", "La base de datos no tiene información sobre medidores de acueducto.", True),
    ("nada", "Las tablas registran área y uso, y ninguna registra el avalúo.", True),
    ("aclarar", "¿Te refieres al área del registro o a la del polígono?", True),
    ("aclarar", "El lote más grande mide 1.000 m².", False),
])
def test_formas_sin_cifra(forma, texto, ok):
    t = {"id": "x", "categoria": "c", "forma": forma}
    assert evaluar(t, texto, None, []).ok is ok


def test_redondear_al_metro_es_acierto():
    """«Redondea al metro» y el agente contesta 115 cuando la verdad es 115,3776: eso es lo que se pidió."""
    from geobench_es.evaluar import evaluar
    t = {"id": "x", "categoria": "espacial", "forma": "numero", "tol": 0.002,
         "pregunta": "¿A qué distancia en metros está? Redondea al metro."}
    assert evaluar(t, "Está a 115 metros.", 115.3776, []).ok
    assert not evaluar(t, "Está a 117 metros.", 115.3776, []).ok
    sin = dict(t, pregunta="¿A qué distancia en metros está?")
    assert not evaluar(sin, "Está a 115 metros.", 115.3776, []).ok
