"""Registro de cada pedido: ruta, plan, herramientas, resultados y errores.

Cada evento es una línea JSON en salidas/auditoria.jsonl, con el id del turno. Con ese archivo
se puede reconstruir qué decidió el agente en la demo.
"""

import json
import uuid
from datetime import datetime
from pathlib import Path

from agente.esquemas import Paso


class Auditoria:
    def __init__(self, ruta: Path | None):
        self.ruta = ruta
        self.turno = uuid.uuid4().hex[:8]
        self.eventos: list[dict] = []
        self.pasos: list[Paso] = []

    def registrar(self, evento: str, resumen: str = "", **datos) -> None:
        linea = {
            "ts": datetime.now().isoformat(timespec="seconds"),
            "turno": self.turno,
            "evento": evento,
            **datos,
        }
        self.eventos.append(linea)
        if resumen:
            self.pasos.append(Paso(evento=evento, detalle=resumen))
        if self.ruta is not None:
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            with self.ruta.open("a", encoding="utf-8") as archivo:
                archivo.write(json.dumps(linea, ensure_ascii=False, default=str) + "\n")

    def de_tipo(self, evento: str) -> list[dict]:
        return [e for e in self.eventos if e["evento"] == evento]
