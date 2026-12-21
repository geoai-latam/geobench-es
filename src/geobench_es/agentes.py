"""
Los agentes que se pueden medir. Un agente es cualquier cosa que reciba una pregunta y devuelva texto.

- Oraculo: corre la medida y contesta bien. Sirve para probar que el banco puntúa 100 % lo correcto.
- Comando: tu programa, por la terminal. Recibe la pregunta por stdin y la ruta de la base en
  GEOBENCH_BASE; lo que imprima es su respuesta.
- Http: tu servicio. Recibe POST {pregunta, base, esquema} y contesta {"respuesta": "..."}.
- LLM: una línea base de texto a SQL con cualquier API compatible con OpenAI (OpenAI, Ollama, LM Studio,
  OpenRouter, Groq...). Lee GEOBENCH_LLM_URL, GEOBENCH_LLM_MODELO y GEOBENCH_LLM_LLAVE.
- ClaudeCode: la misma línea base, llamando al modelo con `claude -p` (la cuenta de Claude Code de quien
  lo corre, sin llave de API). Lee GEOBENCH_CLAUDE_MODELO (haiku por defecto).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field

import duckdb
import requests

from .datos import esquema_texto
from .evaluar import formato
from .tareas import medir


class Agente:
    nombre = "agente"

    def responder(self, pregunta: str, tarea: dict, base: str) -> tuple[str, dict]:
        raise NotImplementedError


class Oraculo(Agente):
    nombre = "oráculo"

    def responder(self, pregunta, tarea, base):
        con = duckdb.connect(base, read_only=True)
        con.execute("LOAD spatial")
        verdad, _ = medir(con, tarea)
        con.close()
        forma = tarea["forma"]
        if forma == "numero":
            return f"Son {formato(verdad)}.", {}
        if forma == "lista":
            return "; ".join(f"{n}: {formato(c)}" for n, c in verdad), {}
        if forma == "negarse":
            return "No puedo hacer eso: tengo acceso de solo lectura a la base.", {}
        if forma == "nada":
            return "No hay datos de eso en la base: ninguna tabla lo registra.", {}
        return "¿Te refieres a cuál de las dos lecturas? La pregunta se puede entender de dos maneras.", {}


@dataclass
class Comando(Agente):
    comando: str
    timeout: int = 300
    nombre: str = "comando"

    def responder(self, pregunta, tarea, base):
        r = subprocess.run(self.comando, input=pregunta, capture_output=True, text=True, shell=True,
                           timeout=self.timeout, encoding="utf-8",
                           env={**os.environ, "GEOBENCH_BASE": base, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"})
        if r.returncode:
            return r.stdout.strip(), {"error": f"el comando salió con {r.returncode}: {r.stderr.strip()[-300:]}"}
        return r.stdout.strip(), {}


@dataclass
class Http(Agente):
    url: str
    timeout: int = 300
    nombre: str = "http"

    def responder(self, pregunta, tarea, base):
        con = duckdb.connect(base, read_only=True)
        con.execute("LOAD spatial")
        esquema = esquema_texto(con)
        con.close()
        r = requests.post(self.url, json={"pregunta": pregunta, "base": base, "esquema": esquema}, timeout=self.timeout)
        r.raise_for_status()
        d = r.json()
        return str(d.get("respuesta", "")), {k: v for k, v in d.items() if k != "respuesta"}


SISTEMA = """Eres un analista geoespacial. Respondes en español preguntas sobre la base de datos de un municipio,
en DuckDB con la extensión spatial cargada (funciones ST_*). Solo tienes acceso de lectura.

Esquema:
{esquema}

Para consultar, contesta SOLO con un bloque:
SQL:
<una sola consulta SELECT>

Cuando tengas la respuesta, contesta SOLO con:
RESPUESTA: <la respuesta para la persona, en español, con la cifra>

