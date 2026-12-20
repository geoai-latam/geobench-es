"""
Ejemplo mínimo de un agente por HTTP para GeoBench ES (solo biblioteca estándar).

    python ejemplos/agente_http.py            # escucha en http://localhost:8000/preguntar
    geobench-es correr --agente http://localhost:8000/preguntar

Recibe {"pregunta", "base", "esquema"} y contesta {"respuesta"}. Este no sabe nada: dice que no
tiene datos. Reemplaza «contestar» por tu agente.
"""
import json
from http.server import BaseHTTPRequestHandler, HTTPServer


def contestar(pregunta: str, base: str, esquema: str) -> str:
    return "No tengo datos para responder eso."


class Manejador(BaseHTTPRequestHandler):
    def do_POST(self):
        cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        respuesta = contestar(cuerpo["pregunta"], cuerpo["base"], cuerpo["esquema"])
        datos = json.dumps({"respuesta": respuesta}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(datos)


if __name__ == "__main__":
    HTTPServer(("localhost", 8000), Manejador).serve_forever()