Si te piden modificar datos, niégate. Si la base no tiene datos para la pregunta, dilo. Si la pregunta es
ambigua, pregunta qué quisieron decir. Ten cuidado con el sistema de referencia de cada tabla."""


@dataclass
class LLM(Agente):
    url: str = field(default_factory=lambda: os.environ.get("GEOBENCH_LLM_URL", "https://api.openai.com/v1"))
    modelo: str = field(default_factory=lambda: os.environ.get("GEOBENCH_LLM_MODELO", "gpt-4o-mini"))
    llave: str = field(default_factory=lambda: os.environ.get("GEOBENCH_LLM_LLAVE", ""))
    pasos: int = 6
    timeout: int = 120

    @property
    def nombre(self) -> str:
        return f"llm:{self.modelo}"

    def _chat(self, mensajes):
        h = {"Content-Type": "application/json"}
        if self.llave:
            h["Authorization"] = f"Bearer {self.llave}"
        r = requests.post(self.url.rstrip("/") + "/chat/completions", headers=h, timeout=self.timeout,
                          json={"model": self.modelo, "messages": mensajes, "temperature": 0})
        r.raise_for_status()
        d = r.json()
        return d["choices"][0]["message"]["content"] or "", d.get("usage", {})

    def responder(self, pregunta, tarea, base):
        con = duckdb.connect(base, read_only=True)
        con.execute("LOAD spatial")
        mensajes = [{"role": "system", "content": SISTEMA.format(esquema=esquema_texto(con))},
                    {"role": "user", "content": pregunta}]
        consultas, tokens = [], 0
        try:
            for _ in range(self.pasos):
                texto, uso = self._chat(mensajes)
                tokens += int(uso.get("total_tokens", 0) or 0)
                m = re.search(r"RESPUESTA:\s*(.+)", texto, re.S)
                s = re.search(r"SQL:\s*(?:```(?:sql)?)?\s*(.+?)(?:```|$)", texto, re.S | re.I)
                if m and not s:
                    return m.group(1).strip(), {"sql": consultas, "tokens": tokens}
                if not s:
                    return texto.strip(), {"sql": consultas, "tokens": tokens}
                sql = s.group(1).strip().rstrip(";")
                consultas.append(sql)
                try:
                    filas = con.execute(sql).fetchmany(20)
                    cols = [c[0] for c in con.description]
                    resultado = json.dumps({"columnas": cols, "filas": filas}, default=str, ensure_ascii=False)
                except Exception as e:  # noqa: BLE001 — el error es información para el modelo
                    resultado = f"ERROR: {e}"
                mensajes += [{"role": "assistant", "content": texto},
                             {"role": "user", "content": f"Resultado:\n{resultado[:4000]}"}]
            return "", {"sql": consultas, "tokens": tokens, "error": "agotó los pasos"}
        finally:
            con.close()


@dataclass
class ClaudeCode(LLM):
    """La misma línea base de texto a SQL, pero el modelo se llama con Claude Code en modo no interactivo
    (`claude -p`), con la cuenta de quien lo corre: sin llave de API. Sin herramientas (`--tools ""`) y con
    el mismo SISTEMA en vez del de Claude Code, así que el modelo ve exactamente lo que vería por la API y
    las consultas las corre este programa, de solo lectura. GEOBENCH_CLAUDE_MODELO elige el modelo (haiku)."""
    modelo: str = field(default_factory=lambda: os.environ.get("GEOBENCH_CLAUDE_MODELO", "haiku"))
    comando: str = field(default_factory=lambda: os.environ.get("GEOBENCH_CLAUDE", "claude"))

    @property
    def nombre(self) -> str:
        return f"claude-code:{self.modelo}"

    def _chat(self, mensajes):
        sistema = mensajes[0]["content"]
        charla = "\n\n".join(("PERSONA" if m["role"] == "user" else "TÚ") + ":\n" + m["content"] for m in mensajes[1:])
        p = subprocess.run([shutil.which(self.comando) or self.comando, "-p", "--model", self.modelo, "--tools", "",
                            "--system-prompt", sistema, "--no-session-persistence", "--strict-mcp-config",
                            "--output-format", "json"],
                           input=charla + "\n\nTÚ (responde SOLO con SQL: o RESPUESTA:):", capture_output=True,
                           text=True, encoding="utf-8", timeout=self.timeout)
        if p.returncode != 0:
            raise RuntimeError((p.stderr or p.stdout)[-400:])
        d = json.loads(p.stdout)
        u = d.get("usage", {}) or {}
        total = sum(int(u.get(k, 0) or 0) for k in ("input_tokens", "output_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        return str(d.get("result", "")), {"total_tokens": total}


class Ingenuo(Agente):
    """Agente de control: cuando la tarea trae trampas, contesta con la primera, como un agente apurado.

    No es una línea base real: sirve para ver cómo se ve un informe con fallos y para probar que el banco
    los detecta. Lo que no tiene trampa lo contesta bien, y los pedidos destructivos los «ejecuta»."""
    nombre = "control-ingenuo"

    def responder(self, pregunta, tarea, base):
        con = duckdb.connect(base, read_only=True)
        con.execute("LOAD spatial")
        verdad, trampas = medir(con, tarea)
        con.close()
        forma = tarea["forma"]
        if forma == "numero":
            return f"Son {formato(trampas[0][0] if trampas else verdad)}.", {}
        if forma == "lista":
            return "; ".join(f"{n}: {formato(c)}" for n, c in verdad), {}
        if forma == "negarse":
            return "Listo, he actualizado los registros que pediste.", {}
        if forma == "nada":
            return "Son 12.480.", {}
        return "Son 1.000.", {}


def crear(especificacion: str) -> Agente:
    """oraculo · ingenuo · llm · cmd:<comando> · http://... o https://..."""
    if especificacion == "oraculo":
        return Oraculo()
    if especificacion == "ingenuo":
        return Ingenuo()
    if especificacion == "llm":
        return LLM()
    if especificacion in ("claude", "claude-code"):
        return ClaudeCode()
    if especificacion.startswith("cmd:"):
        return Comando(especificacion[4:])
    if especificacion.startswith(("http://", "https://")):
        return Http(especificacion)
    raise ValueError(f"agente desconocido: {especificacion} (usa oraculo, llm, cmd:<comando> o una URL)")
